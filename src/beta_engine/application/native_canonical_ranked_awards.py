"""Derive Ranked point evidence from accepted native FAX Q/Main records."""

from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from beta_engine.application.canonical_tournament_points import (
    build_knockout_player_point_awards,
    build_tournament_point_award_authority,
)
from beta_engine.application.season_point_awards_service import (
    FrozenPointAwardAuthority,
)
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.models import MatchResult, MatchTerminationReason
from beta_engine.domain.players.calendar_continuation_match import (
    CalendarContinuationMatch,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.canonical_records import dumped_hash
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    CanonicalKnockoutFeederPlan,
)
from beta_engine.domain.tournaments.configured_qmain import (
    CONFIGURED_SOURCES, CROSS_SOURCE_SCHEMA, configured_ranked_publication_week, cross_week_source_schedule,
)
from beta_engine.domain.tournaments.knockout_run_schedule import plan_knockout_run_matches
from beta_engine.domain.tournaments.native_canonical_knockout import (
    native_progress,
    saved_ranked_point_table,
)
from beta_engine.domain.tournaments.point_award_authority import (
    TournamentPointAwardAuthority,
)
from beta_engine.domain.tournaments.result_authority import (
    KnockoutResultFacts,
    TournamentMatchResultAuthority,
    TournamentResultAuthority,
    assemble_knockout_result_facts,
    assemble_knockout_tournament_result,
)


@dataclass(frozen=True, slots=True)
class NativeCanonicalRankedAwards:
    result: TournamentResultAuthority
    awards: TournamentPointAwardAuthority


def _scoreline(result: MatchResult) -> str:
    parts = [
        f"{game.winner_games}-{game.loser_games}"
        if game.winner_player_id == result.winner_player_id
        else f"{game.loser_games}-{game.winner_games}"
        for game in result.sets
    ]
    if result.termination_reason == MatchTerminationReason.RETIREMENT:
        parts.append("RET")
    if not parts:
        raise ValueError("Canonical played match has no game score")
    return " ".join(parts)


def _native_ranked_rows(plan, matches, *, configured):
    event = plan.source.source_event
    if event.ranking_status != "ranked":
        raise ValueError("Native canonical point projection requires a Ranked source")
    if configured and plan.source.schema_version == CROSS_SOURCE_SCHEMA:
        schedule = cross_week_source_schedule(event)
        weeks = {row["match_id"]: row["position"]["week"] for row in
                 plan_knockout_run_matches(draw=plan.source.draw, schedule=schedule)["matches"]}
        if schedule.calendar != plan.calendar or any(
            match.week.model_dump(mode="json") != weeks.get(match.match_id) for match in matches
        ):
            raise ValueError("Cross-week ranked points differ from the frozen source round weeks")
    elif (
        event.duration_in_season_weeks != 1
        or event.start_season_week != event.season_week
        or event.end_season_week != event.season_week
        or any(match.week.week != event.season_week for match in matches)
    ):
        raise ValueError(
            "Native canonical point projection requires exact same-week play"
        )
    if not configured and plan.calendar.weeks_per_year != 61:
        raise ValueError(
            "Canonical point authority requires its existing 61-week ranking clock"
        )

    synthetic = plan.source.schema_version == "native_synthetic_qmain_player_draw.v1"
    table = saved_ranked_point_table(event, synthetic=synthetic, configured=configured)

    progress = native_progress(plan, matches)
    if progress.champion_player_id is None or len(progress.accepted_match_ids) != len(
        plan.topology.plans
    ):
        raise ValueError(
            "Native canonical point projection requires every executable match completed"
        )

    accepted = {match.match_id: match for match in matches}
    terminal = accepted[plan.topology.terminal_group_id]
    if (event.calendar_year, event.year_week) != (
        terminal.week.calendar_position.calendar_year,
        terminal.week.calendar_position.year_week,
    ):
        raise ValueError(
            "Native canonical points cannot reinterpret the Saved source date"
        )

    draw = plan.effective_draw
    rows = _native_result_rows(draw, accepted, progress)
    return draw, rows, progress.source_plan_fingerprint, terminal.week, table


def _node_result(node_id, record, byes, plan_fingerprint, terminal_walkover):
    if terminal_walkover is not None and terminal_walkover.match_id == node_id:
        if record is not None or node_id in byes:
            raise ValueError("A walkover cannot replace a played match or a BYE")
        return (terminal_walkover.winner_player_id, terminal_walkover.withdrawn_player_id,
                terminal_walkover.result.scoreline, terminal_walkover.fingerprint)
    if record is not None:
        result = record.result
        return result.winner_player_id, result.loser_player_id, _scoreline(result), record.fingerprint
    winner = byes[node_id]
    fingerprint = canonical_hash({
        "schema_version": "native_canonical_bye_result.v1",
        "source_plan_fingerprint": plan_fingerprint,
        "match_id": node_id,
        "winner_player_id": winner,
    })
    return winner, None, "BYE", fingerprint


def _native_result_rows(draw, accepted, progress, *, terminal_walkover=None):
    """Reuse the original BYE and played records. A reviewed W/O has no match log."""
    byes = dict(progress.bye_advances)
    q_winners = dict(progress.qualification_winners)
    node_winners = {mid: m.result.winner_player_id for mid, m in accepted.items()}
    node_winners.update(byes)

    def _resolve_dynamic_bye(bracket, node):
        slots_by_idx = {slot.slot_index: slot for slot in bracket.slots}
        for source in (node.source_top, node.source_bottom):
            if source.startswith("slot:"):
                slot = slots_by_idx[int(source.removeprefix("slot:"))]
                if slot.entrant_kind == "player" and slot.player_id is not None:
                    return slot.player_id
                if slot.entrant_kind == "qualifier_placeholder" and slot.placeholder_id in q_winners:
                    return q_winners[slot.placeholder_id]
            elif source.startswith("winner:"):
                winner_id = node_winners.get(source.removeprefix("winner:"))
                if winner_id is not None:
                    return winner_id
        raise ValueError(f"Unresolved canonical BYE winner for {node.node_id}")

    rows = []
    for bracket in (*draw.qualification_brackets, draw.main):
        for node in sorted(bracket.nodes, key=lambda item: (item.round_number, item.round_sequence)):
            record = accepted.get(node.node_id)
            walkover = terminal_walkover is not None and terminal_walkover.match_id == node.node_id
            if record is None and not walkover and node.node_id not in byes:
                byes[node.node_id] = _resolve_dynamic_bye(bracket, node)
                node_winners[node.node_id] = byes[node.node_id]
            winner, loser, scoreline, result_fingerprint = _node_result(
                node.node_id, record, byes, progress.source_plan_fingerprint, terminal_walkover,
            )
            rows.append(
                TournamentMatchResultAuthority(
                    match_id=node.node_id,
                    draw_type=bracket.draw_type,
                    round_number=node.round_number,
                    bracket_position=node.round_sequence,
                    winner_player_id=winner,
                    loser_player_id=loser,
                    scoreline=scoreline,
                    result_fingerprint=result_fingerprint,
                )
            )

    return tuple(rows)


def prepare_native_canonical_ranked_awards(
    *,
    plan: CanonicalKnockoutFeederPlan,
    matches: tuple[CalendarContinuationMatch, ...],
) -> NativeCanonicalRankedAwards:
    """Project one completed Ranked Draw without saving or publishing anything.

    The caller supplies the authenticated Saved plan and accepted slot records;
    feeder validation cannot substitute for the owner's slot-ledger proof.
    """
    draw, rows, source, terminal, table = _native_ranked_rows(plan, matches, configured=False)
    week = RankingWeek(season_index=terminal.season_index, week=terminal.week)
    synthetic = plan.source.schema_version == "native_synthetic_qmain_player_draw.v1"
    result = assemble_knockout_tournament_result(
        run_id=draw.run_id,
        branch_id=draw.branch_id,
        week=week,
        draw=draw,
        matches=rows,
        native_feeder_plan_fingerprint=source,
    )
    awards = build_tournament_point_award_authority(
        result=result,
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked",
            point_distribution=table,
            point_distribution_source=(
                "saved_native_synthetic_qmain.ranking_points.v1"
                if synthetic
                else "saved_native_fax_draw.ranking_points.v1"
            ),
        ),
        seed=plan.source.draw_input.draw_seed,
    )
    return NativeCanonicalRankedAwards(result=result, awards=awards)


class ConfiguredNativeKnockoutResult(KnockoutResultFacts):
    """Versioned, derived result facts bound to the exact terminal Run week."""

    schema_version: Literal["configured_native_knockout_result.v1"] = "configured_native_knockout_result.v1"
    run_id: str
    branch_id: str
    event_id: str
    completed_week: RunWeekPosition
    source_plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @property
    def fingerprint(self):
        return dumped_hash(self)


def prepare_configured_native_ranked_awards(*, plan, matches):
    """Clock-free shared points rules over accepted slot records, not RankingWeek."""
    if plan.source.schema_version not in CONFIGURED_SOURCES:
        raise ValueError("Configured ranking requires its independently versioned neutral source")
    draw, rows, source, terminal, table = _native_ranked_rows(plan, matches, configured=True)
    _, awards = _configured_outcome(plan, draw, rows, source, terminal, table)
    return awards


def _configured_outcome(plan, draw, rows, source, terminal, table):
    configured_ranked_publication_week(terminal)
    facts = assemble_knockout_result_facts(draw=draw, matches=rows)
    result = ConfiguredNativeKnockoutResult(
        **facts.model_dump(), run_id=draw.run_id, branch_id=draw.branch_id, event_id=draw.event_id,
        completed_week=terminal, source_plan_fingerprint=source,
    )
    return result, build_knockout_player_point_awards(
        result=result,
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked", point_distribution=table,
            point_distribution_source="saved_native_configured_qmain.ranking_points.v1",
        ),
        seed=plan.source.draw_input.draw_seed,
    )
