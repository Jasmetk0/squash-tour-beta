"""Audit public visibility of ordinary package editions at a Saved Run week."""
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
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


def _announcement_events(weeks, transitions):
    """Index by expected week so wrong-week witnesses are still checked."""
    events = defaultdict(list)
    for transition in transitions:
        ids = transition.public_event.get("announced_edition_ids", [])
        if not isinstance(ids, list) or any(type(eid) is not str for eid in ids):
            raise ValueError("Malformed native public announcement")
        for ordinal in {weeks[eid].ordinal for eid in ids if eid in weeks}:
            events[ordinal].append(transition)
    return events


@dataclass(frozen=True, slots=True)
class _NoticeCut:
    current: RunWeekPosition
    as_of: RunWeekPosition
    opening_ids: Collection[str] = ()


def _visible_ids(weeks, transitions, rankings, cut: _NoticeCut):
    """Group by expected week, including wrong-week witnesses for validation."""
    groups = defaultdict(list)
    for eid, week in weeks.items():
        groups[week.ordinal].append(eid)
    events = _announcement_events(weeks, transitions)
    visible = []
    for ordinal, ids in sorted(groups.items()):
        if ordinal < 0:
            if events[ordinal] or not set(ids).issubset(cut.opening_ids):
                raise ValueError("Missing or repeated historical announcement")
            visible.extend(sorted(ids))
            continue
        batch = CalendarAnnouncementBatch(weeks[ids[0]], tuple(sorted(ids)))
        snapshot = rankings.get(ordinal)
        state = SimpleNamespace(
            week=cut.current, transitions=events[ordinal], rankings=() if snapshot is None else (snapshot,),
        )
        # Check every due publication even when querying an earlier cut.
        published = batch.public_ids(state, as_of=cut.current)
        if ordinal <= cut.as_of.ordinal:
            visible.extend(published)
    return tuple(visible)


def _notice_position(runtime):
    if runtime.pending or runtime.state != runtime.signed:
        raise ValueError("TEMPLATE_NOTICE_CLEAN_SAVED_REQUIRED")
    if getattr(runtime, "_historical_decode_anchor", None) is not None:
        # A private ancestor is authenticated against its anchor, not today's draft.
        history_lookup.check_history_head(runtime)
        return runtime.head_id, runtime.head_root
    from beta_engine.experiment_gen2.ordinary_template_publication import saved_review_position

    return saved_review_position(runtime, "TEMPLATE_NOTICE")


def _notice_cut(runtime, as_of):
    current = runtime.signed.week
    if not isinstance(as_of, RunWeekPosition) or as_of.calendar != runtime.clock:
        raise ValueError("TEMPLATE_NOTICE_INVALID_CUT")
    if as_of.ordinal > current.ordinal:
        raise ValueError("TEMPLATE_NOTICE_INVALID_CUT")
    return current


def _notice_weeks(runtime, request):
    packages = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    verify_saved_template_selection(request, packages)
    weeks = {spec.edition_id: spec.announcement_week for spec in runtime.native_qmain.editions}
    if set(weeks) != {item.source.edition_id for item in request.editions}:
        raise ValueError("TEMPLATE_NOTICE_SCOPE_MISMATCH")
    return weeks


def saved_template_announcements(runtime, request: NativeTemplatePackage, *, as_of: RunWeekPosition):
    """Return announced ordinary IDs only, in notice order, without future fields.

    Internal audit on an authenticated L5 Saved head. This function neither
    publishes a notice nor makes any Entry decision. Closed history and live
    records share the same World Event and Official snapshot checks.
    """
    before = _notice_position(runtime)
    current = _notice_cut(runtime, as_of)
    weeks = _notice_weeks(runtime, request)
    records = _records(runtime, "tour.transitions", runtime.signed.transitions, CalendarTourTransition)
    opening = {item.source.edition_id for item in request.editions if item.opening_notice is not None}
    if opening:
        from beta_engine.experiment_gen2.native_entry_portfolio import verify_opening_notices

        verify_opening_notices(runtime, runtime.native_qmain, runtime.native_qmain.fingerprint)
    due = {w.ordinal for w in weeks.values() if 0 <= w.ordinal <= current.ordinal}
    snapshots = runtime.rankings_at(due) if due else {}
    visible = _visible_ids(weeks, records, snapshots, _NoticeCut(current, as_of, opening))
    if before != _notice_position(runtime):
        raise ValueError("TEMPLATE_NOTICE_SAVED_HEAD_CHANGED")
    return visible
