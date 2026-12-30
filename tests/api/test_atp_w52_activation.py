"""Verify ownership of the real SQLite connection on failed Managed W52 activation."""

import asyncio
import sqlite3

import pytest

from beta_engine.api import gen2_managed_admin as admin
from beta_engine.api import gen2_managed_archives as archives
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env
from tests.support.gen2_managed import route
from tests.support.gen2_portable_support import make_managed_registry


def _closed(connection):
    try:
        assert connection.execute("SELECT 1").fetchone()[0] == 1
    except sqlite3.ProgrammingError as error:
        assert "closed" in str(error).lower()
        return True
    return False


@pytest.mark.pr_critical
@pytest.mark.parametrize("key", admin.profiles.W52_KEYS)
@pytest.mark.parametrize("fault", [ValueError, G2IntegrityError, G2ConflictError, asyncio.CancelledError])
def test_failed_w52_activation_closes_before_replace_and_can_reopen(tmp_path, monkeypatch, key, fault):
    registered, captured = [], []
    register = archives._register_sync_archive_routes
    binding = admin.profiles.imported_w52_binding

    def observe_registration(deps):
        registered.append(deps)
        register(deps)

    def interrupt(runtime, **options):
        assert binding(runtime, **options) is None
        captured.append((runtime.store.db, runtime.head_id))
        raise fault("Interrupted after W52 verification")

    async def probe(tour):
        with monkeypatch.context() as hooks:
            hooks.setattr(archives, "_register_sync_archive_routes", observe_registration)
            app = admin.create_managed_admin_app(tmp_path, port=14285)
        deps, = registered
        mounted = next(item.app for item in app.routes if item.name == "managed-gen2-branch")
        params = {"run_id": tour.run_id, "branch_id": tour.branch_id}
        events = []

        async def send(event):
            events.append(event)

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def open_status():
            events.clear()
            scope = {
                "type": "http", "method": "GET", "path_params": params, "headers": [], "query_string": b"",
                "path": route(params, "calendar-tour/opening-status"),
            }
            await mounted(scope, receive, send)
            status, = [event["status"] for event in events if event["type"] == "http.response.start"]
            return status

        async with app.router.lifespan_context(app):
            with monkeypatch.context() as hooks:
                hooks.setattr(admin.profiles, "imported_w52_binding", interrupt)
                if fault is asyncio.CancelledError:
                    with pytest.raises(asyncio.CancelledError):
                        await open_status()
                    assert not events
                else:
                    assert await open_status() == 409
            assert app.state.active is None and not app.state.lock.locked()
            (failed, head), = captured
            immediate = _closed(failed)
            guard = archives._verified_replacement_guard(deps)

            def reserve_only():
                with guard(tour.run_id):
                    pass

            await asyncio.to_thread(reserve_only)
            after_guard = _closed(failed)
            assert await open_status() == 200 and _closed(failed)
            live = app.state.active[1].state.gen2
            assert live.head_id == head and not _closed(live.store.db)
            assert await open_status() == 200 and app.state.active[1].state.gen2 is live
            connection = live.store.db
            await asyncio.to_thread(reserve_only)
            assert app.state.active is None and _closed(connection)
            assert await open_status() == 200
            last = app.state.active[1].state.gen2.store.db
            assert not _closed(last)
        assert _closed(last)
        assert (immediate, after_guard) == (True, True)

    with configured_l5_verification_env():
        tour = make_managed_registry(tmp_path).create(command_id="created", name="W52 open", package_key=key)
        asyncio.run(probe(tour))
