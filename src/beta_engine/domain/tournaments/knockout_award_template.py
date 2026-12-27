"""Versioned fixed-stage knockout award tables; no result or ranking authority.

Physical bracket labels are explicit. Source facts, authorization, effective dates,
ranking policy and competition format remain separately versioned inputs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.rankings.points import (
    knockout_loss_point_stage,
    normalize_ranking_points_table,
)
from beta_engine.domain.run_packages import canonical_hash


class StageAward(FrozenInput):
    stage: str = Field(min_length=1)
    points: int = Field(ge=0)


def _physical_capacity(value: int) -> bool:
    if type(value) is not int:
        return False
    return 2 <= value <= 128 and value & (value - 1) == 0


def _main_stages(capacity: int) -> tuple[str, ...]:
    rounds = capacity.bit_length() - 1
    return ("champion",) + tuple(
        knockout_loss_point_stage(draw_type="main", round_number=n, final_round=rounds)
        for n in range(rounds, 0, -1)
    )


def _qualification_stages(capacity: int) -> tuple[str, ...]:
    if not capacity:
        return ()
    rounds = capacity.bit_length() - 1
    return ("qualifier",) + tuple(f"round_{n}_loss" for n in range(rounds, 0, -1))


def _validate_table(rows: tuple[StageAward, ...], stages: tuple[str, ...], label: str) -> None:
    if tuple(row.stage for row in rows) != stages:
        raise ValueError(f"{label}_STAGES_EXACT_ORDER_REQUIRED")
    if any(a.points < b.points for a, b in zip(rows, rows[1:])):
        raise ValueError(f"{label}_POINTS_NOT_DESCENDING")


class KnockoutAwardTemplate(FrozenInput):
    """Fixed ranked/unranked awards for one exact nominal physical shape.

    Distinct early Q awards are valid authored data even where the current
    result-stage vocabulary cannot express them. Missing values are not zero.
    """

    schema_version: Literal["knockout_award_template.v1"] = "knockout_award_template.v1"
    template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    revision: int = Field(ge=1)
    award_rule: Literal["fixed-stage.v1"]
    ranking_status: Literal["ranked", "unranked"]
    main_physical_capacity: int
    qualification_section_physical_capacity: int
    main_awards: tuple[StageAward, ...]
    qualification_awards: tuple[StageAward, ...]

    @model_validator(mode="after")
    def validate_authored_table(self) -> KnockoutAwardTemplate:
        self._validate_capacities()
        if self.ranking_status == "unranked":
            self._validate_unranked()
        else:
            self._validate_ranked()
        return self

    def _validate_capacities(self) -> None:
        if not _physical_capacity(self.main_physical_capacity):
            raise ValueError("MAIN_PHYSICAL_CAPACITY")
        q = self.qualification_section_physical_capacity
        if type(q) is not int:
            raise ValueError("Q_PHYSICAL_CAPACITY")
        if q != 0 and not _physical_capacity(q):
            raise ValueError("Q_PHYSICAL_CAPACITY")

    def _validate_unranked(self) -> None:
        if self.main_awards or self.qualification_awards:
            raise ValueError("UNRANKED_AWARDS_FORBIDDEN")

    def _validate_ranked(self) -> None:
        _validate_table(self.main_awards, _main_stages(self.main_physical_capacity), "MAIN")
        _validate_table(self.qualification_awards, _qualification_stages(self.qualification_section_physical_capacity), "Q")

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class KnockoutAwardEditionRef(FrozenInput):
    """One exact selected format/award pair; not approval or source clearance."""

    edition_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    format_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    award_template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    award_template_revision: int = Field(ge=1)
    award_template_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class KnockoutAwardProjection(FrozenInput):
    schema_version: Literal["knockout_award_projection.v1"] = "knockout_award_projection.v1"
    template: KnockoutAwardTemplate
    edition: KnockoutAwardEditionRef
    qualification_physical_capacities: tuple[int, ...]
    blockers: tuple[Literal["Q_STAGE_COLLISION"], ...]
    # None means incompatible; () means explicitly unranked, never missing points.
    canonical_point_distribution: tuple[StageAward, ...] | None
    sporting_execution_ready: Literal[False] = False

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


@dataclass(frozen=True, slots=True)
class KnockoutAwardFormatShape:
    """Caller-supplied format reference; validated in the projection boundary.

    Keeping the shape together prevents unrelated capacity parameters being
    passed independently. It is not a persisted or authenticated authority.
    """

    format_fingerprint: str
    main_physical_capacity: int
    qualification_physical_capacities: tuple[int, ...]


def _validated_award_binding(
    template: KnockoutAwardTemplate, edition: KnockoutAwardEditionRef,
    format_shape: KnockoutAwardFormatShape,
) -> tuple[KnockoutAwardTemplate, KnockoutAwardEditionRef]:
    template = KnockoutAwardTemplate.model_validate(template.model_dump(round_trip=True))
    edition = KnockoutAwardEditionRef.model_validate(edition.model_dump(round_trip=True))
    supplied = (
        edition.award_template_id, edition.award_template_revision,
        edition.award_template_fingerprint, edition.format_fingerprint,
    )
    expected = (
        template.template_id, template.revision, template.fingerprint,
        format_shape.format_fingerprint,
    )
    if supplied != expected:
        raise ValueError("AWARD_BINDING_MISMATCH")
    return template, edition


def _matches_qualification_shape(capacities: tuple[int, ...], q: int) -> bool:
    if type(capacities) is not tuple:
        return False
    if bool(q) != bool(capacities):
        return False
    return all(_physical_capacity(capacity) and capacity == q for capacity in capacities)


def _validate_format_shape(template: KnockoutAwardTemplate, shape: KnockoutAwardFormatShape) -> None:
    main = shape.main_physical_capacity
    if not _physical_capacity(main):
        raise ValueError("AWARD_FORMAT_MISMATCH")
    if main != template.main_physical_capacity:
        raise ValueError("AWARD_FORMAT_MISMATCH")
    if not _matches_qualification_shape(
        shape.qualification_physical_capacities, template.qualification_section_physical_capacity,
    ):
        raise ValueError("AWARD_FORMAT_MISMATCH")


def _project_qualification_points(template: KnockoutAwardTemplate) -> dict[str, int] | None:
    q = template.qualification_section_physical_capacity
    if not q:
        return {}
    rounds = q.bit_length() - 1
    authored = {row.stage: row.points for row in template.qualification_awards}
    table = {"qualification_winner": authored["qualifier"]}
    for n in range(1, rounds + 1):
        stage = knockout_loss_point_stage(
            draw_type="qualification", round_number=n, final_round=rounds,
        )
        points = authored[f"round_{n}_loss"]
        if table.get(stage, points) != points:
            return None
        table[stage] = points
    return table


def _project_point_distribution(template: KnockoutAwardTemplate) -> tuple[StageAward, ...] | None:
    if template.ranking_status == "unranked":
        return ()
    qualification = _project_qualification_points(template)
    if qualification is None:
        return None
    table = {row.stage: row.points for row in template.main_awards}
    table.update(qualification)
    return tuple(
        StageAward(stage=stage, points=points)
        for stage, points in sorted(normalize_ranking_points_table(table).items())
    )


def project_knockout_award_template(
    *, template: KnockoutAwardTemplate, edition: KnockoutAwardEditionRef,
    format_shape: KnockoutAwardFormatShape,
) -> KnockoutAwardProjection:
    """Check a caller-resolved format and map physical Q rounds to current stages.

    Caller must authenticate format identity/shape, source, effective policy and
    approval at adoption. This function is not a result or ranking owner.
    """
    if not isinstance(format_shape, KnockoutAwardFormatShape):
        raise ValueError("AWARD_FORMAT_MISMATCH")
    template, edition = _validated_award_binding(template, edition, format_shape)
    _validate_format_shape(template, format_shape)
    distribution = _project_point_distribution(template)
    return KnockoutAwardProjection(
        template=template,
        edition=edition,
        qualification_physical_capacities=format_shape.qualification_physical_capacities,
        blockers=("Q_STAGE_COLLISION",) if distribution is None else (),
        canonical_point_distribution=distribution,
    )
