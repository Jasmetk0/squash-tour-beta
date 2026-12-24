"""Scheduling/application boundary contracts; not real MatchEngine acceptance."""
import json
from types import SimpleNamespace

import pytest

from beta_engine.application import calendar_native_groups as commands
from beta_engine.domain.tournaments import calendar_global_slots as slots
from beta_engine.domain.tournaments.calendar_groups import NativeGroupSlotSchedule
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority, CalendarTourEdition
from beta_engine.domain.tournaments.format_authority import TournamentGroupRulesPolicy
from beta_engine.domain.tournaments.group_standings_authority import (
    TournamentGroupStandingsTieCase,
    TournamentGroupStandingsUnresolvedTie,
)
from tests.domain.test_calendar_global_slot_contracts import authority

pytestmark = pytest.mark.pr_critical


def case():
    return TournamentGroupStandingsTieCase(group_index=1, player_ids=('A', 'B', 'C'),
        reason='exact-tie', source_match_results=(('match', 'a' * 64),))


@pytest.mark.parametrize('fork', [False, True])
@pytest.mark.parametrize('start,explicit', [
    # Keep the reviewed same-week frontier IDs while adding explicit geometry.
    *(pytest.param(start, False, id=str(start)) for start in (3, 4, 5, 7, 8)),
    *(pytest.param(start, True, id=f'{start}-explicit') for start in (3, 4, 5, 7, 8)),
])
def test_tie_cannot_skip_its_playoff_frontier(monkeypatch, fork, start, explicit):
    group = SimpleNamespace(edition=SimpleNamespace(
        schema_version='calendar_tournament_edition.v3', edition_id='groups',
        week=authority('other').edition.week, start_slot=1,
        group_slot_schedule=NativeGroupSlotSchedule(group_slots=(1, 4, 6), knockout_slots=(10, 12)) if explicit else None,
        group_configuration=SimpleNamespace(format_kind='groups_knockout')),
        # Same-week groups carry no cross-week canonical knockout binding.
        canonical_binding=None, tournament_fingerprint=None,
        draw=SimpleNamespace(schedule=SimpleNamespace(
            match_day_count=3, matches=tuple(range(12)))))
    other = authority('other', start=start)
    original = slots.edition_plan
    def plan(a, matches, history):
        if a is group:
            raise TournamentGroupStandingsUnresolvedTie(case())
        return original(a, matches, history)
    monkeypatch.setattr(slots, 'edition_plan', plan)
    state = SimpleNamespace(week=group.edition.week, editions=(group, other))
    cp = SimpleNamespace(global_slots=(), history_global_slots=()) if fork else SimpleNamespace(events=())
    number, due, _ = slots.next_schedule(state, cp)
    playoff = 10 if explicit else 7
    assert number == min(playoff, start + 3)
    if number == playoff:
        assert any(a is group and not ids for a, _, ids in due)
        with pytest.raises(TournamentGroupStandingsUnresolvedTie):
            slots.freeze_slot(state, cp, world=None, lifecycle=None, health=None, source=None, head='saved')
    group.edition.group_configuration.format_kind = 'groups'
    assert slots.next_schedule(state, cp)[0] == start + 3


def test_http_json_order_is_accepted_without_coercing_invalid_players(monkeypatch):
    group = SimpleNamespace(edition=SimpleNamespace(
        schema_version='calendar_tournament_edition.v3', edition_id='groups'), tournament_fingerprint=None)
    slot = slots.GlobalSlot.model_construct(scheduled=(SimpleNamespace(edition_id='groups'),),
                                            group_tie_decisions=())
    class Checkpoint:
        events = (slot,)
        tournaments = ()
        fingerprint = 'checkpoint'
        def model_copy(self, *, update):
            result = Checkpoint()
            result.events = update['events']
            return result
    class State:
        editions = ()
        def model_copy(self, *, update):
            return update
    payload = case().model_dump(mode='json')
    monkeypatch.setattr(commands, 'group_progress', lambda *_: {'tie_case': payload})
    command = SimpleNamespace(data={'case': payload, 'ordered_player_ids': ['C', 'B', 'A']},
        command_id='decision', operator_label='Admin', audit_reason='Reviewed case', action='resolve-group-tie')
    capture = {}
    commands.apply_group_tie(None, (None, None, None, None, Checkpoint()), State(), group,
                             command, persist=False, _successor_out=capture)
    assert capture['checkpoint'].events[0].group_tie_decisions[0].decision.ordered_player_ids == ('C', 'B', 'A')
    assert slot.group_tie_decisions == ()
    command.data['ordered_player_ids'] = ['C', 'C', 'A']
    with pytest.raises(ValueError):
        commands.apply_group_tie(None, (None, None, None, None, Checkpoint()), State(), group,
                                 command, persist=False)


def test_delayed_fork_decision_preserves_slot_order_matches_and_players():
    from beta_engine.domain.native_fork_runtime import (
        ForkCompetitionView,
        NativeForkRuntime,
    )
    from beta_engine.domain.tournaments.calendar_groups import NativeGroupTieDecision
    from beta_engine.domain.tournaments.group_standings_authority import (
        TournamentGroupTieResolutionDecision,
    )
    record = NativeGroupTieDecision(edition_id='groups', command_id='review', operator_label='Admin',
        decision=TournamentGroupTieResolutionDecision(case=case(), ordered_player_ids=('C', 'B', 'A'),
                                                      admin_reason='Explicit review'))
    # Adapter-only synthetic fixtures, not persisted production matches.
    match = SimpleNamespace(match_id='accepted')
    old = slots.GlobalSlot.model_construct(number=6, accepted=(match,), group_tie_decisions=())
    later = slots.GlobalSlot.model_construct(number=8, accepted=(), group_tie_decisions=())
    runtime = NativeForkRuntime.model_construct(global_slots=(old, later), players=())
    cp = ForkCompetitionView(runtime, SimpleNamespace())
    updated = old.model_copy(update={'group_tie_decisions': (record,)})
    successor = cp.with_group_tie_decision(0, updated)
    assert successor.runtime.players is runtime.players
    assert len(successor.global_slots) == 2
    assert successor.global_slots[0].accepted == old.accepted
    assert successor.global_slots[1] is later
    assert cp.global_slots[0].group_tie_decisions == ()
    for forged in (updated.model_copy(update={'number': 9}),
                   updated.model_copy(update={'accepted': ()}),
                   updated.model_copy(update={'group_tie_decisions': (record, record)})):
        with pytest.raises(ValueError, match='only append one'):
            cp.with_group_tie_decision(0, forged)
    with pytest.raises(ValueError, match='not owned'):
        cp.with_group_tie_decision(-1, updated)



def _group_edition_data(*, hybrid=True, group_size=4):
    data = authority('group-edition').edition.model_dump(mode='json')
    rules = TournamentGroupRulesPolicy(run_id='run', branch_id='branch',
        effective_from_season_index=0, default_match_best_of=3, adopted_by_command_id='group-rules')
    data.update(
        schema_version='calendar_tournament_edition.v3',
        main_entrant_count=2 * group_size,
        point_table={'champion': 100, 'finalist': 60, 'semifinal': 30} if hybrid else {},
        group_configuration={
            'format_kind': 'groups_knockout' if hybrid else 'groups',
            'rules': rules.model_dump(mode='json'), 'played_group_win_points': 7,
            'groups': {
                'group_count': 2, 'group_size': group_size, 'match_best_of': 3,
                'rules_source_kind': 'season_policy',
                'group_rules_policy_fingerprint': rules.fingerprint,
                'group_rules_effective_from_season_index': 0,
                'advancing_per_group': 2 if hybrid else 0,
                'knockout_crossings': [
                    {'match_index': i, 'top': {'group_index': a, 'finishing_position': b},
                     'bottom': {'group_index': c, 'finishing_position': d}}
                    for i, (a, b, c, d) in enumerate(((1, 1, 2, 2), (2, 1, 1, 2)), 1)
                ] if hybrid else [],
            },
        },
    )
    return data


def _decode_edition(data):
    return CalendarTourEdition.model_validate_json(json.dumps(data))


@pytest.mark.parametrize('fork', [False, True])
def test_explicit_group_first_slot_blocks_play_until_its_draw_is_saved(fork):
    edition = _decode_edition({**_group_edition_data(), 'group_slot_schedule': {
        'group_slots': [2, 4, 6], 'knockout_slots': [9, 12],
    }})
    group = CalendarEditionAuthority(
        edition=edition, created_command_id='schedule-group', created_saved_head='saved',
    )
    other = authority('other', start=1)
    state = SimpleNamespace(week=edition.week, editions=(other, group))
    cp = SimpleNamespace(global_slots=(), history_global_slots=()) if fork else SimpleNamespace(events=())
    assert slots.next_schedule(state, cp) == (2, ((group, 0, ()),), None)
    with pytest.raises(ValueError, match='Saved draws'):
        slots.freeze_slot(state, cp, world=None, lifecycle=None, health=None, source=None, head='saved')


@pytest.mark.parametrize('group_slots,knockout_slots', [
    ([1, 2], [4, 5]),                      # missing group Match Day
    ([1, 2, 3, 4], [5, 6]),                # too many group Match Days
    ([1, 2, 3], [4]),                      # missing final
    ([1, 2, 3], [4, 5, 6]),                # too many knockout rounds
    ([1, 1, 3], [4, 5]),                   # simultaneous dependent group days
    ([1, 3, 2], [4, 5]),                   # reversed group days
    ([1, 2, 3], [3, 5]),                   # playoff before all group evidence
    ([1, 2, 3], [5, 4]),                   # reversed knockout rounds
    ([0, 2, 3], [4, 5]),                   # invalid slot
    ([True, 2, 3], [4, 5]),                # no coercion
])
def test_explicit_group_slot_geometry_rejects_incomplete_or_unordered_maps(group_slots, knockout_slots):
    with pytest.raises(ValueError):
        _decode_edition({**_group_edition_data(), 'group_slot_schedule': {
            'group_slots': group_slots, 'knockout_slots': knockout_slots,
        }})


def test_pure_odd_groups_require_exact_days_without_knockout_slots():
    data = _group_edition_data(hybrid=False, group_size=3)
    valid = _decode_edition({**data, 'group_slot_schedule': {'group_slots': [2, 4, 6]}})
    assert valid.group_slot_schedule.knockout_slots == ()
    with pytest.raises(ValueError, match='canonical group Match Day'):
        _decode_edition({**data, 'group_slot_schedule': {'group_slots': [2, 4]}})
    with pytest.raises(ValueError, match='configured knockout round'):
        _decode_edition({**data, 'group_slot_schedule': {
            'group_slots': [2, 4, 6], 'knockout_slots': [8],
        }})


def test_explicit_group_schedule_is_fingerprinted_without_changing_absent_legacy_shape():
    data = _group_edition_data()
    legacy = _decode_edition(data)
    null = _decode_edition({**data, 'group_slot_schedule': None})
    assert 'group_slot_schedule' not in legacy.model_dump(mode='json')
    assert legacy.model_dump_json() == null.model_dump_json()
    assert legacy.fingerprint == null.fingerprint
    explicit_data = {
        'schema_version': 'native_group_slot_schedule.v1',
        'group_slots': [1, 3, 5], 'knockout_slots': [7, 11],
    }
    explicit = _decode_edition({**data, 'group_slot_schedule': explicit_data})
    assert explicit.model_dump(mode='json')['group_slot_schedule'] == explicit_data
    assert explicit.fingerprint != legacy.fingerprint
    assert CalendarTourEdition.model_validate_json(explicit.model_dump_json()) == explicit
    assert [slots.group_day_slot(legacy, day) for day in (1, 2, 3)] == [4, 5, 6]
    assert [slots.group_knockout_slot(legacy, 3, round_number) for round_number in (1, 2)] == [7, 8]
    assert [slots.group_day_slot(explicit, day) for day in (1, 2, 3)] == [1, 3, 5]
    assert [slots.group_knockout_slot(explicit, 3, round_number) for round_number in (1, 2)] == [7, 11]
    with pytest.raises(ValueError, match='Historical knockout Edition'):
        _decode_edition({**authority('other').edition.model_dump(mode='json'), 'group_slot_schedule': explicit_data})



def test_new_explicit_group_week_does_not_mix_with_legacy_sequential_executor():
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourState
    from tests.domain.test_calendar_tour_contract import approved_authority

    legacy, _ = approved_authority()
    group = CalendarEditionAuthority(
        edition=_decode_edition({**_group_edition_data(), 'group_slot_schedule': {
            'group_slots': [1, 3, 5], 'knockout_slots': [7, 9],
        }}),
        created_command_id='schedule-group', created_saved_head='saved',
    )
    state = CalendarTourState.model_construct(editions=(legacy, group))
    with pytest.raises(ValueError, match='legacy sequential executor'):
        state.validate_explicit_group_weeks()
    historical = group.model_copy(update={'edition': _decode_edition(_group_edition_data())})
    unchanged = CalendarTourState.model_construct(editions=(legacy, historical))
    assert unchanged.validate_explicit_group_weeks() is unchanged
