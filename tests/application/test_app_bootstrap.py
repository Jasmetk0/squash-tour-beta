from __future__ import annotations

import asyncio
import importlib
import sys
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import pytest
from sqlalchemy import inspect

import beta_engine
from beta_engine.api.deps import build_runtime
from beta_engine.application.full_simulation_tasks import FullSimulationTaskWorker
from beta_engine.main import create_app


def test_create_app_does_not_build_runtime_during_construction(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    build_calls: list[str | None] = []

    def fake_build_runtime(*, database_url: str | None = None):
        build_calls.append(database_url)
        raise AssertionError("build_runtime must not be called during create_app construction")

    monkeypatch.setattr("beta_engine.main.build_runtime", fake_build_runtime)

    app = create_app(database_url="sqlite:///construction-test.db")

    assert build_calls == []
    assert not hasattr(app.state, "runtime")
    assert not (tmp_path / "construction-test.db").exists()


@contextmanager
def _observe_builder(patch, expected, target="beta_engine.main.build_runtime"):
    # Observe the actual builder, including schema bootstrap. Reject a wrong
    # location before opening anything, even when testing the default URL.
    calls = []

    def observe(*, database_url=None):
        assert database_url == expected
        runtime = build_runtime(database_url=database_url)
        calls.append((database_url, runtime))
        return runtime

    with patch.context() as scoped:
        scoped.setattr(target, observe)
        try:
            yield calls
        finally:
            for _, runtime in calls:
                runtime.repository._engine.dispose()


@asynccontextmanager
async def _running(app, calls, path):
    assert not calls and not path.exists()
    assert not hasattr(app.state, "runtime")
    assert not hasattr(app.state, "full_simulation_worker")
    async with app.router.lifespan_context(app):
        [(_, runtime)] = calls
        assert app.state.runtime is runtime
        assert path.is_file() and path.stat().st_size > 0
        engine = runtime.repository._engine
        assert Path(engine.url.database).samefile(path)
        assert inspect(engine).has_table("branch_saved_revisions")
        worker = app.state.full_simulation_worker
        assert isinstance(worker, FullSimulationTaskWorker)
        assert worker.factory is runtime.repository._session_factory
        assert worker.thread.is_alive() and not worker.stopping.is_set()
        yield worker


def _check_shutdown(worker):
    try:
        assert worker.stopping.is_set()
        assert not worker.thread.is_alive()
    finally:
        if worker.thread.is_alive():
            worker.close()


async def _normal_start(app, calls, path):
    async with _running(app, calls, path) as worker:
        assert not worker.queue
    _check_shutdown(worker)


@pytest.mark.smoke
def test_create_app_builds_runtime_on_startup_with_passed_database_url(monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    url = "sqlite:///custom.db"
    with _observe_builder(monkeypatch, url) as calls:
        app = create_app(database_url=url)
        asyncio.run(_normal_start(app, calls, tmp_path / "custom.db"))
        assert [argument for argument, _ in calls] == [url]


def test_module_level_app_runtime_built_only_when_lifespan_starts(monkeypatch, tmp_path) -> None:
    # The ordinary module-level app has no explicit URL. Keep the fallback
    # SQLite file and any config lookup local to this test.
    original = sys.modules["beta_engine.main"]
    with monkeypatch.context() as isolated:
        isolated.chdir(tmp_path)
        isolated.delenv("SQUASH_ENGINE_MODE", raising=False)
        isolated.delenv("SQUASH_GEN1_DATABASE_URL", raising=False)
        isolated.delitem(sys.modules, "beta_engine.main")
        isolated.delattr(beta_engine, "main")
        with _observe_builder(isolated, None, "beta_engine.api.deps.build_runtime") as calls:
            fresh = importlib.import_module("beta_engine.main")
            assert not hasattr(fresh.app.state, "runtime")
            reloaded = importlib.reload(fresh)
            assert hasattr(reloaded, "app")
            asyncio.run(_normal_start(reloaded.app, calls, tmp_path / "beta_engine.db"))
            assert [argument for argument, _ in calls] == [None]
    assert sys.modules["beta_engine.main"] is original is beta_engine.main


def test_lifespan_context_runs_startup_and_sets_runtime(monkeypatch, tmp_path) -> None:
    path = tmp_path / "lifespan-runtime.db"
    url = f"sqlite:///{path}"
    with _observe_builder(monkeypatch, url) as calls:
        app = create_app(database_url=url)
        asyncio.run(_normal_start(app, calls, path))
        assert [argument for argument, _ in calls] == [url]


@pytest.mark.pr_critical
@pytest.mark.parametrize("error", [RuntimeError, asyncio.CancelledError])
def test_lifespan_also_closes_the_real_worker_when_the_body_raises(monkeypatch, tmp_path, error):
    path = tmp_path / "interrupted.db"
    url = f"sqlite:///{path}"

    async def interrupt(app, calls):
        failure = error("interrupted request")
        with pytest.raises(error) as caught:
            async with _running(app, calls, path) as worker:
                raise failure
        assert caught.value is failure
        _check_shutdown(worker)

    with _observe_builder(monkeypatch, url) as calls:
        asyncio.run(interrupt(create_app(database_url=url), calls))
        assert [argument for argument, _ in calls] == [url]
