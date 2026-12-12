"""Read the real W1 handoff. A preview grants no application, cut, WC or Draw."""

from sqlalchemy import text

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    FIRST_LIVE,
    HISTORY,
    following_plan,
    window_choices,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.entries import EntryEngine, EntryTarget, EntryTuningConfig
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding, unbound_edition
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.db.tournament_application_submissions import (
    load_saved_application_submissions,
)


def _source(packages, week):
    if not packages or following_plan(packages) != EIGHT_MAIN:
        raise ValueError("This Run has no reviewed transition from historical Main to live Q")
    (entity,) = [
        e for e in packages.entities
        if e.source_package_id == CALENDAR and e.source_entity_id == FIRST_LIVE
    ]
    original = unbound_edition(entity)
    if original.content_fingerprint != entity.source_baseline_fingerprint:
        raise ValueError("The opening Edition was edited")
    event = SeasonCalendarEvent.model_validate(original.payload)
    play = entry_position(week.calendar, event.start_season_week - 1)
    binding = confirmed_binding(packages, entity, play)
    public = binding.public_at(week, play=play)
    if not public or public["window"] != "qualification" or not public["ranking"]:
        raise ValueError("Qualification requires an open window and public Entry ranking")
    if binding.publication.effective.ordinal != -1:
        raise ValueError("The W1 Qualification must use the YW36 Entry cutoff")
    return event, binding


def _main_submissions(payload, scope):
    rows = [
        item for item in load_saved_application_submissions(payload, **scope) or ()
        if item.event_id == FIRST_LIVE
    ]
    ids = {item.player_id for item in rows}
    if not ids or len(ids) != len(rows) or any(
        item.entry_window != "main" or item.submission_week.ordinal != -2 for item in rows
    ):
        raise ValueError("Expected distinct original YW35 Main submissions")
    return ids, canonical_hash(sorted(item.fingerprint for item in rows))


def _choices(world, life, event, packages, main):
    (version,) = [v for v in packages.package_versions if v.package_id == HISTORY]
    tuning = EntryTuningConfig.model_validate(version.provenance["tuning"])
    countries = WorldPackageRunAdapter.project_countries(
        packages, package_id=world.world_package_id
    ).countries
    engine = EntryEngine(rng=DeterministicRng(world.bootstrap_seed), tuning=tuning)
    pros = historical_professionals(packages)
    active = {p.player_id for p in life.players if p.status == "active"}
    proposals = {}
    for player, decision, source in window_choices(
        world, life, pros, {c.code: c for c in countries}, [event], engine, life.week,
        EntryTarget.QUALIFICATION, main, check_retirement=True,
    ):
        pid = player.player_id
        if pid in main or pid in proposals or pid not in active or decision.event_id != FIRST_LIVE:
            raise ValueError("Invalid live Qualification candidate")
        require_professional_for_entry(life, pid, life.week)
        proposals[pid] = canonical_hash(source)
    return dict(sorted(proposals.items()))


def _saved_inputs(repository, scope, expected_revision_id):
    """Match native Inspect's single physical SQLite snapshot for every source."""
    with repository._session_factory() as session:
        session.execute(text("BEGIN"))
        ctx, current, signed = CalendarTourService(repository)._context(session, **scope)
        _, revision, world, _, checkpoint, saved, _ = ctx
        if (
            revision.saved_head_revision_id != expected_revision_id
            or revision.working_draft.status != "clean"
            or signed is None or current != signed or checkpoint != saved
            or getattr(checkpoint, "schema_version", None) != "fax_sporting_root.v1"
            or signed.week.ordinal != 0 or signed.slot_cursor or signed.editions
        ):
            raise ValueError("Live Q preview requires the clean unplayed native W1 head")
        return revision.saved_revision.payload, world, signed


def preview_first_live_qualification(repository, *, run_id, branch_id, expected_revision_id):
    """Use only the clean native root at slot zero, before any W1 action."""
    scope = {"run_id": run_id, "branch_id": branch_id}
    payload, world, signed = _saved_inputs(repository, scope, expected_revision_id)
    packages = load_saved_run_package_state(payload, **scope)
    event, binding = _source(packages, signed.week)
    (life,) = load_saved_lifecycle(payload, **scope)
    if life.week != signed.week or life.fingerprint != signed.lifecycle_fingerprint:
        raise ValueError("The W1 roster differs from its Saved lifecycle")
    main, main_fp = _main_submissions(payload, scope)
    proposals = _choices(world, life, event, packages, main)
    report = {
        "schema_version": "fax_first_live_qualification_preview.v1",
        **scope, "saved_revision_id": expected_revision_id,
        "event_id": event.event_id,
        "tour_fingerprint": signed.fingerprint,
        "week": life.week.model_dump(mode="json"),
        "announcement_fingerprint": binding.announcement.fingerprint,
        "entry_ranking_fingerprint": binding.publication.fingerprint,
        "main_count": len(main), "main_fingerprint": main_fp,
        "candidate_fingerprints": proposals,
    }
    return {**report, "preview_fingerprint": canonical_hash(report)}
