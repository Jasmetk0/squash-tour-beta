"""One reviewed Best N amendment. The frozen opening and historical snapshots never change."""
import json
import re
from typing import Literal

from pydantic import Field

from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_tour import BestNAmendment, effective_policy
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio
from beta_engine.experiment_gen2.ranking_change_review import (
    RankingChangeReview, matches_transition, proposed_policy, review_change,
)


class AmendmentRequest(FrozenInput):
    schema_version: Literal["native_best_n_change.v1"]
    review: RankingChangeReview
    review_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


def _source(runtime):
    if not isinstance(runtime.native_qmain, EntryPortfolio):
        raise ValueError("RANKING_AMENDMENT_REQUIRES_ENTRY_PORTFOLIO")
    packages = load_saved_run_package_state(runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id)
    source = packages.package_versions[-1].provenance.get("synthetic_ordinary_input")
    if not source or not source.get("ranking_timeline"):
        raise ValueError("RANKING_AMENDMENT_REQUIRES_VERSIONED_PACKAGE")
    return source


def _check_position(rt, command):
    rt._check_head()
    if (command.edition_id is not None or command.expected_saved_head != rt.head_id
            or command.expected_tour_fingerprint != rt.tour_fingerprint
            or command.expected_checkpoint_fingerprint != rt.cp_fp
            or not command.audit_reason.strip() or not command.operator_label.strip()):
        raise ValueError("RANKING_AMENDMENT_POSITION_MISMATCH")
    data = AmendmentRequest.model_validate_json(json.dumps(command.data))
    witness = data.review.transition
    if (witness is None or witness.command.command_id == command.command_id
            or witness.command.command_id in rt.receipt_ids):
        raise ValueError("RANKING_AMENDMENT_REQUIRES_UNUSED_TRANSITION")
    return data


def _result(event):
    return {"action": "policy", "command_id": event.command_id, "amendment": event.model_dump(mode="json")}


def _event(state, command_id, data, proposed, decided):
    request = data.review
    target = RunWeekPosition(calendar=decided.calendar, season_index=request.season_index, week=request.week)
    prior = effective_policy(state, decided).ranking
    return BestNAmendment(command_id=command_id, decided_week=decided, effective_week=target,
                          ranking=proposed_policy(prior, request), review_fingerprint=data.review_fingerprint,
                          proposed_fingerprint=proposed)


class RankingAmendmentService:
    def __init__(self, runtime):
        self.runtime = runtime

    def prepare(self, command):
        rt = self.runtime
        data = _check_position(rt, command)
        source = _source(rt)
        report = review_change(rt, data.review, in_step=True)
        if data.review_fingerprint != report["review_fingerprint"]:
            raise ValueError("RANKING_AMENDMENT_STALE_IMPACT")
        if source.get("entry_ranking") and report["entry_references"]:
            raise ValueError("RANKING_AMENDMENT_PINNED_ENTRY_REFERENCE")
        event = _event(rt.state, command.command_id, data, report["projection"]["proposed_fingerprint"], rt.state.week)
        impact = {"review": report, "amendment": event.model_dump(mode="json")}
        preview = {"schema_version": "calendar_tour_command_preview.v1", "run_id": rt.run_id,
                   "branch_id": rt.branch_id, "command": command.model_dump(mode="json"),
                   "week": rt.state.week.model_dump(mode="json"), "edition": None, "impact": impact}
        preview["preview_fingerprint"] = canonical_hash(preview)
        return preview, None, rt.state, event, None

    def _apply(self, session, ctx, state, authority, command, *, transition_candidate):
        events = (*state.ranking_amendments, authority)
        planned = state.model_copy(update={"ranking_amendments": events})
        return self.runtime._validate_tour(planned), _result(authority)


def verify_saved_amendments(rt):
    """Check the ordered frame against its window or closed receipts. Replay also redoes the projection."""
    _source(rt)
    events = rt.state.ranking_amendments
    ids = tuple(event.command_id for event in events)
    receipts = {receipt.command_id: receipt for receipt in rt.iter_history_receipts(ids)}
    for event in events:
        receipt = receipts.get(event.command_id)
        expected = _result(event)
        if not receipt or receipt.result != expected or canonical_bytes(receipt.result) != canonical_bytes(expected):
            raise G2IntegrityError("Missing or divergent Best N receipt")
        _verify_confirmed_amendment(rt.state, event, receipt.request)
    published = tuple(
        (event.effective_week.ordinal, event.proposed_fingerprint) for event in events
        if event.effective_week.ordinal <= rt.state.week.ordinal
    )
    _verify_publications(rt, published)


def _verify_publications(rt, published):
    if not published:
        return

    def ordinal(snapshot):
        return rt.clock.ordinal(snapshot.week.season_index, snapshot.week.week)

    snapshots = {ordinal(snapshot): snapshot for snapshot in rt.state.rankings}
    closed = None
    for week, fingerprint in published:
        snapshot = snapshots.get(week)
        if snapshot is None:
            # Closed ranking weeks are contiguous. Open only the selected row
            # and compare it immediately, without retaining archived rankings.
            if closed is None:
                first = rt.summary["facts"]["initial_ranking_ordinal"]
                closed = first, rt.closed["tour.rankings"].element_digests(rt.sink)
            first, digests = closed
            index = week - first
            if not 0 <= index < len(digests):
                raise G2IntegrityError("Best N effective week has no Saved ranking publication")
            payload = history_lookup.read(rt.sink, digests[index])
            snapshot = CalendarOfficialRankingSnapshot.model_validate_json(payload)
            history_lookup.owned(rt, snapshot)
        if ordinal(snapshot) != week or snapshot.fingerprint != fingerprint:
            raise G2IntegrityError("Best N amendment differs from its Saved ranking publication")


def _same_publication(event, command, review):
    witness = review.transition
    if witness is None or witness.command.command_id == command.command_id:
        return False
    if event.effective_week.ordinal != event.decided_week.ordinal + 1:
        return False
    return matches_transition(
        witness.command, event.effective_week, command.expected_saved_head,
        command.expected_tour_fingerprint, command.expected_checkpoint_fingerprint,
    )


def _verified_policy_command(request):
    if not isinstance(request, dict) or request.get("explicit_confirmation") is not True:
        raise G2IntegrityError("Best N receipt lacks an explicit confirmation")
    confirmation = CalendarTourCommit.model_validate(request)
    command = confirmation.command
    # The live path binds a real Tour digest and a non-blank audit identity.
    # Agreement between two missing digests cannot establish that position.
    if (
        not confirmation.matches_request(request)
        or command.action != "policy"
        or command.edition_id is not None
        or re.fullmatch(r"[a-f0-9]{64}", command.expected_tour_fingerprint or "") is None
        or not command.audit_reason.strip()
        or not command.operator_label.strip()
    ):
        raise G2IntegrityError("Best N event differs from its confirmed request")
    return command


def _verify_confirmed_amendment(state, event: BestNAmendment, request) -> None:
    command = _verified_policy_command(request)
    data = AmendmentRequest.model_validate_json(json.dumps(command.data))
    expected = _event(state, command.command_id, data, event.proposed_fingerprint, event.decided_week)
    same_revision = command.expected_saved_head == data.review.expected_revision
    if event != expected or not same_revision or not _same_publication(event, command, data.review):
        raise G2IntegrityError("Best N event differs from its confirmed request")
