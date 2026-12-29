"""A three-week sporting schedule, independent of all historical calendars."""
from copy import deepcopy
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
from tests.support import atp_multiweek_seasons as campaign
from tests.support.atp_multiweek_saved import check_handoff, check_prepared_draws, check_upcoming
from tests.support.atp_template_seasons import FEATURE, _check_rollover_week, _check_unplayed_draw, preflight

pytestmark = pytest.mark.smoke


@pytest.fixture(scope="module")
def template():
    original, players = campaign.selection()
    decoded = NativeTemplatePackage.model_validate_json(original.model_dump_json())
    assert players == 896 and decoded == original
    return decoded


def test_two_weeks_of_main_do_not_expose_a_single_extra_qualification_slot(template):
    source, ordered = preflight(template, opening_wc=True)
    assert source == campaign.SOURCE and ordered[0] == FEATURE
    assert len(ordered) == len(set(ordered)) == 10
    assert [s.week.ordinal for s in template.finals] == [47, 99]
    for i, item in enumerate(template.editions):
        plan = item.source.schedule
        start = (0, 19, 32, 44)[i % 4] + 52 * (i // 4)
        assert [(p.week.ordinal, p.slot) for p in plan.qualification] == [(start, n) for n in (1, 2, 3)]
        first = 3 if i % 2 else 4
        expected = [(start + 1, n) for n in range(1, first + 1)]
        expected.extend((start + 2, n) for n in range(1, 8 - first))
        assert [(p.week.ordinal, p.slot) for p in plan.main] == expected
        assert item.components.format_template.main_seeds == (16 if i < 6 else 32)
        assert item.components.format_template.qualification_seeds == 32
        assert item.nominations is not None
        assert (item.opening_notice is not None) == (i == 0)
        assert (item.phase_policy is not None) == (i != 0)


def test_same_number_of_rounds_with_a_substituted_schedule_is_not_the_same_draw(template):
    first, *rest = template.editions
    change = campaign._spread(first, 0, 1, 3)
    assert change.source.schedule != first.source.schedule
    # Leave the old binding and opening notice in place.
    forgery = first.model_copy(update={"source": change.source})
    edited = template.model_copy(update={"editions": (forgery, *rest)})
    with pytest.raises(ValueError):
        preflight(edited, opening_wc=True)


@pytest.mark.parametrize("defect", ["week", "season_index", "calendar", "type"])
def test_http_week_must_match_the_actual_rollover_on_the_original_clock(template, defect):
    when = dict(week=1, season_index=1, calendar=template.calendar.to_metadata())
    _check_rollover_week(when, template.calendar, 0)
    if defect == "calendar":
        when["calendar"]["start_year"] += 1
    elif defect == "type":
        when["week"] = True
    else:
        when[defect] += 1
    with pytest.raises(AssertionError):
        _check_rollover_week(when, template.calendar, 0)


def test_correct_next_q_pairs_cannot_hide_swapped_main_players_in_the_http_draw():
    saved = {"open": {"qualification_sections": [["q1", "q2"]], "main": {"slots": ["a", "b"]}}}
    shown = deepcopy(saved)
    check_prepared_draws(shown, saved)
    shown["open"]["main"]["slots"].reverse()
    with pytest.raises(AssertionError):
        check_prepared_draws(shown, saved)


def _node(mid, top, bottom):
    return Record(match_id=mid, participant_sources=(top, bottom))


def _position(week, slot):
    return Record(week=Record(ordinal=week - 1, season_index=0, week=week), slot=slot)


def _completed(mid, a, b):
    return (dict(match_id=mid, player_a_id=a, player_b_id=b, winner_player_id=b, slot=4), 5, 0, 2, None)


@pytest.mark.parametrize("defect", ["missing", "extra", "reversed", "slot", "winner", "double"])
def test_restart_requires_the_exact_prior_opponents_and_next_pairs(defect):
    nodes = [_node("a", "player:p1", "player:p2"), _node("b", "player:p3", "player:p4"),
             _node("next", "winner:a", "winner:b")]
    positions = dict(a=_position(2, 4), b=_position(2, 4), next=_position(3, 1))
    played = dict(a=_completed("a", "p1", "p2"), b=_completed("b", "p3", "p4"))
    assert check_upcoming(nodes, positions, played, 3) == [
        dict(match_id="next", player_a_id="p2", player_b_id="p4"),
    ]
    if defect == "missing":
        del played["a"]
    elif defect == "extra":
        played["x"] = _completed("x", "p1", "p2")
    elif defect == "reversed":
        played["a"] = _completed("a", "p2", "p1")
    elif defect == "slot":
        played["a"][0]["slot"] = 1
    elif defect == "winner":
        played["a"][0]["winner_player_id"] = "stranger"
    else:
        nodes[-1] = _node("next", "winner:a", "winner:a")
    with pytest.raises(AssertionError):
        check_upcoming(nodes, positions, played, 3)


@pytest.mark.parametrize("defect", ["early", "repeated", "parent", "order", "rollover", "stale"])
def test_s2_draw_cannot_cross_the_boundary_or_lose_its_saved_parent(defect):
    chain = [
        ("open", {"command_id": "open-w52", "action": "transition"}),
        ("draw", {"command_id": "Q", "action": "resolve-live-entry", "expected_saved_head": "open"}),
        ("head", {"command_id": "open-w53", "action": "season-transition", "expected_saved_head": "draw"}),
    ]
    assert check_handoff(chain, "Q", "head") == "open"
    changed = deepcopy(chain)
    if defect == "early":
        changed[0][1]["command_id"] = "open-w51"
    elif defect == "repeated":
        changed.append(changed[1])
    elif defect == "parent":
        changed[2][1]["expected_saved_head"] = "open"
    elif defect == "order":
        changed[1], changed[2] = changed[2], changed[1]
    elif defect == "rollover":
        changed[2][1]["action"] = "transition"
    with pytest.raises(AssertionError):
        check_handoff(changed, "Q", "old" if defect == "stale" else "head")


@pytest.mark.parametrize("defect", [
    "source", "absent", "command", "published", "fingerprint", "results", "matches",
    "blocked", "edition", "repeated", "played", "player", "foreign",
])
def test_s2_carries_the_draw_source_without_having_played_a_match(defect):
    entrants = [f"p{i}" for i in range(128)]
    inputs = dict(committed_by_command_id="draw", qualification_player_ids=entrants)
    binding = dict(saved_revision_id="open", draw_input=inputs)
    row = dict(edition=dict(edition_id="E"), canonical_binding=binding, created_saved_head="open",
               played_saved_head="open", draw_command_id="draw", created_command_id="draw",
               draw={"slots": entrants}, result_confirmed=False, tournament_fingerprint=None)
    pairs = [dict(edition_id="E", match_id=f"m{i}", player_a_id=entrants[2*i],
                  player_b_id=entrants[2*i+1], completed=False) for i in range(64)]
    slot = dict(number=1, completed=0, remaining=64, blockers=[], conflicts=[], matches=pairs)
    evidence = {}
    _check_unplayed_draw(row, binding, evidence, slot)
    target, key, value = {
        "source": (row, "played_saved_head", "another"),
        "absent": (row, "played_saved_head", None),
        "command": (row, "draw_command_id", "another"),
        "published": (row, "result_confirmed", True),
        "fingerprint": (row, "tournament_fingerprint", "premature"),
        "results": (evidence, "results", [{"player_id": "p1"}]),
        "matches": (evidence, "matches", [pairs[0]]),
        "blocked": (slot, "blockers", ["blocked"]),
        "edition": (pairs[0], "edition_id", "other"),
        "repeated": (pairs[0], "match_id", "m1"),
        "played": (pairs[0], "completed", True),
        "player": (pairs[0], "player_a_id", "p2"),
        "foreign": (pairs[0], "player_a_id", "unknown"),
    }[defect]
    target[key] = value
    with pytest.raises(AssertionError):
        _check_unplayed_draw(row, binding, evidence, slot)
