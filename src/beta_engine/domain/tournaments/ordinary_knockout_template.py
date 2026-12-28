"""Versioned ordinary knockout template projection, independent of sport package.

This is a read-only format/admission projection, not a tournament authority.
It does not select players, resolve entry policy, assign seeds, award points,
materialize a Run or approve a source. Existing draw schemas remain unchanged.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import project_qualification_seed_slots
from beta_engine.domain.tournaments.draw_input_authority import (
    canonical_classic_seed_count,
    canonical_qualification_seed_count,
    qualification_section_capacity,
    requires_padded_qualification_sections,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity
from beta_engine.domain.tournaments.fax_reference_bracket_topology import bracket_capacity


class OrdinaryKnockoutTemplate(FrozenInput):
    """Fully specified nominal shape; incomplete proposals stay outside V1.

    Q sections describe admitted real players, not padded physical slots.
    Reserved seats and Q Wild Cards are explicit, even when zero. An authored
    qualification count is not permission to change existing draw algorithms.
    """

    schema_version: Literal["ordinary_knockout_template.v1"] = "ordinary_knockout_template.v1"
    template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    revision: int = Field(ge=1)
    main_entrants: int = Field(ge=2, le=128)
    direct_main_entrants: int = Field(ge=0, le=128)
    main_wild_cards: int = Field(ge=0, le=128)
    other_main_reserved: int = Field(ge=0, le=128)
    main_byes: int = Field(ge=0, le=126)
    qualification_sections: tuple[int, ...] = Field(max_length=128)
    qualification_wild_cards: int = Field(ge=0, le=128 * 128)
    main_seeds: int = Field(ge=0, le=128)
    main_seed_policy: Literal["template-count.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    qualification_seed_policy: Literal["master-classic.v1", "template-count.v1", "template-count.v2"]
    qualification_seeds: int = Field(ge=0, le=128 * 128)

    @model_validator(mode="after")
    def validate_nominal_geometry(self) -> OrdinaryKnockoutTemplate:
        sections = self.qualification_sections
        if any(not 2 <= x <= 128 for x in sections):
            raise ValueError("Q_SECTION_CAPACITY")
        self._validate_main_geometry(len(sections))
        if self.main_seed_policy is not None:
            self._validate_main_seeding()
        self._validate_qualification_counts(sum(sections))
        return self

    def _validate_main_seeding(self) -> None:
        # A complete bracket can protect a smaller number of full seed tiers.
        count = self.main_seeds
        self._require_main_seed_source()
        self._require_full_main_revision()
        if not 2 <= count < self.main_entrants // 4 or count.bit_count() != 1:
            raise ValueError("MAIN_SEED_REDUCED_TIERS_REQUIRED")
        if count > self.direct_main_entrants + self.main_wild_cards:
            raise ValueError("MAIN_SEED_POOL_TOO_SMALL")

    def _require_full_main_revision(self) -> None:
        if (self.main_byes, self.other_main_reserved) != (0, 0) or self.revision < 2:
            raise ValueError("MAIN_SEED_FULL_REVISION_REQUIRED")

    def _require_main_seed_source(self):
        if self.qualification_seed_policy != "template-count.v2" or not self.qualification_sections:
            raise ValueError("MAIN_SEED_EXPLICIT_DRAW_REQUIRED")

    def _validate_main_geometry(self, section_count: int) -> None:
        assigned = self.direct_main_entrants + self.main_wild_cards + self.other_main_reserved
        if assigned + section_count != self.main_entrants:
            raise ValueError("MAIN_SEAT_CONSERVATION")
        if self.main_byes != bracket_capacity(self.main_entrants) - self.main_entrants:
            raise ValueError("MAIN_BYE_GEOMETRY")

    def _validate_qualification_counts(self, q_count: int) -> None:
        if self.qualification_wild_cards > q_count:
            raise ValueError("Q_WILD_CARD_CAPACITY")
        if self.qualification_seeds > q_count or self.main_seeds > self.main_entrants:
            raise ValueError("SEED_CAPACITY")

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


class KnockoutTemplateEditionRef(FrozenInput):
    """Exact immutable template selection for one Edition, not its approval."""

    edition_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    template_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$")
    template_revision: int = Field(ge=1)
    template_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


TemplateBlocker = Literal[
    "UNEQUAL_Q_SECTIONS",
    "OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED",
    "Q_WILD_CARD_AUTHORITY_REQUIRED",
    "MAIN_SEED_POLICY_RUNTIME_REQUIRED",
    "Q_SEED_POLICY_RUNTIME_REQUIRED",
    "Q_MASTER_COUNT_CONFLICT",
]
InitialDrawInputSchema = Literal[
    "tournament_draw_input_authority.v2",
    "tournament_draw_input_authority.v3",
    "tournament_draw_input_authority.v12",
]


class KnockoutTemplateProjection(FrozenInput):
    """Geometry plus compatibility with the current *full-field* initializer.

    A nonempty blocker tuple means no native input candidate. Empty blockers
    do not establish eligibility, actual seed allocation, points or runtime
    readiness. A future short field must be reviewed by the real authorities.
    """

    schema_version: Literal["ordinary_knockout_template_projection.v1"] = (
        "ordinary_knockout_template_projection.v1"
    )
    template: OrdinaryKnockoutTemplate
    edition: KnockoutTemplateEditionRef
    main_physical_capacity: int
    qualification_physical_capacities: tuple[int, ...]
    qualification_byes: tuple[int, ...]
    nominal_played_match_count: int
    main_master_seed_count: int
    qualification_master_seed_count: int | None
    blockers: tuple[TemplateBlocker, ...]
    initial_draw_input_schema: InitialDrawInputSchema | None
    initial_entry_capacity: TournamentEntryFieldCapacity | None
    sporting_execution_ready: Literal[False] = False

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def _validated_binding(
    template: OrdinaryKnockoutTemplate, edition: KnockoutTemplateEditionRef,
) -> tuple[OrdinaryKnockoutTemplate, KnockoutTemplateEditionRef]:
    # model_copy(update=...) can bypass validation; revalidate boundary inputs.
    template = OrdinaryKnockoutTemplate.model_validate(template.model_dump(round_trip=True))
    edition = KnockoutTemplateEditionRef.model_validate(edition.model_dump(round_trip=True))
    supplied = (edition.template_id, edition.template_revision, edition.template_fingerprint)
    expected = (template.template_id, template.revision, template.fingerprint)
    if supplied != expected:
        raise ValueError("TEMPLATE_REVISION_MISMATCH")
    return template, edition


def _nominal_capacity(template: OrdinaryKnockoutTemplate) -> TournamentEntryFieldCapacity:
    # Main geometry only until reserved-seat and admission blockers are resolved.
    capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=template.main_entrants,
        qualification_draw_size=sum(template.qualification_sections),
        qualifier_spots=len(template.qualification_sections),
        wild_card_slots=template.main_wild_cards,
    )
    if capacity.bye_slots != template.main_byes:
        raise ValueError("MAIN_BYE_GEOMETRY")
    return capacity


def capacity_after_main_review(shape: KnockoutTemplateProjection) -> TournamentEntryFieldCapacity:
    """Check all independent geometry rules again with assigned and released seats filled."""
    if shape.blockers != ("OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED",):
        raise ValueError("MAIN_RESERVATION_OTHER_BLOCKERS")
    capacity = _nominal_capacity(shape.template)
    actual = capacity.direct_main_slots + capacity.wild_card_slots
    if shape.template.main_seeds != canonical_classic_seed_count(
        bracket_capacity=capacity.main_draw_size, actual_player_count=actual,
    ):
        raise ValueError("MAIN_RESERVATION_SEED_COUNT")
    return capacity


def _main_compatibility(
    template: OrdinaryKnockoutTemplate, capacity: TournamentEntryFieldCapacity,
) -> tuple[int, tuple[TemplateBlocker, ...]]:
    blockers: list[TemplateBlocker] = []
    if template.other_main_reserved:
        blockers.append("OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED")
    if template.qualification_wild_cards:
        blockers.append("Q_WILD_CARD_AUTHORITY_REQUIRED")
    master = canonical_classic_seed_count(
        bracket_capacity=capacity.main_draw_size,
        actual_player_count=template.direct_main_entrants + template.main_wild_cards,
    )
    if template.main_seeds != master:
        blockers.append("MAIN_SEED_POLICY_RUNTIME_REQUIRED")
    return master, tuple(blockers)


def _qualification_count_blockers(
    template: OrdinaryKnockoutTemplate, master: int,
) -> tuple[TemplateBlocker, ...]:
    blockers: list[TemplateBlocker] = []
    mismatch = template.qualification_seeds != master
    if template.qualification_seed_policy == "master-classic.v1":
        if mismatch:
            blockers.append("Q_MASTER_COUNT_CONFLICT")
    elif mismatch or template.qualification_sections:
        # Even equal nominal counts need an explicit policy for a short field.
        blockers.append("Q_SEED_POLICY_RUNTIME_REQUIRED")
    return tuple(blockers)


def _qualification_compatibility(
    template: OrdinaryKnockoutTemplate, capacity: TournamentEntryFieldCapacity,
    q_physical: tuple[int, ...],
) -> tuple[int | None, bool, tuple[TemplateBlocker, ...]]:
    sections = template.qualification_sections
    if sections and len(set(sections)) != 1:
        return None, False, ("UNEQUAL_Q_SECTIONS",)
    padded = requires_padded_qualification_sections(capacity)
    if sections and qualification_section_capacity(capacity, pad_sections=padded) != q_physical[0]:
        raise ValueError("Q_SHARED_GEOMETRY_MISMATCH")
    master = canonical_qualification_seed_count(
        capacity=capacity, actual_player_count=sum(sections), pad_sections=padded,
    )
    return master, padded, _qualification_count_blockers(template, master)


def _initial_schema(
    template: OrdinaryKnockoutTemplate, capacity: TournamentEntryFieldCapacity,
    padded: bool, blockers: tuple[TemplateBlocker, ...],
) -> InitialDrawInputSchema | None:
    if blockers:
        return None
    if capacity.direct_main_slots != template.direct_main_entrants:
        raise ValueError("DIRECT_COUNT_MISMATCH")
    if padded:
        return "tournament_draw_input_authority.v12"
    return "tournament_draw_input_authority.v3" if template.main_wild_cards else "tournament_draw_input_authority.v2"


def project_ordinary_knockout_template(
    *, template: OrdinaryKnockoutTemplate, edition: KnockoutTemplateEditionRef
) -> KnockoutTemplateProjection:
    """Project exact versioned geometry through shared domain capacity rules."""
    template, edition = _validated_binding(template, edition)
    sections = template.qualification_sections
    capacity = _nominal_capacity(template)
    q_physical = tuple(bracket_capacity(n) for n in sections)
    q_byes = tuple(p - n for p, n in zip(q_physical, sections, strict=True))
    main_master, main_blockers = _main_compatibility(template, capacity)
    q_master, padded, q_blockers = _qualification_compatibility(template, capacity, q_physical)
    blockers = main_blockers + q_blockers
    schema = _initial_schema(template, capacity, padded, blockers)
    return KnockoutTemplateProjection(
        template=template,
        edition=edition,
        main_physical_capacity=capacity.main_draw_size,
        qualification_physical_capacities=q_physical,
        qualification_byes=q_byes,
        nominal_played_match_count=template.main_entrants - 1 + sum(sections) - len(sections),
        main_master_seed_count=main_master,
        qualification_master_seed_count=q_master,
        blockers=blockers,
        initial_draw_input_schema=schema,
        initial_entry_capacity=capacity if schema is not None else None,
    )


class QualificationTemplateSeedPlacement(FrozenInput):
    section_ordinal: int = Field(ge=1)
    slot_index: int = Field(ge=1, le=128)
    seed_number: int = Field(ge=1)
    player_id: str = Field(min_length=1)


class QualificationTemplateSeedPlan(FrozenInput):
    """Read-only initial full-field preview, never a Saved Draw Input."""

    schema_version: Literal["qualification_template_seed_plan.v1"] = (
        "qualification_template_seed_plan.v1"
    )
    placement_rule: Literal["canonical-layered-idealized.v1"] = (
        "canonical-layered-idealized.v1"
    )
    edition: KnockoutTemplateEditionRef
    ranked_qualification_field_fingerprint: str
    draw_seed: int
    seed_count: int
    placements: tuple[QualificationTemplateSeedPlacement, ...]
    sporting_execution_ready: Literal[False] = False

    @property
    def fingerprint(self) -> str:
        return canonical_hash(self.model_dump(mode="json"))


def _valid_player_id(player_id: str) -> bool:
    return type(player_id) is str and bool(player_id.strip())


def _validate_ranked_qualification_field(
    ranked_ids: tuple[str, ...], q_count: int, draw_seed: int,
) -> None:
    if type(draw_seed) is not int:
        raise ValueError("Q_SEED_DRAW_SEED_TYPE")
    # A mutable or unordered input cannot attest to an exact ranking order.
    if type(ranked_ids) is not tuple:
        raise ValueError("Q_SEED_ORDERED_TUPLE_REQUIRED")
    if len(ranked_ids) != q_count:
        raise ValueError("Q_SEED_FULL_FIELD_REQUIRED")
    _require_distinct_qualifiers(ranked_ids)


def _require_distinct_qualifiers(ranked_ids):
    if not all(map(_valid_player_id, ranked_ids)) or len(set(ranked_ids)) != len(ranked_ids):
        raise ValueError("Q_SEED_FIELD_IDENTITY")


def _validate_seed_plan_compatibility(projection: KnockoutTemplateProjection) -> None:
    if "UNEQUAL_Q_SECTIONS" in projection.blockers:
        raise ValueError("Q_SEED_EQUAL_SECTIONS_REQUIRED")
    if "Q_MASTER_COUNT_CONFLICT" in projection.blockers:
        raise ValueError("Q_MASTER_COUNT_CONFLICT")
    _validate_seed_layers(projection.template, projection.qualification_byes)


def _validate_seed_layers(template: OrdinaryKnockoutTemplate, byes: tuple[int, ...]) -> None:
    if template.qualification_seed_policy != "master-classic.v1" and any(byes):
        raise ValueError("Q_SEED_EXPLICIT_PADDED_POLICY_REQUIRED")
    sections = template.qualification_sections
    if sections and template.qualification_seeds % len(sections):
        raise ValueError("Q_SEED_COMPLETE_LAYERS_REQUIRED")


def _seed_placements(
    projection: KnockoutTemplateProjection, ranked_ids: tuple[str, ...], draw_seed: int,
) -> tuple[QualificationTemplateSeedPlacement, ...]:
    template = projection.template
    if not template.qualification_sections:
        return ()
    positions = project_qualification_seed_slots(
        global_seeds=tuple(ranked_ids[:template.qualification_seeds]),
        section_count=len(template.qualification_sections),
        section_size=projection.qualification_physical_capacities[0],
        draw_seed=draw_seed,
        event_id=projection.edition.edition_id,
    )
    return tuple(
        QualificationTemplateSeedPlacement(
            section_ordinal=section, slot_index=slot, seed_number=seed_number, player_id=pid,
        ) for section, slot, seed_number, pid in positions
    )


def project_full_field_qualification_seed_plan(
    *,
    template: OrdinaryKnockoutTemplate,
    edition: KnockoutTemplateEditionRef,
    ranked_qualification_player_ids: tuple[str, ...],
    draw_seed: int,
) -> QualificationTemplateSeedPlan:
    """Preview authored seed count through the shared deterministic placement.

    Ranked input is an already ordered field supplied by the caller, not
    verified admission or ranking evidence. For an explicit count, this
    candidate supports only the full, equal, binary field and complete seed
    layers using the existing canonical placement. Other rules remain
    unimplemented; no short-field or repair policy is inferred.
    """
    projection = project_ordinary_knockout_template(template=template, edition=edition)
    template = projection.template
    _validate_ranked_qualification_field(
        ranked_qualification_player_ids, sum(template.qualification_sections), draw_seed,
    )
    _validate_seed_plan_compatibility(projection)
    return QualificationTemplateSeedPlan(
        edition=projection.edition,
        ranked_qualification_field_fingerprint=canonical_hash(tuple(ranked_qualification_player_ids)),
        draw_seed=draw_seed,
        seed_count=template.qualification_seeds,
        placements=_seed_placements(projection, ranked_qualification_player_ids, draw_seed),
    )
