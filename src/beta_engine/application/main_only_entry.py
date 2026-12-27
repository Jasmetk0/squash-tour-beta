"""A single entry window feeding an ordinary direct-only knockout.

Upstream owns valid submissions and the publication. No synthetic Q close,
Finals admission, automatic Wild Card or alternate replacement after the draw.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.application.native_entry_validation import field_applications
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority, TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority, TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule, plan_knockout_run_matches
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, OrdinaryKnockoutTemplate, project_ordinary_knockout_template,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority


class MainOnlyEntryPlan(FrozenInput):
    schema_version: Literal["direct-main-entry.v1"]
    edition: KnockoutTemplateEditionRef
    schedule: KnockoutRunSchedule
    open_week: RunWeekPosition
    close_week: RunWeekPosition
    publication: RunWeekPosition
    draw_week: RunWeekPosition
    decision_slots_per_week: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_clock(self) -> MainOnlyEntryPlan:
        weeks = (self.open_week, self.close_week, self.publication, self.draw_week)
        if self.schedule.qualification or any(w.calendar != self.schedule.calendar for w in weeks):
            raise ValueError("MAIN_ONLY_SCHEDULE")
        if not (self.open_week.ordinal <= self.close_week.ordinal < self.draw_week.ordinal
                < self.schedule.main[0].week.ordinal):
            raise ValueError("MAIN_ONLY_CHRONOLOGY")
        if self.publication.ordinal > self.close_week.ordinal:
            raise ValueError("MAIN_ONLY_LATE_PUBLICATION")
        return self


@dataclass(frozen=True)
class MainOnlyDraw:
    source_fingerprint: str
    initial: TournamentEntryField
    active: TournamentEntryField
    inputs: TournamentDrawInputAuthority
    draw: TournamentDrawAuthority
    match_plan_fingerprint: str


def _validated_submissions(plan, submissions):
    rows = []
    for raw in submissions:
        app = TournamentApplicationSubmissionAuthority.model_validate_json(raw.model_dump_json())
        week = app.submission_week
        if (app.entry_window != "main" or not isinstance(week, RunWeekPosition)
                or week.calendar != plan.schedule.calendar
                or not plan.open_week.ordinal <= week.ordinal <= plan.close_week.ordinal
                or app.decision_slot_ordinal > plan.decision_slots_per_week):
            raise ValueError("MAIN_ONLY_APPLICATION_WINDOW")
        rows.append(app)
    return tuple(sorted(rows, key=lambda row: row.application_id))


def _direct_capacity(plan, template):
    projection = project_ordinary_knockout_template(template=template, edition=plan.edition)
    capacity = projection.initial_entry_capacity
    # BYEs occupy physical slots. Every real entrant must have a direct seat.
    if projection.blockers or capacity is None or capacity.direct_main_slots != projection.template.main_entrants:
        raise ValueError("MAIN_ONLY_DIRECT_FIELD_REQUIRED")
    plan.schedule.validate_capacities(main_capacity=capacity.main_draw_size, qualification_capacities=())
    return capacity


def _field(plan, template, ranking, applications, withdrawals):
    capacity = _direct_capacity(plan, template)
    initial = TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=applications, capacity=capacity,
    )
    active = TournamentEntryFieldResolver.repair_pre_draw(
        authority=ranking, applications=applications, previous=initial,
        withdrawn_player_ids=withdrawals,
    )
    if len(active.direct_main_player_ids) != capacity.direct_main_slots:
        raise ValueError("MAIN_ONLY_INSUFFICIENT_ENTRANTS")
    return initial, active


def build_main_only_draw(
    *, plan: MainOnlyEntryPlan, template: OrdinaryKnockoutTemplate,
    ranking: TournamentRankingSnapshotAuthority, submissions, withdrawals=(),
    command_id: str, draw_seed: int,
) -> MainOnlyDraw:
    plan = MainOnlyEntryPlan.model_validate_json(plan.model_dump_json())
    ranking = TournamentRankingSnapshotAuthority.model_validate_json(ranking.model_dump_json())
    if ranking.event_id != plan.edition.edition_id or ranking.ranking_week != plan.publication:
        raise ValueError("MAIN_ONLY_PUBLICATION")
    rows = _validated_submissions(plan, submissions)
    initial, active = _field(plan, template, ranking, field_applications(rows), withdrawals)
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=active, field_sequence=1 if active == initial else 2,
        command_id=command_id, draw_seed=draw_seed, main_seed_count=None,
        qualification_seed_count=None, schema_version="tournament_draw_input_authority.v2",
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id=command_id)
    matches = plan_knockout_run_matches(draw=draw, schedule=plan.schedule)
    source = canonical_hash(dict(plan=plan.model_dump(mode="json"), ranking=ranking.fingerprint,
                                 submissions=[row.fingerprint for row in rows], field=active.fingerprint))
    return MainOnlyDraw(source, initial, active, inputs, draw, matches["fingerprint"])
