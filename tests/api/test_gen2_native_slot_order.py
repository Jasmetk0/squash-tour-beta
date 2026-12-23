"""Pure-native replacement evidence for the batch-versus-reverse-slot contract."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from hashlib import sha256

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command
from tests.api.test_gen2_admin_restore import _rows
from tests.api.test_gen2_internal import call, serve
from tests.api.test_gen2_native_sporting import EVENT, _save, _step
from tests.support.gen2_native import NativeScenario, RankedMain, run_cli
from tests.support.gen2_native_qmain import published_professionals


def _draw_native_cup(database, source):
    scenario = NativeScenario(name="Native slot order", main=RankedMain())
    career = scenario.create(database, source=source)
    package = scenario.main.document(scenario.calendar)
    owner, route = career.owner(), career.route()
    with serve(database, *owner) as (base, health):
        assert health["engine"] == "gen2"
        url = base + route
        _step(url, "create-edition", "schedule", data=package["entities"][0]["payload"])
        _save(url)
        for week in (2, 3):
            _step(url, "transition", f"open-w{week}")
            _save(url)
        current = call("GET", url, 200)
        assert len(current["players"]) == 8
        # Only a player who has already turned pro can enter.
        professionals = published_professionals(current)
        entrants = sorted(professionals)[:4]
        assert len(entrants) == 4
        _step(url, "submit", "submit", edition_id=EVENT, data={"player_ids": entrants})
        _step(url, "approve", "approve", edition_id=EVENT)
        _step(url, "draw", "draw", edition_id=EVENT)
        draw = _save(url)
    assert draw["state"]["week"]["week"] == 3
    assert not draw["edition_evidence"].get(EVENT, {}).get("matches")
    return career.root, owner, route, draw, entrants, professionals


def _request_to_play(url, view, action, name, match_id=None):
    cmd = command(view, action, name=name, data={"match_id": match_id} if match_id else None)
    review = call("POST", url + "/preview", 200, cmd)
    assert call("GET", url, 200) == view
    return {
        "command": cmd,
        "expected_preview_fingerprint": review["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def _play_and_publish(database, owner, route, draw, *, split):
    draw_id = draw["saved_head_revision_id"]
    match_ids = [item["match_id"] for item in draw["next_slot"]["matches"]]
    assert len(set(match_ids)) == len(match_ids) == 2

    with serve(database, *owner) as (base, _):
        url = base + route
        view = call("GET", url, 200)
        assert view == {**draw, "draft_version": 0}
        if split:
            first = _request_to_play(url, view, "next-match", "reverse-first", match_ids[1])
            reply = call("POST", url + "/execute", 201, first)
            assert reply["match_ids"] == [match_ids[1]]
            partial = call("GET", url, 200)
            assert not partial["saved"] and partial["saved_head_revision_id"] == draw_id
            assert partial["next_slot"]["number"] == view["next_slot"]["number"]
            assert partial["next_slot"]["completed"] == partial["next_slot"]["remaining"] == 1
            assert partial["next_slot"]["snapshot_fingerprint"]
            assert {item["match_id"]: item["completed"] for item in partial["next_slot"]["matches"]} == {
                match_ids[0]: False, match_ids[1]: True,
            }
        else:
            body = _request_to_play(url, view, "next-slot", "all-semifinals")
            reply = call("POST", url + "/execute", 201, body)
            assert reply["match_ids"] == match_ids
            completed = call("GET", url, 200)

    # Reopen the durable journal in a fresh OS process. Draft replay may verify
    # the result, but must not reseed it, expose it as Saved, or accept it twice.
    with serve(database, *owner) as (base, _):
        url = base + route
        recovery = {
            "schema_version": "gen2_admin_draft_recovery.v1", "status": "verified_working_draft",
            "entries": 1, "saved_head_revision_id": draw_id,
        }
        if split:
            partial = {**partial, "draft_recovery": recovery}
            assert call("GET", url, 200) == partial
            pristine = _rows(database)
            assert call("POST", url + "/execute", 201, first) == reply
            changed = {**first, "command": {**first["command"], "seed": first["command"]["seed"] + 1}}
            call("POST", url + "/execute", 409, changed)
            assert _rows(database) == pristine and call("GET", url, 200) == partial
            second = _request_to_play(url, partial, "next-match", "reverse-last", match_ids[0])
            assert call("POST", url + "/execute", 201, second)["match_ids"] == [match_ids[0]]
            completed = call("GET", url, 200)
            stale = {
                "expected_draft_version": partial["draft_version"],
                "expected_calendar_tour_fingerprint": partial["tour_fingerprint"],
            }
            pristine = _rows(database)
            call("POST", url + "/save", 409, stale)
            assert _rows(database) == pristine
        else:
            completed = {**completed, "draft_recovery": recovery}
        assert call("GET", url, 200) == completed and not completed["saved"]
        assert completed["saved_head_revision_id"] == draw_id
        assert completed["next_slot"]["number"] > draw["next_slot"]["number"]
        semis_saved = _save(url)
        assert "draft_recovery" not in semis_saved
        final = _step(url, "next-slot", "final")
        assert len(final["match_ids"]) == 1
        _save(url)
        _step(url, "confirm-result", "confirm", edition_id=EVENT)
        _save(url)
        _step(url, "transition", "publish-ranking")
        published = _save(url)

    with serve(database, *owner) as (base, _):
        url = base + route
        assert call("GET", url, 200) == {**published, "draft_version": 0}
        lineage = call("GET", url + "/saved-revisions", 200)
        assert "migration_base_revision_id" not in lineage
        assert lineage["saved_revisions"][-5]["revision_id"] == draw_id
        assert lineage["saved_revisions"][-4]["revision_id"] == semis_saved["saved_head_revision_id"]
    return published, [*match_ids, *final["match_ids"]], lineage


def _native_match_hashes(database, owner, head, match_ids):
    # The internal L5 profile is process-local. Open an independent reader to
    # compare complete accepted records rather than only counts/scores in the DTO.
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_native_slot_order",
         str(database), owner[1], owner[3], head, *match_ids],
        check=True, capture_output=True, text=True, timeout=120,
    )
    return json.loads(result.stdout)


@pytest.mark.smoke
def test_native_slot_batch_and_reverse_match_order_have_same_sporting_outcome(tmp_path):
    original, batch, reverse = (tmp_path / f"{name}.sqlite" for name in ("seed", "batch", "reverse"))
    root, owner, route, draw, entrants, professionals = _draw_native_cup(original, tmp_path / "edition.json")
    original_rows = _rows(original)
    histories, projections = [], []
    for database, split, steps in ((batch, False, 10), (reverse, True, 11)):
        copy_database(original, database)
        published, match_ids, lineage = _play_and_publish(database, owner, route, draw, split=split)
        head = published["saved_head_revision_id"]
        report = run_cli("audit", database, *owner)
        assert report == {
            "started_at": root, "head": head, "anchor": "not-used", "steps": steps,
            "revisions": len(lineage["saved_revisions"]) - 1,
        }
        assert lineage["native_root_revision_id"] == root
        ranking = published["state"]["rankings"][-1]
        assert [row["points"] for row in ranking["rows"]] == [100, 60, 30, 30] + [0] * (len(ranking["rows"]) - 4)
        assert set(professionals) <= {row["player_id"] for row in ranking["rows"]}
        assert {row["player_id"] for row in ranking["rows"] if row["points"]} == set(entrants)
        histories.append(_native_match_hashes(database, owner, head, match_ids))
        projections.append((
            published["checkpoint_fingerprint"], published["state"]["week"],
            published["state"]["rankings"], published["edition_evidence"], published["contributions"],
        ))

    # Signed command receipts and revision heads legitimately differ between
    # branches of this experiment; the resulting sporting state must not.
    assert histories[0] == histories[1]
    assert projections[0] == projections[1]
    assert _rows(original) == original_rows


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    _, path, run, branch, expected_head, *ids = sys.argv
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch)) as runtime,
    ):
        assert runtime.head_id == expected_head
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not store.db.execute("PRAGMA foreign_key_check").fetchall()
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert all(
            name.startswith("l5_")
            for name, in store.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        )
        records = [runtime.match_detail(mid) for mid in ids]
        assert [record.match_id for record in records] == ids
        semi_a, semi_b, final = records
        assert semi_a.source_checkpoint_fingerprint == semi_b.source_checkpoint_fingerprint
        assert {semi_a.result.winner_player_id, semi_b.result.winner_player_id} == {
            final.result.player_a_id, final.result.player_b_id,
        }
        assert all(m.result.rally_log.events and m.result.timeline_log and m.result.stamina_log for m in records)
        print(json.dumps({record.match_id: sha256(record.model_dump_json().encode()).hexdigest()
                          for record in records}, sort_keys=True))
