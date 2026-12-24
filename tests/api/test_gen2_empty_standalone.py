"""Name-only native L5 root, authored players and real standalone Squash."""

import os
import subprocess
from contextlib import closing

import pytest

from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_http import call, invoke, run_cli, serve
from tests.support.gen2_native import NativeCareer


def _position(view):
    return {
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_draft_version": view["draft_version"],
        "expected_draft_fingerprint": view["draft_fingerprint"],
    }


def _command(view, action, command_id, data):
    return {"action": action, "command_id": command_id, **_position(view), "data": data}


def _review(url, before, action, command_id, data, expected=200):
    command = _command(before, action, command_id, data)
    receipt = call("POST", url + "/preview", expected, command)
    assert call("GET", url, 200) == before
    if expected != 200:
        return receipt
    return {
        "command": command,
        "preview_fingerprint": receipt["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def _save(url, before):
    receipt = call("POST", url + "/save", 201, _position(before))
    after = call("GET", url, 200)
    assert after["saved_head_revision_id"] != before["saved_head_revision_id"]
    assert after["draft_version"] == 0
    assert after["saved"] == after["draft"] == before["draft"]
    return after, receipt


@pytest.mark.smoke
def test_name_only_native_root_plays_manual_match_after_roster_save_and_restart(tmp_path):
    path = tmp_path / "empty.sqlite"
    args = ("create-empty", path, "--name", "Generated native empty Run")
    preview = run_cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob("empty.sqlite*"))
    assert preview["display_name"] == "Generated native empty Run"
    invalid = subprocess.run(
        invoke("create-empty", path, "--name", "Different unreviewed name",
               "--confirm", preview["preview_fingerprint"]),
        capture_output=True, text=True, timeout=120,
    )
    assert invalid.returncode and not any(tmp_path.glob("empty.sqlite*"))
    opening = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert opening == {**preview, "preview_only": False, "root": opening["root"]}
    career = NativeCareer(path, opening)

    # Reuse the repository's existing authored squash-player DTO. The helper
    # supplies values only; no stock fixture or database is created.
    a = _player("P-A", "Generated A", technique=82).model_dump(mode="json")
    b = _player("P-B", "Generated B", technique=78).model_dump(mode="json")
    match_data = {"player_a_id": "P-A", "player_b_id": "P-B", "seed": 777}
    route = f"/admin/runs/{career.run}/branches/{career.source}/standalone-match"

    with serve(path, *career.owner()) as (base, health):
        assert health["engine"] == "gen2"
        url = base + route
        empty = call("GET", url, 200)
        assert empty["saved_head_revision_id"] == career.root
        assert empty["saved_head_root"] == opening["root"]
        assert empty["saved"] == empty["draft"] == {"players": [], "match": None}
        assert empty["draft_version"] == 0
        call("GET", base + career.route(), 404)
        call("GET", base + f"/admin/runs/foreign-run/branches/{career.source}/standalone-match", 404)
        _review(url, empty, "simulate", "premature-match", match_data, expected=409)

        first = _review(url, empty, "add-player", "add-a", {"player": a})
        call("POST", url + "/execute", 409, {**first, "preview_fingerprint": "0" * 64})
        assert call("GET", url, 200) == empty
        completed = call("POST", url + "/execute", 201, first)
        assert call("POST", url + "/execute", 201, first) == completed
        mismatched = {**first, "command": {**first["command"], "data": {"player": b}}}
        call("POST", url + "/execute", 409, mismatched)
        with closing(career.sqlite()) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        one = call("GET", url, 200)
        assert one["saved"] == empty["saved"] and len(one["draft"]["players"]) == 1
        assert one["saved_head_revision_id"] == career.root
        _review(url, one, "add-player", "duplicate-id", {"player": a}, expected=409)
        _review(url, one, "simulate", "not-enough-authored-players", match_data, expected=409)

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == one
        assert one["saved"]["players"] == [] and one["draft"]["players"]
        second = _review(url, one, "add-player", "add-b", {"player": b})
        call("POST", url + "/execute", 201, second)
        roster_draft = call("GET", url, 200)
        assert {p["player_id"] for p in roster_draft["draft"]["players"]} == {"P-A", "P-B"}
        assert roster_draft["saved"] == empty["saved"] and roster_draft["draft"]["match"] is None
        call("POST", url + "/save", 409, _position(one))
        assert call("GET", url, 200) == roster_draft
        roster, _ = _save(url, roster_draft)

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == roster
        run_match = _review(url, roster, "simulate", "play-authored-pair", match_data)
        call("POST", url + "/execute", 409, {**run_match, "explicit_confirmation": False})
        call("POST", url + "/execute", 422, {**run_match, "explicit_confirmation": 1})
        assert call("GET", url, 200) == roster
        match_receipt = call("POST", url + "/execute", 201, run_match)
        assert call("POST", url + "/execute", 201, run_match) == match_receipt
        played = call("GET", url, 200)
        assert played["saved"] == roster["saved"]
        match = played["draft"]["match"]
        assert match is not None
        result = match["result"] if "result" in match else match
        assert {result["winner_player_id"], result["loser_player_id"]} == {"P-A", "P-B"}
        assert result["rally_log"]["events"] and result["timeline_log"] and result["stamina_log"]
        saved, _ = _save(url, played)

    with serve(path, *career.owner()) as (base, health):
        assert health["engine"] == "gen2"
        assert call("GET", base + route, 200) == saved
        assert call("POST", base + route + "/execute", 201, run_match) == match_receipt
        assert call("GET", base + route, 200) == saved

    # Stage 9 guard: the current browser bridge is a scoped Active Tour
    # surface. A native manual file must fail closed instead of opening
    # the stock Admin or silently serving a partial manual browser mode.
    env = {**os.environ, "SQUASH_GEN2_READ_V2": "1"}
    unsupported_web = subprocess.run(
        invoke("serve", path, *career.owner(), "--web"),
        env=env, capture_output=True, text=True, timeout=30,
    )
    assert unsupported_web.returncode
    assert "uses its scoped Admin surface, not Active Tour reads" in unsupported_web.stderr

    audit = career.audit()
    assert audit["head"] == saved["saved_head_revision_id"]
    assert audit["started_at"] == career.root and audit["anchor"] == "not-used"
    assert audit["steps"] == 3
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert {"l5_blobs", "l5_branches", "l5_revisions"} <= {
            row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert all(row[0].startswith(("l5_", "sqlite_"))
                   for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'"))
