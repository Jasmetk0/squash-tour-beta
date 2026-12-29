"""Shared helpers for v13/v14 Qualification-WC post-draw repair domain and HTTP/SQLite tests."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from beta_engine.application.authoritative_slot_matches import (
    AuthoritativeSlotMatchExecutor,
)
from beta_engine.domain.rankings.official import (
    OfficialRankingPlayer,
    OfficialRankingPolicy,
    OfficialRankingResult,
    RankingWeek,
    calculate_official_ranking,
)
from beta_engine.domain.tournaments.draw_authority import (
    TournamentDrawAuthority,
    TournamentDrawAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_process_authority import (
    TournamentDrawProcessAuthority,
    TournamentDrawProcessAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryField,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    QualificationWildCardAuthority,
    build_qualification_wild_cards,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayerReplacementCutoffAuthority,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthority,
    TournamentWildCardAuthorityBuilder,
)
from beta_engine.infrastructure.db import (
    tournament_lucky_loser_authority as lucky_loser_db,
)
from beta_engine.infrastructure.db.models import (
    SimulationEventGroupModel,
    SimulationSlotModel,
)
from beta_engine.infrastructure.db.tournament_draw_process_authority import (
    TournamentDrawProcessAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_entry_field import (
    TournamentEntryFieldStore,
)
from beta_engine.infrastructure.db.tournament_qualification_wild_card_authority import (
    QualificationWildCardCommitRequest,
    TournamentQualificationWildCardAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_wild_card_authority import (
    TournamentWildCardAuthorityStore,
)


@dataclass(frozen=True, slots=True)
class V13ScenarioSpec:
    player_count: int = 18
    main_wcs: tuple[str, ...] = ("P05", "P06")
    main_rwcs: tuple[str, ...] = ("P17", "P08")
    q_wcs: tuple[str, ...] = ("P15", "P16")
    q_rwcs: tuple[str, ...] = ("P18",)
    draw_seed: int = 424242


@dataclass(frozen=True, slots=True)
class V13DomainFixture:
    ranking: TournamentRankingSnapshotAuthority
    field: TournamentEntryField
    main_wc: TournamentWildCardAuthority
    q_wc: QualificationWildCardAuthority
    draw_input: TournamentDrawInputAuthority
    draw: TournamentDrawAuthority
    process: TournamentDrawProcessAuthority


def build_ranking_and_apps(
    *,
    run_id: str,
    branch_id: str,
    event_id: str,
    player_count: int,
):
    player_ids = tuple(f"P{index:02d}" for index in range(1, player_count + 1))
    week = RankingWeek(season_index=0, week=2)
    completed = RankingWeek(season_index=0, week=1)
    snapshot = calculate_official_ranking(
        run_id=run_id,
        branch_id=branch_id,
        week=week,
        policy=OfficialRankingPolicy(policy_id="v13-repair-policy"),
        players=tuple(
            OfficialRankingPlayer(
                player_id=pid,
                tie_break_token=f"tb-{pid}",
                tour_entry_week=completed,
            )
            for pid in player_ids
        ),
        results=tuple(
            OfficialRankingResult(
                edition_id=f"prior-{pid}",
                player_id=pid,
                source_fingerprint=f"src-{pid}",
                completed_week=completed,
                first_publication_week=week,
                main_points=(player_count + 1 - index) * 10,
            )
            for index, pid in enumerate(player_ids, start=1)
        ),
    )
    ranking = TournamentRankingSnapshotAuthority(
        run_id=run_id,
        branch_id=branch_id,
        event_id=event_id,
        ranking_week=week,
        ranking_snapshot=snapshot,
        adopted_by_command_id="cmd-ranking",
    )
    apps = tuple(
        TournamentEntryApplication(
            application_id=f"app-{pid}",
            run_id=run_id,
            branch_id=branch_id,
            event_id=event_id,
            player_id=pid,
            entry_window="main",
            decision_slot_ordinal=1,
            nr_tie_break_token=f"nr-{pid}",
            eligible=True,
        )
        for pid in player_ids
    )
    capacity = TournamentEntryFieldCapacity(
        main_draw_size=8,
        wild_card_slots=2,
        qualification_draw_size=8,
        qualifier_spots=2,
        bye_slots=0,
    )
    return ranking, apps, capacity


def build_v13_domain_fixture(
    spec: V13ScenarioSpec = V13ScenarioSpec(),
    *,
    run_id: str = "run-v13",
    branch_id: str = "branch-v13",
    event_id: str = "event-v13",
) -> V13DomainFixture:
    ranking, apps, capacity = build_ranking_and_apps(
        run_id=run_id,
        branch_id=branch_id,
        event_id=event_id,
        player_count=spec.player_count,
    )
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=apps,
        capacity=capacity,
    )
    main_wc = TournamentWildCardAuthorityBuilder.build(
        field=field,
        field_sequence=1,
        command_id="cmd-main-wc",
        original_wild_card_player_ids=spec.main_wcs,
        reserve_wild_card_player_ids=spec.main_rwcs,
    )
    q_wc = build_qualification_wild_cards(
        field=field,
        main_wild_cards=main_wc,
        field_sequence=1,
        command_id="cmd-q-wc",
        slot_count=len(spec.q_wcs),
        original_player_ids=spec.q_wcs,
        reserve_player_ids=spec.q_rwcs,
    )
    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking,
        field=field,
        field_sequence=1,
        command_id="cmd-draw-input",
        draw_seed=spec.draw_seed,
        main_seed_count=None,
        qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=main_wc,
        qualification_wild_card_authority=q_wc,
    )
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=draw_input,
        command_id="cmd-draw",
    )
    process = TournamentDrawProcessAuthorityBuilder.build(
        draw=draw,
        command_id="cmd-process",
        main_process_window_count=3,
        qualification_process_window_count=3,
    )
    return V13DomainFixture(
        ranking=ranking,
        field=field,
        main_wc=main_wc,
        q_wc=q_wc,
        draw_input=draw_input,
        draw=draw,
        process=process,
    )


def open_cutoff(draw: TournamentDrawAuthority, player_id: str) -> TournamentPlayerReplacementCutoffAuthority:
    return TournamentPlayerReplacementCutoffAuthority(
        run_id=draw.run_id,
        branch_id=draw.branch_id,
        event_id=draw.event_id,
        player_id=player_id,
        status="replacement_open",
        played_matches=(),
    )


@dataclass(frozen=True, slots=True)
class V13EventRef:
    run_id: str
    branch_id: str
    event_id: str


def install_v13_sqlite_prerequisites(
    server,
    target: V13EventRef,
    *,
    spec: V13ScenarioSpec = V13ScenarioSpec(),
):
    """Persist authentic ranking, entry field, Main WC, and Q-WC authorities into SQLite."""
    from beta_engine.infrastructure.db.models import PublishedOfficialRankingModel

    ranking, apps, capacity = build_ranking_and_apps(
        run_id=target.run_id,
        branch_id=target.branch_id,
        event_id=target.event_id,
        player_count=spec.player_count,
    )
    snapshot = ranking.ranking_snapshot
    with server.app.state.runtime.repository._session_factory.begin() as session:
        session.add(
            PublishedOfficialRankingModel(
                run_id=target.run_id,
                branch_id=target.branch_id,
                week_ordinal=snapshot.week.ordinal,
                snapshot_fingerprint=snapshot.fingerprint,
                payload_json=snapshot.model_dump_json(),
            )
        )
        session.flush()
        TournamentRankingSnapshotAuthorityStore(session).adopt(
            run_id=target.run_id,
            branch_id=target.branch_id,
            event_id=target.event_id,
            ranking_week=snapshot.week,
            command_id="cmd-ranking",
        )
        field = TournamentEntryFieldStore(session).stage_initial(
            run_id=target.run_id,
            branch_id=target.branch_id,
            event_id=target.event_id,
            command_id="cmd-field",
            applications=apps,
            capacity=capacity,
        )
        main_wc = TournamentWildCardAuthorityStore(session).resolve(
            run_id=target.run_id,
            branch_id=target.branch_id,
            event_id=target.event_id,
            command_id="cmd-main-wc",
            original_wild_card_player_ids=spec.main_wcs,
            reserve_wild_card_player_ids=spec.main_rwcs,
        )
        q_wc = TournamentQualificationWildCardAuthorityStore(session).commit(
            run_id=target.run_id,
            branch_id=target.branch_id,
            event_id=target.event_id,
            request=QualificationWildCardCommitRequest(
                command_id="cmd-q-wc",
                slot_count=len(spec.q_wcs),
                original_player_ids=spec.q_wcs,
                reserve_player_ids=spec.q_rwcs,
            ),
        )
    return field, main_wc, q_wc


def configure_draw_process(server, target: V13EventRef) -> None:
    with server.app.state.runtime.repository._session_factory.begin() as session:
        TournamentDrawProcessAuthorityStore(session).configure(
            run_id=target.run_id,
            branch_id=target.branch_id,
            event_id=target.event_id,
            command_id="cmd-process",
            main_process_window_count=3,
            qualification_process_window_count=3,
        )


def _resolve_node_side(source: str, slot_players: dict[int, str | None], winners: dict[str, str]) -> str:
    player = (
        slot_players[int(source.removeprefix("slot:"))]
        if source.startswith("slot:")
        else winners[source.removeprefix("winner:")]
    )
    assert player is not None
    return player


def _ensure_q_slot(session, draw: TournamentDrawAuthority, round_number: int, seen: set[int]) -> None:
    if round_number in seen:
        return
    seen.add(round_number)
    session.add(
        SimulationSlotModel(
            run_id=draw.run_id,
            branch_id=draw.branch_id,
            week_ordinal=2,
            slot_id=f"slot-q-{round_number}",
            slot_ordinal=round_number,
            plan_fingerprint=f"{round_number + 5000:064x}",
            slot_start_fingerprint=f"{round_number + 6000:064x}",
            status="completed",
            payload_json="{}",
            slot_start_checkpoint_json="{}",
            terminal_checkpoint_json="{}",
        )
    )


def install_completed_qualification_matches(
    server,
    monkeypatch,
    *,
    draw: TournamentDrawAuthority,
) -> tuple[str, ...]:
    """Persist completed Q match rows and bind canonical group loader for HTTP LL tests."""
    outcomes: dict[str, tuple[str, str]] = {}
    losers: list[str] = []
    with server.app.state.runtime.repository._session_factory.begin() as session:
        added_slots: set[int] = set()
        seq = 0
        for bracket in draw.qualification_brackets:
            slot_players = {slot.slot_index: slot.player_id for slot in bracket.slots}
            winners: dict[str, str] = {}
            for node in sorted(bracket.nodes, key=lambda item: (item.round_number, item.round_sequence)):
                _ensure_q_slot(session, draw, node.round_number, added_slots)
                p_top = _resolve_node_side(node.source_top, slot_players, winners)
                p_bot = _resolve_node_side(node.source_bottom, slot_players, winners)
                winners[node.node_id] = p_top
                outcomes[node.node_id] = (p_top, p_bot)
                losers.append(p_bot)
                seq += 1
                session.add(
                    SimulationEventGroupModel(
                        run_id=draw.run_id,
                        branch_id=draw.branch_id,
                        week_ordinal=2,
                        slot_id=f"slot-q-{node.round_number}",
                        group_id=f"group-q-{seq}",
                        command_fingerprint=f"{seq + 2000:064x}",
                        match_id=node.node_id,
                        match_input_fingerprint=f"{seq:064x}",
                        result_fingerprint=f"{seq + 1000:064x}",
                        payload_json="{}",
                    )
                )

    def _load_group(row):
        winner, loser = outcomes[row.match_id]
        return SimpleNamespace(
            authoritative_input=SimpleNamespace(event_id=draw.event_id),
            result=SimpleNamespace(
                match_id=row.match_id,
                player_a_id=winner,
                player_b_id=loser,
                winner_player_id=winner,
                loser_player_id=loser,
            ),
        )

    monkeypatch.setattr(AuthoritativeSlotMatchExecutor, "_load_group", staticmethod(_load_group))
    monkeypatch.setattr(lucky_loser_db, "load_authoritative_group", _load_group)
    return tuple(losers)
