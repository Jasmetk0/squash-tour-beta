"""Audit public visibility of ordinary package editions at a Saved Run week."""
from collections import defaultdict
from types import SimpleNamespace

from beta_engine.application.calendar_announcement_batch import CalendarAnnouncementBatch
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.native_finals_admission import _records
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeTemplatePackage, verify_saved_template_selection,
)


def _visible_ids(weeks, transitions, rankings, *, current, as_of):
    """Group by expected week, including wrong-week witnesses for validation."""
    groups = defaultdict(list)
    events = defaultdict(list)
    for eid, week in weeks.items():
        groups[week.ordinal].append(eid)
    for transition in transitions:
        ids = transition.public_event.get("announced_edition_ids", [])
        if not isinstance(ids, list) or any(type(eid) is not str for eid in ids):
            raise ValueError("Malformed native public announcement")
        for ordinal in {weeks[eid].ordinal for eid in ids if eid in weeks}:
            events[ordinal].append(transition)

    visible = []
    for ordinal, ids in sorted(groups.items()):
        batch = CalendarAnnouncementBatch(weeks[ids[0]], tuple(sorted(ids)))
        snapshot = rankings.get(ordinal)
        state = SimpleNamespace(
            week=current, transitions=events[ordinal], rankings=() if snapshot is None else (snapshot,),
        )
        # Check every due publication even when querying an earlier cut.
        published = batch.public_ids(state, as_of=current)
        if ordinal <= as_of.ordinal:
            visible.extend(published)
    return tuple(visible)


def saved_template_announcements(runtime, request: NativeTemplatePackage, *, as_of: RunWeekPosition):
    """Return announced ordinary IDs only, in notice order, without future fields.

    Internal audit on an authenticated L5 Saved head. This function neither
    publishes a notice nor makes any Entry decision. Closed history and live
    records share the same World Event and Official snapshot checks.
    """
    history_lookup.check_history_head(runtime)
    current = runtime.signed.week
    if runtime.pending or runtime.state != runtime.signed:
        raise ValueError("TEMPLATE_NOTICE_CLEAN_SAVED_REQUIRED")
    if not isinstance(as_of, RunWeekPosition) or as_of.calendar != runtime.clock or as_of.ordinal > current.ordinal:
        raise ValueError("TEMPLATE_NOTICE_INVALID_CUT")
    packages = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    verify_saved_template_selection(request, packages)
    weeks = {spec.edition_id: spec.announcement_week for spec in runtime.native_qmain.editions}
    if set(weeks) != {item.source.edition_id for item in request.editions}:
        raise ValueError("TEMPLATE_NOTICE_SCOPE_MISMATCH")
    records = _records(runtime, "tour.transitions", runtime.signed.transitions, CalendarTourTransition)
    snapshots = runtime.rankings_at({w.ordinal for w in weeks.values() if w.ordinal <= current.ordinal})
    visible = _visible_ids(weeks, records, snapshots, current=current, as_of=as_of)
    history_lookup.check_history_head(runtime)
    return visible
