from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from beta_engine.application.authoritative_run_simulation_driver import (
    AuthoritativeSimulationCommand,
    AuthoritativeWalkoverCommand,
)
from beta_engine.application.season_match_service import (
    MatchPackageGenerateRequest,
    MatchSimulateRequest,
)
from beta_engine.application.authoritative_slot_matches import (
    AuthoritativeSlotMatchExecutor,
)
from beta_engine.infrastructure.db.models import (
    AuthoritativeSimulationCommandModel,
    OwnedTournamentRankingSourceModel,
    RunBranchModel,
    RunContainerModel,
    SimulationEventGroupModel,
    SimulationSlotModel,
)
from beta_engine.infrastructure.db.owned_tournament_sources import (
    OwnedTournamentRankingSourceStore,
)

from test_authoritative_slot_matches import _driver_command, _driver_fixture
from test_season_match_service import make_match_service
from tests.support.legacy_match_snapshot import store_legacy_generation_result


pytestmark = pytest.mark.smoke


def test_adopted_tournament_freezes_point_authority(tmp_path):
    driver, factory, week = _driver_fixture(tmp_path / "frozen-awards")
    semifinals, _ = _driver_command(driver, week, "semifinals")
    driver.simulate_next_slot(semifinals)

    match_registry = driver.match_service._load_registry()
    event_id = next(iter(match_registry.matches_by_event_id))
    calendar_service = driver.awards_service.calendar_service
    calendar_registry = calendar_service._load_registry()
    calendar = calendar_registry.calendars_by_season["2000/2001"]
    event = next(item for item in calendar.events if item.event_id == event_id)
    event.ranking_points_table = {
        "winner": 999,
        "finalist": 888,
        "semifinalist": 777,
    }
    event.point_distribution_ref = None
    calendar_service._save_registry(calendar_registry)

    final, _ = _driver_command(driver, week, "final")
    driver.simulate_next_slot(final)
    with factory() as session:
        source = OwnedTournamentRankingSourceStore(session).history(
            run_id="run", branch_id="branch"
        )[0]
        by_stage = {
            award.reached_stage: award.ranking_points_awarded
            for award in source.awards.awards
        }
        assert by_stage["champion"] == 100
        assert by_stage["finalist"] == 60
        assert by_stage["semifinal"] == 30


@pytest.mark.parametrize("scope", ["run", "branch", "archived"])
def test_simulation_rejects_non_writable_scope_before_any_write(tmp_path, scope):
    driver, factory, week = _driver_fixture(tmp_path / scope)
    command, _ = _driver_command(driver, week, f"blocked-{scope}")
    with factory.begin() as session:
        if scope == "run":
            session.get(RunContainerModel, "run").read_only = 1
        else:
            branch = session.get(RunBranchModel, "branch")
            if scope == "branch":
                branch.read_only = 1
            else:
                branch.status = "archived"

    with pytest.raises(ValueError, match="not writable"):
        driver.simulate_next_slot(command)

    with factory() as session:
        assert session.scalars(select(SimulationSlotModel)).all() == []
        assert session.scalars(select(SimulationEventGroupModel)).all() == []
        assert session.scalars(select(AuthoritativeSimulationCommandModel)).all() == []
        assert session.scalars(select(OwnedTournamentRankingSourceModel)).all() == []


def _stage_walkover_draw(session, week, event_id, direct_players):
    """Persist the original four-player draw through the Run-owned authorities."""
    from beta_engine.domain.rankings.official import (
        OfficialRankingPolicy,
        calculate_official_ranking,
    )
    from beta_engine.domain.tournaments.entry_field import (
        TournamentEntryApplication,
        TournamentEntryFieldCapacity,
    )
    from beta_engine.infrastructure.db.models import PublishedOfficialRankingModel
    from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
    from beta_engine.infrastructure.db.tournament_draw_authority import (
        TournamentDrawAuthorityStore,
    )
    from beta_engine.infrastructure.db.tournament_draw_input_authority import (
        TournamentDrawInputAuthorityStore,
    )
    from beta_engine.infrastructure.db.tournament_entry_field import (
        TournamentEntryFieldStore,
    )
    from beta_engine.infrastructure.db.tournament_ranking_snapshot_authority import (
        TournamentRankingSnapshotAuthorityStore,
    )

    lifecycle = get_lifecycle(session, run_id="run", branch_id="branch", week=week)
    assert lifecycle is not None
    roster = lifecycle.ranking_roster()
    assert {player.player_id for player in roster} == set(direct_players)
    ranking = calculate_official_ranking(
        run_id="run",
        branch_id="branch",
        week=week,
        policy=OfficialRankingPolicy(policy_id="policy"),
        players=roster,
        results=(),
    )
    # This fixture enters all four players this week. They are still NR.
    assert ranking.rows == ()
    session.add(
        PublishedOfficialRankingModel(
            run_id="run",
            branch_id="branch",
            week_ordinal=week.ordinal,
            snapshot_fingerprint=ranking.fingerprint,
            payload_json=ranking.model_dump_json(),
        )
    )
    session.flush()
    scope = {"run_id": "run", "branch_id": "branch", "event_id": event_id}
    TournamentRankingSnapshotAuthorityStore(session).adopt(
        **scope, ranking_week=week, command_id="adopt-ranking"
    )
    applications = tuple(
        TournamentEntryApplication(
            **scope,
            application_id=f"app-{player_id}",
            player_id=player_id,
            entry_window="main",
            decision_slot_ordinal=10,
            nr_tie_break_token=f"entry-{player_id}",
        )
        for player_id in direct_players
    )
    TournamentEntryFieldStore(session).stage_initial(
        **scope,
        applications=applications,
        capacity=TournamentEntryFieldCapacity(
            main_draw_size=4, qualification_draw_size=0, qualifier_spots=0
        ),
        command_id="initial-field",
    )
    draw_input = TournamentDrawInputAuthorityStore(session).commit(
        **scope, command_id="commit-draw-input", draw_seed=1802
    )
    draw = TournamentDrawAuthorityStore(session).generate(
        **scope, command_id="walkover-canonical-draw"
    )
    assert draw.draw_input_fingerprint == draw_input.fingerprint
    assert tuple(slot.player_id for slot in draw.main.slots) == direct_players
    return draw


@pytest.mark.smoke
def test_terminal_walkover_closes_canonical_tournament_with_stage_points(tmp_path):
    driver, factory, week = _driver_fixture(tmp_path / "walkover-close")
    legacy_package = next(
        iter(driver.match_service._load_registry().matches_by_event_id.values())
    )
    opening = sorted(
        (
            match
            for match in legacy_package.main_draw_matches
            if match.round_number == 1
        ),
        key=lambda match: match.bracket_position,
    )
    assert len(opening) == 2
    direct_players = tuple(
        player_id
        for match in opening
        for player_id in (match.top_player_id, match.bottom_player_id)
    )
    assert all(player_id is not None for player_id in direct_players)

    # Preserve the eight-place legacy calendar with qualification. The canonical
    # Draw supplies the actual four-player bracket for this event.
    calendars = driver.awards_service.calendar_service._load_registry()
    calendar = calendars.calendars_by_season[legacy_package.season]
    event = next(e for e in calendar.events if e.event_id == legacy_package.event_id)
    assert (event.main_draw_size, event.qualification_draw_size) == (8, 4)
    with factory.begin() as session:
        draw = _stage_walkover_draw(session, week, event.event_id, direct_players)

    assert sorted(
        (match.round_number, match.bracket_position)
        for match in legacy_package.main_draw_matches
    ) == sorted((node.round_number, node.round_sequence) for node in draw.main.nodes)

    proposed = driver.propose_topological_schedule(run_id="run", branch_id="branch")
    schedule = proposed["schedule"]
    assert schedule["schema_version"] == "week_simulation_schedule.v2"
    slots = schedule["slots"]
    assert [slot["round_number"] for slot in slots] == [1, 1, 2]
    assert all(len(slot["group_ids"]) == 1 for slot in slots)
    assert {slot["group_ids"][0] for slot in slots} == {
        node.node_id for node in draw.main.nodes
    }
    adopted = driver.adopt_topological_schedule_proposal(
        run_id="run",
        branch_id="branch",
        request_id="walkover-match-days",
        expected_week=week,
        expected_schedule_fingerprint=proposed["schedule_fingerprint"],
        expected_position_fingerprint=proposed["position_fingerprint"],
    )
    assert adopted["schedule_fingerprint"] == proposed["schedule_fingerprint"]

    # V2 assigns one global slot to each semifinal. Read a fresh position for both.
    semifinals, _ = _driver_command(driver, week, "walkover-semifinals")
    driver.simulate_next_slot(semifinals)
    second_semifinal, _ = _driver_command(driver, week, "walkover-semifinal-two")
    driver.simulate_next_slot(second_semifinal)

    position = driver.position(run_id="run", branch_id="branch")
    assert len(position.eligible_match_ids) == 1
    final_match_id = position.eligible_match_ids[0]

    with factory() as session:
        semifinal_rows = session.scalars(
            select(SimulationEventGroupModel).where(
                SimulationEventGroupModel.run_id == "run",
                SimulationEventGroupModel.branch_id == "branch",
                SimulationEventGroupModel.week_ordinal == week.ordinal,
            )
        ).all()
        semifinal_groups = [
            AuthoritativeSlotMatchExecutor._load_group(row)
            for row in semifinal_rows
            if row.match_id != final_match_id
        ]
        assert len(semifinal_groups) == 2
        withdrawn = semifinal_groups[0].result.winner_player_id

    payload = driver.commit_post_cutoff_walkover(
        AuthoritativeWalkoverCommand(
            command_id="walkover-final-close",
            run_id="run",
            branch_id="branch",
            expected_week=week,
            expected_position_fingerprint=position.position_fingerprint,
            expected_revision_id="revision",
            group_id=final_match_id,
            withdrawn_player_id=withdrawn,
        )
    )

    assert payload["walkover"]["scoreline"] == "W/O"
    assert payload["walkover"]["withdrawn_player_id"] == withdrawn
    assert payload["position"]["supported_tournament_complete"] is True

    with factory() as session:
        sources = OwnedTournamentRankingSourceStore(session).history(
            run_id="run",
            branch_id="branch",
        )
        assert len(sources) == 1
        source = sources[0]
        assert source.schema_version == "owned_tournament_ranking_source.v5"
        assert source.canonical_result is not None
        assert source.canonical_awards is not None
        assert source.canonical_prize_awards is not None
        assert (
            source.canonical_prize_awards.configuration_status
            == "not_configured"
        )
        assert (
            source.canonical_prize_awards.total_prize_pool_status
            == "not_configured"
        )
        assert source.canonical_prize_awards.total_prize_pool_amount is None

        result = source.canonical_result
        awards = {
            award.player_id: award
            for award in source.canonical_awards.awards
        }
        walkover_match = next(
            match for match in result.matches if match.match_id == final_match_id
        )
        assert walkover_match.scoreline == "W/O"

        winner = next(
            player
            for player in result.players
            if player.player_id == walkover_match.winner_player_id
        )
        loser = next(
            player
            for player in result.players
            if player.player_id == walkover_match.loser_player_id
        )
        assert winner.reached_stage == "champion"
        assert winner.walkovers_received == 1
        assert winner.wins == 1
        assert loser.reached_stage == "finalist"
        assert loser.retired_or_walkover_loss is True
        assert loser.losses == 0

        assert awards[winner.player_id].reached_stage == "champion"
        assert awards[loser.player_id].reached_stage == "finalist"
        assert awards[winner.player_id].ranking_points_awarded > (
            awards[loser.player_id].ranking_points_awarded
        )


def test_pending_next_slot_accepts_matching_close_by_other_commands(tmp_path):
    driver, factory, week = _driver_fixture(tmp_path / "interleaving")
    pending, _ = _driver_command(driver, week, "pending-slot")
    with pytest.raises(RuntimeError, match="before second"):
        driver.simulate_next_slot(pending, fault_at="before_second_group")

    position = driver.position(run_id="run", branch_id="branch")
    other = AuthoritativeSimulationCommand(
        command_id="other-semifinal",
        run_id="run",
        branch_id="branch",
        expected_week=week,
        expected_position_fingerprint=position.position_fingerprint,
        expected_revision_id="revision",
        group_id=position.eligible_match_ids[0],
    )
    driver.simulate_next_match(other)
    final, _ = _driver_command(driver, week, "other-final")
    driver.simulate_next_slot(final)

    resumed = driver.simulate_next_slot(pending)
    assert resumed["supported_tournament_complete"] is True
    with factory() as session:
        assert len(session.scalars(select(SimulationEventGroupModel)).all()) == 3
        assert len(
            OwnedTournamentRankingSourceStore(session).history(
                run_id="run", branch_id="branch"
            )
        ) == 1
        receipt = session.get(
            AuthoritativeSimulationCommandModel,
            ("run", "branch", "pending-slot"),
        )
        assert receipt.status == "complete"


def test_pending_next_slot_still_fails_closed_on_mismatching_owned_source(tmp_path):
    driver, factory, week = _driver_fixture(tmp_path / "interleaving-conflict")
    pending, _ = _driver_command(driver, week, "pending-slot")
    with pytest.raises(RuntimeError, match="before second"):
        driver.simulate_next_slot(pending, fault_at="before_second_group")
    position = driver.position(run_id="run", branch_id="branch")
    other = AuthoritativeSimulationCommand(
        command_id="other-semifinal",
        run_id="run",
        branch_id="branch",
        expected_week=week,
        expected_position_fingerprint=position.position_fingerprint,
        expected_revision_id="revision",
        group_id=position.eligible_match_ids[0],
    )
    driver.simulate_next_match(other)
    final, _ = _driver_command(driver, week, "other-final")
    driver.simulate_next_slot(final)

    with factory.begin() as session:
        row = session.scalar(select(OwnedTournamentRankingSourceModel))
        payload = json.loads(row.payload_json)
        payload["result"]["match_result_refs"][0]["result_fingerprint"] = "0" * 64
        row.payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        # Make the store-level fingerprint agree so the driver must detect the
        # semantic mismatch rather than relying only on row corruption checks.
        from beta_engine.domain.rankings.tournament_source import OwnedTournamentRankingSource

        changed = OwnedTournamentRankingSource.model_validate(payload)
        row.source_fingerprint = changed.fingerprint

    with pytest.raises(ValueError, match="Conflicting owned tournament source"):
        driver.simulate_next_slot(pending)


def test_legacy_replay_reader_accepts_v10_snapshot(tmp_path):
    service, event_id = make_match_service(tmp_path / "replay-v10")
    service.generate_match_package(
        event_id=event_id,
        request=MatchPackageGenerateRequest(seed=101, dry_run=False),
    )
    package = service.simulate_next_match(
        event_id=event_id,
        request=MatchSimulateRequest(seed=777),
    ).match_package
    assert package is not None
    completed = next(
        match
        for match in package.qualification_matches + package.main_draw_matches
        if match.status == "completed"
    )
    # MatchInputSnapshot.create now writes v11, so build a genuine v10 record
    # (its own hash identity, no Health projection) instead of relabelling one.
    legacy = store_legacy_generation_result(
        service,
        event_id=event_id,
        match_id=completed.match_id,
        schema_version="match_input_snapshot.v10",
    )
    stored_package = service._load_registry().matches_by_event_id[event_id]
    result_fp = next(
        match
        for match in stored_package.qualification_matches + stored_package.main_draw_matches
        if match.match_id == completed.match_id
    ).result_fingerprint

    replay = service.get_match_replay(event_id=event_id, match_id=completed.match_id)
    assert replay.verified is True
    assert replay.match_input_snapshot.schema_version == "match_input_snapshot.v10"
    assert replay.match_input_snapshot.snapshot_hash == legacy.snapshot_hash
    assert replay.match_input_snapshot.effective_match_health is None
    assert replay.final_result.simulation_fingerprint == result_fp
    assert replay.rng_rerun is False
