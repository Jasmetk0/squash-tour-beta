from __future__ import annotations

import asyncio
import importlib
import sqlite3
import sys
from contextlib import asynccontextmanager, closing, contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from sqlalchemy import make_url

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


def _absolute_url(path):
    # Resolve before I/O. A literal '?' starts a query and SQLAlchemy 2.1
    # can also unescape an existing %xx in a POSIX or Windows directory.
    raw = str(path)
    for candidate in (raw, quote(raw, safe="/:")):
        if "?" in candidate:
            continue
        value = f"sqlite:///{candidate}"
        parsed = make_url(value)
        if parsed.database == raw and not parsed.query:
            return value
    raise ValueError("temporary path changed during SQLite URL parsing")


@contextmanager
def _observe_workers(patch):
    created = []
    original = FullSimulationTaskWorker.__init__

    def start(worker, *args, **kwargs):
        created.append(worker)
        original(worker, *args, **kwargs)

    patch.setattr(FullSimulationTaskWorker, "__init__", start)
    try:
        yield
        assert len(created) == 1
        assert created[0].stopping.is_set() and not created[0].thread.is_alive()
    finally:
        for worker in created:
            thread = getattr(worker, "thread", None)
            if thread is not None and thread.is_alive():
                worker.close()


@contextmanager
def _observe_builder(patch, expected, target="beta_engine.main.build_runtime"):
    # Record every attempted build, even if a failed first call is swallowed.
    attempts = []
    calls = []

    def observe(*, database_url=None):
        attempts.append(database_url)
        assert database_url == expected
        runtime = build_runtime(database_url=database_url)
        calls.append((database_url, runtime))
        return runtime

    with patch.context() as scoped:
        scoped.setattr(target, observe)
        try:
            with _observe_workers(scoped):
                yield calls
                assert attempts == [expected]
        finally:
            for _, runtime in calls:
                runtime.repository._engine.dispose()


def _verify_sqlite_file(engine, path):
    assert path.is_file() and path.stat().st_size > 0
    assert Path(engine.url.database).samefile(path)
    with engine.connect() as connection:
        databases = connection.exec_driver_sql("PRAGMA database_list")
        [main] = [filename for _, name, filename in databases if name == "main"]
        assert main and Path(main).samefile(path)
    # Check the durable table through a fresh reader. A TEMP table or view
    # visible on the application connection must not satisfy this assertion.
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as reader:
        [kind] = reader.execute(
            "SELECT type FROM main.sqlite_master WHERE name = 'branch_saved_revisions'"
        )
        assert kind == ("table",)
        columns = reader.execute("PRAGMA main.table_info(branch_saved_revisions)")
        required = {"revision_id", "run_id", "branch_id", "sequence", "content_hash", "payload_json"}
        assert required <= {row[1] for row in columns}


@asynccontextmanager
async def _running(app, calls, path):
    assert not calls and not path.exists() and not path.is_symlink()
    assert not hasattr(app.state, "runtime")
    assert not hasattr(app.state, "full_simulation_worker")
    async with app.router.lifespan_context(app):
        [(_, runtime)] = calls
        assert app.state.runtime is runtime
        _verify_sqlite_file(runtime.repository._engine, path)
        worker = app.state.full_simulation_worker
        assert isinstance(worker, FullSimulationTaskWorker)
        assert worker.factory is runtime.repository._session_factory
        assert worker.thread.is_alive() and not worker.stopping.is_set()
        yield worker


def _check_shutdown(worker):
    assert worker.stopping.is_set()
    assert not worker.thread.is_alive()


def _run_isolated(coroutine):
    # A caller may own an idle loop. The explicit factory leaves that binding
    # intact while the runner closes the loop used by this test.
    with asyncio.Runner(loop_factory=asyncio.new_event_loop) as runner:
        return runner.run(coroutine)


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
        _run_isolated(_normal_start(app, calls, tmp_path / "custom.db"))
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
            _run_isolated(_normal_start(reloaded.app, calls, tmp_path / "beta_engine.db"))
            assert [argument for argument, _ in calls] == [None]
    assert sys.modules["beta_engine.main"] is original is beta_engine.main


def test_lifespan_context_runs_startup_and_sets_runtime(monkeypatch, tmp_path) -> None:
    path = tmp_path / "lifespan-runtime.db"
    monkeypatch.chdir(tmp_path)
    url = _absolute_url(path)
    with _observe_builder(monkeypatch, url) as calls:
        app = create_app(database_url=url)
        _run_isolated(_normal_start(app, calls, path))
        assert [argument for argument, _ in calls] == [url]


@pytest.mark.pr_critical
@pytest.mark.parametrize("error", [RuntimeError, asyncio.CancelledError])
def test_lifespan_also_closes_the_real_worker_when_the_body_raises(monkeypatch, tmp_path, error):
    path = tmp_path / "interrupted.db"
    monkeypatch.chdir(tmp_path)
    url = _absolute_url(path)

    async def interrupt(app, calls):
        failure = error("interrupted request")
        with pytest.raises(error) as caught:
            async with _running(app, calls, path) as worker:
                raise failure
        assert caught.value is failure
        _check_shutdown(worker)

    with _observe_builder(monkeypatch, url) as calls:
        _run_isolated(interrupt(create_app(database_url=url), calls))
        assert [argument for argument, _ in calls] == [url]


@pytest.mark.pr_critical
def test_cancelling_a_running_lifespan_joins_its_worker(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "cancelled.db"
    url = _absolute_url(path)

    cancellations = []

    async def cancel(app, calls):
        async with _running(app, calls, path) as worker:
            task = asyncio.current_task()
            assert task.cancel("lifespan cancellation")
            try:
                await asyncio.sleep(0)
            except asyncio.CancelledError as exc:
                cancellations.append(exc)
                raise
        pytest.fail(f"cancellation swallowed by {worker!r}")

    with _observe_builder(monkeypatch, url) as calls:
        with pytest.raises(asyncio.CancelledError) as caught:
            _run_isolated(cancel(create_app(database_url=url), calls))
        [interrupted] = cancellations
        assert caught.value is interrupted
        assert caught.value.args == ("lifespan cancellation",)
        assert [argument for argument, _ in calls] == [url]
