"""Package-owned, not-yet-playable Finals reservation on the native slot axis.

This version freezes a same-week groups/knockout edition, its Race policy
and its exact schedule. It does not publish a Race or authorize a Draw.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_groups import (
    NativeGroupConfiguration, NativeGroupSlotSchedule,
)
from beta_engine.domain.tournaments.calendar_tour import CalendarTourEdition
from beta_engine.domain.tournaments.format_authority import (
    TournamentGroupCrossingMatch, TournamentGroupFormatConfiguration,
    TournamentGroupRulesPolicy, TournamentGroupSeedPlacement,
)

KIND = "native_finals_reservation.v1"
BLOCKER = "native_finals_race_admission_required"
CHRONOLOGICAL_ORDER = "terminal_week_then_edition_id.v1"


class NativeFinalsReservation(FrozenInput):
    schema_version: Literal["native_finals_reservation.v1"] = KIND
    edition_id: str = Field(min_length=3, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    announcement_week: RunWeekPosition
    week: RunWeekPosition
    cutoff_week: RunWeekPosition
    best_n: StrictInt = Field(ge=1)
    eligible_categories: tuple[str, ...] = Field(min_length=1)
    direct_entry_event_ids: tuple[str, ...] = ()
    group_count: StrictInt = Field(ge=1, le=64)
    group_size: StrictInt = Field(ge=2, le=128)
    seed_slots_per_group: StrictInt = Field(ge=0, le=128)
    seed_placements: tuple[TournamentGroupSeedPlacement, ...]
    advancing_per_group: StrictInt = Field(ge=1, le=128)
    crossings: tuple[TournamentGroupCrossingMatch, ...]
    group_best_of: Literal[3, 5]
    group_rules_default_best_of: Literal[3, 5]
    knockout_best_of: Literal[3, 5]
    group_win_points: StrictInt = Field(ge=0, le=1000000)
    knockout_points: dict[str, StrictInt]
    validity_weeks: StrictInt = Field(ge=1)
    slot_schedule: NativeGroupSlotSchedule
    simulation_seed: StrictInt = Field(ge=0, le=2**63 - 1)
    topology_seed: StrictInt = Field(ge=0, le=2**63 - 1)
    # Opt-in only: omission preserves every existing package/replay identity.
    portfolio_order_policy: Literal["terminal_week_then_edition_id.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    @property
    def participant_capacity(self):
        return self.group_count * self.group_size

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @model_validator(mode="after")
    def validate_reservation(self):
        if (
            self.announcement_week.calendar != self.week.calendar
            or self.cutoff_week.calendar != self.week.calendar
            or self.cutoff_week.season_index != self.week.season_index
            or not 0 < self.announcement_week.ordinal < self.cutoff_week.ordinal <= self.week.ordinal
            or self.week.week >= self.week.calendar.weeks_per_year
        ):
            raise ValueError("Finals reservation requires prior announcement, same-season cutoff and a publication week")
        if (
            self.eligible_categories != tuple(sorted(set(self.eligible_categories)))
            or any(not item or item != item.strip() for item in self.eligible_categories)
            or self.direct_entry_event_ids != tuple(sorted(set(self.direct_entry_event_ids)))
            or any(not item or item != item.strip() for item in self.direct_entry_event_ids)
            or self.edition_id in self.direct_entry_event_ids
            or len(self.direct_entry_event_ids) >= self.participant_capacity
        ):
            raise ValueError("Finals reservation needs canonical Race categories and direct entry sources, leaving a Race place")
        # Validate the existing group/KO/point/slot geometry now, using only
        # temporary validation identities. Real scheduling supplies actual owners.
        self.planned_edition(run_id="reservation-validation", branch_id="reservation-validation",
                             command_id="reservation-validation")
        return self

    def planned_edition(self, *, run_id, branch_id, command_id):
        rules = TournamentGroupRulesPolicy(
            run_id=run_id, branch_id=branch_id,
            effective_from_season_index=self.week.season_index,
            default_match_best_of=self.group_rules_default_best_of,
            adopted_by_command_id=command_id,
        )
        groups = TournamentGroupFormatConfiguration(
            group_count=self.group_count, group_size=self.group_size,
            seeded_slots_per_group=self.seed_slots_per_group, group_seed_placements=self.seed_placements,
            match_best_of=self.group_best_of,
            rules_source_kind="season_policy" if self.group_best_of == self.group_rules_default_best_of else "edition_override",
            group_rules_policy_fingerprint=rules.fingerprint,
            group_rules_effective_from_season_index=rules.effective_from_season_index,
            advancing_per_group=self.advancing_per_group, knockout_crossings=self.crossings,
        )
        return CalendarTourEdition(
            schema_version="calendar_tournament_edition.v3", edition_id=self.edition_id,
            name=self.name, week=self.week, announcement_week=self.announcement_week,
            start_slot=self.slot_schedule.group_slots[0], simulation_seed=self.simulation_seed,
            main_entrant_count=self.participant_capacity, ranked=True,
            point_table=self.knockout_points, validity_weeks=self.validity_weeks,
            group_configuration=NativeGroupConfiguration(
                format_kind="groups_knockout", rules=rules, groups=groups,
                knockout_best_of=self.knockout_best_of, played_group_win_points=self.group_win_points,
            ),
            group_slot_schedule=self.slot_schedule,
        )

    def validate_portfolio(self, editions):
        if any(source.edition_id == self.edition_id for source in editions):
            raise ValueError("Finals reservation cannot reuse an ordinary Edition identity")
        if self.week.calendar != editions[0].week.calendar:
            raise ValueError("Finals reservation has a foreign Run calendar")
        eligible = {
            source.edition_id: source.source_event().category
            for source in editions
            if (source.week.season_index == self.week.season_index
                and source.week.ordinal < self.cutoff_week.ordinal)
        }
        if not set(self.eligible_categories).issubset(eligible.values()):
            raise ValueError("Finals Race categories need an owned pre-cutoff ordinary Edition")
        if any(eligible.get(eid) not in self.eligible_categories for eid in self.direct_entry_event_ids):
            raise ValueError("Finals direct entry source must be owned, eligible and completed before cutoff")
