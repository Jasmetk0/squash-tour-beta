"""Explicit pre-Entry returns of unused Main quotas to ranking admission."""
from typing import Literal

from pydantic import model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.main_reservation_field import build_reserved_main_field, checked_shortfall
from beta_engine.domain.tournaments.main_reservation_review import (
    MainReservationProjection, MainReservationReview, MainReservationTemplate, MainReservationUse,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import (
    KnockoutTemplateEditionRef, OrdinaryKnockoutTemplate, capacity_after_main_review,
    project_ordinary_knockout_template,
)


class MainReservationRelease(FrozenInput):
    """No nominee, no conditional fallback. An explicit decision for every place before Entry."""
    schema_version: Literal["main_reservation_release.v1"]
    template: OrdinaryKnockoutTemplate
    edition: KnockoutTemplateEditionRef
    policy: MainReservationTemplate
    uses: tuple[MainReservationUse, ...]

    @property
    def shape(self):
        return project_ordinary_knockout_template(template=self.template, edition=self.edition)

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    @model_validator(mode="after")
    def check_release(self):
        capacity_after_main_review(self.shape)
        if self.policy.format_fingerprint != self.template.fingerprint:
            raise ValueError("MAIN_RELEASE_FORMAT")
        quota = self._checked_quota()
        actual = tuple((u.kind, u.released_to_direct) for u in self.uses)
        if quota != actual or any(u.assigned for u in self.uses):
            raise ValueError("MAIN_RELEASE_EXPLICIT_ALL_REQUIRED")
        return self

    def _checked_quota(self):
        quota = tuple((q.kind, q.places) for q in self.policy.quotas)
        if sum(size for _, size in quota) != self.template.other_main_reserved:
            raise ValueError("MAIN_RELEASE_CAPACITY")
        return quota

    def _review(self, field):
        return MainReservationReview(
            edition=self.edition, template_fingerprint=self.policy.fingerprint,
            ranking_authority_fingerprint=field.tournament_ranking_authority_fingerprint,
            applications_fingerprint=field.applications_fingerprint, uses=self.uses,
        )

    def resolve(self, *, authority, applications, ordinary):
        if ordinary.event_id != self.edition.edition_id or ordinary.capacity != capacity_after_main_review(self.shape):
            raise ValueError("MAIN_RELEASE_FIELD_SCOPE")
        # A partial cut cannot certify a filled ledger. Preserve normal shortfall handling.
        if len(ordinary.direct_main_player_ids) < ordinary.capacity.direct_main_slots:
            return checked_shortfall(authority, applications, ordinary, "MAIN_RELEASE_CUT_CHANGED")
        return build_reserved_main_field(
            template=self.template, policy=self.policy, review=self._review(ordinary),
            authority=authority, applications=applications,
        )

    def verify_draw_field(self, field):
        if (field.event_id != self.edition.edition_id or field.mode != "initial"
                or field.capacity != capacity_after_main_review(self.shape)
                or len(field.direct_main_player_ids) != field.capacity.direct_main_slots
                or field.main_reservation is None or field.main_reservation.assigned_player_ids):
            raise ValueError("MAIN_RELEASE_DRAW_SCOPE")
        expected = MainReservationProjection(
            format=self.shape, policy=self.policy, review=self._review(field),
            direct_main_player_ids=field.direct_main_player_ids, pending_places=0,
        )
        if expected.fingerprint != field.main_reservation.projection_fingerprint:
            raise ValueError("MAIN_RELEASE_DRAW_EVIDENCE")
