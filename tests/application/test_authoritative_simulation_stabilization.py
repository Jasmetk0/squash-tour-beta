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


@pytest.mark.smoke
def test_terminal_walkover_closes_canonical_tournament_with_stage_points(
    tmp_path,
    monkeypatch,
):
    driver, factory, week = _driver_fixture(tmp_path / "walkover-close")

    from beta_engine.application import authoritative_run_simulation_driver as driver_module
    from beta_engine.domain.tournaments.draw_authority import (
        TournamentDrawAuthority,
        TournamentDrawBracket,
        TournamentDrawNode,
        TournamentDrawSlot,
    )
    from beta_engine.infrastructure.db import tournament_walkover_authority as walkover_module
    from beta_engine.infrastructure.db import (
        tournament_replacement_cutoff_authority as cutoff_module,
    )
    from beta_engine.infrastructure.db.models import TournamentDrawAuthorityModel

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
    final = max(
        legacy_package.main_draw_matches,
        key=lambda match: (match.round_number, match.bracket_position),
    )
    assert len(opening) == 2
    direct_players = tuple(
        player_id
        for match in opening
        for player_id in (match.top_player_id, match.bottom_player_id)
    )
    assert all(player_id is not None for player_id in direct_players)

    draw = TournamentDrawAuthority(
        run_id="run",
        branch_id="branch",
        event_id=legacy_package.event_id,
        generated_by_command_id="walkover-canonical-draw",
        draw_input_fingerprint="d" * 64,
        main=TournamentDrawBracket(
            draw_type="main",
            bracket_size=4,
            seed_positions=(),
            slots=tuple(
                TournamentDrawSlot(
                    slot_index=index,
                    entrant_kind="player",
                    player_id=player_id,
                )
                for index, player_id in enumerate(direct_players, start=1)
            ),
            nodes=(
                TournamentDrawNode(
                    node_id=opening[0].match_id,
                    round_number=1,
                    round_sequence=1,
                    source_top="slot:1",
                    source_bottom="slot:2",
                ),
                TournamentDrawNode(
                    node_id=opening[1].match_id,
                    round_number=1,
                    round_sequence=2,
                    source_top="slot:3",
                    source_bottom="slot:4",
                ),
                TournamentDrawNode(
                    node_id=final.match_id,
                    round_number=2,
                    round_sequence=1,
                    source_top=f"winner:{opening[0].match_id}",
                    source_bottom=f"winner:{opening[1].match_id}",
                ),
            ),
        ),
    )

    class CanonicalDrawStore:
        def __init__(self, session):
            self.session = session

        def get(self, *, run_id, branch_id, event_id):
            if (run_id, branch_id, event_id) != (
                "run",
                "branch",
                draw.event_id,
            ):
                return None
            return draw

    monkeypatch.setattr(
        driver_module,
        "TournamentDrawAuthorityStore",
        CanonicalDrawStore,
    )
    monkeypatch.setattr(
        walkover_module,
        "TournamentDrawAuthorityStore",
        CanonicalDrawStore,
    )
    monkeypatch.setattr(
        cutoff_module,
        "TournamentDrawAuthorityStore",
        CanonicalDrawStore,
    )
    with factory.begin() as session:
        session.add(
            TournamentDrawAuthorityModel(
                run_id="run",
                branch_id="branch",
                event_id=draw.event_id,
                command_id=draw.generated_by_command_id,
                request_fingerprint="e" * 64,
                authority_fingerprint=draw.fingerprint,
                draw_input_fingerprint=draw.draw_input_fingerprint,
                payload_json=draw.model_dump_json(),
            )
        )

    # The fixture injects a completed draw, without the upstream ranking or entry
    # workflow. First prove that the real preparation guard rejects that shortcut.
    with pytest.raises(ValueError, match="ranking_snapshot_required"):
        driver.propose_topological_schedule(run_id="run", branch_id="branch")
    inspection = driver_module.CanonicalTournamentPreparationService.inspect_in_session

    def inspect_prepared_draw(session, *, run_id, branch_id, event_id):
        state = inspection(session, run_id=run_id, branch_id=branch_id, event_id=event_id)
        assert (run_id, branch_id, event_id) == ("run", "branch", draw.event_id)
        stored = session.get(TournamentDrawAuthorityModel, (run_id, branch_id, event_id))
        assert stored is not None and stored.authority_fingerprint == draw.fingerprint
        return state.model_copy(update={
            "phase": "draw_ready", "next_required_action": "none", "blockers": (),
            "ranking_snapshot_ready": True, "entry_field_ready": True,
            "draw_input_ready": True, "draw_input_fingerprint": draw.draw_input_fingerprint,
            "draw_ready": True, "effective_draw_fingerprint": draw.fingerprint,
            "initial_draw_fingerprint": draw.fingerprint, "ready_for_match_schedule": True,
        })

    monkeypatch.setattr(driver_module.CanonicalTournamentPreparationService,
                        "inspect_in_session", staticmethod(inspect_prepared_draw))
    proposal = driver.propose_topological_schedule(run_id="run", branch_id="branch")
    driver.adopt_topological_schedule_proposal(
        run_id="run",
        branch_id="branch",
        request_id="canonical-walkover-schedule",
        expected_week=week,
        expected_schedule_fingerprint=proposal["schedule_fingerprint"],
        expected_position_fingerprint=proposal["position_fingerprint"],
    )
    # The current schedule can put same-day semifinals into separate slots.
    for index in range(len(opening)):
        command, current = _driver_command(driver, week, f"walkover-semifinals-{index}")
        if current.eligible_match_ids == (final.match_id,):
            break
        assert current.eligible_match_ids
        assert set(current.eligible_match_ids) <= {match.match_id for match in opening}
        driver.simulate_next_slot(command)

    position = driver.position(run_id="run", branch_id="branch")
    assert len(position.eligible_match_ids) == 1
    final_match_id = position.eligible_match_ids[0]
    assert final_match_id == final.match_id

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
