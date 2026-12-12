"""Isolated Race/field contract. Synthetic results never enter the HTTP/SQLite copy."""

from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_package_run_adapter import RunCalendarProjection
from beta_engine.application.canonical_tournament_preparation import CanonicalTournamentPreparationService
from beta_engine.application.finals_participant_selection import resolve_world_tour_finals_direct_entry_winners
from beta_engine.application.finals_race_projection import build_canonical_world_tour_finals_race_snapshot
from beta_engine.application.finals_race_replacement import (
    FinalsReplacementDecisionCommand,
    FinalsReplacementPreviewCommand,
    WorldTourFinalsReplacementService,
)
from beta_engine.application.pre_alpha_fax_native_finals_race import project_native_fax_race
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceSnapshot,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalRoundSchedule
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_session_factory, create_sqlite_engine
from beta_engine.infrastructure.db.models import Base, RunBranchModel, RunContainerModel
from beta_engine.infrastructure.db.finals_participant_selection import WorldTourFinalsParticipantSelectionStore
from beta_engine.infrastructure.db.finals_race_authority import WorldTourFinalsRaceAuthorityStore
from beta_engine.infrastructure.db.simulation_slot_state import (
    capture_saved_simulation_slots,
    load_saved_simulation_slot_component,
    restore_saved_simulation_slots,
)
from beta_engine.infrastructure.db.tournament_draw_authority import TournamentDrawAuthorityStore
from beta_engine.infrastructure.db.tournament_draw_input_authority import TournamentDrawInputAuthorityStore
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore
from beta_engine.infrastructure.db.tournament_format_authority import TournamentFormatAuthorityStore
from beta_engine.infrastructure.db.tournament_topology_authority import TournamentTopologyAuthorityStore
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.application.test_world_tour_finals_race_projection import cutoff_publication, source, transition
from tests.infrastructure.test_finals_entry_field_authority_bridge import database as finals_db
from tests.support.fax_finals_acceptance import check_season_awards
from tests.support.fax_finals_lab import check_best_15, play_restored_draw
from tests.support.fax_reference import fax_finals_plan
from tests.support.verify_saved_fax_finals import (
    check_preserved_field, direct_winners, read_field, replay_replacements,
)

pytestmark = pytest.mark.pr_critical


def _race_inputs(tmp_path):
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    season = _source(tmp_path).build_calendar(finals_plan=plan)
    projection = RunCalendarProjection(
        package_id="calendar-2000-2001", run_id="run", branch_id="branch", season=plan.season,
        run_package_state_fingerprint="9" * 64, calendar=season, provenance=(),
    )
    players = tuple(f"P{i:02d}" for i in range(1, 13))
    # Deliberately invert the Official order. Only the cutoff comes from that publication.
    publication = cutoff_publication()
    publication.week = RankingWeek(season_index=0, week=plan.cutoff_week)
    publication.rows = tuple(SimpleNamespace(player_id=p) for p in reversed(players))
    authority = transition()
    authority.target_week = publication.week
    authority.players = tuple(SimpleNamespace(player_id=p, tie_break_token=p) for p in players)
    configuration = WorldTourFinalsRaceConfiguration(
        run_id="run", branch_id="branch", target_season_index=0,
        finals_event_id=plan.finals_event_id, eligible_categories=tuple(plan.eligible_categories),
        best_n=plan.race_best_n, cutoff_week=publication.week,
        cutoff_official_ranking_fingerprint=publication.fingerprint,
        cutoff_transition_fingerprint=authority.fingerprint,
        calendar_content_fingerprint=projection.content_fingerprint, adopted_by_command_id="test-race",
    )
    # Sixteen different play weeks, including both direct sources and the last
    # result published at cutoff. The W60 result first published in W61 is late.
    by_week = {e.season_week: e for e in season.events}
    sources = []
    for week in (*range(2, 17), 59, 60):
        event = by_week[week]
        points = {p: 500 - i * 10 for i, p in enumerate(players[:-1])}
        if week == 16:
            points = {p: 1 for p in points}
        if week == 60:
            points = {"P12": 100000}
        direct = event.event_id in plan.direct_entry_event_ids
        if direct:
            points["P12"] = 1000
        record = source(
            edition_id=event.event_id, event_id=event.event_id, completed_week=week,
            publication_week=week + 1, points=points, marker="c",
        )
        record.canonical_result.champion_player_id = "P12" if direct or week == 60 else "P01"
        sources.append(record)
    assert [s.binding.event_id for s in sources[:2]] == plan.direct_entry_event_ids
    return plan, dict(
        configuration=configuration, calendar=projection, cutoff_publication=publication,
        transition_authority=authority,
    ), tuple(sources)


def _selection(plan, inputs, race, sources):
    config = WorldTourFinalsParticipantSelectionConfiguration(
        run_id=race.run_id, branch_id=race.branch_id, target_season_index=0,
        finals_event_id=plan.finals_event_id, participant_capacity=plan.capacity,
        direct_entry_event_ids=tuple(plan.direct_entry_event_ids),
        race_snapshot_fingerprint=race.fingerprint,
        calendar_content_fingerprint=inputs["calendar"].content_fingerprint,
        adopted_by_command_id="test-qualification",
    )
    winners = resolve_world_tour_finals_direct_entry_winners(
        configuration=config, race_snapshot=race, tournament_sources=sources,
    )
    return config, select_world_tour_finals_participants(
        configuration=config, race_snapshot=race, direct_entry_winners=winners,
    )


def test_best_15_frozen_cutoff_and_repeat_winner(tmp_path):
    plan, inputs, sources = _race_inputs(tmp_path)
    race = build_canonical_world_tour_finals_race_snapshot(**inputs, tournament_sources=sources)
    assert race == build_canonical_world_tour_finals_race_snapshot(
        **inputs, tournament_sources=tuple(reversed(sources[:-1])),
    )
    assert race.eligible_result_count == 16 * 11 + 2
    assert [r.player_id for r in race.rows] == [f"P{i:02d}" for i in range(1, 13)]
    assert race.rows[0].race_points == 15 * 500
    assert race.rows[-1].race_points == 2000
    assert {r.completed_week.week for r in race.rows[0].counted_results} == {*range(2, 16), 59}
    _, selected = _selection(plan, inputs, race, sources)
    assert [p.race_rank for p in selected.participants] == [1, 2, 3, 4, 5, 6, 7, 12]
    direct = selected.participants[-1]
    assert direct.player_id == "P12" and direct.seed == 8
    assert direct.direct_entry_event_ids == tuple(plan.direct_entry_event_ids)


def _replace(factory, withdrawn, expected_reserve, *, decline_first=False):
    service = WorldTourFinalsReplacementService(factory)
    key = dict(run_id="run", branch_id="branch", target_season_index=0)
    prior = service.inspect(**key)
    vacancy = f"vacancy-{withdrawn}"
    offer = service.preview(FinalsReplacementPreviewCommand(
        **key, withdrawn_player_id=withdrawn, withdrawal_reason="injury", vacancy_id=vacancy,
        expected_effective_state_fingerprint=prior.fingerprint if prior else None, command_id=f"offer-{withdrawn}",
    ))
    current = service.inspect(**key)
    if prior:
        assert current == prior
    decision = dict(**key, vacancy_id=vacancy, expected_effective_state_fingerprint=current.fingerprint)
    if decline_first:
        assert offer.offered_candidate_player_id == "P08"
        first = offer
        offer = service.decide(FinalsReplacementDecisionCommand(
            **decision, expected_preview_fingerprint=first.fingerprint, decision="decline",
            command_id=f"decline-{withdrawn}",
        ))
        assert service.inspect(**key) == current
        before = _capture(factory)
        with pytest.raises(ValueError, match="preview changed"):
            service.decide(FinalsReplacementDecisionCommand(
                **decision, expected_preview_fingerprint=first.fingerprint, decision="accept",
                command_id=f"stale-{withdrawn}",
            ))
        assert _capture(factory) == before
    assert offer.offered_candidate_player_id == expected_reserve
    request = FinalsReplacementDecisionCommand(
        **decision, expected_preview_fingerprint=offer.fingerprint, decision="accept", command_id=f"accept-{withdrawn}",
    )
    accepted = service.decide(request)
    saved = _capture(factory)
    assert service.decide(request) == accepted
    assert _capture(factory) == saved
    field = service.inspect(**key)
    assert field.fingerprint == accepted.resulting_effective_state_fingerprint
    assert field.predecessor_fingerprint == current.fingerprint
    assert field.withdrawn_player_ids == (*current.withdrawn_player_ids, withdrawn)
    assert [p.seed for p in field.participants] == list(range(1, 9))


@pytest.fixture(params=["v10", "v11", "v11-cascade"])
def finals_draw(tmp_path, finals_db, request):
    variant = request.param
    version = variant.split("-")[0]
    plan, inputs, sources = _race_inputs(tmp_path)
    race = build_canonical_world_tour_finals_race_snapshot(**inputs, tournament_sources=sources)
    config, selected = _selection(plan, inputs, race, sources)
    scope = dict(run_id="run", branch_id="branch", event_id=plan.finals_event_id)
    with finals_db.begin() as session:
        race_store = WorldTourFinalsRaceAuthorityStore(session)
        race_store.put_configuration(inputs["configuration"])
        race_store.put_snapshot(race)
        participants = WorldTourFinalsParticipantSelectionStore(session)
        participants.put_configuration(config)
        participants.put_snapshot(selected)
        initial = TournamentEntryFieldStore(session).stage_initial_from_finals_participant_selection(
            **scope, target_season_index=0, command_id="entry",
        )
    expected = ("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P12")
    withdrawals = ()
    if variant == "v11":
        _replace(finals_db, "P12", "P09", decline_first=True)
        expected = (*expected[:-1], "P09")
        withdrawals = ("P12",)
    elif variant == "v11-cascade":
        _replace(finals_db, "P01", "P08")
        _replace(finals_db, "P08", "P09")
        expected = ("P02", "P03", "P04", "P05", "P06", "P07", "P09", "P12")
        withdrawals = ("P01", "P08")
    event = inputs["calendar"].calendar.events[-1]
    with finals_db.begin() as session:
        history = TournamentEntryFieldStore(session).history(**scope)
        assert len(history) == 1 + len(withdrawals)
        assert history[0] == initial and initial.direct_main_player_ids[-1] == "P12"
        assert history[-1].direct_main_player_ids == expected
        TournamentFormatAuthorityStore(session).configure(
            **scope, command_id="format", format_kind=plan.format,
        )
        draw_input = TournamentDrawInputAuthorityStore(session).commit(
            **scope, command_id="draw-input", draw_seed=123,
        )
        assert draw_input.entry_field_fingerprint == history[-1].fingerprint
        assert draw_input.finals_participant_selection_fingerprint == selected.fingerprint
        assert draw_input.finals_race_snapshot_fingerprint == race.fingerprint
        assert draw_input.tournament_ranking_authority_fingerprint is None
        assert draw_input.ranking_snapshot_fingerprint is None
        assert draw_input.direct_main_player_ids == expected
        assert draw_input.withdrawn_player_ids == withdrawals
        assert draw_input.qualification_seed_count == 0
        assert draw_input.main_seed_count == event.seeds_count == 2
        assert draw_input.main_seed_player_ids == expected[:2]
        draw = TournamentDrawAuthorityStore(session).generate(**scope, command_id="draw")
        assert draw.main.bracket_size == event.main_draw_size == 8
        assert not draw.main.bye_slot_indexes and not draw.qualification_brackets
        assert sorted(node.round_number for node in draw.main.nodes) == [1, 1, 1, 1, 2, 2, 3]
        assert {slot.player_id for slot in draw.main.slots} == set(expected)
        assert {
            slot.seed_number: slot.player_id for slot in draw.main.slots if slot.seed_number is not None
        } == {1: expected[0], 2: expected[1]}
        topology = TournamentTopologyAuthorityStore(session).generate(**scope, command_id="topology")
        assert topology.knockout_draw_fingerprint == draw.fingerprint

    with finals_db.begin() as session:
        assert TournamentDrawInputAuthorityStore(session).get(**scope) == draw_input
        assert TournamentDrawAuthorityStore(session).get(**scope) == draw
        assert TournamentTopologyAuthorityStore(session).get(**scope) == topology
    assert draw == TournamentDrawAuthorityBuilder.build(
        draw_input=draw_input, command_id=draw.generated_by_command_id, algorithm_version=draw.algorithm_version,
    )
    state = CanonicalTournamentPreparationService(finals_db).inspect(**scope)
    assert state.phase == "draw_ready" and state.ready_for_match_schedule

    return version, inputs["calendar"], draw_input, draw, tuple(r.player_id for r in race.rows)


def _capture(factory):
    payload = {"content": {}}
    with factory.begin() as session:
        capture_saved_simulation_slots(session, payload, run_id="run", branch_id="branch")
    return payload


def _field_params(projection):
    # Independent synthetic result inputs for the two direct-entry Editions.
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    return dict(
        run="run", branch="branch", calendar_fingerprint=projection.content_fingerprint,
        direct_entry_winners=tuple((event, "P12") for event in plan.direct_entry_event_ids),
    )


def _restore_in_empty_database(tmp_path, payload):
    """Use the production component restore in a fresh file with only an empty owner."""
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'restored.sqlite'}"))
    try:
        Base.metadata.create_all(engine)
        factory = create_session_factory(engine)
        with factory.begin() as session:
            session.add(RunContainerModel(run_id="run", timeline_start_season=2000, timeline_end_season=2049))
            session.add(RunBranchModel(run_id="run", branch_id="branch", display_name="Timeline 1"))
        empty = _capture(factory)
        with factory.begin() as session:
            restore_saved_simulation_slots(
                session, current_payload=empty, target_payload=json.loads(json.dumps(payload)),
                run_id="run", branch_id="branch",
            )
        engine.dispose()
        return _capture(factory)
    finally:
        engine.dispose()


def test_fax_finals_race_to_sqlite_knockout_draw(finals_draw, finals_db):
    version, projection, draw_input, draw, _ = finals_draw
    event = projection.calendar.events[-1]
    payload = _capture(finals_db)
    params = _field_params(projection)
    restored_input, restored_draw, bracket = read_field(payload, version=version, **params)
    assert (restored_input, restored_draw) == (draw_input, draw)
    component = load_saved_simulation_slot_component(payload, run_id="run", branch_id="branch")
    snapshot, = component["finals_race_snapshots"]
    race = json.loads(snapshot["payload_json"])
    standings = dict(
        as_of_week=race["cutoff_week"], official_fingerprint=race["cutoff_official_ranking_fingerprint"],
        best_n=race["best_n"], eligible_result_count=race["eligible_result_count"], finals_event_id=event.event_id,
        rows=[{k: v for k, v in row.items() if k != "tie_break_token"} for row in race["rows"]],
    )
    assert read_field(payload, version=version, standings=standings, **params)[0] == draw_input
    standings["rows"][0]["counted_results"][0]["source_award_fingerprint"] = "0" * 64
    with pytest.raises(AssertionError, match="confirmed native awards"):
        read_field(payload, version=version, standings=standings, **params)
    assert bracket.ids == tuple(node.node_id for node in draw.main.nodes)
    assert bracket.players == tuple(slot.player_id for slot in draw.main.slots)
    assert bracket.width == event.season_week == 61 and bracket.table == event.ranking_points_table
    with pytest.raises(AssertionError):
        read_field(payload, version="v10" if version == "v11" else "v11", **params)
    with pytest.raises(AssertionError):
        read_field(payload, version=version, **{**params, "calendar_fingerprint": "0" * 64})

    first, second = params["direct_entry_winners"]
    with pytest.raises(AssertionError, match="confirmed direct winners"):
        read_field(payload, version=version, **{**params, "direct_entry_winners": ((first[0], "P11"), second)})
    if draw_input.withdrawn_player_ids:
        _reject_broken_history(payload, draw_input.withdrawn_player_ids)

    # A generic Finals Draw is still unplayable on the Saved FAX Q/Main path.
    # Pin both concrete refusals so the future Main-only integration must update this evidence.
    with pytest.raises(ValueError, match="actual Q spots"):
        FaxReferencePlayerDraw(
            run_package_state_fingerprint=projection.run_package_state_fingerprint,
            calendar_projection_fingerprint=projection.content_fingerprint,
            source_event=event, draw_input=draw_input, draw=draw,
        )
    with pytest.raises(ValueError, match="Explicit Q/Main round slots"):
        NativeCanonicalRoundSchedule(qualification=(), main=(1, 2, 3))


def _reject_broken_history(payload, withdrawn):
    # Work on detached rows after the normal envelope verification. Even intact
    # last acceptance evidence must not hide a missing earlier replacement.
    component = load_saved_simulation_slot_component(payload, run_id="run", branch_id="branch")
    race = WorldTourFinalsRaceSnapshot.model_validate_json(component["finals_race_snapshots"][0]["payload_json"])
    selection = WorldTourFinalsParticipantSelectionSnapshot.model_validate_json(
        component["finals_participant_snapshots"][0]["payload_json"]
    )
    states = component["finals_effective_states"]
    offers = deepcopy(component["finals_replacement_authorities"])
    older = f"vacancy-{withdrawn[0]}"
    incomplete = [r for r in offers if r["vacancy_id"] != older]
    with pytest.raises(AssertionError, match="Missing or unrelated replacement history"):
        replay_replacements(race, selection, states, incomplete)
    first = next(r for r in offers if r["vacancy_id"] == older and r["sequence"] == 1)
    original = json.loads(first["payload_json"])
    first["payload_json"] = json.dumps({**original, "offered_candidate_player_id": "P11"})
    with pytest.raises(AssertionError, match="First offer"):
        replay_replacements(race, selection, states, offers)
    first["payload_json"] = json.dumps(original)
    if len(withdrawn) == 1:
        with pytest.raises(AssertionError, match="does not replay"):
            replay_replacements(race, selection, states, [r for r in offers if r["sequence"] != 2])


def test_restored_finals_draw_plays_seven_lab_matches_and_displaces_one_best15_result(
    finals_draw, finals_db, tmp_path,
):
    version, projection, source, draw, roster = finals_draw
    params = dict(version=version, **_field_params(projection))
    before = _capture(finals_db)
    restored = read_field(before, **params)
    assert restored[:2] == (source, draw)
    played, awards = play_restored_draw(*restored)
    assert {a.player_id for a in awards} == set(source.direct_main_player_ids)
    assert not {a.player_id for a in awards}.intersection(source.withdrawn_player_ids)

    # Persist only the field, its sources and Draw. The Lab replay uses a
    # second physical SQLite file restored solely from the serialized component.
    after = _restore_in_empty_database(tmp_path, before)
    assert after == before == _capture(finals_db)
    reopened = check_preserved_field(after, restored, **params)
    different = (source.model_copy(update={"finals_race_snapshot_fingerprint": "0" * 64}), draw, restored[2])
    with pytest.raises(AssertionError, match="differs from the frozen source"):
        check_preserved_field(after, different, **params)
    assert play_restored_draw(*reopened) == (played, awards)
    check_best_15(reopened[2], awards, roster=roster)


def test_saved_direct_winners_require_confirmed_results_available_by_cutoff():
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    # Detached read-model examples. The native runner reads its own Saved view.
    view = {"state": {"editions": []}, "edition_evidence": {}}
    for event_id in plan.direct_entry_event_ids:
        view["state"]["editions"].append({
            "edition": {"edition_id": event_id}, "result_confirmed": True, "tournament_fingerprint": "f" * 64,
        })
        view["edition_evidence"][event_id] = {"results": [{
            "edition_id": event_id, "stage": "champion", "player_id": "P12", "ranked": True,
            "terminal_status": "completed", "first_publication_week": {"season_index": 0, "week": 60},
        }]}
    assert direct_winners(view, plan) == tuple((eid, "P12") for eid in plan.direct_entry_event_ids)
    view["state"]["editions"][0]["result_confirmed"] = False
    with pytest.raises(AssertionError):
        direct_winners(view, plan)
    view["state"]["editions"][0]["result_confirmed"] = True
    view["edition_evidence"][plan.direct_entry_event_ids[0]]["results"][0]["first_publication_week"]["week"] = 61
    with pytest.raises(AssertionError):
        direct_winners(view, plan)


def test_rejects_missing_late_or_wrong_branch_direct_evidence(tmp_path):
    plan, inputs, sources = _race_inputs(tmp_path)
    race = build_canonical_world_tour_finals_race_snapshot(**inputs, tournament_sources=sources)
    with pytest.raises(ValueError, match="exactly one"):
        _selection(plan, inputs, race, sources[1:])
    sources[0].binding.first_publication_week = RankingWeek(season_index=0, week=61)
    with pytest.raises(ValueError, match="not public"):
        _selection(plan, inputs, race, sources)
    sources[0].binding.branch_id = "unrelated"
    with pytest.raises(ValueError, match="scope mismatch"):
        _selection(plan, inputs, race, sources)


def test_signed_awards_reconcile_two_editions_and_do_not_mix_in_next_season():
    def edition(event, season):
        return {
            "edition": {"edition_id": event, "week": {"season_index": season}},
            "tournament_fingerprint": event + "-hash", "result_confirmed": True,
        }

    def result(event, pid, main, qualification=0):
        return {"edition_id": event, "player_id": pid, "main_points": main,
                "qualification_points": qualification}

    view = {
        "state": {"editions": [edition("gold", 0), edition("finals", 0), edition("next", 1)]},
        "edition_evidence": {
            "gold": {"results": [result("gold", "A", 80, 40), result("gold", "B", 0, 20)]},
            "finals": {"results": [result("finals", "A", 1800), result("finals", "C", 1100)]},
            "next": {"results": [result("next", "A", 900)]},
        },
    }
    signed = {
        "completed_edition_count": 2,
        "editions": [{"edition_id": eid, "source_tournament_fingerprint": eid + "-hash"}
                     for eid in ("gold", "finals")],
        "players": [
            {"player_id": "A", "awarded_points": 1920, "edition_appearances": 2},
            {"player_id": "B", "awarded_points": 20, "edition_appearances": 1},
            {"player_id": "C", "awarded_points": 1100, "edition_appearances": 1},
        ],
    }
    check_season_awards(view, signed)
    shifted = deepcopy(signed)
    shifted["players"][0]["awarded_points"] -= 40
    shifted["players"][1]["awarded_points"] += 40
    with pytest.raises(AssertionError):
        check_season_awards(view, shifted)
    for damage in ("extra", "stale", "appearance", "missing"):
        changed = deepcopy(signed)
        if damage == "extra":
            changed["players"].append(changed["players"][0])
        elif damage == "stale":
            changed["editions"][1]["source_tournament_fingerprint"] = "previous-draw"
        elif damage == "appearance":
            changed["players"][0]["edition_appearances"] = 1
        else:
            changed["players"].pop(1)
        with pytest.raises(AssertionError):
            check_season_awards(view, changed)


def _native_inputs(tmp_path):
    """Small in-memory doubles for the read side, on the full planned Calendar."""
    plan, inputs, _ = _race_inputs(tmp_path)
    calendar = inputs["calendar"]
    ns = SimpleNamespace
    scope = dict(run_id="run", branch_id="branch")

    def position(week):
        return RunWeekPosition(calendar=plan.planned_announcement().calendar, season_index=0, week=week)

    target = position(60)
    life = ns(
        **scope, week=target, policy=ns(requires_turn_pro=True),
        players=tuple(ns(player_id=p, tie_break_token=p, tour_entry_week=pos)
                      for p, pos in (("A", position(1)), ("B", position(1)), ("C", position(1)),
                                     ("same-week", target), ("not-pro", None))),
    )
    official = ns(
        **scope, week=target, fingerprint="a" * 64,
        rows=tuple(ns(player_id=p, points=9999) for p in ("B", "A", "C")),
    )
    draw = ns(direct_main_player_ids=("A",), wild_card_player_ids=("B",), qualification_player_ids=("C",))
    editions, receipts = [], []
    for event in calendar.calendar.events:
        if event.category not in plan.eligible_categories:
            continue
        eid = event.event_id
        week = event.end_season_week
        fingerprint = canonical_hash({"event": eid})
        editions.append(ns(
            edition=ns(edition_id=eid, ranked=True, week=position(week)),
            result_confirmed=True, tournament_fingerprint=fingerprint,
            canonical_binding=ns(source_event=event, draw_input=draw),
        ))
        awards = []
        for pid in ("A", "B", "C"):
            points = 100000 if week == 60 else 160 if pid == "C" and week == 59 else 150
            awards.append(dict(
                player_id=pid, reached_stage="quarterfinal", qualifier=pid == "C",
                qualification_points_awarded=40 if pid == "C" else None,
                ranking_points_awarded=points, race_points_awarded=points,
                award_fingerprint=canonical_hash({"event": eid, "pid": pid}),
                source_player_result_fingerprint="b" * 64,
            ))
        receipts.append(ns(result={"completed_editions": {eid: {
            "fingerprint": fingerprint, "prepared_awards": awards,
        }}}))
    tour = ns(
        **scope, week=position(61), editions=editions, receipts=receipts, rankings=(official,),
        transitions=(ns(target_week=target, ranking_fingerprint=official.fingerprint),),
    )
    return dict(plan=plan, calendar=calendar, tour=tour, lifecycles=(life,), week=60)


def test_native_race_at_w60_counts_full_awards_once_without_official_order_or_late_results(tmp_path):
    data = _native_inputs(tmp_path)
    tour = data["tour"]
    expected = [e for e in tour.editions if e.edition.week.week < 60]
    assert 15 < len(expected) < len(tour.editions)
    result = project_native_fax_race(**data)
    assert result.eligible_result_count == len(expected) * 3 and result.best_n == 15
    assert [(r.player_id, r.race_points) for r in result.rows] == [
        ("C", 14 * 150 + 160), ("A", 15 * 150), ("B", 15 * 150),
    ]
    for row in result.rows:
        assert len({r.edition_id for r in row.counted_results}) == 15
        assert max(r.completed_week.week for r in row.counted_results) == 59
    tour.receipts.reverse()
    tour.editions.reverse()
    assert project_native_fax_race(**data) == result


def test_native_race_rejects_gaps_duplicate_and_mismatched_player_evidence(tmp_path):
    data = _native_inputs(tmp_path)
    tour = data["tour"]
    index = next(i for i, a in enumerate(tour.editions) if a.edition.week.week == 1)
    event = tour.editions[index]
    receipt = tour.receipts[index]
    played = receipt.result["completed_editions"][event.edition.edition_id]
    tour.receipts.append(receipt)
    with pytest.raises(ValueError, match="Duplicate FAX"):
        project_native_fax_race(**data)
    tour.receipts.pop()
    tour.receipts.pop(index)
    with pytest.raises(ValueError, match="confirmed FAX Race evidence"):
        project_native_fax_race(**data)
    tour.receipts.append(receipt)
    event.result_confirmed = False
    with pytest.raises(ValueError, match="confirmed FAX Race evidence"):
        project_native_fax_race(**data)
    event.result_confirmed = True
    awards = played["prepared_awards"]
    qualifier = awards.pop()
    with pytest.raises(ValueError, match="Saved Draw"):
        project_native_fax_race(**data)
    awards.append(awards[0])
    with pytest.raises(ValueError, match="Saved Draw"):
        project_native_fax_race(**data)
    awards[-1] = qualifier
    qualifier["race_points_awarded"] += qualifier["qualification_points_awarded"]
    with pytest.raises(ValueError, match="actual ranking award"):
        project_native_fax_race(**data)


def test_native_race_requires_exact_publication_and_professional_roster(tmp_path):
    data = _native_inputs(tmp_path)
    tour = data["tour"]
    with pytest.raises(ValueError, match="window"):
        project_native_fax_race(**dict(data, week=61))
    with pytest.raises(ValueError, match="Official publication"):
        project_native_fax_race(**dict(data, week=59))
    with pytest.raises(ValueError, match="lifecycle"):
        project_native_fax_race(**dict(data, lifecycles=()))
    tour.rankings[0].rows += (SimpleNamespace(player_id="same-week"),)
    with pytest.raises(ValueError, match="outside"):
        project_native_fax_race(**data)
    tour.transitions[0].ranking_fingerprint = "b" * 64
    with pytest.raises(ValueError, match="Transition"):
        project_native_fax_race(**data)


def test_native_race_w1_is_empty_and_pinned_to_the_reviewed_best_n_and_official(tmp_path):
    data = dict(_native_inputs(tmp_path), week=1)
    tour = data["tour"]
    first = RankingWeek(season_index=0, week=1)
    opening = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id="run", branch_id="branch", target_season_index=0, cutoff_week=first,
        cutoff_official_ranking_fingerprint="e" * 64, eligibility_fingerprint="d" * 64,
        policy_id="fax-opening-empty-race.v1", best_n=15, eligible_results=(),
        players=tuple(WorldTourFinalsRacePlayer(player_id=p, tie_break_token=p) for p in ("A", "B", "C")),
    ))
    publication = SimpleNamespace(
        run_id="run", branch_id="branch", week=first, fingerprint="e" * 64,
        rows=tuple(SimpleNamespace(player_id=p) for p in ("C", "B", "A")),
    )
    tour.rankings = (publication, *tour.rankings)
    tour.opening_finals_race = opening
    # Even on the W61 head with a full season of confirmed results.
    assert project_native_fax_race(**data) == opening
    tour.opening_finals_race = opening.model_copy(update={"best_n": 12})
    with pytest.raises(ValueError, match="opening Race"):
        project_native_fax_race(**data)
    tour.opening_finals_race = opening
    publication.fingerprint = "b" * 64
    with pytest.raises(ValueError, match="opening Race"):
        project_native_fax_race(**data)
    tour.week = data["plan"].planned_announcement().model_copy(update={"week": 1})
    with pytest.raises(ValueError, match="future"):
        project_native_fax_race(**dict(data, week=2))


def test_native_race_keeps_retired_pro_history_separate_from_finals_availability(tmp_path):
    data = _native_inputs(tmp_path)
    life, = data["lifecycles"]
    publication, = data["tour"].rankings
    publication.rows = tuple(row for row in publication.rows if row.player_id != "B")
    life.players[1].status = "retired"
    life.players += (SimpleNamespace(
        player_id="retired-zero", tie_break_token="retired-zero",
        tour_entry_week=life.players[0].tour_entry_week, status="retired",
    ),)

    rows = {r.player_id: r for r in project_native_fax_race(**data).rows}
    assert rows["B"].race_points == 15 * 150
    assert len(rows["B"].counted_results) == 15
    assert rows["retired-zero"].race_points == 0
    assert not rows["retired-zero"].counted_results
