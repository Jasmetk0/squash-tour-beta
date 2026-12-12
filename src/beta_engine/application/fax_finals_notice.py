"""Publish the reviewed FAX Finals before the Saved Main-only Draw exists."""

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.pre_alpha_fax_reference_finals import (
    FINALS_ID,
    FINALS_KEY,
    FaxReferenceFinalsPlan,
)
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.fax_reference_player_draw import FINALS_DRAW_INPUT_VERSIONS
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


def _reviewed_event(state, payload):
    packages = load_saved_run_package_state(
        payload, run_id=state.run_id, branch_id=state.branch_id,
    )
    if packages is None:
        raise ValueError("Missing native FAX Calendar for public announcement")
    adapter = CalendarPackageRunAdapter
    package_id = adapter.package_id_for_season("2000/2001")
    version, = (v for v in packages.package_versions if v.package_id == package_id)
    raw = version.provenance.get(FINALS_KEY)
    if raw is None:
        return None
    plan = FaxReferenceFinalsPlan.model_validate(raw)
    if plan.race_best_n != state.opening_finals_race.best_n:
        raise ValueError("Opening Race differs from the planned Finals")
    projection = adapter.project_calendar(packages, package_id=package_id)
    plan.validate_calendar(projection.calendar.events)
    entity, = (
        e for e in packages.entities
        if e.source_package_id == package_id and e.source_entity_id == FINALS_ID
    )
    if entity.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("Edited FAX Finals require a new Calendar review")
    return next(e for e in projection.calendar.events if e.event_id == FINALS_ID)


def _public_notice(event):
    return {
        "edition_id": event.event_id,
        "name": event.event_name,
        "season_index": 0,
        "play_week": event.season_week,
        "source_event_fingerprint": canonical_hash(event.model_dump(mode="json")),
    }


def publish_finals_notice(state, payload, target, public):
    """Called by the real transition and its independent native command replay."""
    if (target.season_index, target.week) != (0, 60):
        return
    if getattr(state, "opening_finals_race", None) is None:
        return
    event = _reviewed_event(state, payload)
    if event is None:
        return
    if target != FaxReferenceFinalsPlan.planned_announcement():
        raise ValueError("Unexpected Finals announcement clock")
    if any(a.edition.edition_id == FINALS_ID for a in state.editions):
        raise ValueError("The reviewed Finals cannot be adopted before announcement")
    if any(FINALS_ID in t.public_event["announced_edition_ids"] for t in state.transitions):
        raise ValueError("Duplicate FAX Finals announcement")
    public["announced_edition_ids"].append(FINALS_ID)
    public["fax_finals_notice"] = _public_notice(event)


def require_finals_notice(state, binding, notice, play):
    """Use exactly one prior public event, never the Calendar date alone."""
    event = binding.source_event
    if (
        getattr(state, "opening_finals_race", None) is None
        or binding.draw_input.schema_version not in FINALS_DRAW_INPUT_VERSIONS
        or event.event_id != FINALS_ID
        or play != state.week
        or (play.season_index, play.week) != (0, 61)
        or notice != FaxReferenceFinalsPlan.planned_announcement()
    ):
        raise ValueError("Expected reviewed native FAX Finals at W61")
    publications = [
        t for t in state.transitions
        for eid in t.public_event.get("announced_edition_ids", ())
        if eid == FINALS_ID
    ]
    if len(publications) != 1:
        raise ValueError("Expected a single public Finals announcement")
    transition = publications[0]
    public = transition.public_event
    if (
        transition.target_week != notice
        or public.get("kind") != "week_transition_completed"
        or public.get("week") != notice.model_dump(mode="json")
        or public.get("source_command_id") != transition.command_id
        or public.get("ranking_fingerprint") != transition.ranking_fingerprint
        or public.get("fax_finals_notice") != _public_notice(event)
    ):
        raise ValueError("Saved Finals Draw differs from its public W60 announcement")
