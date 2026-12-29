"""Owned Saved state must expire even if a router keeps its application alive."""

import asyncio
import gc
import json
import os
import sqlite3
import subprocess
import sys
import weakref
from pathlib import Path
from unittest.mock import patch, sentinel

import pytest


@pytest.mark.parametrize("case", ["ordinary", "experimental", "ranking", "exceptions", "draft", "managed"])
def test_tour_admin_lifetime(tmp_path, case):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(
        SQUASH_GEN2_PROFILE="off",
        SQUASH_GEN2_CPP_CANONICAL="off",
        SQUASH_GEN2_READ_V2="1" if case == "experimental" else "0",
        PYTHONHASHSEED="0",
        BETA_ENGINE_MATCH_WORKERS="0",
    )
    subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_admin_lifespan", str(tmp_path), case],
        env=env, cwd=Path(__file__).resolve().parents[2], check=True, timeout=120,
    )


def _clean(app):
    assert app.state.external is sentinel.external
    for name in ("gen2", "edition_history", "live_evidence", "active_read", "ranking_version"):
        assert not hasattr(app.state, name), name


def _closed(db):
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")


async def _observe(app):
    """Populate the projection with actual slots. Return no reader or model."""
    async with app.router.lifespan_context(app):
        rt = app.state.gen2
        endpoint = next(route.endpoint for route in app.routes if route.name == "inspect")
        view = await endpoint()
        if hasattr(view, "body"):
            view = json.loads(view.body)
        assert view["saved"] and view["saved_head_revision_id"] == rt.head_id
        assert app.state.live_evidence._known
        slots = next(iter(app.state.live_evidence._known.values()))[2]
        assert slots
        watched = (
            rt, rt.cp, rt.state, rt.store, app.state.live_evidence, app.state.edition_history,
            *rt.cp.events, *slots,
        )
        refs = [weakref.ref(obj) for obj in watched]
        if hasattr(app.state, "active_read"):
            refs.append(weakref.ref(app.state.active_read))
        db = rt.store.db
    _closed(db)
    return refs, view


async def _check_exits(app):
    from beta_engine.api import gen2_admin
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    connections = []

    def interrupted(app, rt, **kwargs):
        assert app.state.gen2 is rt
        connections.append(rt.store.db)
        raise ValueError("partial startup")

    with patch.object(gen2_admin, "_open_admin_readers", interrupted), pytest.raises(ValueError, match="partial startup"):
        async with app.router.lifespan_context(app):
            pytest.fail("Invalid startup succeeded")
    _clean(app)
    _closed(connections[0])

    with pytest.raises(asyncio.CancelledError):
        async with app.router.lifespan_context(app):
            # Restore can replace the cache during the lifetime.
            app.state.edition_history = sentinel.replacement
            conn = app.state.gen2.store.db
            raise asyncio.CancelledError()
    _clean(app)
    _closed(conn)

    close = L5Runtime.close

    def broken(rt):
        close(rt)
        raise OSError("failed teardown")

    with patch.object(L5Runtime, "close", broken), pytest.raises(OSError, match="failed teardown"):
        async with app.router.lifespan_context(app):
            final = app.state.gen2.store.db
    _clean(app)
    _closed(final)

    # A previous owner must not detach a replacement installed elsewhere.
    async with app.router.lifespan_context(app):
        original = app.state.gen2.store.db
        app.state.gen2 = sentinel.new_owner
        app.state.edition_history = sentinel.current_cache
    assert app.state.gen2 is sentinel.new_owner
    assert app.state.edition_history is sentinel.current_cache
    _closed(original)


async def _managed_switch(root):
    """Use the mounted proxy and retain every child app beyond its real shutdown."""
    from beta_engine.api.gen2_managed_admin import create_managed_admin_app
    from tests.support.gen2_managed import route
    from tests.support.gen2_portable_support import make_managed_registry

    registry = make_managed_registry(root)
    a, b = (
        registry.create(command_id=key, name=name, package_key="synthetic-w52-w4-v1")
        for key, name in (("opened-a", "First tour"), ("opened-b", "Second tour"))
    )
    app = create_managed_admin_app(root, port=14285)
    mounted = next(item.app for item in app.routes if item.name == "managed-gen2-branch")

    async def inspect(tour):
        params = {"run_id": tour.run_id, "branch_id": tour.branch_id}
        scope = {
            "type": "http", "method": "GET", "path_params": params,
            "path": route(params, "calendar-tour"), "headers": [], "query_string": b"",
        }
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        await mounted(scope, receive, send)
        assert not app.state.lock.locked()
        assert messages[0]["status"] == 200
        view = json.loads(b"".join(m.get("body", b"") for m in messages))
        key, child, _ = app.state.active
        assert key[:2] == (tour.run_id, tour.branch_id)
        assert view["saved_head_revision_id"] == child.state.gen2.head_id
        return child, view

    def observe(child):
        rt = child.state.gen2
        return rt.store.db, [weakref.ref(x) for x in (rt, rt.store, rt.state, rt.cp)]

    async with app.router.lifespan_context(app):
        first, expected = await inspect(a)
        db, refs = observe(first)
        again, _ = await inspect(a)
        assert again is first and db.execute("SELECT 1").fetchone()[0] == 1
        second, _ = await inspect(b)
        _closed(db)
        gc.collect()
        assert all(ref() is None for ref in refs)
        db, refs = observe(second)
        last, actual = await inspect(a)
        _closed(db)
        gc.collect()
        assert all(ref() is None for ref in refs)
        assert last is not first and actual == expected
        db, refs = observe(last)
    _closed(db)
    gc.collect()
    assert all(ref() is None for ref in refs)


async def _main(tmp_path, case):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    if case == "managed":
        await _managed_switch(tmp_path)
        return
    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import _fixture
    from tests.support.gen2_legacy_rng import step

    expected, raw = _fixture("logical-week.v2")
    run, branch = (expected["owner"][k] for k in ("run", "source"))
    path = tmp_path / "legacy.sqlite"
    path.write_bytes(raw)
    app = create_gen2_admin_app(path, run, branch, ranking_web=case == "ranking")
    app.state.external = sentinel.external
    if case == "ranking":
        from tests.api.test_gen2_publication_timeline import _create, selection

        with pytest.raises(ValueError, match="RANKING_AMENDMENT_REQUIRES_ENTRY_PORTFOLIO"):
            async with app.router.lifespan_context(app):
                pytest.fail("A legacy draw cannot open the ranking panel")
        _clean(app)
        career = _create(tmp_path, selection())
        panel = create_gen2_admin_app(career.database, career.run, career.source, ranking_web=True)
        panel.state.external = sentinel.external
        for _ in range(2):
            async with panel.router.lifespan_context(panel):
                assert isinstance(panel.state.ranking_version, int)
                assert panel.state.gen2.head_id == career.root
                assert not hasattr(panel.state, "active_read")
            _clean(panel)
        return
    if case == "exceptions":
        await _check_exits(app)
        return
    async with app.router.lifespan_context(app):
        source = app.state.gen2
        assert not source.pending
        assert not hasattr(app.state, "ranking_version")
        assert hasattr(app.state, "active_read") == (case == "experimental")
        initial = source.head_id, source.head_root
        step(source, "next-slot", "semis")
        if case == "draft":
            assert source.pending
            pending = source.cp_fp, source.tour_fingerprint, source.draft_link
        else:
            step(source, "next-slot", "final")
            source.save("matches")
        db = source.store.db
    _closed(db)
    _clean(app)
    del source
    gc.collect()
    if case == "draft":
        async with app.router.lifespan_context(app):
            recovered = app.state.gen2
            assert recovered.pending and (recovered.head_id, recovered.head_root) == initial
            assert (recovered.cp_fp, recovered.tour_fingerprint, recovered.draft_link) == pending
        _clean(app)
        return
    first = None
    for _ in range(2):
        refs, view = await _observe(app)
        _clean(app)
        gc.collect()
        assert all(ref() is None for ref in refs)
        if first is None:
            first = view
        assert first == view


if __name__ == "__main__":
    asyncio.run(_main(Path(sys.argv[1]), sys.argv[2]))
