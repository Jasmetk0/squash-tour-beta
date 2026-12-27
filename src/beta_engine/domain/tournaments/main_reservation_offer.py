"""An explicitly conditional one-place Main nomination for ordinary packages."""
from typing import Literal

from pydantic import model_validator

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver
from beta_engine.domain.tournaments.main_reservation_field import build_reserved_main_field
from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.main_reservation_review import (
    MainReservationProjection, MainReservationUse,
)
from beta_engine.domain.tournaments.ordinary_knockout_template import capacity_after_main_review


class MainReservationOffer(FrozenInput):
    """The author supplies both outcomes. This model never derives a sporting entitlement."""
    schema_version: Literal["main_reservation_offer.v1"]
    condition: Literal["eligible-main-outside-direct-at-each-cut.v1"]
    nomination: MainReservationUse
    otherwise: MainReservationRelease

    @model_validator(mode="after")
    def check_offer(self):
        if self.otherwise.template.other_main_reserved != 1:
            raise ValueError("MAIN_OFFER_SINGLE_PLACE")
        release, = self.otherwise.uses
        use = self.nomination
        if use.kind != release.kind or len(use.assigned) != 1 or use.released_to_direct:
            raise ValueError("MAIN_OFFER_NOMINATION")
        if use.evidence_fingerprint == release.evidence_fingerprint:
            raise ValueError("MAIN_OFFER_SEPARATE_EVIDENCE")
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))

    def _review(self, field, assigned):
        # Bind the unchosen alternative as well, even when two offers would
        # happen to produce identical direct and qualification lists.
        use = self.nomination if assigned else self.otherwise.uses[0]
        decision = use.model_copy(update={"evidence_fingerprint": self.fingerprint})
        return self.otherwise._review(field).model_copy(update={"uses": (decision,)})

    @staticmethod
    def _checked_shortfall(authority, rows, ordinary):
        # No reservation is materialized at a short cut. Verify the whole
        # field that will be returned, including its scope and Q partition.
        expected = TournamentEntryFieldResolver.build_initial(
            authority=authority, applications=rows, capacity=ordinary.capacity,
        )
        if ordinary != expected:
            raise ValueError("MAIN_OFFER_CUT_CHANGED")
        return ordinary

    def resolve(self, *, authority, applications, ordinary):
        plan = self.otherwise
        if ordinary.event_id != plan.edition.edition_id or ordinary.capacity != capacity_after_main_review(plan.shape):
            raise ValueError("MAIN_OFFER_FIELD_SCOPE")
        rows = tuple(applications)
        slots = ordinary.capacity.direct_main_slots
        if len(ordinary.direct_main_player_ids) < slots:
            return self._checked_shortfall(authority, rows, ordinary)
        priority, digest = TournamentEntryFieldResolver.review_main_priority(authority=authority, applications=rows)
        if (ordinary.applications_fingerprint != digest or ordinary.direct_main_player_ids != priority[:slots]
                or ordinary.tournament_ranking_authority_fingerprint != authority.fingerprint):
            raise ValueError("MAIN_OFFER_CUT_CHANGED")
        nominee, = self.nomination.assigned
        return build_reserved_main_field(
            template=plan.template, policy=plan.policy, authority=authority, applications=rows,
            review=self._review(ordinary, nominee in priority[slots - 1:]),
        )

    def cut_evidence(self, field):
        stamp = field.main_reservation
        return {
            "offer": self.fingerprint,
            "projection": stamp.projection_fingerprint if stamp else None,
            "assigned": list(stamp.assigned_player_ids) if stamp else [],
        }

    def _checked_draw_scope(self, field):
        plan = self.otherwise
        if field.event_id != plan.edition.edition_id or field.mode != "initial" or field.main_reservation is None:
            raise ValueError("MAIN_OFFER_DRAW_SCOPE")
        shape = plan.shape
        if (field.capacity != capacity_after_main_review(shape)
                or len(field.direct_main_player_ids) != field.capacity.direct_main_slots):
            raise ValueError("MAIN_OFFER_DRAW_SCOPE")
        return shape, field.main_reservation

    def verify_draw_field(self, field):
        shape, stamp = self._checked_draw_scope(field)
        direct = field.direct_main_player_ids
        assigned = stamp.assigned_player_ids
        if assigned and (assigned != self.nomination.assigned or assigned != direct[-1:]):
            raise ValueError("MAIN_OFFER_DRAW_ASSIGNEE")
        expected = MainReservationProjection(
            format=shape, policy=self.otherwise.policy, review=self._review(field, bool(assigned)),
            direct_main_player_ids=direct[:-1] if assigned else direct, pending_places=0,
        )
        if expected.fingerprint != stamp.projection_fingerprint:
            raise ValueError("MAIN_OFFER_DRAW_EVIDENCE")


def reservation_plan(offer, release):
    if offer is not None and release is not None:
        raise ValueError("MAIN_OFFER_AMBIGUOUS")
    return offer or release


def reservation_scope(spec):
    plan = reservation_plan(spec.main_offer, spec.main_release)
    return plan.otherwise if isinstance(plan, MainReservationOffer) else plan
