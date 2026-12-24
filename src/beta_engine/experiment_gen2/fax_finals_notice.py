"""Private v5 fixture. Publish the W60 Finals event at the actual W59 transition."""

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.calendar_tour_service import CalendarTourCommit, CalendarTourService
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.application.pre_alpha_fax_reference_finals import (
    FINALS_ID, FINALS_KEY, FaxReferenceFinalsPlan,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_regular_sources import sources


# Reviewed #2084 test input only. PLATINUM 080 remains unsupported.
PLAN = "db6a815b8aea0c8e5d5e1e9f76a94b7f90c5d70e04bb90cd93cfeb5fc4880a8b"


def planned(rt):
    if (rt.state.week.season_index or rt.state.week.week not in (59, 60, 61)
            or not getattr(rt.state, "opening_finals_race", None)):
        return None
    original = sources(rt)
    if not original:
        return None
    packages = original[0]
    version, = [v for v in packages.package_versions if v.package_id == CALENDAR]
    raw = version.provenance.get(FINALS_KEY)
    if raw is None:
        return None
    plan = FaxReferenceFinalsPlan.model_validate(raw)
    calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR)
    plan.validate_calendar(calendar.calendar.events)
    if (canonical_hash(raw) != PLAN or plan.planned_announcement().calendar != rt.clock
            or rt.state.opening_finals_race.best_n != plan.race_best_n):
        raise ValueError("Expected the original #2084 test plan and matching opening Race")
    event, = [e for e in calendar.calendar.events if e.event_id == FINALS_ID]
    return calendar, plan, event


def notice(plan, event):
    week = plan.planned_announcement()
    return dict(
        event_id=event.event_id, name=event.event_name, category=event.category,
        week=week.model_dump(mode="json"), host_country=event.host_country,
        play_week=entry_position(week.calendar, week.ordinal + 1).model_dump(mode="json"),
    )


def _check_receipt(receipt, transition, expected):
    if receipt is None or receipt.request.get("explicit_confirmation") is not True:
        raise ValueError("W60 publication requires a confirmed transition")
    command = CalendarTourCommit.model_validate(receipt.request).command
    result = receipt.result
    if (command.action != "transition" or result.get("action") != command.action
            or command.edition_id is not None or command.data
            or command.command_id != transition.command_id or receipt.command_id != command.command_id
            or result.get("command_id") != command.command_id):
        raise ValueError("W60 publication belongs to a different command")
    impact = result.get("impact")
    if not isinstance(impact, dict) or impact.get("fax_finals_announcement") != expected:
        raise ValueError("W60 receipt differs from the public event")


def publication(rt):
    signed = publication_if_planned(rt)
    if signed is None:
        raise ValueError("Missing W60 Finals plan")
    return signed


def publication_if_planned(rt):
    """Check the real transition and signed command on the one reviewed calendar."""
    source = planned(rt)
    if source is None:
        return None
    calendar, plan, event = source
    at = plan.planned_announcement()
    transition, = [t for t in rt.signed.transitions if t.target_week == at]
    receipt = next((r for r in rt.signed.receipts if r.command_id == transition.command_id), None)
    if receipt is None:
        receipt = rt.history_receipt(transition.command_id)
    expected = notice(plan, event)
    _check_receipt(receipt, transition, expected)
    if (transition.public_event.get("kind") != "week_transition_completed"
            or transition.public_event.get("fax_finals_announcement") != expected
            or transition.public_event["announced_edition_ids"].count(FINALS_ID) != 1
            or transition.public_event["source_command_id"] != transition.command_id
            or transition.public_event["week"] != expected["week"]
            or transition.public_event["ranking_fingerprint"] != transition.ranking_fingerprint):
        raise ValueError("Missing or altered W60 public event")
    return calendar, plan, transition, expected


def include_preview(rt, prepared):
    data = planned(rt)
    if not data:
        return prepared
    _, plan, event = data
    preview, *rest = prepared
    if rest[-1].week != plan.planned_announcement():
        raise ValueError("Wrong Finals announcement date")
    payload = {k: v for k, v in preview.items() if k != "preview_fingerprint"}
    payload["impact"] = {**payload["impact"], "fax_finals_announcement": notice(plan, event)}
    return {**payload, "preview_fingerprint": canonical_hash(payload)}, *rest


class FinalsPublisher(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _apply(self, *args, **kwargs):
        state, result = super()._apply(*args, **kwargs)
        data = planned(self.runtime)
        if not data:
            return state, result
        _, plan, event = data
        announcement = notice(plan, event)
        latest = state.transitions[-1]
        public = latest.public_event
        ids = public["announced_edition_ids"]
        if (result["impact"].get("fax_finals_announcement") != announcement
                or latest.target_week != plan.planned_announcement() or FINALS_ID in ids):
            raise ValueError("Missing or duplicated Finals announcement at publication")
        updated = {**public, "fax_finals_announcement": announcement,
                   "announced_edition_ids": [*ids, FINALS_ID]}
        transition = latest.model_copy(update={"public_event": updated})
        return state.model_copy(update={"transitions": (*state.transitions[:-1], transition)}), result
