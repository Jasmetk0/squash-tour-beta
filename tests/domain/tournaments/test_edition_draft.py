"""Readiness is explicit and scoped; no private data can grant admission."""

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.configured_qmain import ConfiguredQMainGeometry
from beta_engine.domain.tournaments.edition_draft import (
    OPERATIONS,
    EditionDraft,
    edition_findings,
)


def week(n, *, width=52):
    return RunWeekPosition(calendar=RunCalendar(width, 1, 2000, 2), season_index=0, week=n)


def known_draft(**overrides):
    defaults = {
        "edition_id": "synthetic-draft", "name": "Rozpracovaný",
        "week": week(8), "announcement_week": week(5), "seed": 0,
        "geometry": ConfiguredQMainGeometry(main_entrants=4, qualification_entrants=4, qualifier_spots=1),
        "qualification_slots": (1, 2), "main_slots": (3, 4),
        "point_table": {"champion": 10, "finalist": 5, "semifinal": 0, "qualification_winner": 3,
                        "qualification_final": 1, "qualification_semifinal": 0},
    }
    return EditionDraft(**(defaults | overrides))


def findings(draft):
    return {f.code: f for f in edition_findings(draft, current_week=week(2))}


def test_complete_planning_is_still_hidden_and_unknown_prize_does_not_block():
    result = findings(known_draft(source_package_id="unproven"))
    assert set(result) == {"optional-prize-money-unknown", "unadmitted-draft"}
    assert result["optional-prize-money-unknown"].classification == "optional_unknown"
    assert not result["optional-prize-money-unknown"].blocks
    assert result["unadmitted-draft"].classification == "unresolved_dependency"
    assert result["unadmitted-draft"].blocks == OPERATIONS


def test_ranked_missing_both_main_and_q_is_not_replaced_with_zero():
    result = findings(known_draft(point_table={"champion": 6, "semifinal": 0, "qualification_winner": None}))
    assert result["missing-points-finalist"].classification == "required_parameter"
    assert result["missing-points-qualification_winner"].blocks == OPERATIONS
    assert "missing-points-semifinal" not in result
    assert "invalid-point-order" not in result


def test_malformed_known_input_is_distinct_from_unknown_or_required():
    result = findings(known_draft(
        week=week(8, width=61), qualification_slots=(2, 1), main_slots=(3, 4),
        point_table={"champion": 4, "finalist": 5, "qualification_winner": -1},
        prize_money_table={"champion": 500},
    ))
    for issue in ("foreign-run-clock-week", "invalid-qualification_slots", "invalid-points-qualification_winner",
                  "invalid-point-order", "invalid-prize-money"):
        assert result[issue].classification == "invalid" and result[issue].repair
    assert "simulate" not in result["invalid-prize-money"].blocks


def test_unranked_draft_never_requires_points_and_bad_money_is_not_unknown():
    result = findings(known_draft(ranking_status="unranked", point_table={}))
    assert not any(key.startswith("missing-points-") for key in result)
    result = findings(known_draft(ranking_status="unranked", point_table={"champion": 0}))
    assert result["unranked-points"].classification == "invalid"


def test_partial_slots_and_cross_stage_collision_target_specific_repair():
    partial = findings(known_draft(qualification_slots=(2, 1), main_slots=None))
    assert partial["invalid-qualification_slots"].field == "qualification_slots"
    assert partial["missing-main_slots"].classification == "required_parameter"
    assert "announce" not in partial["invalid-qualification_slots"].blocks
    collision = findings(known_draft(qualification_slots=(1,), main_slots=(1, 2, 3)))
    assert collision["invalid-round-slots"].field == "main_slots"
    assert "announce" not in collision["invalid-round-slots"].blocks
