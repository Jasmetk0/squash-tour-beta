"""FAX v0.3 design adapter to the shared cross-week canonical round schedule.

A physical design day is not an engine slot duration or a Health-rest unit.
Dense slot ordinals are shared by all Editions on each active day of a week.
No Entry, actual Draw, result, public event or Saved state is created here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from beta_engine.application.fax_reference_v03_entry_plan import FAX_V03_DESIGN_FINGERPRINT
from beta_engine.domain.calendar.run_calendar import CALENDAR_SCHEMA_VERSION, RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    FaxMainBracketGeometry,
    FaxQualificationSectionGeometry,
    build_knockout_bracket_parts,
)
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRoundPosition,
    KnockoutRunSchedule,
    plan_knockout_run_matches,
)

SLOT_POLICY = "fax_v03_dense_active_days_per_week.v1"


@dataclass(frozen=True, slots=True)
class FaxV03PlayDay:
    season_day: int
    position: KnockoutRoundPosition

    @property
    def day_of_week(self) -> int:
        return (self.season_day - 1) % 7 + 1


@dataclass(frozen=True, slots=True)
class FaxV03KnockoutSchedule:
    event_id: str
    main: FaxMainBracketGeometry
    qualification: tuple[FaxQualificationSectionGeometry, ...]
    schedule: KnockoutRunSchedule

    @property
    def potential_matches(self) -> int:
        return self.main.actual_match_count_if_fully_played + sum(
            section.actual_match_count_if_fully_played for section in self.qualification
        )

    def project_reviewed_draw_geometry(self, draw: TournamentDrawAuthority) -> dict[str, Any]:
        """Bind an externally authenticated, fully filled initial Draw's geometry.

        This deliberately rejects replacements/extra BYEs rather than silently
        revising the initial reference. The caller still owns Saved authentication,
        eligibility, Q Wild Cards, ranking policy and activation. This does not
        assert that arbitrary Draw provenance is authentic.
        """
        main = draw.main
        q = draw.qualification_brackets
        if (
            draw.event_id != self.event_id
            or draw.schema_version != "tournament_draw_authority.v2"
            or main.bracket_size != self.main.bracket_capacity
            or main.nodes != self.main.nodes
            or len(main.bye_slot_indexes) != self.main.unplaced_byes
            or tuple(sorted(x for x, _ in main.qualifier_placeholder_slots))
            != tuple(sorted(self.main.qualifier_placeholder_ids))
            or len([s for s in main.slots if s.entrant_kind == "player"])
            != self.main.direct_main_slots + self.main.wild_card_slots
            or len([s for s in main.slots if s.entry_status == "wild_card"])
            != self.main.wild_card_slots
            or main.lucky_loser_placeholder_slots
            or len(q) != len(self.qualification)
        ):
            raise ValueError(f"{self.event_id}: Draw differs from initial reference geometry")
        for bracket, section in zip(q, self.qualification, strict=True):
            if (
                bracket.section_id != section.section_id
                or bracket.bracket_size != section.bracket_capacity
                or bracket.nodes != section.nodes
                or len(bracket.bye_slot_indexes) != section.unplaced_byes
                or sum(s.entrant_kind == "player" for s in bracket.slots)
                != section.source_entrant_count
            ):
                raise ValueError(f"{self.event_id}: Qualification differs from reference geometry")
        projection = plan_knockout_run_matches(draw=draw, schedule=self.schedule)
        if len(projection["matches"]) != self.potential_matches:
            raise ValueError(f"{self.event_id}: executable match count differs from reference")
        return projection


@dataclass(frozen=True, slots=True)
class FaxV03FinalsReservation:
    event_id: str
    group_rounds: tuple[FaxV03PlayDay, ...]
    semifinals: FaxV03PlayDay
    final: FaxV03PlayDay
    group_match_count: int
    knockout_match_count: int


@dataclass(frozen=True, slots=True)
class FaxV03RoundPlan:
    design_fingerprint: str
    slot_policy: str
    days: tuple[FaxV03PlayDay, ...]
    ordinary: tuple[FaxV03KnockoutSchedule, ...]
    finals: FaxV03FinalsReservation

    @property
    def potential_matches(self) -> int:
        return sum(item.potential_matches for item in self.ordinary) + (
            self.finals.group_match_count + self.finals.knockout_match_count
        )


def build_fax_v03_round_plan(
    *, design: dict[str, Any], calendar: RunCalendar, target_season_index: int,
) -> FaxV03RoundPlan:
    """Map all 76 reviewed Editions without installing a runtime source.

    Exact days, including gaps and Finals days, share one global day->slot
    mapping. A dense slot number is local to the week, not a calendar day.
    The canonical schedule already owns chronological and capacity validation.
    """
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("Unreviewed FAX v0.3 design fingerprint")
    if (
        calendar.schema_version != CALENDAR_SCHEMA_VERSION
        or calendar.weeks_per_year != design["calendar"]["weeks_per_season"]
        or calendar.season_start_year_week != design["calendar"]["season_start_year_week"]
    ):
        raise ValueError("FAX v0.3 requires an explicit W61/O37 Run calendar")
    calendar.season_to_calendar(target_season_index, 1)
    finals = design["finals"]
    active_days = sorted({
        *(day for row in design["editions"] for day in (
            *row["qualification_round_days"], *row["main_round_days"]
        )),
        *finals["group_round_days"], finals["semifinal_day"], finals["final_day"],
    })
    by_day: dict[int, FaxV03PlayDay] = {}
    slots_per_week: dict[int, int] = {}
    for day in active_days:
        week = (day - 1) // 7 + 1
        slots_per_week[week] = slots_per_week.get(week, 0) + 1
        by_day[day] = FaxV03PlayDay(
            season_day=day,
            position=KnockoutRoundPosition(
                week=RunWeekPosition(calendar=calendar, season_index=target_season_index, week=week),
                slot=slots_per_week[week],
            ),
        )

    ordinary = []
    for row in design["editions"]:
        event_id = f"FAX-V03-{row['id']}"
        main, q = build_knockout_bracket_parts(
            event_id=event_id, main_entrants=row["main_draw_size"],
            qualification_entrants=row["qualification_draw_size"],
            qualifier_spots=row["qualifier_spots"], wild_cards=row["main_wild_cards"],
            byes=row["main_byes"],
        )
        schedule = KnockoutRunSchedule(
            calendar=calendar,
            qualification=tuple(by_day[d].position for d in row["qualification_round_days"]),
            main=tuple(by_day[d].position for d in row["main_round_days"]),
        )
        schedule.validate_capacities(
            main_capacity=main.bracket_capacity,
            qualification_capacities=tuple(section.bracket_capacity for section in q),
        )
        item = FaxV03KnockoutSchedule(event_id, main, q, schedule)
        if (
            main.direct_main_slots != row["main_direct_slots"]
            or main.actual_match_count_if_fully_played != row["main_match_count"]
            or sum(section.actual_match_count_if_fully_played for section in q)
            != row["qualification_match_count"]
        ):
            raise ValueError(f"{event_id}: canonical geometry differs from reviewed source")
        ordinary.append(item)

    return FaxV03RoundPlan(
        design_fingerprint=FAX_V03_DESIGN_FINGERPRINT,
        slot_policy=SLOT_POLICY,
        days=tuple(by_day.values()),
        ordinary=tuple(ordinary),
        finals=FaxV03FinalsReservation(
            event_id=f"FAX-V03-{finals['id']}",
            group_rounds=tuple(by_day[d] for d in finals["group_round_days"]),
            semifinals=by_day[finals["semifinal_day"]],
            final=by_day[finals["final_day"]],
            group_match_count=finals["group_match_count"],
            knockout_match_count=finals["knockout_match_count"],
        ),
    )
