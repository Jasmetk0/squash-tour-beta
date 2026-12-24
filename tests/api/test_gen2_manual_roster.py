"""Real SQLite/HTTP evidence for the opt-in manual roster and match history."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError, sha, u_text
from beta_engine.experiment_gen2.native_empty import ManualRuntime
from tests.api.test_gen2_empty_standalone import _position, _review, _save
from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_http import call, run_cli, serve
from tests.support.gen2_native import NativeCareer

LEGACY_ROSTER_ROOT = "0cd2080699afde1f617938ddbe16d9118ff9ab2acee9336f1a21111ab3988291"
LEGACY_MATCH_ROOT = "16e22a3ebdaa4626ddfadad2adcf3fe98d5af9ed2ee8d3165fd51f7c65e5bf1f"
LEGACY_MATCH_DIGEST = "ad1b4a1dba87a9454537a3c08f5d24bd630131033ae1da468af10259ff2dee5f"


def add(url, view, action, player, command):
    approval = _review(url, view, action, command, {"player": player})
    call("POST", url + "/execute", 201, approval)
    return call("GET", url, 200)


def match_data(a, b, seed=12):
    return {"player_a_id": a, "player_b_id": b, "seed": seed}


@pytest.mark.smoke
def test_legacy_to_managed_roster_repeated_matches_edit_and_exact_replay_after_restart(tmp_path):
    path = tmp_path / "synthetic-roster.sqlite"
    cmd = "create-empty", path, "--name", "Synthetic mixed manual compatibility"
    preview = run_cli(*cmd)
    opening = run_cli(*cmd, "--confirm", preview["preview_fingerprint"])
    career = NativeCareer(path, opening)
    route = f"/admin/runs/{career.run}/branches/{career.source}/standalone-match"
    a, b, c = [
        _player(pid, name, technique=technique).model_dump(mode="json")
        for pid, name, technique in (("A", "Original A", 82), ("B", "Original B", 75), ("C", "Živá C", 80))
    ]

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        v = add(url, call("GET", url, 200), "add-player", a, "legacy-add-A")
        v = add(url, v, "add-player", b, "legacy-add-B")
        v, _ = _save(url, v)
        assert v["saved_head_root"] == LEGACY_ROSTER_ROOT
        legacy_play = _review(url, v, "simulate", "legacy-A-B", match_data("A", "B"))
        legacy_receipt = call("POST", url + "/execute", 201, legacy_play)
        legacy, _ = _save(url, call("GET", url, 200))
        assert legacy["saved_head_root"] == LEGACY_MATCH_ROOT
        legacy_match = legacy["saved"]["match"]
        assert sha(u_text(legacy_match)) == LEGACY_MATCH_DIGEST
        assert set(legacy["saved"]) == {"players", "match"}

    with closing(career.sqlite()) as db:
        legacy_header = db.execute(
            "SELECT header FROM l5_revisions WHERE root=?", (LEGACY_MATCH_ROOT,)
        ).fetchone()

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == legacy
        assert call("POST", url + "/execute", 201, legacy_play) == legacy_receipt
        draft = add(url, legacy, "add-roster-player", c, "expand-C")
        assert draft["saved"] == legacy["saved"]
        assert draft["draft"]["schema_version"] == "gen2.manual_roster_state.v2"
        assert draft["draft"]["match"] == legacy_match
        assert len(draft["draft"]["matches"]) == 1
        _review(url, draft, "play-exhibition", "unsaved-C", match_data("C", "A"), expected=409)
        _review(url, draft, "add-roster-player", "duplicate-C", {"player": c}, expected=409)
        _review(url, draft, "update-roster-player", "unknown-D", {"player": {**c, "player_id": "D"}}, expected=409)
        _review(url, draft, "simulate", "obsolete-v1", match_data("A", "B"), expected=409)

        changed = add(url, draft, "update-roster-player", {**a, "name": "Edited A"}, "edit-A")
        assert changed["draft"]["matches"][0]["player_a_name"] == "Original A"
        call("POST", url + "/save", 409, _position(draft))
        roster, _ = _save(url, changed)
        assert [p["name"] for p in roster["saved"]["players"]] == ["Edited A", "Original B", "Živá C"]

        _review(url, roster, "play-exhibition", "same-player", match_data("C", "C"), expected=409)
        _review(url, roster, "play-exhibition", "foreign-player", match_data("C", "D"), expected=409)
        rpc1 = _review(url, roster, "play-exhibition", "A-C-round1", match_data("A", "C"))
        receipt1 = call("POST", url + "/execute", 201, rpc1)
        first = call("GET", url, 200)
        rpc2 = _review(url, first, "play-exhibition", "B-C-round1", match_data("B", "C", 13))
        call("POST", url + "/execute", 201, rpc2)
        staged = call("GET", url, 200)
        ids = [row["match_id"] for row in staged["draft"]["matches"]]
        assert len(set(ids)) == 3 and ids[0] == "manual-exhibition-1"
        assert staged["draft"]["matches"][1]["player_a_name"] == "Edited A"
        assert staged["saved"] == roster["saved"]
        detail = call("GET", f"{url}/matches/{ids[1]}", 200)
        assert not detail["saved"]
        assert detail["match"]["result"]["rally_log"]["events"]
        assert call("GET", f"{url}/matches/{ids[0]}", 200)["match"] == legacy_match
        call("GET", f"{url}/matches/foreign-id", 404)

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == staged
        assert call("POST", url + "/execute", 201, rpc1) == receipt1
        recast = {**rpc1, "command": {
            **rpc1["command"], "data": match_data("B", "C", 25),
        }}
        call("POST", url + "/execute", 409, recast)
        rpc3 = _review(url, staged, "play-exhibition", "A-C-rematch", match_data("A", "C"))
        call("POST", url + "/execute", 201, rpc3)
        finished, _ = _save(url, call("GET", url, 200))
        final_rows = finished["saved"]["matches"]
        assert len({row["match_id"] for row in final_rows}) == 4
        assert [(row["player_a_id"], row["player_b_id"]) for row in final_rows] == [
            ("A", "B"), ("A", "C"), ("B", "C"), ("A", "C"),
        ]
        for row in final_rows:
            assert max(row["sets_won"].values()) == 3 and row["rally_count"] > 0

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == finished
        assert call("GET", f"{url}/matches/{ids[1]}", 200) == {**detail, "saved": True}
        assert call("POST", url + "/execute", 201, rpc1) == receipt1

    report = career.audit()
    assert report["head"] == finished["saved_head_revision_id"]
    assert report["started_at"] == opening["revision_id"]
    assert report["steps"] == 8 and report["anchor"] == "not-used"
    with closing(career.sqlite()) as db:
        assert db.execute("SELECT header FROM l5_revisions WHERE root=?", (LEGACY_MATCH_ROOT,)).fetchone() == legacy_header
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

    # Work on this disposable copy only. A referenced result is not an
    # optional projection or a cache that may be rebuilt without detection.
    with closing(L5Store(path, run_id=career.run)) as store:
        bound = store.branch_head(career.run, career.source)
        header = store.read_header(career.run, *bound)
        state = store.get_json(header["components"]["manual_standalone"])
        assert "match" not in state and "matches" not in state
        assert len(state["match_refs"]) == 4
        digest = state["match_refs"][1]["digest"]
        assert store.get_json(digest) == detail["match"]
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
        with pytest.raises(G2IntegrityError, match="missing"):
            ManualRuntime(store, career.run, career.source)
        assert store.branch_head(career.run, career.source) == bound
