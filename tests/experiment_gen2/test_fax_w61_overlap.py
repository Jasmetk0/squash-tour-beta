"""Controlled V6 obligations. Uses real ranking, Entry, field, Finals stores and Draws.

The projection, AI, lifecycle, title results and adoption envelopes are fixtures.
No CalendarTour command handler or live L5 ledger is replaced.
"""

from copy import deepcopy
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.application.native_canonical_draw_adoption import _announced_finals
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID, FaxReferenceFinalsPlan
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration, WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput, WorldTourFinalsRacePlayer, WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race, select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt, CalendarTourTransition
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.opening_main import regular_command
from beta_engine.experiment_gen2 import fax_finals_entry as finals
from beta_engine.experiment_gen2 import fax_finals_notice, fax_finals_race
from beta_engine.experiment_gen2.fax_second_preview import reviewed_calendar
from beta_engine.experiment_gen2.fax_w61_overlap import inspect_w61, require_w61_complete
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.saved_draw import required_draws
from tests.experiment_gen2.test_fax_second_season import (
    CLOCK, S1, S2, SCOPE, Projection, at, exercise, pair as pair, rebuild,
)
from tests.support.fax_reference import fax_finals_plan


pytestmark = pytest.mark.pr_critical
W61 = at(0, 61)
REGULAR = regular_command(W61)
OPENING = (S2 + "001", S2 + "002")
TARGETS = (FINALS_ID, *OPENING)


def cutoff(plan, event, official):
    notice = fax_finals_notice.notice(plan, event)
    transition = CalendarTourTransition(
        command_id="transition-59", completed_week=at(0, 59), target_week=at(0, 60),
        ranking_fingerprint=official.fingerprint, sporting_advance_fingerprint="a" * 64,
        health_fingerprint="b" * 64, retired_player_ids=(), ages=(), public_event={
            "kind": "week_transition_completed", "source_command_id": "transition-59", "week": notice["week"],
            "announced_edition_ids": [FINALS_ID], "fax_finals_announcement": notice,
            "ranking_fingerprint": official.fingerprint,
        },
    )
    receipt = CalendarTourReceipt(
        command_id=transition.command_id,
        request={
            "explicit_confirmation": True, "expected_preview_fingerprint": "c" * 64,
            "command": {
                "command_id": transition.command_id, "action": "transition", "operator_label": "Admin",
                "expected_saved_head": "before-w60", "expected_checkpoint_fingerprint": "b" * 64,
                "audit_reason": "Advance W59 to publish Finals",
            },
        },
        result={"action": "transition", "command_id": transition.command_id,
                "impact": {"fax_finals_announcement": notice}},
    )
    return transition, receipt


def nominations(pair, calendar, plan, transition, roster):
    scope = dict(**SCOPE, target_season_index=0)
    common = dict(
        **scope, finals_event_id=FINALS_ID, calendar_content_fingerprint=calendar.content_fingerprint,
        adopted_by_command_id=finals.COMMAND,
    )
    config = WorldTourFinalsRaceConfiguration(
        **common, eligible_categories=tuple(plan.eligible_categories), best_n=plan.race_best_n,
        cutoff_week=RankingWeek(season_index=0, week=plan.cutoff_week),
        cutoff_official_ranking_fingerprint=transition.ranking_fingerprint,
        cutoff_transition_fingerprint=canonical_hash(transition.model_dump(mode="json")),
    )
    champions = ((S1 + "003", "p127"), (S1 + "004", "p126"))
    players = tuple(WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
                    for p in roster)
    results = tuple(WorldTourFinalsRaceResult(
        **SCOPE, edition_id=eid, event_id=eid, player_id=pid,
        completed_week=RankingWeek(season_index=0, week=pair.first[eid].season_week),
        race_points=pair.first[eid].ranking_points_table["champion"], source_award_fingerprint=canonical_hash(eid),
    ) for eid, pid in champions)
    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        **scope, cutoff_week=config.cutoff_week, cutoff_official_ranking_fingerprint=transition.ranking_fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=results,
    ))
    field = WorldTourFinalsParticipantSelectionConfiguration(
        **common, participant_capacity=plan.capacity, direct_entry_event_ids=tuple(plan.direct_entry_event_ids),
        race_snapshot_fingerprint=race.fingerprint,
    )
    selected = select_world_tour_finals_participants(
        configuration=field, race_snapshot=race, direct_entry_winners=champions,
    )
    return config, race, field, selected


def finals_record(rt, frozen, plan):
    config, race, _, selected = frozen
    component = finals.capture(frozen, rt.world.bootstrap_seed, plan)
    command = {
        "command_id": finals.COMMAND, "action": "resolve-live-entry", "data": dict(finals.SCOPE),
        "expected_saved_head": "controlled-w61", "expected_checkpoint_fingerprint": "a" * 64,
        "operator_label": "Admin", "audit_reason": "Confirm the signed W61 field",
    }
    row = CalendarTourReceipt(
        command_id=finals.COMMAND,
        request={"command": command, "expected_preview_fingerprint": "f" * 64, "explicit_confirmation": True},
        result={"command_id": finals.COMMAND, "action": command["action"], "entry": {
            "schema_version": "fax_finals_week.v1", "week": W61.model_dump(mode="json"),
            "draws": [FINALS_ID], "publication": config.cutoff_transition_fingerprint,
            "race": race.fingerprint, "selection": selected.fingerprint, "component": component,
        }},
    )
    inputs = TournamentDrawInputAuthority.model_validate_json(component["draw_inputs"][0]["payload_json"])
    draw = TournamentDrawAuthority.model_validate_json(component["draw_authorities"][0]["payload_json"])
    return row, (inputs, draw)


def adoption(calendar, event, week, source):
    inputs, draw = source
    binding = Record(
        source_event=event, draw_input=inputs, calendar=CLOCK,
        calendar_projection_fingerprint=calendar.fingerprint,
        run_package_state_fingerprint=calendar.run_package_state_fingerprint,
    )
    return Record(edition=Record(edition_id=event.event_id, week=week), canonical_binding=binding, draw=draw)


@pytest.fixture(scope="module")
def prepared(pair):
    with pytest.MonkeyPatch.context() as patches:
        rt, entities, history = exercise(pair, patches)
        first = CalendarPackageRunAdapter.project_calendar(pair.state, package_id=CALENDAR)
        second = reviewed_calendar(pair.review, pair.state)
        plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
        transition, announced = cutoff(plan, pair.first[FINALS_ID], rt.ranking_at(at(0, 60).ordinal))
        life, _ = rt.history_at(W61.ordinal)
        frozen = nominations(pair, first, plan, transition, life.players)
        patches.setattr(fax_finals_notice, "planned", lambda _: (first, plan, pair.first[FINALS_ID]))
        patches.setattr(fax_finals_race, "qualification", lambda *_: frozen)
        final, source = finals_record(rt, frozen, plan)
        draws = (adoption(first, pair.first[FINALS_ID], W61, source),) + tuple(
            adoption(second, pair.second[eid], at(1, 1), rebuild(rt, entities, pair, eid)) for eid in OPENING
        )
        rt.signed = Projection(
            **SCOPE, week=W61, slot_cursor=0, opening_finals_race=True, lifecycle_fingerprint=life.fingerprint,
            transitions=(transition,), receipts=(announced,), editions=(),
        )
        rt.pointer_id = rt.branch_id
        rt.cp = Record(week=W61)
        rt.clock = CLOCK
        rt.pending = ()
        rt.head_id, rt.head_root = "controlled-w61", "0" * 64
        rt._check_head = lambda: None
        rt._native_inputs = lambda: (life, None)
        rt.saved = Record(competition_root=Record(
            schema_version="fax_sporting_root.v1", package_fingerprint=pair.state.fingerprint,
        ))
        rt.payload = {"content": {"run_package_state": {
            "state": pair.state.model_dump(mode="json"), "fingerprint": pair.state.fingerprint,
        }}}
        prefix = {regular_command(at(0, w)): history[regular_command(at(0, w))] for w in range(52, 61)}
        yield rt, prefix, (history[REGULAR], final), draws


@pytest.fixture
def scenario(prepared):
    rt, prefix, nominations, draws = deepcopy(prepared)
    rt.state = rt.signed
    rt.history_receipt = prefix.get
    return rt, prefix, nominations, draws


def test_v5_finals_remain_separate_from_v6_review(pair, scenario):
    rt, _, nominations, _ = scenario
    rt.signed.receipts += nominations
    assert required_draws(rt) == (FINALS_ID,)
    check = inspect_w61(rt, pair.review)
    assert check.missing_draws == TARGETS and check.missing_entries == ()


@pytest.mark.parametrize("reverse", [False, True])
def test_both_nominations_then_all_three_draws_in_either_order(pair, scenario, reverse):
    rt, _, nominations, draws = scenario
    if reverse:
        nominations, draws = nominations[::-1], draws[::-1]
    assert inspect_w61(rt, pair.review).missing_entries == (REGULAR, finals.COMMAND)
    for index, row in enumerate(nominations):
        with pytest.raises(ValueError, match="Missing W61 nominations"):
            require_w61_complete(rt, pair.review)
        rt.signed.receipts += (row,)
        if index == 0:
            assert inspect_w61(rt, pair.review).missing_entries == (nominations[1].command_id,)
    for index, authority in enumerate(draws):
        with pytest.raises(ValueError, match="Missing W61 Draws"):
            require_w61_complete(rt, pair.review)
        rt.signed.editions += (authority,)
        assert len(inspect_w61(rt, pair.review).missing_draws) == 2 - index
    result = require_w61_complete(rt, pair.review)
    assert tuple(eid for eid, _ in result.checked_draws) == TARGETS
    rt.signed.receipts = rt.signed.receipts[::-1]
    rt.signed.editions = rt.signed.editions[::-1]
    assert require_w61_complete(rt, pair.review) == result


@pytest.mark.parametrize("case", ["early", "duplicate", "changed_draw", "changed_edition", "final", "regular",
                                  "archived_notice", "foreign", "unsaved", "competing", "duplicate_entry"])
def test_w61_rejects_incomplete_or_changed_evidence(pair, scenario, case):
    rt, prefix, nominations, draws = scenario
    rt.signed.receipts += nominations
    rt.signed.editions = draws
    if case == "early":
        rt.signed.receipts = rt.signed.receipts[:-1]
    elif case == "duplicate":
        rt.signed.editions += draws[:1]
    elif case == "changed_draw":
        draws[1].draw = draws[2].draw
    elif case == "changed_edition":
        draws[0].canonical_binding.source_event.host_country = "ZZZ"
    elif case == "final":
        nominations[1].result["entry"]["selection"] = "0" * 64
    elif case == "regular":
        nominations[0].result["entry"]["fields"].clear()
    elif case == "archived_notice":
        prefix.pop(regular_command(at(0, 54)))
    elif case == "foreign":
        rt.pointer_id = "other"
    elif case == "unsaved":
        rt.pending = ("another-command",)
    elif case == "competing":
        sequence = iter(("before", "after"))
        rt._check_head = lambda: setattr(rt, "head_id", next(sequence))
    else:
        rt.signed.receipts += nominations[:1]
    with pytest.raises((ValueError, G2IntegrityError)):
        require_w61_complete(rt, pair.review)


@pytest.fixture
def signed_field(scenario):
    """Use the original computed field and Draw in the native announcement check."""
    rt, _, nominations, draws = scenario
    final = CalendarTourReceipt.model_validate_json(nominations[1].model_dump_json())
    rt.signed.receipts += (nominations[0], final)
    source = draws[0].canonical_binding
    source.schema_version = "fax_reference_player_draw.v2"
    rt.cp.competition_root = rt.saved.competition_root
    return rt.signed, rt.cp, Record(source=source), at(0, 60), W61


def test_w61_signed_field_reconstructs_without_mutation(signed_field):
    state = signed_field[0]
    row = state.receipts[-1]
    before = row.model_dump_json()
    assert _announced_finals(*signed_field)
    assert finals.receipt(state) is row
    assert row.model_dump_json() == before


def test_w61_requires_one_receipt_at_the_right_week(signed_field):
    state = signed_field[0]
    row = state.receipts[-1]
    state.receipts += (row,)
    assert not _announced_finals(*signed_field)
    with pytest.raises(ValueError):
        finals.receipt(state)
    state.receipts = state.receipts[:-2]
    assert finals.receipt(state) is None
    assert not _announced_finals(*signed_field)
    state.receipts += (row,)
    state.week = at(0, 60)
    assert finals.receipt(state) is None
    assert not _announced_finals(*signed_field)


_CORRUPTIONS = (
    ("request", "explicit_confirmation", None),
    ("request", "explicit_confirmation", False),
    ("request", "explicit_confirmation", 1),
    ("request", "explicit_confirmation", "true"),
    ("request", "expected_preview_fingerprint", "incomplete"),
    ("command", "edition_id", FINALS_ID),
    ("command", "command_id", "foreign"),
    ("command", "action", "draw"),
    ("command", "data", {"scope": "fax-regular-week.v1"}),
    ("result", "command_id", "foreign"),
    ("result", "action", "draw"),
    ("entry", "draws", [FINALS_ID, FINALS_ID]),
    ("entry", "schema_version", "fax_regular_week.v1"),
    ("entry", "week", at(0, 60).model_dump(mode="json")),
)


@pytest.mark.parametrize("area,key,bad", _CORRUPTIONS)
@pytest.mark.parametrize("boundary", ["reader", "adoption"])
def test_w61_refuses_damaged_selection(signed_field, area, key, bad, boundary):
    state = signed_field[0]
    row = state.receipts[-1]
    target = {
        "request": row.request, "command": row.request["command"],
        "result": row.result, "entry": row.result["entry"],
    }[area]
    if bad is None:
        del target[key]
    else:
        target[key] = bad
    if boundary == "reader":
        with pytest.raises(ValueError):
            finals.receipt(state)
    else:
        assert not _announced_finals(*signed_field)


@pytest.mark.parametrize("key", ["publication", "race", "selection"])
def test_w61_confirmation_alone_cannot_authorize_another_draw(signed_field, key):
    state = signed_field[0]
    state.receipts[-1].result["entry"][key] = "0" * 64
    assert not _announced_finals(*signed_field)
