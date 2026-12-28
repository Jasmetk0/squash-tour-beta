"""Review a Main reservation ledger against an exact ordinary format and frozen applications.

No historical default or eligibility inference. This cannot create a Field or a Draw.
"""
from typing import Annotated, Literal

from pydantic import Field, model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, KnockoutTemplateProjection, OrdinaryKnockoutTemplate,
    project_ordinary_knockout_template,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority

Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9._-]{0,63}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Player = Annotated[str, Field(min_length=1)]


class MainReservationQuota(FrozenInput):
    kind: Code
    places: int = Field(ge=1, le=128)


class MainReservationTemplate(FrozenInput):
    """Reusable component. No priority is implied by quota order."""
    schema_version: Literal["main_reservations.v1"]
    template_id: str = Field(min_length=1, max_length=160)
    revision: int = Field(ge=1)
    format_fingerprint: Digest
    quotas: tuple[MainReservationQuota, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def unique_kinds(self):
        kinds = tuple(q.kind for q in self.quotas)
        if kinds != tuple(sorted(set(kinds))):
            raise ValueError("MAIN_RESERVATION_QUOTA_ORDER")
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


class MainReservationUse(FrozenInput):
    kind: Code
    assigned: tuple[Player, ...] = Field(max_length=128)
    released_to_direct: int = Field(ge=0, le=128)
    evidence_fingerprint: Digest


class MainReservationReview(FrozenInput):
    edition: KnockoutTemplateEditionRef
    template_fingerprint: Digest
    ranking_authority_fingerprint: Digest
    applications_fingerprint: Digest
    uses: tuple[MainReservationUse, ...] = Field(min_length=1, max_length=128)

    @property
    def assigned_player_ids(self) -> tuple[str, ...]:
        return tuple(pid for row in self.uses for pid in row.assigned)


class MainReservationProjection(FrozenInput):
    format: KnockoutTemplateProjection
    policy: MainReservationTemplate
    review: MainReservationReview
    direct_main_player_ids: tuple[Player, ...]
    pending_places: int = Field(ge=0)
    sporting_execution_ready: Literal[False] = False

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def _ordered_review(policy, review):
    by_kind = {item.kind: item for item in review.uses}
    if len(by_kind) != len(review.uses) or set(by_kind) != {quota.kind for quota in policy.quotas}:
        raise ValueError("MAIN_RESERVATION_USE_SET")
    ordered = []
    for quota in policy.quotas:
        item = by_kind[quota.kind]
        if len(item.assigned) + item.released_to_direct > quota.places:
            raise ValueError("MAIN_RESERVATION_OVERFLOW")
        ordered.append(item.model_copy(update={"assigned": tuple(sorted(item.assigned))}))
    return review.model_copy(update={"uses": tuple(ordered)})


def _require_binding(shape, policy, review, authority):
    if shape.template.fingerprint != policy.format_fingerprint or policy.fingerprint != review.template_fingerprint:
        raise ValueError("MAIN_RESERVATION_TEMPLATE_MISMATCH")
    if sum(q.places for q in policy.quotas) != shape.template.other_main_reserved:
        raise ValueError("MAIN_RESERVATION_CAPACITY_MISMATCH")
    if (authority.event_id != shape.edition.edition_id
            or authority.fingerprint != review.ranking_authority_fingerprint):
        raise ValueError("MAIN_RESERVATION_AUTHORITY_MISMATCH")


def _checked_assignees(review, priority):
    assigned = review.assigned_player_ids
    unique = set(assigned)
    if len(unique) != len(assigned) or not unique.issubset(priority):
        raise ValueError("MAIN_RESERVATION_ASSIGNEE")
    return unique


def _allocation(template, review, priority):
    assigned = _checked_assignees(review, priority)
    released = sum(row.released_to_direct for row in review.uses)
    count = template.direct_main_entrants + released
    direct = priority[:count]
    if len(direct) != count:
        raise ValueError("MAIN_RESERVATION_DIRECT_SHORTFALL")
    # Require explicit reconciliation instead of consuming two places or
    # silently substituting another player for an already admitted applicant.
    if not assigned.isdisjoint(direct):
        raise ValueError("MAIN_RESERVATION_DIRECT_CONFLICT")
    return direct, template.other_main_reserved - released - len(assigned)


def project_main_reservations(*, template: OrdinaryKnockoutTemplate, policy: MainReservationTemplate,
                              review: MainReservationReview, authority: TournamentRankingSnapshotAuthority,
                              applications) -> MainReservationProjection:
    """Review eligible Main applicants only. External and dual-role cases remain unresolved."""
    policy = MainReservationTemplate.model_validate_json(policy.model_dump_json())
    review = MainReservationReview.model_validate_json(review.model_dump_json())
    authority = TournamentRankingSnapshotAuthority.model_validate_json(authority.model_dump_json())
    shape = project_ordinary_knockout_template(template=template, edition=review.edition)
    _require_binding(shape, policy, review, authority)
    review = _ordered_review(policy, review)
    priority, digest = TournamentEntryFieldResolver.review_main_priority(
        authority=authority, applications=applications,
    )
    if digest != review.applications_fingerprint:
        raise ValueError("MAIN_RESERVATION_APPLICATIONS_CHANGED")
    direct, pending = _allocation(shape.template, review, priority)
    return MainReservationProjection(format=shape, policy=policy, review=review,
                                     direct_main_player_ids=direct, pending_places=pending)
