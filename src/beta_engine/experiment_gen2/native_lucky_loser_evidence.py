"""Detached verification of independent Lucky Loser response/availability facts.

No product issuer exists yet. The caller must independently verify and pin
the source statements through their owning authorities before using this
reader. A digest supplied by an untrusted artifact cannot authenticate it.
This module is intentionally not an Admin/Viewer command, policy or store.
"""

from typing import Literal

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2.native_post_draw_review import ReviewRepairEvidence
from beta_engine.experiment_gen2.native_post_draw_successor import (
    Digest,
    Identity,
    NativeAvailabilityDecision,
    NativeAvailabilityPrefix,
    Position,
)


class CandidateFactIdentity(FrozenInput):
    """One exact decision point, physical target and eligible Q loss."""

    anchor_fingerprint: Digest
    freeze_activation_fingerprint: Digest
    player_id: Identity
    priority_ordinal: Position
    owned_elimination_result_fingerprint: Digest
    observed_global_slot: Position
    first_main_global_slot: Position


class CandidateResponse(FrozenInput):
    schema_version: Literal["native_ll_candidate_response.v1"] = "native_ll_candidate_response.v1"
    issuer_kind: Literal["player_ai"] = "player_ai"
    issuer_id: Identity
    source_receipt_fingerprint: Digest
    identity: CandidateFactIdentity
    decision: Literal["accepted_exact_offer", "declined_exact_offer"]

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


class CandidateAvailability(FrozenInput):
    schema_version: Literal["native_ll_candidate_availability.v1"] = "native_ll_candidate_availability.v1"
    issuer_kind: Literal["scheduler"] = "scheduler"
    issuer_id: Identity
    source_receipt_fingerprint: Digest
    identity: CandidateFactIdentity
    state: Literal["available", "unavailable"]

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


class CandidateStatement(FrozenInput):
    response: CandidateResponse | None = None
    availability: CandidateAvailability | None = None


class EvidencePin(FrozenInput):
    """Owned factual receipt identity obtained independently of the payload."""

    issuer_id: Identity
    statement_fingerprint: Digest
    source_receipt_fingerprint: Digest


class CandidatePins(FrozenInput):
    response: EvidencePin | None = None
    availability: EvidencePin | None = None


def _check_fact(payload, trusted_pin, identity, seen):
    if payload is None and trusted_pin is None:
        return
    if (
        payload is None or trusted_pin is None or payload.identity != identity
        or payload.issuer_id != trusted_pin.issuer_id
        or payload.fingerprint != trusted_pin.statement_fingerprint
        or payload.source_receipt_fingerprint != trusted_pin.source_receipt_fingerprint
        or payload.source_receipt_fingerprint in seen
    ):
        raise ValueError("Lucky Loser evidence is unpinned, reused, or refers to another exact candidate position")
    seen.add(payload.source_receipt_fingerprint)


def verified_candidate_prefix(
    *,
    authority: CalendarEditionAuthority,
    current: ReviewRepairEvidence,
    statements: tuple[CandidateStatement, ...],
    authenticated_pins: tuple[CandidatePins, ...],
) -> NativeAvailabilityPrefix:
    """Verify a full ordered prefix ending at the first positively available player.

    Any candidate not evaluated by the owner facts remains unknown. Declining
    before accepting is not a no-show or a reason to sanction. "Available"
    alone, or willingness to stay as a reserve, never means acceptance of the exact offer.
    """
    anchor, freeze = current.anchor, current.freeze_activation
    binding = authority.canonical_binding
    if (
        not binding or not isinstance(binding.schedule, NativeCanonicalRoundSchedule)
        or authority.execution_fingerprint != anchor.edition_authority_fingerprint
        or current.order.fingerprint != anchor.order_fingerprint or not freeze
        or freeze.anchor_fingerprint != anchor.fingerprint
        or freeze.process_authority.phase_for(draw_type="main", process_window_ordinal=freeze.window_ordinal) != "draw_frozen"
        or not freeze.global_slot <= anchor.saved_slot_cursor < binding.schedule.main[0]
    ):
        raise ValueError("Lucky Loser candidate facts require the exact verified original Draw, Save and activated Main Freeze")
    if not 1 <= len(statements) == len(authenticated_pins) <= len(current.order.candidates):
        raise ValueError("Lucky Loser facts and authenticated pins must form the same ordered prefix")
    seen = set()
    decisions = []
    for index, (statement, pins) in enumerate(zip(statements, authenticated_pins, strict=True)):
        # Revalidate nested fields even when a caller retained an unchecked
        # model_copy update in memory.
        statement = CandidateStatement.model_validate_json(statement.model_dump_json())
        candidate = current.order.candidates[index]
        identity = CandidateFactIdentity(
            anchor_fingerprint=anchor.fingerprint, freeze_activation_fingerprint=freeze.signed_activation_fingerprint,
            player_id=candidate.player_id, priority_ordinal=candidate.priority_ordinal,
            owned_elimination_result_fingerprint=candidate.elimination_result_fingerprint,
            observed_global_slot=anchor.saved_slot_cursor, first_main_global_slot=binding.schedule.main[0],
        )
        _check_fact(statement.response, pins.response, identity, seen)
        _check_fact(statement.availability, pins.availability, identity, seen)
        response, availability = statement.response, statement.availability
        if response and response.decision == "declined_exact_offer":
            status = "declined"
        elif availability and availability.state == "unavailable":
            status = "unavailable"
        elif response and response.decision == "accepted_exact_offer" and availability and availability.state == "available":
            status = "accepted_and_available"
        else:
            raise ValueError("Lucky Loser exact acceptance and actual availability remain unverified")
        if (status == "accepted_and_available") != (index == len(statements) - 1):
            raise ValueError("A Lucky Loser prefix must stop at its first explicitly accepted and available candidate")
        decisions.append(NativeAvailabilityDecision(
            player_id=candidate.player_id, status=status,
            signed_decision_fingerprint=canonical_hash({
                "schema_version": "native_ll_paired_facts.v1", "identity": identity.model_dump(mode="json"),
                "response": response.fingerprint if response else None,
                "availability": availability.fingerprint if availability else None,
            }),
        ))
    return NativeAvailabilityPrefix(anchor_fingerprint=anchor.fingerprint, decisions=tuple(decisions))
