"""Isolated Race/field contract. Synthetic results never enter the HTTP/SQLite copy."""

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
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsRaceConfiguration,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalRoundSchedule
from beta_engine.infrastructure.db.finals_participant_selection import WorldTourFinalsParticipantSelectionStore
from beta_engine.infrastructure.db.finals_race_authority import WorldTourFinalsRaceAuthorityStore
from beta_engine.infrastructure.db.simulation_slot_state import capture_saved_simulation_slots
from beta_engine.infrastructure.db.tournament_draw_authority import TournamentDrawAuthorityStore
from beta_engine.infrastructure.db.tournament_draw_input_authority import TournamentDrawInputAuthorityStore
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore
from beta_engine.infrastructure.db.tournament_format_authority import TournamentFormatAuthorityStore
from beta_engine.infrastructure.db.tournament_topology_authority import TournamentTopologyAuthorityStore
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.application.test_world_tour_finals_race_projection import cutoff_publication, source, transition
from tests.infrastructure.test_finals_entry_field_authority_bridge import database as finals_db
from tests.support.fax_finals_lab import check_best_15, play_restored_draw
from tests.support.fax_reference import fax_finals_plan
from tests.support.verify_saved_fax_finals import read_field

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


def _replace_double_winner(factory):
    service = WorldTourFinalsReplacementService(factory)
    key = dict(run_id="run", branch_id="branch", target_season_index=0)
    offer = service.preview(FinalsReplacementPreviewCommand(
        **key, withdrawn_player_id="P12", withdrawal_reason="injury", vacancy_id="vacancy",
        expected_effective_state_fingerprint=None, command_id="offer",
    ))
    assert offer.offered_candidate_player_id == "P08"
    initial = service.inspect(**key)
    vacancy = dict(**key, vacancy_id="vacancy", expected_effective_state_fingerprint=initial.fingerprint)
    declined = service.decide(FinalsReplacementDecisionCommand(
        **vacancy, expected_preview_fingerprint=offer.fingerprint, decision="decline", command_id="decline",
    ))
    assert declined.offered_candidate_player_id == "P09"
    assert service.inspect(**key) == initial
    accepted = service.decide(FinalsReplacementDecisionCommand(
        **vacancy, expected_preview_fingerprint=declined.fingerprint, decision="accept", command_id="accept",
    ))
    field = service.inspect(**key)
    assert accepted.resulting_effective_state_fingerprint == field.fingerprint
    assert [p.race_rank for p in field.participants] == [1, 2, 3, 4, 5, 6, 7, 9]
    assert [p.seed for p in field.participants] == list(range(1, 9))


@pytest.fixture(params=["v10", "v11"])
def finals_draw(tmp_path, finals_db, request):
    replace = request.param == "v11"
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
    if replace:
        _replace_double_winner(finals_db)

    expected = ("P01", "P02", "P03", "P04", "P05", "P06", "P07", "P09" if replace else "P12")
    event = inputs["calendar"].calendar.events[-1]
    with finals_db.begin() as session:
        history = TournamentEntryFieldStore(session).history(**scope)
        assert len(history) == (2 if replace else 1)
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
        } == {1: "P01", 2: "P02"}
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

    return request.param, inputs["calendar"], draw_input, draw, tuple(r.player_id for r in race.rows)


def _capture(factory):
    payload = {"content": {}}
    with factory.begin() as session:
        capture_saved_simulation_slots(session, payload, run_id="run", branch_id="branch")
    return payload


def test_fax_finals_race_to_sqlite_knockout_draw(finals_draw, finals_db):
    version, projection, draw_input, draw, _ = finals_draw
    event = projection.calendar.events[-1]
    payload = _capture(finals_db)
    params = dict(run="run", branch="branch", calendar_fingerprint=projection.content_fingerprint)
    restored_input, restored_draw, bracket = read_field(payload, version=version, **params)
    assert (restored_input, restored_draw) == (draw_input, draw)
    assert bracket.ids == tuple(node.node_id for node in draw.main.nodes)
    assert bracket.players == tuple(slot.player_id for slot in draw.main.slots)
    assert bracket.width == event.season_week == 61 and bracket.table == event.ranking_points_table
    with pytest.raises(AssertionError):
        read_field(payload, version="v10" if version == "v11" else "v11", **params)
    with pytest.raises(AssertionError):
        read_field(payload, version=version, **{**params, "calendar_fingerprint": "0" * 64})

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


def test_restored_finals_draw_plays_seven_lab_matches_and_displaces_one_best15_result(finals_draw, finals_db):
    version, projection, source, draw, roster = finals_draw
    params = dict(run="run", branch="branch", version=version, calendar_fingerprint=projection.content_fingerprint)
    before = _capture(finals_db)
    restored = read_field(before, **params)
    assert restored[:2] == (source, draw)
    played, awards = play_restored_draw(*restored)
    expected = {"P01", "P02", "P03", "P04", "P05", "P06", "P07", "P09" if version == "v11" else "P12"}
    assert {a.player_id for a in awards} == expected

    # Drop every pooled connection to the file-backed fixture. Only the Race,
    # selection and Draw are persisted. Lab output stays outside the database.
    with finals_db.begin() as session:
        engine = session.get_bind()
    engine.dispose()
    after = _capture(finals_db)
    assert after == before
    reopened = read_field(after, **params)
    assert reopened == restored
    assert play_restored_draw(*reopened) == (played, awards)
    check_best_15(reopened[2], awards, roster=roster)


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
