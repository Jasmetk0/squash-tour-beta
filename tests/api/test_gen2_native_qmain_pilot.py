"""One authored synthetic Category, a parentless L5 store, real Q/Main and replay."""

import json
import subprocess
from contextlib import closing

import pytest

from tests.support.gen2_http import invoke, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario

EVENT = "synthetic-qmain"
ADOPTION = "native_qmain_adoption.v1"
PACKAGE_SCOPE = "native_qmain_edition"
KIND = "native_qmain_edition.v1"
FORK = "synthetic-qmain-alternative"


def synthetic_qmain_package(scenario):
    """No historic source data; all inputs are authored for the small pilot."""
    clock = scenario.calendar
    return {
        "schema_version": 1,
        "package_type": "Category",
        "package_id": "test_only_synthetic_qmain",
        "source_version": 1,
        "provenance": {"purpose": "Generated test-only Q/Main pilot"},
        "explicit_scope": [PACKAGE_SCOPE],
        "entities": [{
            "source_entity_id": EVENT,
            "entity_kind": KIND,
            "entity_schema_version": 1,
            "scope": PACKAGE_SCOPE,
            "payload": {
                "schema_version": KIND,
                "edition_id": EVENT,
                "name": "Synthetic Qualification Cup",
                "week": {"calendar": clock, "season_index": 0, "week": 4},
                "announcement_week": {"calendar": clock, "season_index": 0, "week": 3},
                "seed": 891,
                "qualification_slots": [1],
                "main_slots": [2, 3, 4],
                "point_table": {
                    "champion": 100,
                    "finalist": 60,
                    "semifinal": 30,
                    "quarterfinal": 15,
                    "qualification_winner": 7,
                    "qualification_final": 2,
                },
            },
        }],
    }


def _create(tmp_path):
    scenario = NativeScenario(name="Synthetic Native Q/Main", population=16, width=61, offset=37)
    path, source = tmp_path / "career.sqlite", tmp_path / "synthetic-edition.json"
    document = synthetic_qmain_package(scenario)
    original = json.dumps(document, sort_keys=True)
    source.write_text(original, encoding="utf-8")
    args = (
        "create", path, "--name", scenario.name, "--world", "official_fax_world",
        "--players", scenario.population, "--seed", scenario.seed, "--year", scenario.year,
        "--weeks", scenario.width, "--offset", scenario.offset, "--seasons", scenario.seasons,
        "--edition-package", source,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob("career.sqlite*"))
    assert preview["edition_package"]["edition_id"] == EVENT
    assert preview["edition_package"]["package_id"] == document["package_id"]

    # A perfectly readable but altered Package must not reuse approved preview evidence.
    document["entities"][0]["payload"]["seed"] += 1
    source.write_text(json.dumps(document, sort_keys=True), encoding="utf-8")
    reject = subprocess.run(
        invoke(*args, "--confirm", preview["preview_fingerprint"]),
        capture_output=True, text=True, timeout=120,
    )
    assert reject.returncode != 0 and "Creation inputs changed" in reject.stderr
    assert not any(tmp_path.glob("career.sqlite*"))
    source.write_text(original, encoding="utf-8")
    opening = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    assert opening == {**preview, "preview_only": False, "root": opening["root"]}
    return NativeCareer(path, opening)


def _head(career, pointer):
    with closing(career.sqlite()) as db:
        return db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (pointer,),
        ).fetchone()


def _same_state(actual, expected):
    for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players",
                "edition_evidence", "contributions"):
        assert actual[key] == expected[key], key


def _match_ids(result, count):
    found = result["match_ids"]
    assert len(set(found)) == len(found) == count
    return found


def _players(rows):
    return {player for m in rows for player in (m["player_a_id"], m["player_b_id"])}


@pytest.mark.smoke
def test_parentless_native_qmain_survives_saved_q_restart_fork_restore_and_replay(tmp_path):
    career = _create(tmp_path)
    assert _head(career, career.source) == (career.root, career.opening["root"])
    with closing(career.sqlite()) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"l5_branches", "l5_revisions"} <= tables
        assert all(t.startswith(("l5_", "sqlite_")) for t in tables), tables

    with career.serve() as tour:
        opening = tour.view()
        assert opening["saved_head_revision_id"] == career.root
        assert not opening["state"]["editions"] and len(opening["players"]) == 16
        tour.step("transition", "open-w2")
        before_edition = tour.save()
        # Use the actual signed current ranking, not test-generated eligible flags.
        eligible = {row["player_id"] for row in before_edition["state"]["rankings"][-1]["rows"]}
        entrant_ids = [p["player_id"] for p in before_edition["players"]
                       if p["status"] == "active" and p["player_id"] in eligible][:10]
        assert len(entrant_ids) == 10, before_edition["state"]["rankings"][-1]["rows"]
        data = {"schema_version": ADOPTION, "edition_id": EVENT, "player_ids": entrant_ids}
        for name, ids in (
            ("foreign-entry", [*entrant_ids[:-1], "not-a-run-player"]),
            ("duplicate-entry", [*entrant_ids[:-1], entrant_ids[0]]),
            ("incomplete-field", entrant_ids[:-1]),
        ):
            tour.review("create-edition", name, data={**data, "player_ids": ids}, expected=409)

        not_pro = next(p["player_id"] for p in before_edition["players"]
                       if p["status"] == "active" and p["player_id"] not in eligible)
        denial = tour.review(
            "create-edition", "premature-application",
            data={**data, "player_ids": [*entrant_ids[:-1], not_pro]}, expected=409,
        )
        assert "has not turned pro" in str(denial)
        tour.review(
            "create-edition", "client-cannot-pick-qualifier",
            data={**data, "qualification_winners": entrant_ids[:2]}, expected=409,
        )

        clock = before_edition["run_calendar"]
        unrelated = {
            "schema_version": "calendar_tournament_edition.v2",
            "edition_id": "unreviewed-extra-edition",
            "name": "Separate tournament not in the reviewed pilot Package",
            "week": {"calendar": clock, "season_index": 0, "week": 4},
            "announcement_week": {"calendar": clock, "season_index": 0, "week": 3},
            "start_slot": 1,
            "main_entrant_count": 4,
            "ranked": True,
            "validity_weeks": 61,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }
        outside = tour.review("create-edition", "unreviewed-extra-edition",
                              data=unrelated, expected=409)
        assert "one reviewed Package Edition" in str(outside)

        edition = tour.review("create-edition", "reviewed-synthetic-field", data=data)
        receipt = tour.execute(edition)
        assert tour.execute(edition) == receipt
        tour.save()
        tour.review("next-slot", "no-play-before-announcement", expected=409)
        tour.step("transition", "open-announcement")
        announced = tour.save()
        assert EVENT in announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        tour.step("transition", "open-play")
        ready = tour.save()
        tour.review("confirm-result", "not-played-yet", edition_id=EVENT, expected=409)
        q_rows = ready["next_slot"]["matches"]
        assert ready["next_slot"]["number"] == 1 and len(q_rows) == 2
        q_field = _players(q_rows)
        assert len(q_field) == 4 and q_field <= set(entrant_ids)
        q_result = tour.step("next-slot", "real-qualification")
        q_ids = _match_ids(q_result, 2)
        assert set(q_ids) == {row["match_id"] for row in q_rows}
        assert q_result["slot"] == 1
        after_q = tour.save()
        after_q_id = after_q["saved_head_revision_id"]
        assert after_q_id != ready["saved_head_revision_id"]
        assert after_q["next_slot"]["number"] == 2
        frozen_main = _players(after_q["next_slot"]["matches"])
        assert len(frozen_main) == 8 and len(frozen_main & q_field) == 2
        tour.review("confirm-result", "main-not-played-yet", edition_id=EVENT, expected=409)

    with career.serve() as tour:
        cold_q = tour.view()
        assert cold_q["saved_head_revision_id"] == after_q_id
        _same_state(cold_q, after_q)
        first_main = tour.step("next-slot", "real-main-quarterfinals")
        first_main_ids = _match_ids(first_main, 4)
        second_main = tour.step("next-slot", "real-main-semifinals")
        second_main_ids = _match_ids(second_main, 2)
        last_main = tour.step("next-slot", "real-main-final")
        final_id, = _match_ids(last_main, 1)
        assert [first_main["slot"], second_main["slot"], last_main["slot"]] == [2, 3, 4]
        played = tour.save()
        matches = played["edition_evidence"][EVENT]["matches"]
        by_id = {m["match_id"]: m for m in matches}
        assert len(matches) == len(by_id) == 9
        assert set(by_id) == {*q_ids, *first_main_ids, *second_main_ids, final_id}
        assert all(m["rally_count"] > 0 for m in matches)
        q_matches = [by_id[mid] for mid in q_ids]
        assert _players(q_matches) == q_field
        q_winners = {m["winner_player_id"] for m in q_matches}
        assert len(q_winners) == 2 and q_winners <= q_field
        q_losers = q_field - q_winners
        opening_main = _players([by_id[mid] for mid in first_main_ids])
        assert len(opening_main) == 8
        assert opening_main == frozen_main == set(entrant_ids) - q_losers
        assert q_winners <= opening_main and not opening_main & q_losers

        tour.step("confirm-result", "award-nine-played-matches", edition_id=EVENT)
        confirmed = tour.save()
        assert not any(
            row["edition_id"] == EVENT for entry in confirmed["state"]["rankings"][-1]["rows"]
            for row in entry["counted_results"]
        )
        tour.step("transition", "publish-ranking")
        published = tour.save()
        source_head = _head(career, career.source)
        published_id = published["saved_head_revision_id"]
        points = {row["player_id"]: row["points"] for row in published["state"]["rankings"][-1]["rows"]}
        assert published["state"]["week"]["week"] == 5
        assert {pid for pid, pts in points.items() if pts > 0} == set(entrant_ids)
        assert all(points[p] == 2 for p in q_losers)
        awarded = {r["player_id"]: r for r in published["edition_evidence"][EVENT]["results"]}
        assert set(awarded) == set(entrant_ids)
        assert all(awarded[pid]["qualification_points"] == 7 for pid in q_winners)
        assert all(awarded[pid]["main_points"] == 0 for pid in q_losers)
        assert all(points[pid] == r["main_points"] + r["qualification_points"] for pid, r in awarded.items())
        assert awarded[by_id[final_id]["winner_player_id"]]["main_points"] == 100
        assert {r["status"] for groups in published["contributions"].values() for r in groups} == {"counted"}

    fork = career.fork(branch=FORK, revision="synthetic-qmain-fork-saved")["revision_id"]
    with career.serve(branch=FORK) as tour:
        inherited = tour.view()
        assert inherited["branch_id"] == FORK and inherited["sporting_branch_id"] == career.source
        _same_state(inherited, published)
        restored_id = tour.restore(after_q_id)["saved_revision"]["revision_id"]
        _same_state(tour.view(), after_q)

    with career.serve(branch=FORK) as tour:
        assert tour.view()["saved_head_revision_id"] == restored_id
        _same_state(tour.view(), after_q)
        # Execute, not just inspect, the inherited Q feed after a real Restore.
        assert _players(tour.view()["next_slot"]["matches"]) == frozen_main
        child_main = tour.step("next-slot", "fork-main-from-restored-qualification")
        assert set(_match_ids(child_main, 4)) == set(first_main_ids)
        child_save = tour.save()["saved_head_revision_id"]
        recovered_id = tour.restore(published_id)["saved_revision"]["revision_id"]
        _same_state(tour.view(), published)
        lineage = tour.lineage()["saved_revisions"]
        assert [row["revision_id"] for row in lineage[-4:]] == [
            fork, restored_id, child_save, recovered_id,
        ]

    assert _head(career, career.source) == source_head
    with career.serve() as tour:
        assert tour.lineage()["native_root_revision_id"] == career.root
        _same_state(tour.view(), published)
        tour.revision(fork, expected=409)
    for branch, revision, steps in ((career.source, published_id, 10), (FORK, recovered_id, 11)):
        audit = career.audit(branch=branch)
        assert audit["head"] == revision and audit["steps"] == steps
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
