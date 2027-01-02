"""Real scoped Gen II Restore API on an isolated generated Saved-v2 Run.

No FAX checkpoint, user data or stock Viewer-checkpoint compatibility claim.
"""
from contextlib import closing
from hashlib import file_digest
import json
import sqlite3
import subprocess
import sys
from urllib import error, request

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_closed_editions import _step, _commit
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke
OWNER = ("--run", "run", "--branch", "branch")


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _rows(path):
    # Exact logical bytes of every L5 table, even with live WAL/journal.
    tables = (
        "l5_meta", "l5_blobs", "l5_revisions", "l5_branches", "l5_drafts", "l5_index",
    )
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        return tuple(tuple(sorted(db.execute(f"SELECT * FROM {table}").fetchall()))
                     for table in tables)


def _path(url, target):
    return url + "/saved-revisions/" + target


def _review(url, target):
    review = call("GET", _path(url, target) + "/restore-preflight", 200)
    assert review["schema_version"] == "gen2_saved_restore_preflight.v1"
    assert review["can_restore"] and review["run_id"] == "run" and review["branch_id"] == "branch"
    assert review["target_saved_revision"]["revision_id"] == target
    return review


def _body(review):
    return {**review["review"], "explicit_confirmation": True}


def _restore(url, target, review):
    receipt = call("POST", _path(url, target) + "/restore", 201, _body(review))
    assert receipt["schema_version"] == "gen2_saved_restore_receipt.v1"
    assert receipt["target_saved_revision"] == review["target_saved_revision"]
    assert receipt["recovery_authority"] == {
        "kind": "authenticated_saved_parent",
        "revision_id": review["review"]["expected_head_revision_id"],
        "root": review["review"]["expected_head_root"],
    }
    saved = receipt["saved_revision"]
    assert saved["kind"] == "branch_restore_saved_revision"
    assert saved["parent_revision_id"] == receipt["recovery_authority"]["revision_id"]
    assert saved["parent_root"] == receipt["recovery_authority"]["root"]
    assert saved["content_hash_algorithm"] == "g2.l5"
    assert receipt["working_draft"] == {
        "status": "clean", "change_count": 0, "draft_version": 0,
        "base_saved_revision_id": saved["revision_id"],
    }
    return saved["revision_id"]


def _snapshot(url):
    return call("GET", url + "/v2/active", 200)["snapshot"]


def _post_with_snapshot(url, payload, snapshot, expected):
    req = request.Request(url, data=json.dumps(payload).encode(), method="POST",
                          headers={"content-type": "application/json",
                                   "X-Gen2-Snapshot": snapshot})
    try:
        # Keep the existing actual HTTP acceptance transport timeout.
        with request.urlopen(req, timeout=120) as response:
            status = response.status
    except error.HTTPError as exc:
        status = exc.code
        exc.close()
    assert status == expected


def _parity(actual, expected):
    assert actual["saved"] and actual["sporting_saved"]
    for field in ("checkpoint_fingerprint", "players", "edition_evidence", "contributions",
                  "saved_completed_seasons"):
        assert actual[field] == expected[field], field
    assert actual["state"]["week"] == expected["state"]["week"]
    for field in ("rankings", "transitions"):
        assert actual["state"][field][-1:] == expected["state"][field][-1:], field


def test_gen2_http_restore_review_cache_and_competing_writer(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    monkeypatch.setenv("SQUASH_GEN2_READ_V2", "1")
    monkeypatch.delenv("SQUASH_GEN2_PROFILE", raising=False)  # the engine refuses both together
    source = tmp_path / "source.sqlite"
    gen2 = tmp_path / "gen2.sqlite"
    race = tmp_path / "race.sqlite"
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        ready(stock, 52, population=8)
        opening = inspect(stock)
        start = opening["saved_head_revision_id"]
    original = _digest(source)
    subprocess.run(invoke("migrate", source, gen2, *OWNER, "--saved-head", start),
                   check=True, timeout=120)
    # Create an authentic sibling outside this pointer's reachable lineage.
    subprocess.run([sys.executable, "-c", _FORK, str(gen2)], check=True, timeout=120)

    with serve(gen2, *OWNER) as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR
        initial = call("GET", url, 200)
        assert initial["saved_head_revision_id"] == start
        _parity(initial, opening)
        pristine = _rows(gen2)
        for forbidden in (start, "missing-revision", "sibling-saved"):
            call("GET", _path(url, forbidden) + "/restore-preflight", 409)
        other = url.replace("/branches/branch/", "/branches/sibling/")
        call("GET", _path(other, start) + "/restore-preflight", 404)
        assert _rows(gen2) == pristine

        first = _step(url, initial, "next-slot", "restore-slot-one")
        before = _rows(gen2)
        old_review = _review(url, start)
        assert old_review["target_saved_revision"]["week"] == initial["state"]["week"]
        assert old_review["review"]["expected_head_revision_id"] == first["saved_head_revision_id"]
        assert _review(url, start) == old_review
        old_snapshot = _snapshot(url)
        assert _rows(gen2) == before

        cmd = command(first, "next-slot", name="restore-slot-two")
        preview = call("POST", url + "/preview", 200, cmd)
        call("POST", url + "/execute", 201, {
            "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        draft = call("GET", url, 200)
        assert not draft["saved"]
        dirty_rows = _rows(gen2)
        call("GET", _path(url, start) + "/restore-preflight", 409)
        call("POST", _path(url, start) + "/restore", 409, _body(old_review))
        assert _rows(gen2) == dirty_rows and call("GET", url, 200) == draft
        second = gen2_save(url, draft)
        current = call("GET", url, 200)
        assert current["saved_head_revision_id"] == second
        stale_rows = _rows(gen2)
        call("POST", _path(url, start) + "/restore", 409, _body(old_review))
        assert _rows(gen2) == stale_rows

        for eid in ("parallel-a", "parallel-b"):
            current = _commit(url, command(current, "confirm-result",
                                           name="restore-confirm-" + eid, edition_id=eid))
        final = _step(url, current, "transition", "restore-publish")
        published_id = final["saved_head_revision_id"]
        assert final["state"]["week"]["week"] == 5
        assert {k: len(v["matches"]) for k, v in final["edition_evidence"].items()} == {
            "parallel-a": 3, "parallel-b": 3,
        }
        token = _snapshot(url)
        active = call("GET", url + "/v2/active", 200)
        assert active["snapshot"] == token and active["data"]["closed_edition_count"] == 2
        call("GET", url + "/v2/history/0?snapshot=" + token, 200)
        verified = call("GET", url + "/v2/verified?snapshot=" + token, 200)
        assert verified["data"]["edition_evidence"] == final["edition_evidence"]
        copy_database(gen2, race)

        before = _rows(gen2)
        review = _review(url, start)
        assert review["review"]["expected_head_revision_id"] == published_id
        body = _body(review)
        route = _path(url, start) + "/restore"
        for rejected in (
            {**body, "explicit_confirmation": False},
            {**body, "expected_target_root": "0" * 64},
            {**body, "expected_head_root": "0" * 64},
            {**body, "expected_draft_version": 1},
            {**body, "expected_review_fingerprint": "0" * 64},
        ):
            call("POST", route, 409, rejected)
        call("POST", route, 422, {**body, "explicit_confirmation": "true"})
        call("POST", _path(url, "sibling-saved") + "/restore", 409, body)
        _post_with_snapshot(route, body, old_snapshot, 409)
        assert _rows(gen2) == before and call("GET", url, 200) == final

        restored_id = _restore(url, start, review)
        restored = call("GET", url, 200)
        assert restored["saved_head_revision_id"] == restored_id != start
        _parity(restored, initial)
        fresh = _snapshot(url)
        assert fresh != token
        call("GET", url + "/v2/verified?snapshot=" + token, 409)
        call("GET", url + "/v2/history/0?snapshot=" + token, 409)
        verified = call("GET", url + "/v2/verified?snapshot=" + fresh, 200)
        assert verified["data"]["edition_evidence"] == initial["edition_evidence"]
        assert call("GET", url + "/v2/active", 200)["data"]["closed_edition_count"] == 0
        after = _rows(gen2)
        call("POST", route, 409, body)  # lost response is a stale review, not a second restore
        assert _rows(gen2) == after

    # Cold restart; explicitly recover the former W5 head via true ancestry.
    with serve(gen2, *OWNER) as (base, _):
        url = base + TOUR
        reopened = call("GET", url, 200)
        assert reopened["saved_head_revision_id"] == restored_id
        _parity(reopened, initial)
        recovery = _review(url, published_id)
        recovered_id = _restore(url, published_id, recovery)
        reopened = call("GET", url, 200)
        assert reopened["saved_head_revision_id"] == recovered_id
        _parity(reopened, final)
    report = _audit(gen2)
    assert report["started_at"] == start and report["head"] == recovered_id
    assert report["anchor"] == "not-used" and report["steps"] == 5 and report["revisions"] == 7

    # Real two-server race on a disposable copy. Do not lose a different
    # process's unsaved journal even though its Saved HEAD has not moved.
    with serve(race, *OWNER) as (base, _):
        older_url = base + TOUR
        review = _review(older_url, start)
        with serve(race, *OWNER) as (writer_base, _):
            writer_url = writer_base + TOUR
            view = call("GET", writer_url, 200)
            assert view["saved_head_revision_id"] == published_id
            cmd = command(view, "transition", name="competing-week")
            preview = call("POST", writer_url + "/preview", 200, cmd)
            call("POST", writer_url + "/execute", 201, {
                "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True,
            })
            pending = call("GET", writer_url, 200)
            assert not pending["saved"] and pending["saved_head_revision_id"] == published_id
            journal = _rows(race)
            call("POST", _path(older_url, start) + "/restore", 409, _body(review))
            assert _rows(race) == journal and call("GET", writer_url, 200) == pending
            writer_head = gen2_save(writer_url, pending)
            saved_rows = _rows(race)
            call("POST", _path(older_url, start) + "/restore", 409, _body(review))
            assert _rows(race) == saved_rows
    race_report = _audit(race)
    assert race_report["started_at"] == start and race_report["head"] == writer_head
    assert race_report["anchor"] == "not-used" and race_report["steps"] == 6 and race_report["revisions"] == 6
    assert _digest(source) == original
    print("GEN2_HTTP_RESTORE_PASS", report["steps"], report["revisions"],
          race_report["steps"], race_report["revisions"], flush=True)


def _audit(path):
    result = subprocess.run(invoke("audit", path, *OWNER), check=True, capture_output=True,
                            text=True, timeout=120)
    return json.loads(result.stdout)


_FORK = """
import sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
with closing(L5Store(sys.argv[1], run_id="run")) as store:
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        version = store.db.execute("PRAGMA data_version").fetchone()[0]
        before = store.branch_head("run", "branch")
        with closing(L5Store(sys.argv[1], run_id="run")) as writer:
            with closing(L5Runtime.open(writer, "run", "branch")) as competing:
                competing.fork("sibling", "sibling-saved")
        assert store.db.execute("PRAGMA data_version").fetchone()[0] != version
        try:
            rt.restore(before[0], "must-not-exist", expected_data_version=version)
        except G2ConflictError as exc:
            assert "changed since Restore review" in str(exc)
        else:
            raise AssertionError("Restore accepted a changed database review epoch")
        assert store.branch_head("run", "branch") == before
        assert store.revision_root("must-not-exist") is None
"""
