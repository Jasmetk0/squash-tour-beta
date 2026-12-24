"""Shared group Draw is bound to the exact selected field, not applications."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import (
    WorldTourFinalsRaceConfiguration, WorldTourFinalsRaceInput, WorldTourFinalsRacePlayer,
    WorldTourFinalsParticipantSelectionConfiguration, calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.experiment_gen2.native_finals_admission import NativeFinalsAdmission, _passed_over
from beta_engine.experiment_gen2.native_finals_draw import build, planned_part
from tests.experiment_gen2.test_native_finals_reservation import read, synthetic_document

pytestmark = pytest.mark.pr_critical


def example():
    clock = RunCalendar(52, 1, 2030, 2)
    portfolio = read(synthetic_document(clock), clock)
    spec = portfolio.finals
    scope = dict(run_id="r", branch_id="b", target_season_index=0, finals_event_id=spec.edition_id,
                 calendar_content_fingerprint=portfolio.fingerprint, adopted_by_command_id="admission")
    config = WorldTourFinalsRaceConfiguration(
        **scope, eligible_categories=spec.eligible_categories, best_n=spec.best_n,
        cutoff_week=RankingWeek(season_index=0, week=10), cutoff_official_ranking_fingerprint="a"*64,
        cutoff_transition_fingerprint="b"*64,
    )
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id="r", branch_id="b", target_season_index=0, cutoff_week=config.cutoff_week,
        cutoff_official_ranking_fingerprint=config.cutoff_official_ranking_fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id, best_n=spec.best_n,
        players=tuple(WorldTourFinalsRacePlayer(player_id=f"p{i}", tie_break_token=f"t{i:02}")
                      for i in range(10)), eligible_results=(),
    ))
    selection_config = WorldTourFinalsParticipantSelectionConfiguration(
        **scope, participant_capacity=spec.participant_capacity, direct_entry_event_ids=spec.direct_entry_event_ids,
        race_snapshot_fingerprint=race.fingerprint,
    )
    winners = ((spec.direct_entry_event_ids[0], "p9"),)
    selected = select_world_tour_finals_participants(configuration=selection_config, race_snapshot=race,
                                                    direct_entry_winners=winners)
    admission = NativeFinalsAdmission(
        reservation_fingerprint=spec.fingerprint, portfolio_fingerprint=portfolio.fingerprint,
        source_saved_head="cutoff-head", configuration=config, race=race,
        selection_configuration=selection_config, direct_winners=winners, selection=selected,
    )
    planned = CalendarEditionAuthority(
        edition=spec.planned_edition(run_id="r", branch_id="b", command_id="schedule"),
        created_command_id="schedule", created_saved_head="root",
    )
    return portfolio, planned, admission


def test_exact_selected_field_and_slot_authority():
    portfolio, planned, admission = example()
    spec = portfolio.finals
    drawn = build(planned, spec, admission, admission_id="admission", command_id="draw", source_saved_head="saved")
    assert planned_part(drawn) == planned
    assert "finals_draw_evidence" not in planned.model_dump(mode="json")
    assert drawn.ranking_authority is None and not drawn.submissions
    assert drawn.field.direct_main_player_ids == tuple(p.player_id for p in admission.selection.participants)
    assert drawn.draw_seed == spec.topology_seed
    assert drawn.finals_draw_evidence.admission_fingerprint == admission.fingerprint
    assert len(drawn.draw.schedule.matches) == 12
    assert drawn.execution_fingerprint != planned.execution_fingerprint
    slot = SimpleNamespace(run_id="r", branch_id="b", week=spec.week,
                           number=spec.slot_schedule.group_slots[0], authorities=(drawn,))
    assert portfolio.owns_shared_slot(slot)
    slot.number = 9999
    assert not portfolio.owns_shared_slot(slot)


@pytest.mark.parametrize("change", ["remove-proof", "swap-field", "change-seed", "foreign-selection"])
def test_foreign_or_detached_finals_draw_is_rejected(change):
    portfolio, planned, admission = example()
    drawn = build(planned, portfolio.finals, admission, admission_id="admission", command_id="draw",
                  source_saved_head="saved")
    import json
    payload = drawn.model_dump(mode="json")
    if change == "remove-proof":
        payload.pop("finals_draw_evidence")
    elif change == "swap-field":
        payload["field"]["direct_main_player_ids"].reverse()
    elif change == "change-seed":
        payload["draw_seed"] += 1
    else:
        payload["finals_draw_evidence"]["selection"]["branch_id"] = "foreign"
    with pytest.raises(ValueError):
        CalendarEditionAuthority.model_validate_json(json.dumps(payload))


def test_retired_players_leave_their_places_to_the_next_ones_of_the_race():
    _, _, admission = example()
    race, winners = admission.race, admission.direct_winners
    config = admission.selection_configuration
    order = [row.player_id for row in race.rows]
    champion = winners[0][1]

    def select(*retired):
        return select_world_tour_finals_participants(
            configuration=config, race_snapshot=race, direct_entry_winners=winners,
            unavailable_player_ids=frozenset(retired))

    # Nobody of the field retired: the decision is the same, also in its stored form.
    assert select() == admission.selection
    outsider = next(p for p in reversed(order) if p not in {s.player_id for s in admission.selection.participants})
    assert select(outsider) == admission.selection
    assert _passed_over(race, winners, admission.selection, {outsider}) == ()
    assert "passed_over_player_ids" not in admission.model_dump(mode="json")

    # A place from the Race and a direct entry both go to the next ones of the Race.
    chosen = select(order[0], champion)
    expected = [p for p in order if p not in (order[0], champion)][:config.participant_capacity]
    assert [p.player_id for p in chosen.participants] == expected
    assert [p.seed for p in chosen.participants] == list(range(1, config.participant_capacity + 1))
    assert {p.qualification_source for p in chosen.participants} == {"race"}
    assert _passed_over(race, winners, chosen, {order[0], champion}) == tuple(
        p for p in order if p in (order[0], champion))
    with pytest.raises(ValueError, match="enough players"):
        select(*order[:3])
