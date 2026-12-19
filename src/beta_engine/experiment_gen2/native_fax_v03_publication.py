"""Publish the owned FAX reference on a real native official Week Transition.

The source is a reservation/notice, not an installed Entry, Draw or match
authority. Advance only through its one public announcement; the next week
would open the first Entry window, so that transition remains blocked.
"""
from beta_engine.application.calendar_announcement_batch import CalendarAnnouncementBatch
from beta_engine.application.fax_reference_v03_entry_plan import build_fax_v03_preseason_plan
from beta_engine.domain.tournaments.edition_entry_timing import entry_window_at, resolve_entry_timing
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2.ledger import G2IntegrityError

NOTICE_KEY = "fax_v03_season_announcement"
NOTICE_SCHEMA = "fax_v03_season_announcement.v1"


def can_advance(source, week):
    if not source.publication_enabled:
        return False
    announcement = source.announcement
    return week.calendar == announcement.calendar and week.ordinal < boundary_ordinal(source)


def boundary_ordinal(source):
    return source.announcement.ordinal + int(source.entry_enabled) + int(source.second_entry_enabled)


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
    if state.week.calendar != at.calendar or state.week.ordinal > boundary_ordinal(source):
        raise G2IntegrityError("Reference source cannot advance beyond its publication boundary")
    expected = notice(source)
    batch = CalendarAnnouncementBatch(at, tuple(expected["edition_ids"]))
    batch.public_ids(state, as_of=at)
    transition, = (t for t in state.transitions if t.target_week == at)
    receipt = next((r for r in state.receipts if r.command_id == transition.command_id), None)
    if (
        receipt is None or transition.public_event.get(NOTICE_KEY) != expected
        or transition.public_event.get("announced_edition_ids") != expected["edition_ids"]
    ):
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
    first_due = source.entry_enabled and week.ordinal >= source.announcement.ordinal + 1
    second_due = source.second_entry_enabled and week.ordinal == source.announcement.ordinal + 2
    allowed_extra = (1, 2) if second_due else (0, 1) if first_due else (0,)
    if (
        runtime.pointer_id != runtime.branch_id
        or week.ordinal > boundary_ordinal(source)
        or runtime.windows["tour.editions"].count != 0
        or runtime.windows["tour.transitions"].count != week.ordinal
        or runtime.windows["tour.receipts"].count - week.ordinal not in allowed_extra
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
    if source.entry_enabled:
        from beta_engine.experiment_gen2.native_fax_v03_first_entry import signed_entry

        entry = signed_entry(runtime, source)
        second = None
        if second_due:
            from beta_engine.experiment_gen2.native_fax_v03_second_entry import signed_second

            if entry is None:
                raise G2IntegrityError("Second Main needs the historical first Saved slot")
            second = signed_second(runtime, source)
        if runtime.windows["tour.receipts"].count != week.ordinal + int(entry is not None) + int(second is not None):
            raise G2IntegrityError("Reference Entry receipt count differs from the Saved authority")


def publication_read(runtime, source):
    """Project a compact, date-accurate catalog only from the Saved notice.

    This is visibility of planned reservations, not an installed Entry list.
    Calendar metadata is carried once, rather than repeated per date.
    """
    public = signed_publication(runtime, source)
    if public is None:
        return None, None
    payload = source.document.entities[0].payload
    design = payload["design"]
    plan = build_fax_v03_preseason_plan(
        design=design, calendar=source.announcement.calendar,
        target_season_index=payload["target_season_index"],
    )
    at = runtime.signed.week
    def date(position):
        return {"season_index": position.season_index, "week": position.week}
    records = []
    for row, item in zip(design["editions"], plan.ordinary, strict=True):
        if item.event_id != f"FAX-V03-{row['id']}":
            raise G2IntegrityError("Reference catalog differs from its owned Edition identity")
        records.append({
            "event_id": item.event_id,
            "category_code": row["category_code"],
            "main_entrants": row["main_draw_size"],
            "qualification_entrants": row["qualification_draw_size"],
            "qualifier_spots": row["qualifier_spots"],
            "main_wild_cards": row["main_wild_cards"],
            "qualification_wild_cards": row["qualification_wild_cards"],
            "main_byes": row["main_byes"],
            "main_seeds": row["main_seeds"],
            "planned_entry_window": entry_window_at(resolve_entry_timing(item.timing, item.first_play), at),
            "entry_execution_ready": False,
            "main_open": date(item.timing.main_open),
            "main_close": date(item.main_close),
            "qualification_open": date(item.qualification_open),
            "qualification_close": date(item.qualification_close),
            "stabilization_start": date(item.stabilization_start),
            "stabilization_end": date(item.stabilization_end),
            "draw": date(item.draw),
            "first_play": date(item.first_play),
            "ranking_completed_week": date(item.ranking_completed_week),
            "ranking_publication_week": date(item.ranking_publication_week),
            "qualification_round_days": row["qualification_round_days"],
            "main_round_days": row["main_round_days"],
        })
    finals = design["finals"]
    records.append({
        "event_id": plan.finals_event_id,
        "category_code": finals["category_code"],
        "main_entrants": finals["main_draw_size"],
        "qualification_entrants": 0,
        "planned_entry_window": "race_only",
        "entry_execution_ready": False,
        "race_cutoff": date(plan.finals_race_cutoff),
        "group_count": finals["group_count"],
        "players_per_group": finals["players_per_group"],
        "advance_per_group": finals["advance_per_group"],
        "group_round_days": finals["group_round_days"],
        "semifinal_day": finals["semifinal_day"],
        "final_day": finals["final_day"],
    })
    if [row["event_id"] for row in records] != public["edition_ids"]:
        raise G2IntegrityError("Reference catalog differs from its Saved publication")
    return public, {
        "schema_version": "fax_v03_saved_reference_catalog.v1",
        "source_fingerprint": public["source_fingerprint"],
        "calendar": at.calendar.to_metadata(),
        "target_season_index": plan.finals_race_cutoff.season_index,
        "editions": records,
        "sporting_execution_ready": False,
    }
