"""Opt-in real Chromium + built Admin + managed HTTP + L5 acceptance."""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, played_evidence, serve_managed

PROJECT = Path(__file__).resolve().parents[2]

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit real local Chromium smoke"),
]


def browser(base, phase, *args):
    call = subprocess.run(
        ["node", str(PROJECT / "web/scripts/gen2-managed-browser.mjs"), base, phase, *args],
        check=True, stdout=subprocess.PIPE, text=True, timeout=220,
    )
    return json.loads(call.stdout)


@pytest.mark.parametrize(("profile", "replay_steps"), [("manual", 3), ("manual-roster", 6)])
def test_managed_admin_browser_create_play_save_and_reopen(tmp_path, profile, replay_steps):
    assert (PROJECT / "web/dist/index.html").is_file(), "Build the real Admin before running this smoke"
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, f"{profile}-create")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
    with serve_managed(root, web=True) as (_, base, _):
        reopened = browser(base, f"{profile}-reopen")
    assert created == {**reopened, "writes": created["writes"]}
    assert created["writes"] > 0 and not reopened["writes"]
    (database,) = root.rglob("career.sqlite")
    with closing(sqlite3.connect(database)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert all(name.startswith(("l5_", "sqlite_")) for name, in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ))
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == created["saved"]
    assert audit["steps"] == replay_steps


def _advance_to_season_end(client, url, current):
    for week in range(6, 53):
        payload = current.json()
        position = current.headers["X-Gen2-Managed-Snapshot"]
        command = {
            "action": "transition", "command_id": f"browser-season-week-{week}", "seed": 231,
            "operator_label": "Admin", "audit_reason": "Advance generated career to exercise completed season UI",
            "expected_saved_head": payload["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": payload["checkpoint_fingerprint"],
            "expected_tour_fingerprint": payload["tour_fingerprint"], "data": {},
        }
        preview = call(client, "POST", url + "/preview", 200, data=command, snapshot=position).json()
        execution = call(client, "POST", url + "/execute", 201, snapshot=position, data={
            "command": preview["command"], "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        draft = call(client, "GET", url, 200)
        assert draft.json()["state"]["week"]["week"] == week
        assert draft.headers["X-Gen2-Managed-Snapshot"] == execution.headers["X-Gen2-Managed-Snapshot"]
        from tests.support.gen2_http import save_request
        call(client, "POST", url + "/save", 201, data=save_request(draft.json()),
             snapshot=draft.headers["X-Gen2-Managed-Snapshot"])
        current = call(client, "GET", url, 200)
    assert current.json()["state"]["week"]["week"] == 52 and current.json()["saved"]


def test_managed_admin_browser_qualification_main_and_published_ranking(tmp_path):
    from tests.support.gen2_managed import route
    from tests.support.gen2_native import NativeCareer
    from tests.support.gen2_native_qmain import complete_match_hashes

    assert (PROJECT / "web/dist/index.html").is_file(), "Build the real Admin before running this smoke"
    root = tmp_path / "managed"
    edition = "synthetic-neutral-w52"
    with serve_managed(root, web=True) as (client, base, _):
        qualified = browser(base, "tour-qualification")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        url = route(run, "calendar-tour")
        q = call(client, "GET", url, 200).json()
        assert q["saved"] and q["saved_head_revision_id"] == qualified["saved"]
        assert q["next_slot"]["number"] == 2
    (database,) = root.rglob("career.sqlite")
    q_snapshot = tmp_path / "qualification.sqlite"
    with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(q_snapshot)) as target:
        source.backup(target)

    with serve_managed(root, web=True) as (client, base, _):
        main = browser(base, "tour-main")
        final = call(client, "GET", url, 200).json()
        assert final["saved"] and final["state"]["week"]["week"] == 5
        assert final["saved_head_revision_id"] == main["saved"]
        final_evidence = played_evidence(client, url, final, edition)
        q_matches = [m for m in final_evidence["matches"] if m["slot"] == 1]
        assert len(q_matches) == 2
        qualifier_ids = {m["winner_player_id"] for m in q_matches}
        main_first_players = {m[key] for m in final_evidence["matches"] if m["slot"] == 2
                              for key in ("player_a_id", "player_b_id")}
        assert len(final_evidence["matches"]) == 9 and qualifier_ids <= main_first_players
        assert all(m["rally_count"] > 0 for m in final_evidence["matches"])
        ranking = final["state"]["rankings"][-1]
        assert ranking["week"]["week"] == 5
        awarded = {row["player_id"]: row["main_points"] + row["qualification_points"]
                   for row in final_evidence["results"]}
        assert len(awarded) == 10 and all(awarded[player] > 0 for player in qualifier_ids)
        assert all(row["points"] == awarded.get(row["player_id"], 0) for row in ranking["rows"])
    with serve_managed(root, web=True) as (client, base, _):
        cold = browser(base, "tour-reopen")
        assert cold == {**main, "writes": 0}
        # Reuse the same cold Saved career, with a qualifier who also played the Main draw.
        player = min(qualifier_ids)
        played = [m for m in final_evidence["matches"] if player in (m["player_a_id"], m["player_b_id"])]
        assert len(played) >= 2
        subprocess.run(
            ["node", str(PROJECT / "web/scripts/gen2-managed-player-browser.mjs"), base, main["exact_path"],
             main["saved"], player, str(awarded[player]), str(len(played)), qualified["saved"]],
            check=True, timeout=100,
        )
        reopened = call(client, "GET", url, 200).json()
        assert reopened == {**final, "draft_version": 0}
        lineage = call(client, "GET", url + "/saved-revisions", 200).json()

    (database,) = root.rglob("career.sqlite")
    command = ("--run", run["run_id"], "--branch", run["branch_id"])
    control = NativeCareer(database, {**run, "revision_id": lineage["native_root_revision_id"]})
    details = complete_match_hashes(control, main["saved"], [m["match_id"] for m in final_evidence["matches"]])
    assert len(details) == 9
    q_details = complete_match_hashes(NativeCareer(q_snapshot, control.opening),
                                     qualified["saved"], [m["match_id"] for m in q_matches])
    assert len(q_details) == 2 and q_details == {mid: details[mid] for mid in q_details}
    signed = run_cli("audit", database, *command)
    assert signed["anchor"] == "not-used" and signed["head"] == main["saved"] and signed["steps"] == 10

    with serve_managed(root, web=True) as (client, base, _):
        fork = browser(base, "tour-fork", qualified["saved"])
        fork_id = fork["exact_path"].rsplit("/", 1)[-1]
        assert fork_id != run["branch_id"]
        fork_scope = {**run, "branch_id": fork_id}
        fork_url = route(fork_scope, "calendar-tour")
        assert call(client, "GET", fork_url, 200).json()["saved_head_revision_id"] == fork["saved"]
        assert call(client, "GET", url, 200).json()["saved_head_revision_id"] == main["saved"]
    with serve_managed(root, web=True) as (client, base, _):
        cold_fork = browser(base, "tour-fork-reopen")
        assert cold_fork == {**fork, "writes": 0}
        assert call(client, "GET", fork_url, 200).json()["next_slot"]["number"] == 3
    fork_ids = [m["match_id"] for m in final_evidence["matches"] if m["slot"] in (1, 2)]
    fork_details = complete_match_hashes(control, fork["saved"], fork_ids, branch=fork_id)
    assert len(fork_details) == 6 and fork_details == {mid: details[mid] for mid in fork_details}
    fork_audit = run_cli("audit", database, "--run", run["run_id"], "--branch", fork_id)
    assert fork_audit["head"] == fork["saved"] and fork_audit["anchor"] == "not-used"
    assert fork_audit["steps"] == 6

    if os.environ.get("SQUASH_MANAGED_SEASON") == "1":
        with serve_managed(root, web=True) as (client, base, _):
            _advance_to_season_end(client, url, call(client, "GET", url, 200))
            closed = browser(base, "tour-close-season")
            assert closed["writes"] == 3
        with serve_managed(root, web=True) as (client, base, _):
            cold_season = browser(base, "tour-season-reopen")
            assert cold_season == {**closed, "writes": 0}
            season = call(client, "GET", url, 200).json()
            assert season["state"]["week"]["season_index"] == 1
            assert season["state"]["week"]["week"] == 1
            assert season["saved_completed_seasons"] == [0]
        seasonal = run_cli("audit", database, *command)
        assert seasonal["head"] == closed["saved"] and seasonal["anchor"] == "not-used"
        assert seasonal["steps"] == 58

    # Browser selection and Restore review stay read-only; only explicit
    # confirmation writes a new head. The older W5 node and fork stay put.
    with serve_managed(root, web=True) as (client, base, _):
        old_final = main["saved"]
        old_detail = call(client, "GET", f"{url}/saved-revisions/{old_final}", 200).json()
        confirmed = browser(base, "tour-restore", qualified["saved"])
        restored = call(client, "GET", url, 200).json()
        assert restored["saved"] and restored["saved_head_revision_id"] == confirmed["saved"]
        assert restored["state"]["week"]["week"] == 4
        keep = call(client, "GET", f"{url}/saved-revisions/{old_final}", 200).json()
        assert keep == {**old_detail, "is_branch_head": False}
        assert call(client, "GET", fork_url, 200).json()["saved_head_revision_id"] == fork["saved"]
    with serve_managed(root, web=True) as (_, base, __):
        assert browser(base, "tour-restore-reopen") == {**confirmed, "writes": 0}
    restored_audit = run_cli("audit", database, *command)
    assert restored_audit["head"] == restored["saved_head_revision_id"]
    assert restored_audit["anchor"] == "not-used"



def test_fresh_managed_browser_recovers_exact_confirm_after_process_loss(tmp_path):
    root = tmp_path / "catalogue"
    abandoned = subprocess.run([sys.executable, "-c", """
from pathlib import Path
import os
import sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.managed_registry import ManagedRegistry

root = Path(sys.argv[1])
name = "Interrupted native creation"
review = profiles.opening(root / "never-published.sqlite", name, None)

def interrupt(path, name, key):
    profiles.opening(path, name, key, confirmation=review["preview_fingerprint"])
    os._exit(79)  # Final path does not exist; its durable reservation does.

registry = ManagedRegistry(root, initialize=interrupt, inspect=profiles.inspect_identity)
registry.create(command_id="controlled-interruption", name=name, review_fingerprint=review["preview_fingerprint"])
""", str(root)], capture_output=True, check=False, timeout=30)
    assert abandoned.returncode == 79, abandoned.stderr.decode()
    with serve_managed(root, web=True) as (client, base, _):
        assert call(client, "GET", "/admin/gen2/runs", 200).json() == {"runs": []}
        (pending,) = call(client, "GET", "/admin/gen2/runs/pending", 200).json()["pending"]
        assert set(pending) == {"display_name", "command_id", "preview_fingerprint", "profile_id"}
        assert pending["command_id"] == "controlled-interruption"
        finished = browser(base, "manual-recover")
        assert call(client, "GET", "/admin/gen2/runs/pending", 200).json() == {"pending": []}
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["display_name"] == pending["display_name"] and finished["writes"] == 1
    (database,) = root.rglob("career.sqlite")
    result = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert result["steps"] == 0 and result["head"] == finished["saved"]


def test_managed_manual_browser_fork_restore_and_continue(tmp_path):
    from tests.support.gen2_managed import route

    assert (PROJECT / "web/dist/index.html").is_file(), "Build the real Admin before running this smoke"
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        original = browser(base, "manual-roster-create")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        origin = route(run, "standalone-match")
        before = call(client, "GET", origin, 200).json()
        history = call(client, "GET", origin + "/saved-revisions", 200).json()["saved_revisions"]
        assert len(history) == 5
        target_roster, target_match = (row["revision_id"] for row in history[1:3])
        assert before["saved_head_revision_id"] == original["saved"]
        assert len(before["saved"]["matches"]) == 2

    with serve_managed(root, web=True) as (client, base, _):
        fork = browser(base, "manual-fork", target_roster)
        assert call(client, "GET", origin, 200).json() == before
        child_id = fork["exact_path"].rsplit("/", 1)[-1]
        child_url = route({**run, "branch_id": child_id}, "standalone-match")
        child = call(client, "GET", child_url, 200).json()
        assert child["saved_head_revision_id"] == fork["saved"]
        assert len(child["saved"]["matches"]) == 1
        assert child["saved"]["matches"][0]["match_id"] != before["saved"]["matches"][0]["match_id"]

    with serve_managed(root, web=True) as (client, base, _):
        child_again = browser(base, "manual-fork-reopen")
        assert child_again == {**fork, "writes": 0}
        restored = browser(base, "manual-restore", target_match)
        source = call(client, "GET", origin, 200).json()
        assert source["saved_head_revision_id"] == restored["saved"]
        assert source["saved"]["matches"] == before["saved"]["matches"][:1]
        after = call(client, "GET", origin + "/saved-revisions", 200).json()["saved_revisions"]
        assert after[-2]["revision_id"] == before["saved_head_revision_id"] and after[-2]["root"] == before["saved_head_root"]

    with serve_managed(root, web=True) as (client, base, _):
        assert browser(base, "manual-restore-reopen") == {**restored, "writes": 0}
        assert call(client, "GET", child_url, 200).json() == child
    (database,) = root.rglob("career.sqlite")
    for branch, revision in ((run["branch_id"], restored["saved"]), (child_id, fork["saved"])):
        audit = run_cli("audit", database, "--run", run["run_id"], "--branch", branch)
        assert audit["anchor"] == "not-used" and audit["head"] == revision
