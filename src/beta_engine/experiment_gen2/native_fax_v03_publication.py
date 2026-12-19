"""Publish the owned FAX reference on a real native official Week Transition.

The source is a reservation/notice, not an installed Entry, Draw or match
authority. Advance only through its one public announcement; the next week
would open the first Entry window, so that transition remains blocked.
"""
from beta_engine.application.calendar_announcement_batch import CalendarAnnouncementBatch
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2.ledger import G2IntegrityError

NOTICE_KEY = "fax_v03_season_announcement"
NOTICE_SCHEMA = "fax_v03_season_announcement.v1"


def can_advance(source, week):
    return source.publication_enabled and week.ordinal < source.announcement.ordinal


def notice(source):
    evidence = source.evidence()
    return {
        "schema_version": NOTICE_SCHEMA,
        "package_id": evidence["package_id"],
        "source_fingerprint": evidence["source_fingerprint"],
        "design_fingerprint": evidence["design_fingerprint"],
        "target_season_index": evidence["target_season_index"],
        "week": source.announcement.model_dump(mode="json"),
        "edition_ids": evidence["planned_edition_ids"],
        "sporting_execution_ready": False,
    }


def include_preview(runtime, prepared):
    source = runtime.native_fax_reference
    preview, *rest = prepared
    successor = rest[-1]
    if successor.week.ordinal != runtime.state.week.ordinal + 1:
        raise ValueError("Reference publication requires a consecutive Week Transition")
    if successor.week != source.announcement:
        return prepared
    payload = {k: v for k, v in preview.items() if k != "preview_fingerprint"}
    payload["impact"] = {**payload["impact"], NOTICE_KEY: notice(source)}
    return {**payload, "preview_fingerprint": canonical_hash(payload)}, *rest


class ReferencePublisher(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _apply(self, *args, **kwargs):
        state, result = super()._apply(*args, **kwargs)
        source = self.runtime.native_fax_reference
        latest = state.transitions[-1]
        if latest.target_week != source.announcement:
            return state, result
        expected = notice(source)
        public = latest.public_event
        if result["impact"].get(NOTICE_KEY) != expected or public.get("announced_edition_ids") != []:
            raise ValueError("Reference publication differs from its reviewed atomic batch")
        transition = latest.model_copy(update={"public_event": {
            **public, NOTICE_KEY: expected, "announced_edition_ids": expected["edition_ids"],
        }})
        return state.model_copy(update={"transitions": (*state.transitions[:-1], transition)}), result


def signed_publication(runtime, source):
    """Only the signed Tour/receipt, never its Working Draft, makes a notice public."""
    state = runtime.signed
    at = source.announcement
    if not source.publication_enabled or state.week.ordinal < at.ordinal:
        return None
    if state.week != at:
        raise G2IntegrityError("Reference source cannot advance beyond its publication boundary")
    expected = notice(source)
    batch = CalendarAnnouncementBatch(at, tuple(expected["edition_ids"]))
    batch.public_ids(state, as_of=at)
    transition, = (t for t in state.transitions if t.target_week == at)
    receipt = next((r for r in state.receipts if r.command_id == transition.command_id), None)
    if receipt is None or transition.public_event.get(NOTICE_KEY) != expected:
        raise G2IntegrityError("Reference publication is missing its exact Saved notice and receipt")
    request = CalendarTourCommit.model_validate(receipt.request)
    command, result = request.command, receipt.result
    if (
        command.action != "transition" or command.data or command.edition_id is not None
        or request.explicit_confirmation is not True
        or command.command_id != transition.command_id or receipt.command_id != command.command_id
        or result.get("command_id") != command.command_id or result.get("action") != command.action
        or result.get("impact", {}).get(NOTICE_KEY) != expected
    ):
        raise G2IntegrityError("Reference batch differs from the confirmed transition receipt")
    return expected


def validate_saved_boundary(runtime, source):
    """Cold-open guard over the actual authenticated history and source."""
    week = runtime.state.week
    if (
        runtime.pointer_id != runtime.branch_id
        or week.ordinal > source.announcement.ordinal
        or runtime.windows["tour.editions"].count != 0
        or runtime.windows["tour.transitions"].count != week.ordinal
        or runtime.windows["tour.receipts"].count != week.ordinal
        or runtime.windows["cp.events"].count != week.ordinal
    ):
        raise G2IntegrityError("Reference publication history contains unsupported sporting operations")
    # Earlier closed windows must not contain even a partial/foreign notice.
    historical = (
        CalendarTourTransition.model_validate_json(runtime.sink.get_blob(digest))
        for digest in runtime.closed["tour.transitions"].element_digests(runtime.sink)
    )
    for ordinal, transition in enumerate(
        (*historical, *runtime.state.transitions), start=1,
    ):
        if transition.target_week.ordinal != ordinal:
            raise G2IntegrityError("Reference publication history is not consecutive")
        if transition.target_week == source.announcement:
            continue
        if (
            transition.public_event.get("announced_edition_ids") != []
            or NOTICE_KEY in transition.public_event
        ):
            raise G2IntegrityError("Reference history contains an early or foreign announcement")
    signed_publication(runtime, source)
