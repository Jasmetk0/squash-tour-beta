"""Read-only composition of the three versioned ordinary edition components.

No source approval, package installation, sporting execution or Save authority.
The schedule witness must come from the authentic schedule owner at adoption.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate, EntryTimingTemplateProjection,
    project_entry_timing_template,
)
from beta_engine.domain.tournaments.knockout_award_template import (
    KnockoutAwardEditionRef, KnockoutAwardFormatShape, KnockoutAwardProjection,
    KnockoutAwardTemplate, project_knockout_award_template,
)
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, KnockoutTemplateProjection, OrdinaryKnockoutTemplate,
    project_ordinary_knockout_template,
)


class EditionScheduleWitness(FrozenInput):
    """Caller-supplied identity and position, not authenticated schedule data."""

    edition_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    schedule_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    first_play: RunWeekPosition


class ScheduledEditionInput(FrozenInput):
    """External event-to-plan lookup supplied by the existing schedule owner."""

    edition_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    schedule: KnockoutRunSchedule

    @property
    def witness(self) -> EditionScheduleWitness:
        first = (self.schedule.qualification or self.schedule.main)[0]
        return EditionScheduleWitness(
            edition_id=self.edition_id,
            schedule_fingerprint=self.schedule.fingerprint,
            first_play=first.week,
        )


class OrdinaryEditionTemplateBinding(FrozenInput):
    """Exact immutable selection; an edition binding is not owner approval."""

    schema_version: Literal["ordinary_edition_template_binding.v1"] = (
        "ordinary_edition_template_binding.v1"
    )
    format_ref: KnockoutTemplateEditionRef
    award_ref: KnockoutAwardEditionRef
    timing_ref: EntryTimingEditionRef
    schedule: EditionScheduleWitness

    @model_validator(mode="after")
    def validate_component_identity(self) -> OrdinaryEditionTemplateBinding:
        edition_ids = (
            self.format_ref.edition_id, self.award_ref.edition_id,
            self.timing_ref.edition_id, self.schedule.edition_id,
        )
        if len(set(edition_ids)) != 1:
            raise ValueError("EDITION_COMPONENT_ID_MISMATCH")
        if self.award_ref.format_fingerprint != self.format_ref.template_fingerprint:
            raise ValueError("EDITION_AWARD_FORMAT_MISMATCH")
        if self.timing_ref.schedule_fingerprint != self.schedule.schedule_fingerprint:
            raise ValueError("EDITION_TIMING_SCHEDULE_MISMATCH")
        return self

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class OrdinaryEditionTemplateComponents(FrozenInput):
    format_template: OrdinaryKnockoutTemplate
    award_template: KnockoutAwardTemplate
    timing_template: EntryTimingTemplate


class OrdinaryEditionTemplateProjection(FrozenInput):
    schema_version: Literal["ordinary_edition_template_projection.v1"] = (
        "ordinary_edition_template_projection.v1"
    )
    binding: OrdinaryEditionTemplateBinding
    format_projection: KnockoutTemplateProjection
    award_projection: KnockoutAwardProjection
    timing_projection: EntryTimingTemplateProjection
    sporting_execution_ready: Literal[False] = False

    @property
    def component_blockers(self) -> tuple[str, ...]:
        """Do not hide blockers belonging to an independently checked component."""
        return (
            *(f"format:{code}" for code in self.format_projection.blockers),
            *(f"award:{code}" for code in self.award_projection.blockers),
            *(f"timing:{code}" for code in self.timing_projection.blockers),
        )

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def _validated_schedule_binding(
    binding: OrdinaryEditionTemplateBinding, schedule: EditionScheduleWitness,
) -> OrdinaryEditionTemplateBinding:
    checked = OrdinaryEditionTemplateBinding.model_validate_json(binding.model_dump_json())
    actual = EditionScheduleWitness.model_validate_json(schedule.model_dump_json())
    if checked.schedule != actual:
        raise ValueError("EDITION_SCHEDULE_WITNESS_MISMATCH")
    return checked


def _project_bound_awards(
    template: KnockoutAwardTemplate, ref: KnockoutAwardEditionRef,
    geometry: KnockoutTemplateProjection,
) -> KnockoutAwardProjection:
    # Capacity and digest come from the validated format, never an independent
    # caller-selected capacity with a plausible-looking matching hash.
    shape = KnockoutAwardFormatShape(
        format_fingerprint=geometry.template.fingerprint,
        main_physical_capacity=geometry.main_physical_capacity,
        qualification_physical_capacities=geometry.qualification_physical_capacities,
    )
    return project_knockout_award_template(template=template, edition=ref, format_shape=shape)


def project_ordinary_edition_template(
    *, binding: OrdinaryEditionTemplateBinding,
    components: OrdinaryEditionTemplateComponents,
    schedule: EditionScheduleWitness,
) -> OrdinaryEditionTemplateProjection:
    """Resolve the fixed-stage ordinary subset; no mutable runtime adoption.

    Structurally incompatible award/format combinations (including different
    physical Q section sizes) reject instead of dropping a component. Valid
    but unsupported rules retain their component blockers. Even zero blockers
    are not permission to initialize a Draw, issue points or simulate a career.
    """
    binding = _validated_schedule_binding(binding, schedule)
    geometry = project_ordinary_knockout_template(
        template=components.format_template, edition=binding.format_ref,
    )
    awards = _project_bound_awards(components.award_template, binding.award_ref, geometry)
    timing = project_entry_timing_template(
        template=components.timing_template, edition=binding.timing_ref,
        schedule_fingerprint=binding.schedule.schedule_fingerprint,
        first_play=binding.schedule.first_play,
    )
    return OrdinaryEditionTemplateProjection(
        binding=binding, format_projection=geometry,
        award_projection=awards, timing_projection=timing,
    )


def project_scheduled_ordinary_edition(
    *, binding: OrdinaryEditionTemplateBinding,
    components: OrdinaryEditionTemplateComponents,
    source: ScheduledEditionInput,
    runtime_calendar: RunCalendar,
) -> OrdinaryEditionTemplateProjection:
    """Check a selected edition against its Run round plan, without adoption.

    The caller owns the edition-to-plan lookup. The schedule has no edition ID.
    Only the runtime horizon may grow. Keep the original clock in all hashes.
    """
    checked = ScheduledEditionInput.model_validate_json(source.model_dump_json())
    checked.schedule.validate_runtime_calendar(runtime_calendar)
    projection = project_ordinary_edition_template(
        binding=binding, components=components, schedule=checked.witness,
    )
    geometry = projection.format_projection
    checked.schedule.validate_capacities(
        main_capacity=geometry.main_physical_capacity,
        qualification_capacities=geometry.qualification_physical_capacities,
    )
    return projection
