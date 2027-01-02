"""Actual HTTP Saved lineage and Restore across a real L5 pointer fork."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_admin_restore import _digest, _parity, _path, _restore, _rows
from tests.api.test_gen2_closed_editions import _step
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke
OWNER = ("--run", "run", "--branch", "branch")
FORK = ("--run", "run", "--branch", "sibling")


def _ids(page):
    return [item["revision_id"] for item in page["saved_revisions"]]


def _audit(path, owner):
    return json.loads(subprocess.run(invoke("audit", path, *owner), check=True,
                                     capture_output=True, text=True, timeout=120).stdout)


def _pointer(path, branch):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
                          (branch,)).fetchone()


def test_gen2_http_fork_history_restore_and_source_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    monkeypatch.delenv("SQUASH_GEN2_PROFILE", raising=False)  # the engine refuses both together
    source, db, bad = (tmp_path / name for name in ("source.sqlite", "l5.sqlite", "bad.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        ready(stock, 52, population=8)
        opening = inspect(stock)
        start = opening["saved_head_revision_id"]
    original = _digest(source)
    subprocess.run(invoke("migrate", source, db, *OWNER, "--saved-head", start),
                   check=True, timeout=120)
    with serve(db, *OWNER) as (base, _):
        url = base + TOUR
        first = call("GET", url, 200)
        shared = _step(url, first, "next-slot", "shared-slot")
        shared_id = shared["saved_head_revision_id"]
        branch_head = _pointer(db, "branch")
    # The existing L5 fork operation creates a distinct immutable pointer and
    # does not rewrite the sporting identities in shared source bytes.
    subprocess.run([sys.executable, "-c", _CREATE_FORK, str(db)], check=True, timeout=120)
    assert _pointer(db, "branch") == branch_head
    copy_database(db, bad)
    subprocess.run([sys.executable, "-c", _BAD_FORK, str(bad)], check=True, timeout=120)

    # Advance only the original pointer after forking.
    with serve(db, *OWNER) as (base, _):
        url = base + TOUR
        parent = _step(url, call("GET", url, 200), "next-slot", "source-only-slot")
        parent_id = parent["saved_head_revision_id"]
        before = _rows(db)
        history = call("GET", url + "/saved-revisions", 200)
        assert _ids(history) == [start, shared_id, parent_id]
        call("GET", _path(url, "fork-saved"), 409)
        assert _rows(db) == before
    parent_head = _pointer(db, "branch")

    with serve(db, *FORK) as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR.replace("/branches/branch/", "/branches/sibling/")
        initial = call("GET", url, 200)
        assert initial["branch_id"] == "sibling" and initial["sporting_branch_id"] == "branch"
        assert initial["state"]["branch_id"] == "branch"
        assert initial["saved_head_revision_id"] == "fork-saved"
        _parity(initial, shared)
        before = _rows(db)
        history = call("GET", url + "/saved-revisions", 200)
        assert history["branch_id"] == "sibling" and history["sporting_branch_id"] == "branch"
        assert history["migration_base_revision_id"] == start and not history["includes_pre_migration_history"]
        assert history["total_count"] == 3 and _ids(history) == [start, shared_id, "fork-saved"]
        assert [x["is_shared_revision"] for x in history["saved_revisions"]] == [True, True, False]
        assert [x["sequence"] for x in history["saved_revisions"]] == [1, 2, 1]
        assert history["saved_revisions"][-1]["is_branch_head"]
        page = call("GET", url + "/saved-revisions?limit=1", 200)
        assert _ids(page) == ["fork-saved"] and page["next_before_revision_id"] == "fork-saved"
        page = call("GET", url + "/saved-revisions?limit=1&before_revision_id=fork-saved", 200)
        assert _ids(page) == [shared_id] and page["next_before_revision_id"] == shared_id
        page = call("GET", url + "/saved-revisions?limit=1&before_revision_id=" + shared_id, 200)
        assert _ids(page) == [start] and page["next_before_revision_id"] is None
        detail = call("GET", _path(url, shared_id), 200)
        assert detail["revision_branch_id"] == "branch" and detail["is_shared_revision"]
        assert detail["root"] == branch_head[1]
        assert detail["week"] == shared["state"]["week"]
        for target in (parent_id, "unknown"):
            call("GET", _path(url, target), 409)
            call("GET", _path(url, target) + "/restore-preflight", 409)
            call("GET", url + "/saved-revisions?before_revision_id=" + target, 409)
        call("GET", base + TOUR + "/saved-revisions", 404)
        assert _rows(db) == before

        # Actual sporting command in the alternative pointer. The Saved
        # history remains identical while draft is unsaved.
        cmd = command(initial, "next-match", name="fork-only-match")
        preview = call("POST", url + "/preview", 200, cmd)
        call("POST", url + "/execute", 201, {"command": cmd,
             "expected_preview_fingerprint": preview["preview_fingerprint"],
             "explicit_confirmation": True})
        draft = call("GET", url, 200)
        assert not draft["saved"]
        dirty = _rows(db)
        assert call("GET", url + "/saved-revisions", 200) == history
        call("GET", _path(url, start) + "/restore-preflight", 409)
        assert _rows(db) == dirty
        fork_head = gen2_save(url, draft)
        fork_view = call("GET", url, 200)
        assert fork_view["saved_head_revision_id"] == fork_head
        assert _pointer(db, "branch") == parent_head
        lineage = call("GET", url + "/saved-revisions", 200)
        assert _ids(lineage) == [start, shared_id, "fork-saved", fork_head]

        review = call("GET", _path(url, shared_id) + "/restore-preflight", 200)
        assert review["branch_id"] == "sibling" and review["target_saved_revision"]["root"] == branch_head[1]
        restored_id = _restore(url, shared_id, review)
        restored = call("GET", url, 200)
        _parity(restored, shared)
        assert restored["saved_head_revision_id"] == restored_id
        assert _pointer(db, "branch") == parent_head
        # Previous fork history is immutable, and sibling-only data never
        # becomes reachable through the source pointer.
        assert _ids(call("GET", url + "/saved-revisions", 200)) == [
            start, shared_id, "fork-saved", fork_head, restored_id,
        ]
    with serve(db, *FORK) as (base, _):
        url = base + TOUR.replace("/branches/branch/", "/branches/sibling/")
        assert call("GET", url, 200)["saved_head_revision_id"] == restored_id
        _parity(call("GET", url, 200), shared)
        recovery = call("GET", _path(url, fork_head) + "/restore-preflight", 200)
        recovered_id = _restore(url, fork_head, recovery)
        _parity(call("GET", url, 200), fork_view)
        assert _pointer(db, "branch") == parent_head
    with serve(db, *OWNER) as (base, _):
        url = base + TOUR
        # A clean cold reopen resets this process-local draft counter; every
        # other byte of the public projection must still match the warm Save.
        assert parent["draft_version"] == 1
        assert call("GET", url, 200) == {**parent, "draft_version": 0}
        for rejected in ("fork-saved", fork_head, restored_id, recovered_id):
            call("GET", _path(url, rejected), 409)
    a, b = _audit(db, OWNER), _audit(db, FORK)
    assert (a["steps"], a["revisions"], a["head"]) == (2, 2, parent_id)
    assert (b["steps"], b["revisions"], b["head"]) == (2, 5, recovered_id)
    assert a["started_at"] == b["started_at"] == start and a["anchor"] == b["anchor"] == "not-used"
    assert _digest(source) == original
    print("GEN2_FORK_HISTORY_PASS", a["steps"], a["revisions"], b["steps"], b["revisions"], flush=True)


_CREATE_FORK = """
import sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
with closing(L5Store(sys.argv[1], run_id="run")) as store:
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        rt.fork("sibling", "fork-saved")
"""

_BAD_FORK = """
import sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.l5store import L5Store, digest_text, u_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError
with closing(L5Store(sys.argv[1], run_id="run")) as store:
    rid, root = store.branch_head("run", "sibling")
    header = store.read_header("run", rid, root)
    # Negative test copy only: produce a self-consistent header hash but lie
    # about the source pointer. Hash validity alone must not grant ownership.
    header["fork"]["source_pointer"] = "foreign"
    text = u_text(header)
    changed = digest_text(text)
    store.db.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?",
                     (changed, text.encode(), rid))
    store.db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id='sibling'", (changed,))
    before = store.db.total_changes
    assert store.read_header("run", rid, changed)["fork"]["source_pointer"] == "foreign"
    try:
        store.authenticated_lineage("run", "sibling")
    except G2IntegrityError as exc:
        assert "actual source pointer" in str(exc)
    else:
        raise AssertionError("Authenticated lineage accepted a forged fork owner")
    assert store.db.total_changes == before
"""
