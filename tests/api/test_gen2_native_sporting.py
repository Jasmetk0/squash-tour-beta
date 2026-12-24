"""Actual native Gen II package, ranked knockout, fork, Restore and independent replay."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command
from tests.api.test_gen2_admin_restore import _restore
from tests.api.test_gen2_internal import call, gen2_save, invoke, serve
from tests.api.test_gen2_native_creation import run_cli

EVENT = "native-cup"
FORK = "cup-alternative"
FORK_REVISION = "cup-fork-saved"


def _package():
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "gen2_native_cup_package.json"
    return json.loads(fixture.read_text(encoding="utf-8"))


def _create(path, source):
    package = _package()
    source.write_text(json.dumps(package), encoding="utf-8")
    args = (
        "create", path, "--name", "Native Eight", "--world", "official_fax_world",
        "--players", "8", "--seed", "802", "--year", "2030", "--edition-package", source,
    )
    wrong_clock = subprocess.run(
        invoke(*args, "--weeks", 61), capture_output=True, text=True, timeout=120,
    )
    assert wrong_clock.returncode and "exact Run calendar" in wrong_clock.stderr and not path.exists()
    preview = run_cli(*args)
    assert preview["preview_only"] and not path.exists()
    assert preview["edition_package"]["edition_id"] == EVENT
    assert preview["edition_package"]["package_id"] == package["package_id"]

    changed = _package()
    changed["entities"][0]["payload"]["simulation_seed"] += 1
    source.write_text(json.dumps(changed), encoding="utf-8")
    rejected = subprocess.run(
        invoke(*args, "--confirm", preview["preview_fingerprint"]),
        capture_output=True, text=True, timeout=120,
    )
    assert rejected.returncode and "Creation inputs changed" in rejected.stderr and not path.exists()
    source.write_text(json.dumps(package), encoding="utf-8")
    saved = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert saved == {**preview, "preview_only": False, "root": saved["root"]}
    source.write_text(json.dumps(changed), encoding="utf-8")
    return saved, package["entities"][0]["payload"], changed["entities"][0]["payload"]


def _step(url, action, name, *, edition_id=None, data=None):
    before = call("GET", url, 200)
    cmd = command(before, action, name=name, edition_id=edition_id, data=data)
    review = call("POST", url + "/preview", 200, cmd)
    assert call("GET", url, 200) == before
    body = {
        "command": cmd,
        "expected_preview_fingerprint": review["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    result = call("POST", url + "/execute", 201, body)
    assert call("POST", url + "/execute", 201, body) == result
    return result


def _save(url):
    saved = gen2_save(url, call("GET", url, 200))
    view = call("GET", url, 200)
    assert view["saved"] and view["saved_head_revision_id"] == saved
    return view


def _head(path, owner):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?", (owner,),
        ).fetchone()


def _restore_to(url, target):
    review = call("GET", url + "/saved-revisions/" + target + "/restore-preflight", 200)
    return _restore(url, target, review)


def _assert_same_sporting_state(actual, expected):
    for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "edition_evidence", "contributions"):
        assert actual[key] == expected[key], key


@pytest.mark.pr_critical
def test_native_ranked_tournament(tmp_path):
    path = tmp_path / "career.sqlite"
    opening, edition, changed = _create(path, tmp_path / "edition.json")
    root, run, branch = opening["revision_id"], opening["run_id"], opening["branch_id"]
    owner = ("--run", run, "--branch", branch)
    alternate = ("--run", run, "--branch", FORK)
    route = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    fork_route = f"/admin/runs/{run}/branches/{FORK}/calendar-tour"
    assert _head(path, branch) == (root, opening["root"])

    with serve(path, *owner) as (base, _):
        url = base + route
        first = call("GET", url, 200)
        assert not first["state"]["editions"] and not first["state"]["rankings"][-1]["rows"]
        assert len(first["players"]) == 8
        rejected = call("POST", url + "/preview", 409, command(first, "create-edition", data=changed))
        assert "differs from the frozen native Package" in str(rejected)
        assert call("GET", url, 200) == first
        _step(url, "create-edition", "schedule", data=edition)
        staged = _save(url)
        assert not staged["state"]["transitions"]
        before_announcement = command(staged, "submit", edition_id=EVENT,
                                      data={"player_ids": [first["players"][0]["player_id"]]})
        call("POST", url + "/preview", 409, before_announcement)
        _step(url, "transition", "open-w2")
        announced = _save(url)
        assert announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EVENT]
        _step(url, "transition", "open-w3")
        live = _save(url)
        players = [player["player_id"] for player in live["players"][:4]]
        foreign = command(live, "submit", edition_id=EVENT, data={"player_ids": ["foreign-player"]})
        assert "foreign" in str(call("POST", url + "/preview", 409, foreign))
        _step(url, "submit", "submit", edition_id=EVENT, data={"player_ids": players})
        _step(url, "approve", "approve", edition_id=EVENT)
        _step(url, "draw", "draw", edition_id=EVENT)
        pending = call("GET", url, 200)
        call("POST", url + "/preview", 409, command(pending, "next-slot"))
        draw = _save(url)
        draw_id = draw["saved_head_revision_id"]

        semifinals = _step(url, "next-slot", "semifinals")
        final = _step(url, "next-slot", "final")
        assert len(semifinals["match_ids"]) == 2 and len(final["match_ids"]) == 1
        assert final["slot"] > semifinals["slot"]
        _save(url)
        _step(url, "confirm-result", "confirm", edition_id=EVENT)
        confirmed = _save(url)
        assert {r["status"] for rows in confirmed["contributions"].values() for r in rows} == {
            "awaiting_activation",
        }
        _step(url, "transition", "publish-ranking")
        published = _save(url)
        published_id = published["saved_head_revision_id"]
        matches = published["edition_evidence"][EVENT]["matches"]
        assert {m["match_id"] for m in matches} == {*semifinals["match_ids"], *final["match_ids"]}
        assert all(m["rally_count"] > 0 for m in matches)
        assert {m["slot"] for m in matches if m["match_id"] in semifinals["match_ids"]} == {semifinals["slot"]}
        ranking = published["state"]["rankings"][-1]["rows"]
        assert {r["player_id"] for r in ranking} == {p["player_id"] for p in live["players"]}
        assert {r["player_id"] for r in ranking if r["points"]} == set(players)
        assert [r["points"] for r in ranking] == [100, 60, 30, 30, 0, 0, 0, 0]
        final_match = next(m for m in matches if m["match_id"] == final["match_ids"][0])
        assert ranking[0]["player_id"] == final_match["winner_player_id"]
        assert {r["status"] for rows in published["contributions"].values() for r in rows} == {"counted"}

    # Fork the actual L5 pointer in a separate process, using its shared sporting owner.
    subprocess.run(
        [
            sys.executable, "-m", "tests.api.test_gen2_native_sporting", str(path), run, branch, published_id,
            *semifinals["match_ids"], *final["match_ids"],
        ],
        check=True, timeout=120,
    )
    source_head = _head(path, branch)
    with serve(path, *owner) as (base, _):
        cold = call("GET", base + route, 200)
        assert cold == {**published, "draft_version": 0}
        call("GET", base + route + "/saved-revisions/" + FORK_REVISION, 409)

    with serve(path, *alternate) as (base, _):
        url = base + fork_route
        sibling = call("GET", url, 200)
        assert sibling["branch_id"] == FORK and sibling["sporting_branch_id"] == branch
        _assert_same_sporting_state(sibling, published)
        restored_id = _restore_to(url, draw_id)
        restored = call("GET", url, 200)
        assert restored["saved_head_revision_id"] == restored_id
        _assert_same_sporting_state(restored, draw)

    with serve(path, *alternate) as (base, _):
        url = base + fork_route
        cold = call("GET", url, 200)
        assert cold["saved_head_revision_id"] == restored_id
        _assert_same_sporting_state(cold, draw)
        recovered_id = _restore_to(url, published_id)
        _assert_same_sporting_state(call("GET", url, 200), published)
        history = call("GET", url + "/saved-revisions", 200)
        assert history["native_root_revision_id"] == root
        assert [x["revision_id"] for x in history["saved_revisions"][-3:]] == [
            FORK_REVISION, restored_id, recovered_id,
        ]
    assert _head(path, branch) == source_head

    # Replay every committed command from the parentless root in independent CLI
    # processes on a consistent SQLite copy, including both Restore edges.
    copy = tmp_path / "independent.sqlite"
    copy_database(path, copy)
    assert run_cli("audit", copy, *owner) == {
        "started_at": root, "head": published_id, "anchor": "not-used", "steps": 10, "revisions": 7,
    }
    assert run_cli("audit", copy, *alternate) == {
        "started_at": root, "head": recovered_id, "anchor": "not-used", "steps": 10, "revisions": 10,
    }
    with closing(sqlite3.connect(copy)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert db.execute("SELECT root FROM l5_revisions WHERE revision_id=?", (root,)).fetchone() == (
            opening["root"],
        )
        with db:
            db.execute("UPDATE l5_revisions SET header=? WHERE revision_id=?", (b"{}", draw_id))
    tampered = subprocess.run(invoke("audit", copy, *alternate), capture_output=True, text=True, timeout=120)
    assert tampered.returncode and "G2IntegrityError" in tampered.stderr
    assert _head(path, branch) == source_head


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    _, path, run, branch, expected_head, *match_ids = sys.argv
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch)) as runtime,
    ):
        assert runtime.head_id == expected_head
        semis = [runtime.match_detail(mid) for mid in match_ids[:2]]
        final = runtime.match_detail(match_ids[2])
        assert semis[0].source_checkpoint_fingerprint == semis[1].source_checkpoint_fingerprint
        assert {m.result.winner_player_id for m in semis} == {final.result.player_a_id, final.result.player_b_id}
        for match in [*semis, final]:
            assert (match.input_context.best_of, match.input_context.games_to, match.input_context.win_by) == (5, 11, 2)
            assert match.result.rally_log.events and match.result.timeline_log and match.result.stamina_log
        fork = runtime.fork(FORK, FORK_REVISION, display_name="Cup alternative")
        assert fork["pointer"] == FORK and runtime.head_id == expected_head
        with closing(L5Runtime(store, run, branch)) as probe:
            with pytest.raises(G2IntegrityError, match="outside the authenticated Branch history"):
                probe._load_head(semantic=True, head=(fork["revision_id"], fork["root"]))
