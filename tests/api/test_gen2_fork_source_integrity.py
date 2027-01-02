"""A Fork must never publish an unreadable copy of the active Saved window."""

import sqlite3
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_managed_fork import SNAPSHOT, _advance
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import serve_app_inprocess


def _fork_request(client, url, snapshot, name, revision):
    preview = call(client, "POST", url + "/fork/preview", 200, snapshot=snapshot, data={
        "command_id": name, "display_name": name, "target_revision_id": revision,
    }).json()
    return {"command": preview["command"], "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True}


def _ledger(db):
    return (db.execute("SELECT * FROM l5_branches ORDER BY branch_id").fetchall(),
            db.execute("SELECT revision_id, root FROM l5_revisions ORDER BY revision_id").fetchall(),
            db.execute("SELECT * FROM l5_drafts ORDER BY branch_id, seq").fetchall())


@pytest.mark.smoke
def test_missing_shared_event_blocks_restore_and_both_fork_targets(tmp_path):
    root = tmp_path / "owned"
    with serve_app_inprocess(root) as (app, client, _):
        run = create(client, "Shared event", "synthetic-w52-w4-v1", "create-source")
        parent = route(run, "calendar-tour")
        view = _advance(client, parent, "parent-w2")
        source = view.json()["saved_head_revision_id"]
        request = _fork_request(client, parent, view.headers[SNAPSHOT], "child", source)
        child = call(client, "POST", parent + "/fork/execute", 201, snapshot=view.headers[SNAPSHOT],
                     data=request).json()
        url = route(child, "calendar-tour")
        view = call(client, "GET", url, 200)
        snapshot, head = view.headers[SNAPSHOT], view.json()["saved_head_revision_id"]
        assert head != source
        older = _fork_request(client, url, snapshot, "older", source)
        current = _fork_request(client, url, snapshot, "current", head)
        target = url + "/saved-revisions/" + source
        review = call(client, "GET", target + "/restore-preflight", 200).json()["review"]

        # A second connection loses a body without changing either Branch pointer.
        (digest,) = app.state.active[1].state.gen2.windows["cp.events"].digests
        (database,) = root.rglob("career.sqlite")
        with closing(sqlite3.connect(database)) as db:
            before = _ledger(db)
            with db:
                assert db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,)).rowcount == 1
            call(client, "POST", target + "/restore", 409, snapshot=snapshot,
                 data={**review, "explicit_confirmation": True})
            for commit in (older, current):
                call(client, "POST", url + "/fork/execute", 409, data=commit, snapshot=snapshot)
                assert _ledger(db) == before


@pytest.mark.smoke
def test_current_head_fork_rechecks_the_verified_version_under_the_writer_lock(tmp_path, monkeypatch):
    root = tmp_path / "owned"
    with serve_app_inprocess(root) as (_, client, __):
        run = create(client, "Racing writer", "synthetic-w52-w4-v1", "create-race")
        _advance(client, route(run, "calendar-tour"), "w2")

    (database,) = root.rglob("career.sqlite")
    owner = run["run_id"]
    with (configured_l5_verification_env(), closing(L5Store(database, run_id=owner)) as store,
          closing(L5Store(database, run_id=owner)) as other,
          closing(L5Runtime.open(store, owner, run["branch_id"])) as runtime):
        before = _ledger(store.db)
        verify = runtime._verify_ancestor

        def race(*args, **kwargs):
            result = verify(*args, **kwargs)
            other.put_blob("unrelated write between verification and publication")
            return result

        with monkeypatch.context() as change:
            change.setattr(runtime, "_verify_ancestor", race)
            with pytest.raises(G2ConflictError, match="history changed during Fork"):
                runtime.fork("sibling", "sibling-first")
        assert not store.db.in_transaction and _ledger(store.db) == before
        runtime.fork("sibling", "sibling-first")
        assert store.branch_head(owner, "sibling")[0] == "sibling-first"
