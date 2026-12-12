"""Only project reviewed synthetic decisions. Never register a submission or trigger."""

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
    TournamentApplicationSubmissionBatchAuthority,
)
from tests.support.synthetic_squash_updates import EARLY


SCOPE = {"run_id": "run", "branch_id": "branch"}
EVENT = {**SCOPE, "event_id": EARLY.key}
REVIEW = "synthetic-entry-proposal.v2"


def _submission(request, player, week, evidence):
    return TournamentApplicationSubmissionAuthority(
        schema_version="tournament_application_submission_authority.v2",
        **EVENT, application_id=canonical_hash([request.head, EARLY.key, request.window, player]),
        player_id=player, entry_window=request.window, submission_week=week,
        decision_slot_ordinal=1,
        nr_tie_break_token=canonical_hash([REVIEW, EVENT, player]),
        validation_authority_id=REVIEW, validation_authority_fingerprint=evidence,
        provenance="Synthetic window and v87 checks only. Proposal outside live Tour.",
    )


def review_batch(request, inputs):
    """Use the native v2 wire shape after the pilot checks, one slot per selected week."""
    packages, tour, life = inputs
    evidence = canonical_hash({
        "kind": REVIEW, "scope": EVENT, "head": request.head,
        "package": packages.fingerprint, "tour": tour.fingerprint, "life": life.fingerprint,
        "window": request.window, "players": sorted(request.players),
        "week": tour.week.model_dump(mode="json"), "slot": 1,
    })
    rows = tuple(_submission(request, pid, tour.week, evidence) for pid in request.players)
    return TournamentApplicationSubmissionBatchAuthority.from_submissions(rows)


def _check_batch(batch, clock):
    if (batch.run_id, batch.branch_id) != (SCOPE["run_id"], SCOPE["branch_id"]):
        raise ValueError("Proposal for another Run or Branch")
    if not isinstance(batch.submission_week, RunWeekPosition) or batch.submission_week.calendar != clock:
        raise ValueError("Proposal requires the same native clock")
    for item in batch.submissions:
        _check_member(item, batch)


def _check_member(item, batch):
    if item.event_id != EARLY.key or item.validation_authority_id != REVIEW:
        raise ValueError("Expected this Edition's synthetic proposal")
    if item.submission_week != batch.submission_week:
        raise ValueError("An equal ordinal cannot substitute for the original week")
    if item.validation_authority_fingerprint != batch.submissions[0].validation_authority_fingerprint:
        raise ValueError("One decision slot requires a single source")


def field_rows(batches, clock):
    """Compress (week ordinal, local slot) only at the one-dimensional field boundary."""
    ordered = sorted(batches, key=lambda b: b.decision_position)
    if len({b.decision_position for b in ordered}) != len(ordered):
        raise ValueError("One simultaneous decision slot cannot span two proposals")
    rows = []
    for ordinal, batch in enumerate(ordered, 1):
        _check_batch(batch, clock)
        rows.extend(_field_row(item, ordinal) for item in batch.submissions)
    return tuple(rows)


def _field_row(item, ordinal):
    original = item.to_entry_field_application()
    return original.model_copy(update={"decision_slot_ordinal": ordinal})
