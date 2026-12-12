"""Component replay with SQLite v10/v11 fixtures. No season history is manufactured."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from beta_engine.application.fax_finals_notice import _public_notice
from beta_engine.application.native_canonical_draw_adoption import (
    adopt_saved_draw, require_professional_saved_draw,
)
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.saved_fax_finals_draw_source import validate_saved_fax_finals_draw_source
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.native_canonical_knockout import canonical_edition_plan
from beta_engine.infrastructure.db.simulation_slot_state import load_saved_simulation_slot_component
from tests.application.test_pre_alpha_fax_finals_race import _capture, finals_db, finals_draw

pytestmark = pytest.mark.pr_critical


def _plan(factory, fixture):
    _, calendar, inputs, draw, _ = fixture
    event = calendar.calendar.events[-1]
    component = load_saved_simulation_slot_component(
        _capture(factory), run_id="run", branch_id="branch",
    )
    row, = (r for r in component["draw_inputs"] if r["event_id"] == event.event_id)
    validate_saved_fax_finals_draw_source(
        component, row, inputs, event=event,
        calendar_content_fingerprint=calendar.content_fingerprint,
    )
    source = FaxReferencePlayerDraw(
        schema_version="fax_reference_player_draw.v2",
        run_package_state_fingerprint=calendar.run_package_state_fingerprint,
        calendar_projection_fingerprint=calendar.fingerprint,
        source_event=event, draw_input=inputs, draw=draw,
    )
    return freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id="fixture-head",
        source_saved_content_hash="a" * 64,
        calendar=FaxReferenceFinalsPlan.planned_announcement().calendar,
    )


def _check_active_field(adopted, state, notice):
    state.lifecycle_fingerprint = "b" * 64
    players = [
        NS(player_id=pid, status="active", tour_entry_week=notice)
        for pid in adopted.canonical_binding.draw_input.direct_main_player_ids
    ]
    assert len(players) == 8
    life = NS(
        run_id=state.run_id, branch_id=state.branch_id, week=state.week,
        fingerprint=state.lifecycle_fingerprint, policy=NS(requires_turn_pro=True),
        players=players + [NS(player_id="outside-field", status="retired")],
    )
    require_professional_saved_draw(adopted, state, life)
    players[0].status = "retired"
    with pytest.raises(ValueError, match="Retired Finals participants"):
        require_professional_saved_draw(adopted, state, life)


def test_reviewed_finals_replay_needs_one_exact_earlier_public_notice(finals_draw, finals_db):
    plan = _plan(finals_db, finals_draw)
    event = plan.source.source_event
    notice = FaxReferenceFinalsPlan.planned_announcement()
    play = notice.model_copy(update={"week": 61})
    public = {
        "kind": "week_transition_completed", "week": notice.model_dump(mode="json"),
        "source_command_id": "w60", "ranking_fingerprint": "a" * 64,
        "announced_edition_ids": [event.event_id], "fax_finals_notice": _public_notice(event),
    }
    receipt = NS(
        target_week=notice, public_event=public, command_id="w60", ranking_fingerprint="a" * 64,
    )
    state = NS(
        run_id="run", branch_id="branch", schema_version="calendar_tour_authority.v5",
        week=play, slot_cursor=0, editions=(), transitions=(receipt,), opening_finals_race=NS(best_n=15),
    )
    cp = NS(
        week=play, tournaments=(),
        players=[NS(player_id=p) for p in plan.source.draw_input.direct_main_player_ids],
    )
    ctx = (plan.calendar, None, None, None, cp, None, None)
    command = NS(
        data={
            "event_id": event.event_id, "season": str(event.season),
            "source_plan_fingerprint": plan.fingerprint,
            "schedule": {"schema_version": "native_canonical_round_schedule.v2",
                         "qualification": [], "main": [1, 2, 3]},
        },
        command_id="adopt-finals", edition_id=None, expected_saved_head="fixture-head",
    )

    def replay():
        return adopt_saved_draw(None, ctx, state, command, replay_plan=plan)

    adopted = replay()
    _check_active_field(adopted, state, notice)
    assert adopted.draw == plan.source.draw
    assert adopted.edition.announcement_week == notice
    assert adopted.edition.start_slot == 1
    slots = canonical_edition_plan(adopted, {})
    assert sorted(s[1] for s in slots) == [1, 1, 1, 1, 2, 2, 3]
    assert sum(bool(s[2]) for s in slots) == 4
    for invalid in [(), (receipt, receipt)]:
        state.transitions = invalid
        with pytest.raises(ValueError, match="single public"):
            replay()
    for key in ("week", "source_command_id", "ranking_fingerprint", "fax_finals_notice"):
        broken = deepcopy(receipt)
        del broken.public_event[key]
        state.transitions = (broken,)
        with pytest.raises(ValueError, match="W60 announcement"):
            replay()
    state.transitions = (receipt,)
    state.week = cp.week = notice
    with pytest.raises(ValueError, match="W61"):
        replay()
    state.week = cp.week = play
    state.slot_cursor = 1
    with pytest.raises(ValueError, match="future announcement"):
        replay()


def test_restored_selection_requires_confirmed_native_winners_and_exact_awards(finals_draw, finals_db):
    from beta_engine.application.pre_alpha_fax_native_finals_race import _check_native_field

    _, calendar, inputs, _, _ = finals_draw
    event = calendar.calendar.events[-1]
    component = load_saved_simulation_slot_component(
        _capture(finals_db), run_id="run", branch_id="branch",
    )
    row, = (r for r in component["draw_inputs"] if r["event_id"] == event.event_id)
    frozen, config, selection = validate_saved_fax_finals_draw_source(
        component, row, inputs, event=event,
        calendar_content_fingerprint=calendar.content_fingerprint,
    )
    # The independent SQLite fixture has P12 winning both direct-entry Editions.
    # A v11 reserve changes the effective field, not the original direct winners.
    editions, receipts = [], []
    for week, eid in enumerate(config.direct_entry_event_ids, 2):
        fingerprint = str(week) * 64
        editions.append(NS(
            edition=NS(edition_id=eid, week=NS(season_index=0, week=week)),
            result_confirmed=True, tournament_fingerprint=fingerprint,
        ))
        receipts.append(NS(result={"completed_editions": {eid: {
            "fingerprint": fingerprint, "winner_player_id": "P12",
        }}}))
    tour = NS(editions=editions, receipts=receipts)

    def verify(projected=frozen, *, source=tour):
        _check_native_field(source, projected, frozen, config, selection)

    verify(frozen.model_copy(update={"policy_id": "fax-native-interim-race.v1"}))
    first_row = frozen.rows[0]
    modified_award = first_row.counted_results[0].model_copy(update={"source_award_fingerprint": "0" * 64})
    changed = first_row.model_copy(update={"counted_results": (modified_award, *first_row.counted_results[1:])})
    modified = frozen.model_copy(update={"rows": (changed, *frozen.rows[1:])})
    with pytest.raises(ValueError, match="confirmed native awards"):
        verify(modified)
    with pytest.raises(ValueError, match="confirmed native awards"):
        verify(frozen.model_copy(update={"cutoff_official_ranking_fingerprint": "0" * 64}))

    first = config.direct_entry_event_ids[0]
    wrong_winner = deepcopy(tour)
    wrong_winner.receipts[0].result["completed_editions"][first]["winner_player_id"] = "P11"
    with pytest.raises(ValueError, match="direct winners"):
        verify(source=wrong_winner)
    forged = deepcopy(tour)
    forged.receipts[0].result["completed_editions"][first]["fingerprint"] = "f" * 64
    pending = deepcopy(tour)
    pending.editions[0].result_confirmed = False
    late = deepcopy(tour)
    late.editions[0].edition.week.week = frozen.cutoff_week.week
    for invalid in (forged, pending, late):
        with pytest.raises(ValueError, match="confirmed direct-entry"):
            verify(source=invalid)
    for invalid in (receipts[:-1], [*receipts, receipts[0]]):
        with pytest.raises(ValueError, match="one Saved direct-entry result"):
            verify(source=NS(editions=editions, receipts=invalid))
