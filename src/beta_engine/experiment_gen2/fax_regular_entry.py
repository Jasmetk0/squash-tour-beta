"""Confirm regular FAX Entry against the two preceding weeks' saved receipts."""

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_entry_validation import validate_native_decisions
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.entries import EntryTarget
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.opening_main import REGULAR_SCOPE, regular_command
from beta_engine.domain.tournaments.prestart_entry import edition_version
from beta_engine.experiment_gen2.fax_regular_sources import (
    active_roster, authority_at, batch_from, closure, mains_from, no_application_slot, pending,
    previous, restore_cuts, reviewed_week, sources,
)
from beta_engine.experiment_gen2.fax_week_two import close_pair, window_decisions


def notices(entities, plans, week):
    return [
        {
            "event_id": plan.event_id, "week": week.model_dump(mode="json"),
            "edition_version": edition_version(entities[plan.event_id][0]),
            "main_open": plan.main_open.model_dump(mode="json"),
            "play_week": plan.play.model_dump(mode="json"),
            "host_country": entities[plan.event_id][1].host_country,
        }
        for plan in plans if plan.announcement == week
    ]


def _close_mains(runtime, life, prior, receipt, ids, command_id):
    batch = batch_from(receipt, prior, life.run_id, life.branch_id)
    rows = {eid: [] for eid in ids}
    for row in batch.submissions:
        if row.entry_window == "main":
            if row.event_id not in rows or row.submission_week != prior:
                raise ValueError("Wrong Main submission week or Edition")
            rows[row.event_id].append(row)
    if not all(rows.values()):
        raise ValueError("Cannot close missing Main sources")
    return [closure(authority_at(runtime, life.week, eid, command_id), group) for eid, group in rows.items()]


def _position(runtime, command):
    state = runtime.signed
    if runtime.pending or runtime.state != state or runtime.branch_id != runtime.pointer_id or state.slot_cursor:
        raise ValueError("Require the original Branch at the start of a clean Saved week")
    ready = pending(runtime).get("pending_opening_entry")
    if not ready or not ready["supported"]:
        raise ValueError("Missing or unsupported regular Entry position")
    if (command.data != REGULAR_SCOPE or command.edition_id is not None
            or command.command_id != regular_command(state.week)):
        raise ValueError(f"W{state.week.week} requires the exact regular FAX Entry command")
    life, _ = runtime._native_inputs()
    if life.week != state.week or life.fingerprint != state.lifecycle_fingerprint:
        raise ValueError("Entry roster differs from its owned week")
    return life


def _review_no_windows(life, plans, prior, last):
    """Continue signed public notices and Draws after all regular applications closed."""
    if prior == plans[-1].qualification:
        batch = batch_from(last, prior, life.run_id, life.branch_id)
        due = reviewed_week(plans, prior)
        if (set(last.result["entry"]["fields"]) != set(due["qualification"])
                or any(row.entry_window != "qualification" or row.event_id not in due["qualification"]
                       for row in batch.submissions)):
            raise ValueError("Invalid final regular Qualification")
    else:
        no_application_slot(last, prior, life.run_id, life.branch_id, plans)
    if last.result["entry"]["main_opened"] or last.result["entry"]["main_closed"]:
        raise ValueError("Unresolved Main before a Draw-only FAX week")


def resolve(runtime, command):
    life = _position(runtime, command)
    source = sources(runtime)
    due = reviewed_week(source[2], life.week)
    return _resolve_week(runtime, command, life, source, due)


def _resolve_week(runtime, command, life, source, due):
    """Native validation and cut reconstruction on an already reviewed schedule."""
    packages, entities, plans = source
    week = life.week
    prior = entry_position(week.calendar, week.ordinal - 1)
    earlier = entry_position(week.calendar, week.ordinal - 2)
    last = previous(runtime, prior)
    bulletin = last.result["entry"]
    if bulletin["announcements"] != notices(entities, plans, prior):
        raise ValueError("Missing, late or changed FAX public notice")
    applications = week.ordinal <= plans[-1].qualification.ordinal
    if applications:
        mains = mains_from(life, previous(runtime, earlier), due["qualification"])
        cuts = restore_cuts(runtime, prior, last, mains)
        closed = _close_mains(runtime, life, prior, last, due["main_close"], command.command_id)
    else:
        _review_no_windows(life, plans, prior, last)
        mains, cuts, closed = {}, {}, []
    occupied = {s.player_id for rows in mains.values() for s in rows}
    windows = ((EntryTarget.QUALIFICATION, due["qualification"], occupied),
               (EntryTarget.MAIN, due["main_open"], set()))
    roster = active_roster(runtime, packages, life)
    choices = window_decisions(runtime.world, life, entities, packages, roster,
                               tuple(window for window in windows if window[1]))
    resolved, batch = validate_native_decisions(
        life, choices, slot_ordinal=1,
        batch_fp=canonical_hash([d.model_dump(mode="json") for d in choices]),
        context=canonical_hash([due, closed, canonical_hash(bulletin), life.fingerprint]),
        policy_id="native_entry_concurrent.v1",
    )
    if applications != (batch is not None):
        raise ValueError("Missing or unexpected live FAX Entry decisions")
    fields = close_pair(cuts, mains, batch, life, entities) if applications else {}
    # Carry forward only still-live public host notices. Entry AI consumed
    # last week's announcements; this week's are for the next transition.
    known = [
        item for item in (*bulletin["prior_notices"], *bulletin["announcements"])
        if (item["play_week"]["season_index"], item["play_week"]["week"]) > (week.season_index, week.week)
    ]
    if week.ordinal == 59:
        from beta_engine.experiment_gen2.fax_finals_notice import planned, publication

        if planned(runtime):
            # The Finals host was already made public on entry into W60.
            known.append(publication(runtime)[3])
    return dict(
        schema_version="fax_regular_week.v1", week=week.model_dump(mode="json"),
        draws=list(due["draw"]), fields=fields, main_closed=closed, main_opened=list(due["main_open"]),
        announcements=notices(entities, plans, week), prior_notices=known,
        previous_entry=canonical_hash(bulletin),
        validation=resolved.model_dump(mode="json"),
        submission_batch_fingerprint=batch.fingerprint if applications else None,
    )


class RegularEntry(CalendarTourService):
    """Reuse the normal preview, confirmation, journal and replay contract."""

    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        root = getattr(checkpoint, "competition_root", None)
        return (getattr(root, "schema_version", None) == "fax_sporting_root.v1"
                and command.data == REGULAR_SCOPE and checkpoint.week == self.runtime.signed.week)

    def _apply(self, _session, _ctx, state, _authority, command, **kwargs):
        return state, {"command_id": command.command_id, "action": command.action,
                       "manual_save_required": True, "entry": resolve(self.runtime, command)}
