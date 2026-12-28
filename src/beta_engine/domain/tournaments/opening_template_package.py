"""An archived notice, optionally a Main application, and an in-Run publication.

The Calendar document records facts before W1. It never contains a prospective
Official snapshot and it never registers an Edition in a live Portfolio.
"""
import json
from typing import Literal

from pydantic import Field

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.players.prestart_turn_pro import TURN_PRO, PrestartTurnPro
from beta_engine.domain.prestart_history import historical_records
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingTemplate
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate, project_entry_timing_template,
)
from beta_engine.domain.tournaments.opening_main import (
    AnnouncedOpeningMain, OpeningMainTiming, VariableOpeningMainTiming,
)
from beta_engine.domain.tournaments.prestart_entry import (
    ANNOUNCEMENT, BINDING, PublicAnnouncement, edition_version,
)
from beta_engine.domain.tournaments.prestart_participation import (
    PARTICIPATION, HistoricalEntryReview, PrestartParticipation, participation_index, require_distinct_slot_actions,
)
from beta_engine.domain.tournaments.prestart_template import calendar_template_play
from beta_engine.domain.tournaments.prestart_template_package import (
    check_history_actions, history_document, require_saved_history_document, unique_edition_selections,
)


class OpeningSelection(FrozenInput):
    template: EntryTimingTemplate
    edition: EntryTimingEditionRef
    notice: PublicAnnouncement


class OpeningEntrySource(FrozenInput):
    schema_version: Literal["opening_entry_source.v1"] = "opening_entry_source.v1"
    package_id: str
    revision: int = Field(ge=1)
    selections: tuple[OpeningSelection, ...] = Field(min_length=1)
    entry_ranking: EntryRankingTemplate
    professionals: tuple[PrestartTurnPro, ...] = ()
    actions: tuple[PrestartParticipation, ...] = ()


def project_opening_timing(*, template, edition, schedule_fingerprint, first_play):
    plan = project_entry_timing_template(
        template=template, edition=edition, schedule_fingerprint=schedule_fingerprint, first_play=first_play,
    )
    dates = plan.nominal_ordinals
    initial = _uses_initial_publication(plan)
    timing = _opening_timing(template, dates, first_play.calendar, initial)
    resolved = timing.resolve(first_play)
    _check_opening_dates(resolved, dates, initial)
    if resolved["ranking_publication_week"].ordinal != dates.main_ranking_publication:
        raise ValueError("OPENING_PUBLICATION_MISMATCH")
    return timing


def _require_live_opening_reference(plan):
    dates = plan.nominal_ordinals
    if plan.blockers != ("PRESTART_BINDING_REQUIRED",) or dates.announcement >= 0:
        raise ValueError("OPENING_STANDARD_LIVE_REFERENCE_REQUIRED")
    if dates.main_ranking_publication < 0 or dates.first_operation != dates.main_open:
        raise ValueError("OPENING_STANDARD_LIVE_REFERENCE_REQUIRED")
    return dates


def _uses_initial_publication(plan):
    dates = _require_live_opening_reference(plan)
    rule = plan.template.ranking_reference_rule
    if rule == "single-main-close.v1":
        return False
    if rule == "single-explicit-publication.v1" and _closes_on_first_publication(dates):
        return True
    raise ValueError("OPENING_STANDARD_LIVE_REFERENCE_REQUIRED")


def _closes_on_first_publication(dates):
    return dates.main_open < 0 and (dates.main_close, dates.main_ranking_publication) == (0, 0)


def _opening_timing(template, dates, clock, initial):
    positions = dict(
        announcement=entry_position(clock, dates.announcement),
        main_open=entry_position(clock, dates.main_open),
        draw=entry_position(clock, dates.draw),
    )
    if not initial and (template.main_duration_weeks, template.qualification_duration_weeks) == (2, 1):
        return OpeningMainTiming(**positions)
    return VariableOpeningMainTiming(
        schema_version="opening_main_timing.v3" if initial else "opening_main_timing.v2", **positions,
        main_duration_weeks=template.main_duration_weeks,
        qualification_duration_weeks=template.qualification_duration_weeks,
    )


def _check_opening_dates(resolved, dates, initial):
    keys = ("main_close", "qualification_open", "qualification_close", "final_commitment")
    if any(resolved[key].ordinal != getattr(dates, key) for key in keys):
        raise ValueError("OPENING_TIMING_MISMATCH")
    completed = resolved["default_ranking_completed_week"]
    if not _matches_completed_week(completed, dates.default_ranking_completed_week, initial):
        raise ValueError("OPENING_TIMING_MISMATCH")


def _matches_completed_week(completed, expected, initial):
    if initial:
        return completed is None and expected == -1
    return completed is not None and completed.ordinal == expected


def _review(selected, state, lifecycle):
    entity, play = calendar_template_play(state, selected.edition, lifecycle.week.calendar)
    overrides = entity.payload.get("event_level_overrides", {})
    if any(key in overrides for key in (BINDING, "entry_timing", "entry_timing_review", "native_announcement_week")):
        raise ValueError("OPENING_COMPETING_TIMING")
    version = edition_version(entity)
    timing = project_opening_timing(
        template=selected.template, edition=selected.edition, schedule_fingerprint=version, first_play=play,
    )
    binding = AnnouncedOpeningMain(timing=timing, announcement=selected.notice)
    binding.verify(run_id=state.run_id, branch_id=state.branch_id, event_id=selected.edition.edition_id,
                   version=version, play=play)
    return HistoricalEntryReview(binding, play, lifecycle)


def _check_main_actions(actions, reviews):
    # Avoid treating missing decisions as an empty Main list.
    earlier = {eid for eid, r in reviews.items() if r.binding.timing.main_open.ordinal < 0}
    if any(a.action != "main" for a in actions) or {a.event_id for a in actions} != earlier:
        raise ValueError("OPENING_ARCHIVED_MAIN_SCOPE")


def _check_notices(state, reviews, expected):
    found = [n for n in historical_records(state, ANNOUNCEMENT, PublicAnnouncement) if n.event_id in reviews]
    if len(found) != len(expected) or {r.fingerprint for r in found} != {r.fingerprint for r in expected}:
        raise ValueError("OPENING_NOTICE_CONFLICT")


def _opening_reviews(source, state, lifecycle):
    reviews = {}
    definitions = {}
    for event, selected in unique_edition_selections(source.selections):
        template = selected.template
        key = template.template_id, template.revision
        if definitions.setdefault(key, template.fingerprint) != template.fingerprint:
            raise ValueError("OPENING_TEMPLATE_CONFLICT")
        review = _review(selected, state, lifecycle)
        dates = review.binding.timing.resolve(review.play)
        source.entry_ranking.at_publication(dates["ranking_publication_week"])
        reviews[event] = review
    return reviews


def _validated_source(source, state, lifecycle, *, saved):
    source = OpeningEntrySource.model_validate_json(source.model_dump_json())
    if not lifecycle.policy.requires_turn_pro:
        raise ValueError("OPENING_V87_LIFECYCLE_REQUIRED")
    if not saved and any(v.package_id == source.package_id for v in state.package_versions):
        raise ValueError("PRESTART_HISTORY_ALREADY_BOUND")
    return source


def _checked(source, state, lifecycle, *, saved):
    source = _validated_source(source, state, lifecycle, saved=saved)
    reviews = _opening_reviews(source, state, lifecycle)
    _check_main_actions(source.actions, reviews)
    notices = tuple(s.notice for s in source.selections)
    _check_notices(state, reviews, notices if saved else ())
    check_history_actions(source, state, lifecycle, reviews, saved=saved)
    document = history_document(source, state, notices=notices)
    if saved:
        require_saved_history_document(document, state)
    else:
        _check_import_slots(source, state)
    return document, reviews


def _check_import_slots(source, state):
    # The native validator freezes every Edition sharing this week and slot.
    slots = {}
    for row in source.actions:
        slots.setdefault((row.effective.ordinal, row.decision_slot_ordinal), []).append(row)
    if not slots:
        return
    for row in participation_index(state).values():
        if row.action == "definitive_wc":
            continue
        group = slots.get((row.effective.ordinal, row.decision_slot_ordinal))
        if group and row.effective == group[0].effective:
            group.append(row)
    for actions in slots.values():
        require_distinct_slot_actions(actions)


def compile_opening_entry(source, *, state, lifecycle):
    """Prepare a Calendar entry_history document for ordinary preview and Save."""
    document, _ = _checked(source, state, lifecycle, saved=False)
    return document


def verify_saved_opening_reviews(source, *, state, lifecycle):
    """Authenticate the complete roster before the native slot planner uses its windows."""
    _, reviews = _checked(source, state, lifecycle, saved=True)
    return reviews


def verify_saved_opening_entry(source, *, state, lifecycle, event_id):
    """Check all event bindings before exposing a single reviewed notice."""
    reviews = verify_saved_opening_reviews(source, state=state, lifecycle=lifecycle)
    if event_id not in reviews:
        raise ValueError("OPENING_UNKNOWN_EDITION")
    review = reviews[event_id]
    return review.binding, review.play


def _saved_opening_source(version, entities):
    # Reconstruct only the document that owns the decisions. The verifier
    # below also checks all entities, external Turn Pro references and the
    # original package fingerprint, including the complete timing selection.
    return OpeningEntrySource.model_validate_json(json.dumps({
        "schema_version": version.provenance["schema"],
        "package_id": version.package_id,
        "revision": version.source_version,
        "selections": version.provenance.get("selections"),
        "entry_ranking": version.provenance.get("entry_ranking"),
        "professionals": [e.payload for e in entities if e.entity_kind == TURN_PRO],
        "actions": [e.payload for e in entities if e.entity_kind == PARTICIPATION],
    }))


def _slot_sources(state, actions):
    """Retain package and entity order used for Saved fingerprints."""
    versions = [v for v in state.package_versions if v.provenance.get("schema") == "opening_entry_source.v1"]
    if not versions:
        return
    ids = {action.record_id for action in actions}
    packages = _opening_entities(versions, state.entities)
    for version in versions:
        entities = packages[version.package_id]
        if any(e.entity_kind == PARTICIPATION and e.source_entity_id in ids for e in entities):
            yield version, entities


def _opening_entities(versions, entities):
    # Index once per read, even when many packages share the same slot.
    packages = {v.package_id: [] for v in versions}
    for entity in entities:
        group = packages.get(entity.source_package_id)
        if group is not None:
            group.append(entity)
    return packages


def opening_reviews_for_slot(state, lifecycle, actions):
    """Select by Saved origin. No timing or participant list comes from the HTTP request."""
    reviews = {}
    for version, entities in _slot_sources(state, actions):
        source = _saved_opening_source(version, entities)
        selected = verify_saved_opening_reviews(source, state=state, lifecycle=lifecycle)
        if reviews.keys() & selected.keys():
            raise ValueError("OPENING_NOTICE_CONFLICT")
        reviews.update(selected)
    return reviews
