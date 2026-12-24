"""Reviewed FAX v0.3 Finals through existing Race, Entry and group authorities.

Pure component boundary: not a published Race, installed Tour source, Saved
Draw or ranking write. The caller must authenticate all Run-owned inputs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from beta_engine.application.fax_reference_v03_round_plan import (
    FaxV03FinalsReservation,
    FaxV03PlayDay,
    build_fax_v03_round_plan,
)
from beta_engine.application.finals_participant_selection import (
    WorldTourFinalsParticipantSelectionConfigurationCommand,
    resolve_world_tour_finals_direct_entry_winners,
)
from beta_engine.application.finals_race_authority import WorldTourFinalsRaceConfigurationCommand
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsParticipantSelectionSnapshot,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceSnapshot,
    select_world_tour_finals_participants,
)
from beta_engine.domain.matches.models import MatchResult, MatchTerminationReason
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.rankings.tournament_source import OwnedTournamentRankingSource
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_groups import NativeGroupConfiguration, NativeGroupDraw
from beta_engine.domain.tournaments.entry_field import TournamentEntryField, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.format_authority import (
    TournamentFormatAuthority,
    TournamentGroupCrossingMatch,
    TournamentGroupCrossingSource,
    TournamentGroupFormatConfiguration,
    TournamentGroupRulesPolicy,
    TournamentGroupSeedPlacement,
)
from beta_engine.domain.tournaments.group_match_schedule_authority import TournamentGroupMatchScheduleBuilder
from beta_engine.domain.tournaments.group_standings_authority import (
    TournamentGroupStandingsAuthority,
    TournamentGroupStandingsBuilder,
    TournamentGroupTieResolutionDecision,
)
from beta_engine.domain.tournaments.hybrid_knockout_bracket_authority import (
    TournamentHybridKnockoutBracketAuthority,
    TournamentHybridKnockoutBracketBuilder,
)
from beta_engine.domain.tournaments.hybrid_knockout_entrants_authority import TournamentHybridKnockoutEntrantsBuilder
from beta_engine.domain.tournaments.hybrid_ranking_policy_authority import (
    TournamentHybridRankingPolicyAuthority,
    hybrid_phase_point_components,
)
from beta_engine.domain.tournaments.point_award_authority import TournamentPhasePointComponent
from beta_engine.domain.tournaments.topology_authority import TournamentTopologyAuthorityBuilder
from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverResult

_CATEGORIES = {
    "B": "BRONZE", "S": "SILVER", "G": "GOLD", "P": "PLATINUM",
    "E": "EMERALD", "D": "DIAMOND", "WC": "WORLD_CHAMPIONSHIP",
}


@dataclass(frozen=True, slots=True)
class FaxV03FinalsMatchPosition:
    match_id: str
    day: FaxV03PlayDay
    best_of: int


@dataclass(frozen=True, slots=True)
class FaxV03FinalsPlan:
    design_fingerprint: str
    reservation: FaxV03FinalsReservation
    cutoff_week: RankingWeek
    best_n: int
    eligible_categories: tuple[str, ...]
    # Exact Edition and its terminal season week; no Finals in the Race.
    ordinary_terminal_weeks: tuple[tuple[str, int], ...]
    direct_entry_event_ids: tuple[str, ...]
    participant_capacity: int
    group_count: int
    group_size: int
    seed_slots_per_group: int
    advance_per_group: int
    group_best_of: int
    knockout_best_of: int
    crossings: tuple[TournamentGroupCrossingMatch, ...]
    group_win_points: int
    knockout_points: tuple[tuple[str, int], ...]

    def race_command(self, *, run_id: str, branch_id: str, command_id: str):
        return WorldTourFinalsRaceConfigurationCommand(
            run_id=run_id, branch_id=branch_id, command_id=command_id,
            target_season_index=self.cutoff_week.season_index,
            finals_event_id=self.reservation.event_id, best_n=self.best_n,
            eligible_categories=self.eligible_categories, cutoff_week=self.cutoff_week,
        )

    def selection_command(self, *, run_id: str, branch_id: str, command_id: str):
        return WorldTourFinalsParticipantSelectionConfigurationCommand(
            run_id=run_id, branch_id=branch_id, command_id=command_id,
            target_season_index=self.cutoff_week.season_index,
            direct_entry_event_ids=self.direct_entry_event_ids,
        )

    def select_initial_field(
        self, *, configuration: WorldTourFinalsRaceConfiguration,
        race: WorldTourFinalsRaceSnapshot, sources: tuple[OwnedTournamentRankingSource, ...],
        command_id: str,
    ) -> WorldTourFinalsParticipantSelectionSnapshot:
        """Reuse the canonical direct-champion and Race selection authorities."""
        expected = self.race_command(
            run_id=configuration.run_id, branch_id=configuration.branch_id,
            command_id=configuration.adopted_by_command_id,
        )
        if (
            configuration.target_season_index, configuration.finals_event_id,
            configuration.best_n, configuration.eligible_categories, configuration.cutoff_week,
        ) != (
            expected.target_season_index, expected.finals_event_id,
            expected.best_n, expected.eligible_categories, expected.cutoff_week,
        ):
            raise ValueError("Finals Race configuration differs from reviewed FAX reference")
        if (
            race.run_id, race.branch_id, race.target_season_index, race.cutoff_week,
            race.cutoff_official_ranking_fingerprint, race.eligibility_fingerprint,
            race.best_n, race.policy_id,
        ) != (
            configuration.run_id, configuration.branch_id, configuration.target_season_index,
            configuration.cutoff_week, configuration.cutoff_official_ranking_fingerprint,
            configuration.eligibility_fingerprint, configuration.best_n, configuration.policy_id,
        ):
            raise ValueError("Finals Race snapshot differs from its frozen configuration")
        terminal = dict(self.ordinary_terminal_weeks)
        for row in race.rows:
            for result in row.counted_results:
                if (
                    terminal.get(result.event_id) != result.completed_week.week
                    or result.completed_week.season_index != race.target_season_index
                    or result.completed_week.ordinal >= self.cutoff_week.ordinal
                ):
                    raise ValueError("Finals Race counted result is outside reviewed pre-Finals chronology")
        selection_configuration = WorldTourFinalsParticipantSelectionConfiguration(
            run_id=race.run_id, branch_id=race.branch_id, target_season_index=race.target_season_index,
            finals_event_id=self.reservation.event_id, participant_capacity=self.participant_capacity,
            direct_entry_event_ids=self.direct_entry_event_ids,
            race_snapshot_fingerprint=race.fingerprint,
            calendar_content_fingerprint=configuration.calendar_content_fingerprint,
            adopted_by_command_id=command_id,
        )
        # The general resolver checks scope, canonical result identity and publication cutoff.
        for source in sources:
            binding = source.binding
            if binding.event_id in self.direct_entry_event_ids and (
                binding.completed_week.week != terminal[binding.event_id]
                or binding.first_publication_week is None
                or binding.first_publication_week.ordinal != binding.completed_week.ordinal + 1
            ):
                raise ValueError("Finals direct-entry result differs from reviewed terminal/publication week")
        winners = resolve_world_tour_finals_direct_entry_winners(
            configuration=selection_configuration, race_snapshot=race, tournament_sources=sources,
        )
        return select_world_tour_finals_participants(
            configuration=selection_configuration, race_snapshot=race, direct_entry_winners=winners,
        )

    def prepare_initial_draw(
        self, *, selection: WorldTourFinalsParticipantSelectionSnapshot,
        rules: TournamentGroupRulesPolicy, seed_placements: tuple[TournamentGroupSeedPlacement, ...],
        command_id: str, topology_seed: int,
    ) -> FaxV03InitialFinals:
        """Explicit seed placements are required; never invent a seed-layer policy."""
        if (
            selection.finals_event_id != self.reservation.event_id
            or selection.target_season_index != self.cutoff_week.season_index
            or selection.participant_capacity != self.participant_capacity
            or selection.direct_entry_winner_event_ids != self.direct_entry_event_ids
            or (selection.run_id, selection.branch_id) != (rules.run_id, rules.branch_id)
            or rules.effective_from_season_index > selection.target_season_index
        ):
            raise ValueError("Finals selection or group rules differ from reviewed reference scope")
        field = TournamentEntryFieldResolver.build_from_finals_participant_selection(selection=selection)
        groups = TournamentGroupFormatConfiguration(
            group_count=self.group_count, group_size=self.group_size,
            seeded_slots_per_group=self.seed_slots_per_group, group_seed_placements=seed_placements,
            match_best_of=self.group_best_of,
            rules_source_kind="season_policy" if rules.default_match_best_of == self.group_best_of else "edition_override",
            group_rules_policy_fingerprint=rules.fingerprint,
            group_rules_effective_from_season_index=rules.effective_from_season_index,
            advancing_per_group=self.advance_per_group, knockout_crossings=self.crossings,
        )
        config = NativeGroupConfiguration(
            format_kind="groups_knockout", rules=rules, groups=groups,
            knockout_best_of=self.knockout_best_of, played_group_win_points=self.group_win_points,
        )
        fmt = TournamentFormatAuthority(
            run_id=selection.run_id, branch_id=selection.branch_id,
            event_id=selection.finals_event_id, target_season_index=selection.target_season_index,
            configured_by_command_id=command_id, entry_field_fingerprint=field.fingerprint,
            format_kind=config.format_kind, group_configuration=config.groups,
        )
        topology = TournamentTopologyAuthorityBuilder.build_groups(
            format_authority=fmt, entry_field=field,
            participant_order_player_ids=field.seed_order_player_ids,
            command_id=command_id, topology_seed=topology_seed,
        )
        schedule = TournamentGroupMatchScheduleBuilder.build(
            format_authority=fmt, topology_authority=topology, command_id=command_id,
        )
        if (
            schedule.match_day_count != len(self.reservation.group_rounds)
            or len(schedule.matches) != self.reservation.group_match_count
        ):
            raise ValueError("Finals group schedule differs from reviewed day geometry")
        policy = TournamentHybridRankingPolicyAuthority(
            run_id=selection.run_id, branch_id=selection.branch_id, event_id=selection.finals_event_id,
            configured_by_command_id=command_id, played_group_win_points=self.group_win_points,
            knockout_stage_points=self.knockout_points,
        )
        return FaxV03InitialFinals(
            reservation=self.reservation, selection=selection, field=field,
            config=config, draw=NativeGroupDraw(format=fmt, topology=topology, schedule=schedule),
            ranking_policy=policy,
        )


@dataclass(frozen=True, slots=True)
class FaxV03FinalsAdvancement:
    standings: TournamentGroupStandingsAuthority
    bracket: TournamentHybridKnockoutBracketAuthority
    positions: tuple[FaxV03FinalsMatchPosition, ...]


@dataclass(frozen=True, slots=True)
class FaxV03InitialFinals:
    reservation: FaxV03FinalsReservation
    selection: WorldTourFinalsParticipantSelectionSnapshot
    field: TournamentEntryField
    config: NativeGroupConfiguration
    draw: NativeGroupDraw
    ranking_policy: TournamentHybridRankingPolicyAuthority

    @property
    def group_positions(self) -> tuple[FaxV03FinalsMatchPosition, ...]:
        return tuple(FaxV03FinalsMatchPosition(
            match_id=m.match_id, day=self.reservation.group_rounds[m.match_day_ordinal - 1],
            best_of=m.effective_match_format.format.best_of,
        ) for m in self.draw.schedule.matches)

    def advance_from_group_results(
        self, *, results: tuple[MatchResult | TournamentWalkoverResult, ...],
        command_id: str, admin_decisions: tuple[TournamentGroupTieResolutionDecision, ...] = (),
    ) -> FaxV03FinalsAdvancement:
        """Use shared standings (including decided RET/W/O and explicit tie cases)."""
        by_id = {r.match_id: r for r in results}
        if len(by_id) != len(results) or set(by_id) != {m.match_id for m in self.draw.schedule.matches}:
            raise ValueError("Finals requires exactly one result per frozen group match")
        for result in results:
            if isinstance(result, MatchResult) and (
                result.games_to != 11 or result.win_by != 2
                or (result.termination_reason == MatchTerminationReason.COMPLETED
                    and (result.rally_log is None or not result.rally_log.events))
            ):
                raise ValueError("Finals group result requires its reviewed format and genuine played evidence")
        receipts = tuple(TournamentGroupStandingsBuilder.receipt_from_result(
            scheduled_match=m, result=by_id[m.match_id],
            result_fingerprint=canonical_hash(by_id[m.match_id].model_dump(mode="json")),
            retirement_policy=True,
        ) for m in self.draw.schedule.matches)
        standings = TournamentGroupStandingsBuilder.build(
            schedule=self.draw.schedule, receipts=receipts, command_id=command_id,
            admin_tie_resolutions=admin_decisions, schema_version="tournament_group_standings_authority.v3",
        )
        return self._advancement(standings, command_id)

    def _advancement(self, standings, command_id):
        if standings.group_match_schedule_fingerprint != self.draw.schedule.fingerprint:
            raise ValueError("Finals standings differ from the exact frozen group schedule")
        entrants = TournamentHybridKnockoutEntrantsBuilder.build(
            topology=self.draw.topology, standings=standings, command_id=command_id,
        )
        bracket = TournamentHybridKnockoutBracketBuilder.build(entrants=entrants, command_id=command_id)
        if bracket.round_count != 2 or len(bracket.matches) != self.reservation.knockout_match_count:
            raise ValueError("Finals bracket differs from reviewed knockout geometry")
        positions = tuple(FaxV03FinalsMatchPosition(
            match_id=m.match_id, day=self.reservation.semifinals if m.round_number == 1 else self.reservation.final,
            best_of=self.config.knockout_best_of,
        ) for m in bracket.matches)
        return FaxV03FinalsAdvancement(standings=standings, bracket=bracket, positions=positions)

    def preview_normal_point_components(
        self, *, advancement: FaxV03FinalsAdvancement, knockout_results: tuple[MatchResult, ...],
    ) -> tuple[tuple[str, tuple[TournamentPhasePointComponent, ...]], ...]:
        """Only fully completed normal matches; no provisional abnormal ranking award.

        The shared hybrid composition owns numeric awards. This preview creates no
        Official Ranking result and cannot be used to modify the frozen Race.
        """
        if self._advancement(advancement.standings, advancement.bracket.generated_by_command_id) != advancement:
            raise ValueError("Finals advancement differs from shared frozen bracket")
        if any(r.result_kind != "played" for r in advancement.standings.source_results):
            raise ValueError("Finals abnormal group ranking reward remains unresolved")
        by_id = {r.match_id: r for r in knockout_results}
        bracket = advancement.bracket
        if len(by_id) != len(knockout_results) or set(by_id) != {m.match_id for m in bracket.matches}:
            raise ValueError("Finals requires exactly one result per frozen knockout match")
        stages = {}
        for match in bracket.matches:
            result = by_id[match.match_id]
            players = {
                source.removeprefix("player:") if source.startswith("player:") else
                by_id[source.removeprefix("winner:")].winner_player_id
                for source in match.participant_sources
            }
            if (
                result.termination_reason != MatchTerminationReason.COMPLETED
                or result.best_of != self.config.knockout_best_of
                or result.games_to != 11 or result.win_by != 2
                or result.rally_log is None or not result.rally_log.events
                or {result.winner_player_id, result.loser_player_id} != players
            ):
                raise ValueError("Finals knockout result differs from normal frozen match")
            stages[result.loser_player_id] = "semifinal" if match.round_number == 1 else "finalist"
        stages[by_id[bracket.terminal_match_id].winner_player_id] = "champion"
        return tuple((player.player_id, hybrid_phase_point_components(
            policy=self.ranking_policy,
            played_group_wins=sum(r.winner_player_id == player.player_id for r in advancement.standings.source_results),
            knockout_reached_stage=stages.get(player.player_id),
        )) for player in self.selection.participants)


def build_fax_v03_finals_plan(
    *, design: dict[str, Any], calendar: RunCalendar, target_season_index: int,
) -> FaxV03FinalsPlan:
    rounds = build_fax_v03_round_plan(design=design, calendar=calendar, target_season_index=target_season_index)
    source = design["finals"]
    race = source["race"]
    cutoff = RankingWeek(season_index=target_season_index, week=race["cutoff_season_week"])
    if cutoff.week != rounds.finals.group_rounds[0].position.week.week:
        raise ValueError("Finals Race cutoff must be the publication before the first group day")
    terminal = tuple((f"FAX-V03-{row['id']}", (row["main_round_days"][-1] - 1) // 7 + 1) for row in design["editions"])
    direct = tuple(sorted(f"FAX-V03-{event_id}" for event_id in race["direct_winner_editions"]))
    if any(dict(terminal)[event_id] >= cutoff.week for event_id in direct):
        raise ValueError("Finals direct-entry source must finish before Race cutoff")
    def crossing(value: str):
        return TournamentGroupCrossingSource(group_index=ord(value[0]) - ord("A") + 1, finishing_position=int(value[1:]))
    return FaxV03FinalsPlan(
        design_fingerprint=rounds.design_fingerprint, reservation=rounds.finals, cutoff_week=cutoff,
        best_n=race["best_n"], eligible_categories=tuple(sorted({_CATEGORIES[row["category_code"]] for row in design["editions"]})),
        ordinary_terminal_weeks=terminal, direct_entry_event_ids=direct,
        participant_capacity=source["main_draw_size"], group_count=source["group_count"],
        group_size=source["players_per_group"], seed_slots_per_group=source["seeds_per_group"],
        advance_per_group=source["advance_per_group"],
        group_best_of=int(source["group_match_format"][2:]), knockout_best_of=int(source["knockout_match_format"][2:]),
        crossings=tuple(TournamentGroupCrossingMatch(
            match_index=i, top=crossing(pair.split("-")[0]), bottom=crossing(pair.split("-")[1]),
        ) for i, pair in enumerate(source["semifinal_crossing"], 1)),
        group_win_points=source["group_win_ranking_points"],
        knockout_points=tuple(sorted((stage, points) for stage, points in source["terminal_ranking_points"].items() if stage != "group_exit")),
    )
