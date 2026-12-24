"""Read-only evidence inventory after the approved pair. Never a Draw authority."""

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.fax_opening_history import CALENDAR, following_plan
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.prestart_history import historical_records
from beta_engine.domain.tournaments.edition_entry_timing import (
    PrestartEntryTiming,
    parse_entry_timing,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.fax_reference_player_draw import (
    fax_reference_entry_capacity,
)
from beta_engine.domain.tournaments.prestart_entry import (
    ANNOUNCEMENT,
    BINDING,
    PublicAnnouncement,
    edition_version,
    resolve_records,
    unbound_edition,
)
from beta_engine.domain.tournaments.prestart_participation import (
    OutsideEntryWindow,
    participation_index,
)


def _diagnose_missing_timing(packages, entity, overrides, issues):
    issues.append("entry_timing_missing")
    if not any(
        n.event_id == entity.source_entity_id
        and n.edition_version == edition_version(entity)
        for n in historical_records(packages, ANNOUNCEMENT, PublicAnnouncement)
    ):
        issues.append("announcement_missing")
    # No date to look up yet. A YW31 record on the Branch proves nothing here.
    issues.append("ranking_publication_unresolved")
    if BINDING in overrides:
        issues.append("orphaned_binding")


def _binding(packages, entity, play, issues):
    overrides = entity.payload["event_level_overrides"]
    raw = overrides.get("entry_timing")
    if raw is None:
        _diagnose_missing_timing(packages, entity, overrides, issues)
        return None, None
    try:
        timing = parse_entry_timing(raw)
        if not isinstance(timing, PrestartEntryTiming):
            issues.append("prestart_timing_invalid")
            return None, None
        dates = resolve_entry_timing(timing, play)
    except ValueError:
        issues.append("prestart_timing_invalid")
        return None, None
    publication = dates["ranking_publication_week"].model_dump(mode="json")
    try:
        binding, missing = resolve_records(packages, entity, timing, play)
    except ValueError:
        issues.append("historical_records_invalid_or_ambiguous")
        return None, publication
    issues.extend(row["code"] for row in missing)
    if binding and (
        overrides.get(BINDING) != binding.model_dump(mode="json")
        or "native_announcement_week" in overrides
    ):
        issues.append("historical_binding_mismatch")
        return None, publication
    return binding, publication


def _check_action(record, binding, play, life, professional):
    if professional is None:
        return "turn_pro_missing"
    try:
        record.verify(
            binding=binding, play=play, lifecycle=life, professional=professional
        )
    except OutsideEntryWindow:
        return "application_outside_window"
    except ValueError:
        try:
            require_professional_for_entry(
                life, record.player_id, record.effective, historical=professional
            )
        except ValueError:
            return "turn_pro_invalid_at_action"
        return "participation_evidence_mismatch"
    return None


def _register(record, applications, nominations, issues):
    if record.action == "definitive_wc":
        nominations.add(record.player_id)
        return
    if record.player_id in applications:
        issues.append("duplicate_application")
    applications.add(record.player_id)


def _check_counts(capacity, applications, nominations, issues):
    if not applications:
        issues.append("applications_missing")
    if len(nominations) < capacity.wild_card_slots:
        issues.append("wc_nominations_missing")
    elif len(nominations) > capacity.wild_card_slots:
        issues.append("wc_capacity_exceeded")
    minimum = capacity.direct_main_slots + capacity.qualification_draw_size
    if applications and len(applications - nominations) < minimum:
        issues.append("insufficient_distinct_applicants")
    return minimum


def review_evidence(packages, entity, play, life, capacity, actions, professionals):
    """Check every raw decision, including applicants below the eventual cut.

    A Main application needs no second Q record. A definitive WC is a separate
    dated decision even when the recipient also applied.
    """
    issues = []
    binding, required = _binding(packages, entity, play, issues)
    applications = set()
    nominations = set()
    invalid = []
    for record in actions:
        if record.event_id != entity.source_entity_id:
            continue
        _register(record, applications, nominations, issues)
        if not binding:
            continue
        error = _check_action(
            record, binding, play, life, professionals.get(record.player_id)
        )
        if error:
            issues.append(error)
            invalid.append({"record_id": record.record_id, "code": error})
    minimum = _check_counts(capacity, applications, nominations, issues)
    return {
        "event_id": entity.source_entity_id,
        "edition_version": edition_version(entity),
        "play_week": play.week,
        "play_year_week": play.calendar_position.year_week,
        "required_publication": required,
        "publication_fingerprint": binding.publication.fingerprint if binding else None,
        "applicants": len(applications),
        "minimum_non_wc_applicants": minimum,
        "wc_nominations": len(nominations),
        "wc_slots": capacity.wild_card_slots,
        "invalid_decisions": sorted(invalid, key=lambda row: row["record_id"]),
        "evidence_issues": sorted(set(issues)),
    }


def _following_event(packages, calendar, eid):
    (event,) = [e for e in calendar.events if e.event_id == eid]
    (entity,) = [
        e
        for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id == eid
    ]
    return event, entity


def _following_sources(packages, calendar, eid, week, plan, clock):
    event, entity = _following_event(packages, calendar, eid)
    play = entry_position(clock, week - 1)
    if event.season != plan["season"]:
        raise ValueError("Changed following FAX Edition")
    if (event.start_season_week, event.end_season_week) != (week, week):
        raise ValueError("Changed following FAX Edition")
    if event.year_week != play.calendar_position.year_week:
        raise ValueError("Changed following FAX Edition")
    if unbound_edition(entity).content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("Changed following FAX Edition")
    return event, entity, play


def review_following_editions(packages, life):
    clock = life.week.calendar
    plan = opening_plan_for(packages, CALENDAR)
    if not plan or (
        clock.start_year,
        clock.weeks_per_year,
        clock.season_start_year_week,
    ) != (plan["calendar_year"], 61, plan["play_year_week"]):
        raise ValueError("Expected the planned FAX test Calendar")
    calendar = CalendarPackageRunAdapter.project_calendar(
        packages, package_id=CALENDAR
    ).calendar
    actions = participation_index(packages)
    professionals = historical_professionals(packages)
    following = following_plan(packages)
    reviews = []
    for eid, week in (("FAX-ACCEPT-WT-003", 2), ("FAX-ACCEPT-WT-004", 3)):
        event, entity, play = _following_sources(packages, calendar, eid, week, plan, clock)
        review = review_evidence(
            packages,
            entity,
            play,
            life,
            fax_reference_entry_capacity(event),
            actions.values(),
            professionals,
        )
        # The approved v1 schedule covers 001/002 only. Even a coherent
        # imported binding cannot extend that decision.
        review["covered_by_opening_plan"] = eid in plan["edition_ids"]
        review["covered_by_following_plan"] = bool(
            following and eid in following["editions"]
        )
        reviews.append(review)
    return reviews
