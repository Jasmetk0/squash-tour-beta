"""Actual source-bound native Q/Main BYEs and seed geometry; no historic data."""

import json
import subprocess

import pytest

from tests.api.test_gen2_native_qmain_composition import play_rounds
from tests.api.test_gen2_native_qmain_cross_week import CrossWeekCompositionCase
from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_http import invoke
from tests.support.gen2_native_qmain import (
    PaddedCompositionCase,
    complete_match_hashes,
    players_in,
    published_professionals,
    same_sporting_state,
)


def test_native_qmain_preview_rejects_actual_w52_to_w1_play_without_an_origin(tmp_path):
    case = CrossWeekCompositionCase(
        "synthetic-cross-season-not-admitted", main=4, qualification=4, qualifier_spots=1, main_seed_count=1,
    )
    doc = case.category()
    payload = doc["entities"][0]["payload"]
    payload["announcement_week"]["week"] = 51
    payload["qualification_week"]["week"] = 52
    payload["week"].update(season_index=1, week=1)
    source = tmp_path / "cross-season.json"
    source.write_text(json.dumps(doc), encoding="utf-8")
    setup = case.scenario
    db = tmp_path / "rejected.sqlite"
    result = subprocess.run(invoke(
        "create", db, "--name", setup.name, "--world", "official_fax_world", "--players", setup.population,
        "--seed", setup.seed, "--year", setup.year, "--weeks", setup.width, "--offset", setup.offset,
        "--seasons", setup.seasons, "--edition-package", source,
    ), capture_output=True, text=True, timeout=120, check=False)
    assert result.returncode != 0 and "Tournament Edition cannot cross a Run season boundary" in result.stderr
    assert not list(tmp_path.glob("rejected.sqlite*"))


def _check_draw(draw):
    assert draw["algorithm_version"] == "padded_qualification_sections.v3"
    main = draw["main"]
    assert main["bracket_size"] == 16
    assert {s["idealized_slot_number"] for s in main["slots"] if s["entrant_kind"] == "bye"} == {14, 15, 16}
    assert [r[0] for r in main["seed_positions"]] == [1, 2, 3, 4]
    assert {s["placeholder_id"] for s in main["slots"] if s["entrant_kind"] == "qualifier_placeholder"} == {
        "Q1", "Q2", "Q3", "Q4",
    }
    for i, section in enumerate(draw["qualification_sections"], 1):
        assert section["section_id"] == f"Q{i}" and section["bracket_size"] == 4
        assert {s["idealized_slot_number"] for s in section["slots"] if s["entrant_kind"] == "bye"} == {4}
        assert [r[0] for r in section["seed_positions"]] == [i]
    assert len(draw["qualification_sections"]) == 4


def _bye_recipients(bracket):
    live = {s["slot_index"]: s["player_id"] for s in bracket["slots"] if s["entrant_kind"] == "player"}
    opponents = {(index - 1) ^ 1 for index in bracket["bye_slot_indexes"]}
    return {live[index + 1] for index in opponents}


@pytest.mark.smoke
def test_neutral_padded_qmain_has_real_feeders_and_bye_points_at_w52(tmp_path):
    case = PaddedCompositionCase("synthetic-padded-13-12-w52")
    career = case.create(tmp_path, confirm_changed_source=True)
    event = case.edition_id
    with career.serve() as tour:
        review = _advance_to(tour, 0, 50)
        entrants = published_professionals(review)[:case.entrants]
        assert len(entrants) == case.entrants == 21
        intent = {"schema_version": "native_qmain_adoption.v4", "edition_id": event, "player_ids": entrants}
        tour.review("create-edition", "reject-incomplete-padded-field",
                    data={**intent, "player_ids": entrants[:-1]}, expected=409)
        tour.review("create-edition", "reject-old-adoption-for-padded-field",
                    data={**intent, "schema_version": "native_qmain_adoption.v2"}, expected=409)
        outcome = tour.step("create-edition", "approve-padded-field", data=intent)
        draw = outcome["draw"]
        _check_draw(draw)
        assert tour.save()["state"]["editions"][0]["canonical_binding"]["schema_version"] == (
            "native_canonical_draw_binding.v5"
        )
        _advance_to(tour, 0, 52)
        q_ids, _ = play_rounds(tour, event, case.rounds[0], first_slot=1, phase="padded-q")
        q_saved = tour.save()
        tour.review("confirm-result", "not-a-completed-padded-edition", edition_id=event, expected=409)
        tour.review("season-transition", "cannot-leave-unfinished-padded-edition", expected=409)

    with career.serve() as tour:
        same_sporting_state(tour.view(), q_saved)
        main_ids, opening_main = play_rounds(tour, event, case.rounds[1], first_slot=3, phase="padded-main")
        complete = tour.save()
        rows = complete["edition_evidence"][event]["matches"]
        matches = {m["match_id"]: m for m in rows}
        assert set(matches) == {*q_ids, *main_ids}
        assert len(q_ids) == 8 and len(main_ids) == 12 and len(matches) == 20
        assert all(m["rally_count"] for m in rows)
        q_winners = {matches[mid]["winner_player_id"] for mid in q_ids[-4:]}
        q_players = players_in([matches[mid] for mid in q_ids])
        main_players = players_in([matches[mid] for mid in main_ids])
        assert len(q_players) == 12 and len(q_winners) == 4
        assert len(main_players) == 13 and main_players == set(entrants) - (q_players - q_winners)
        # Inspect actual winners from each immutable section, not just four IDs.
        direct = {s["player_id"] for s in draw["main"]["slots"] if s["entrant_kind"] == "player"}
        resolved = {f"Q{i}": matches[section["nodes"][-1]["node_id"]]["winner_player_id"]
                    for i, section in enumerate(draw["qualification_sections"], 1)}
        assert set(resolved.values()) == q_winners and direct.isdisjoint(q_winners)
        for node in draw["main"]["nodes"][:8]:
            players = {draw["main"]["slots"][i - 1]["player_id"]
                       or resolved.get(draw["main"]["slots"][i - 1]["placeholder_id"])
                       for i in (int(node[key].removeprefix("slot:")) for key in ("source_top", "source_bottom"))}
            if None in players:
                assert node["node_id"] not in matches
            else:
                assert players_in((matches[node["node_id"]],)) == players
        main_byes = _bye_recipients(draw["main"])
        assert len(main_byes) == 3 and not main_byes & opening_main
        q_byes = {_bye_recipients(section).pop() for section in draw["qualification_sections"]}
        assert not q_byes & players_in([matches[mid] for mid in q_ids[:4]])

        tour.step("confirm-result", "confirm-padded-terminal", edition_id=event)
        confirmed = tour.save()
        assert event not in {eid for _, eid in _points(confirmed)}
        published = _advance_to(tour, 1, 1)
        assert published["saved_completed_seasons"] == [0]
        awards = {r["player_id"]: r for r in published["edition_evidence"][event]["results"]}
        assert set(awards) == set(entrants)
        assert all(r["completed_week"]["week"] == 52 and r["first_publication_week"]["week"] == 1
                   and r["first_publication_week"]["season_index"] == 1 and r["validity_weeks"] == 52
                   for r in awards.values())
        assert all(awards[p]["qualification_points"] == 7 for p in q_winners)
        assert awards[matches[main_ids[-1]]["winner_player_id"]]["main_points"] == 100
        q_bye_losers = q_byes - q_winners
        second_round_losses = {
            next(iter(players_in((matches[mid],)) - {matches[mid]["winner_player_id"]})) for mid in main_ids[5:9]
        }
        main_bye_first_losses = second_round_losses & main_byes
        assert q_bye_losers and all(awards[p]["qualification_points"] == 1 for p in q_bye_losers)
        assert main_bye_first_losses and all(awards[p]["main_points"] == 8 for p in main_bye_first_losses)

    with career.serve() as tour:
        same_sporting_state(tour.view(), published)
    audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"] and audit["steps"] == 60
    assert len(complete_match_hashes(career, audit["head"], (*q_ids, *main_ids))) == 20
