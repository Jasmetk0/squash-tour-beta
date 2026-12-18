"""Real authenticated Managed HTTP witness using only a disposable signed career."""

import json
import os
import re
import shutil
import sqlite3
import subprocess
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest

from tests.api.test_gen2_managed_profiles import SNAPSHOT, _operate
from tests.support.gen2_managed import call, create, route, serve_managed


def _durable_bytes(database):
    # The SQLite shared-memory WAL index is ephemeral and may be touched by
    # readers. The database and WAL themselves must not change.
    paths = (database, database.with_name(database.name + "-wal"))
    return tuple(sha256(path.read_bytes()).hexdigest() if path.exists() else None for path in paths)


def _assert_wire_parity(full, action):
    expected = full.json()
    assert expected.pop("schema_version") == "calendar_tour_inspection.v1"
    state = expected.pop("state")
    current_ranking = state["rankings"][-1]
    skipped = {"schema_version", "rankings", "receipts", "transitions"}
    assert skipped <= state.keys()
    assert action.json() == {
        **expected,
        "schema_version": "gen2_calendar_tour_action_inspection.v1",
        "action_state": {key: value for key, value in state.items() if key not in skipped},
        "current_ranking": current_ranking,
    }
    assert full.headers[SNAPSHOT]
    assert action.headers.get_all(SNAPSHOT) == full.headers.get_all(SNAPSHOT) == [full.headers[SNAPSHOT]]
    assert action.headers["Cache-Control"] == full.headers["Cache-Control"] == "no-store"
    return expected, state


def test_signed_managed_action_inspection_retains_live_authority_and_never_writes(tmp_path, tmp_path_factory):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, _):
        run = create(client, "Action projection witness", "synthetic-w52-two-round-q-v1", "action-projection")
        url = route(run, "calendar-tour")
        compact = url + "/action-inspection"
        baseline = call(client, "GET", url, 200)
        database, = root.rglob("career.sqlite")
        before = _durable_bytes(database)
        result = call(client, "GET", compact, 200)
        full, _ = _assert_wire_parity(baseline, result)
        assert full["branch_id"] == run["branch_id"] and full["run_id"] == run["run_id"]
        assert full["saved_head_revision_id"] and full["saved"]
        assert full["checkpoint_fingerprint"] and full["tour_fingerprint"]

        # Both routes reach the same current authority without a write.
        preview = {
            "action": "transition",
            "command_id": "action-projection-preview-only",
            "expected_saved_head": result.json()["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": result.json()["checkpoint_fingerprint"],
            "expected_tour_fingerprint": result.json()["tour_fingerprint"],
            "operator_label": "Admin",
            "audit_reason": "Verify read projection binds the ordinary review path",
            "data": {},
            "edition_id": None,
            "seed": 231,
        }
        def review(token):
            return call(client, "POST", url + "/preview", 200, data=preview, snapshot=token)
        normal_review = review(baseline.headers[SNAPSHOT])
        action_review = review(result.headers[SNAPSHOT])
        assert normal_review.json() == action_review.json()
        assert action_review.json()["preview_fingerprint"]
        assert action_review.headers[SNAPSHOT] == result.headers[SNAPSHOT]

        for invalid in ("?revision=other", "?projection=full&projection=action"):
            rejected = call(client, "GET", compact + invalid, 422)
            assert SNAPSHOT not in rejected.headers
        assert SNAPSHOT not in call(client, "POST", compact, 404, data={}).headers
        assert SNAPSHOT not in call(
            client, "GET", compact.replace(run["branch_id"], "other-branch"), 404
        ).headers
        assert call(client, "GET", url, 200).text == baseline.text
        assert _durable_bytes(database) == before

        # One explicit setup Execute creates substantive ranking/transition
        # history and a dirty Draft. The second pair of reads remains inert.
        _operate(client, url, "action-projection-draft-fixture", "transition")
        draft = call(client, "GET", url, 200)
        before = _durable_bytes(database)
        projected_draft = call(client, "GET", compact, 200)
        dirty, state = _assert_wire_parity(draft, projected_draft)
        assert len(state["rankings"]) >= 2 and state["transitions"]
        assert dirty["draft_version"] > full["draft_version"] and not dirty["saved"]
        assert dirty["saved_head_revision_id"] == full["saved_head_revision_id"]
        assert draft.headers[SNAPSHOT] != baseline.headers[SNAPSHOT]
        assert call(client, "GET", url, 200).text == draft.text
        assert _durable_bytes(database) == before

    # Optional bridge for the independent TypeScript decoder. Only capture the
    # actual HTTP text and header from this disposable, asserted fixture, and
    # only after the signed SQLite witness and server shutdown succeeded.
    if os.environ.get("SQUASH_CAPTURE_SYNTHETIC_ACTION_WIRE") == "1":
        capture = {
            "scope": {"run": run["run_id"], "branch": run["branch_id"]},
            "clean": {"body": result.text, "snapshot": result.headers[SNAPSHOT]},
            "dirty": {"body": projected_draft.text, "snapshot": projected_draft.headers[SNAPSHOT]},
        }
        destination = tmp_path_factory.getbasetemp() / "managed-action-wire.json"
        with destination.open("x", encoding="utf-8") as output:
            json.dump(capture, output, ensure_ascii=False)


def test_nonempty_generated_browser_fork_action_wire(tmp_path, tmp_path_factory):
    source_arg = os.environ.get("SQUASH_SYNTHETIC_BROWSER_ACTION_SOURCE")
    if not source_arg:
        pytest.skip("Supply the disposable generated Q/Main browser test output")
    source = Path(source_arg).resolve(strict=True)
    assert source.name == "managed"
    assert source.parent.name.startswith("test_managed_admin_browser_qua")
    catalogue = source / "catalogue.sqlite"
    assert catalogue.is_file() and not catalogue.is_symlink()
    assert not catalogue.with_name("catalogue.sqlite-wal").exists()
    with closing(sqlite3.connect(catalogue.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        ((name, profile, storage, state, run, primary),) = db.execute(
            "SELECT display_name,package_key,storage_id,state,run_id,branch_id FROM managed_run"
        ).fetchall()
    assert (name, profile, state) == ("Browser generated tour", "synthetic-w52-w4-v1", "ready")
    assert re.fullmatch(r"[0-9a-f]{32}", storage)
    relative = Path("runs") / storage / "career.sqlite"
    source_db = source / relative
    assert source_db.is_file() and source_db == source_db.resolve(strict=True)
    assert not source_db.with_name("career.sqlite-wal").exists()
    source_before = (_durable_bytes(catalogue), _durable_bytes(source_db))

    # The local server sees only physically copied files, never source links,
    # SHM/WAL sidecars, or user data. The source path is not passed to it.
    root = tmp_path / "disposable-managed-action-copy"
    root.mkdir(mode=0o700)
    (root / "runs").mkdir(mode=0o700)
    copy = root / relative
    copy.parent.mkdir(mode=0o700)
    shutil.copy2(catalogue, root / "catalogue.sqlite")
    shutil.copy2(source_db, copy)
    assert (root / "catalogue.sqlite").stat().st_ino != catalogue.stat().st_ino
    assert copy.stat().st_ino != source_db.stat().st_ino
    before = (_durable_bytes(root / "catalogue.sqlite"), _durable_bytes(copy))
    assert before == source_before

    def raw(response):
        return {"body": response.text, "snapshot": response.headers[SNAPSHOT]}

    capture = {}
    expected_edition = "synthetic-neutral-w52"
    browser = os.environ.get("SQUASH_SYNTHETIC_ACTION_BROWSER") == "1"
    with serve_managed(root, web=browser) as (client, origin, _):
        directory = call(client, "GET", f"/admin/gen2/runs/{run}/branches", 200).json()
        assert directory["run_id"] == run and directory["primary_branch_id"] == primary
        (fork,) = [row for row in directory["branches"] if row["branch_id"] != primary]
        assert fork["parent_branch_id"] == primary and fork["from_revision_id"]
        for branch in directory["branches"]:
            is_primary = branch["branch_id"] == primary
            url = route({"run_id": run, "branch_id": branch["branch_id"]}, "calendar-tour")
            full = call(client, "GET", url, 200)
            compact = call(client, "GET", url + "/action-inspection", 200)
            view, tournament = _assert_wire_parity(full, compact)
            assert view["saved"] and view["saved_head_revision_id"] == branch["saved_head_revision_id"]
            assert view["branch_id"] == branch["branch_id"]
            assert view.get("sporting_branch_id", primary) == primary
            assert ("sporting_branch_id" in view) is not is_primary
            (edition,) = tournament["editions"]
            assert edition["edition"]["edition_id"] == expected_edition and edition["draw"]["main"]["slots"]
            # This exact browser fixture ends on a primary restored to W4
            # plus the live W4 Fork. Published W5 is retained in Saved history,
            # not a completed Edition in either of these selected positions.
            assert tournament["week"]["week"] == 4
            assert expected_edition not in view["edition_evidence"]
            assert view["next_slot"]["matches"]
            if is_primary:
                lineage = call(client, "GET", url + "/saved-revisions", 200).json()
                (head,) = [entry for entry in lineage["saved_revisions"] if entry["is_branch_head"]]
                assert head["kind"] == "branch_restore_saved_revision"
                previous = call(client, "GET", url + "/saved-revisions/" + head["parent_revision_id"], 200).json()
                assert previous["week"]["week"] == 5 and not previous["is_branch_head"]
            capture["primary" if is_primary else "fork"] = {
                "scope": {"run": run, "branch": branch["branch_id"]}, "full": raw(full), "action": raw(compact),
            }
        assert capture["primary"]["action"]["snapshot"] != capture["fork"]["action"]["snapshot"]
        if browser:
            project = Path(__file__).resolve().parents[2]
            assert (project / "web/dist/index.html").is_file(), "Build the real Managed Admin first"
            witness = subprocess.run(
                ["node", str(project / "web/scripts/gen2-action-inspection-pilot-browser.mjs"),
                 origin, run, fork["branch_id"]],
                check=True, capture_output=True, text=True, timeout=120,
            )
            assert json.loads(witness.stdout) == {"compact": 2, "explicitFull": 1, "writes": 0,
                                                  "invalidModeDenied": True}
    assert (_durable_bytes(root / "catalogue.sqlite"), _durable_bytes(copy)) == before
    assert (_durable_bytes(catalogue), _durable_bytes(source_db)) == source_before
    destination = tmp_path_factory.getbasetemp() / "managed-action-nonempty-wire.json"
    with destination.open("x", encoding="utf-8") as output:
        json.dump(capture, output, ensure_ascii=False)
