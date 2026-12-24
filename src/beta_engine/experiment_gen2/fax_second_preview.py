"""Controlled S1/S2 fixture preview. No command handler or authority to write a Run."""

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_reference_entry_schedule import operations_due
from beta_engine.application.fax_second_season import SecondSeason, SecondSeasonFinals
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_KEY
from beta_engine.domain.finals import (
    WorldTourFinalsRaceConfiguration, WorldTourFinalsRaceInput, calculate_world_tour_finals_race,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2.fax_regular_sources import entry_obligation
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _check_leaf(packages, document):
    expected = {e.source_entity_id: e.fingerprint for e in document.entities}
    versions = [v for v in packages.package_versions if v.package_id == document.package_id]
    if len(versions) != 1:
        raise G2IntegrityError("Missing or repeated FAX source")
    version = versions[0]
    copied = [e for e in packages.entities if e.source_package_id == document.package_id]
    if (version.source_fingerprint != document.source_fingerprint
            or (version.source_version, version.package_type) != (document.source_version, document.package_type)
            or version.provenance != document.provenance
            or any(e.content_fingerprint != e.source_baseline_fingerprint for e in copied)
            or {e.source_entity_id: e.content_fingerprint for e in copied} != expected):
        raise G2IntegrityError("Changed FAX Series or Calendar source")


def reviewed_calendar(review: SecondSeason, packages):
    """Compare the applied copies to the independent, reviewed Setup on each opening."""
    _check_leaf(packages, CanonicalPackageDocument.model_validate_json(review.predecessor_json))
    series, calendar = review.setup.children
    _check_leaf(packages, series)
    _check_leaf(packages, calendar)
    return CalendarPackageRunAdapter.project_calendar(packages, package_id=calendar.package_id)


def boundary_work(review: SecondSeason, week):
    """Group both seasons, including S1 Finals week. Never auto-post missed work."""
    first_notice = min(p.announcement.ordinal for p in review.entries if p.play.season_index == 1)
    if week.ordinal < first_notice or week.ordinal > review.entries[-1].play.ordinal:
        raise ValueError("Outside the S2 regular Entry boundary")
    due = operations_due(review.entries, week)
    # The v5 replay handler has no authority for a second Calendar. Keep the
    # prospective Admin work separate from the active command list.
    work = entry_obligation(week, due, supported=False)["pending_opening_entry"]
    return {**work, "season_index": week.season_index,
            "requires_live_decisions": bool(due.get("main_open") or due.get("qualification"))}


def _cutoff(final, transition, official, packages):
    cutoff = transition.target_week
    if (cutoff.model_dump(mode="json") != final.event_level_overrides["native_announcement_week"]
            or transition.completed_week.calendar != cutoff.calendar
            or transition.completed_week.ordinal + 1 != cutoff.ordinal):
        raise ValueError("Wrong S2 cutoff transition")
    if ((official.run_id, official.branch_id) != (packages.run_id, packages.branch_id)
            or official.run_calendar != cutoff.calendar.to_metadata()
            or (official.week.season_index, official.week.week) != (cutoff.season_index, cutoff.week)
            or transition.ranking_fingerprint != official.fingerprint):
        raise ValueError("Wrong S2 cutoff publication")
    return cutoff


def race_preview(review, packages, transition, official, players, awards):
    """Apply the shared Race kernel to controlled, already resolved award evidence.

    This does not authenticate a live Finals notice, winner, or completeness of a season.
    No public snapshot or selection is recorded.
    """
    calendar = reviewed_calendar(review, packages)
    final, = [e for e in calendar.calendar.events if e.category == "FINALS"]
    plan = SecondSeasonFinals.model_validate(final.event_level_overrides[FINALS_KEY])
    plan.validate_calendar(calendar.calendar.events)
    cutoff = _cutoff(final, transition, official, packages)
    eligible = {
        e.event_id: e.end_season_week for e in calendar.calendar.events
        if e.category in plan.eligible_categories and e.end_season_week < cutoff.week
    }
    awards = tuple(awards)
    for award in awards:
        if award.event_id != award.edition_id or eligible.get(award.event_id) != award.completed_week.week:
            raise ValueError("Ineligible S2 Race Edition, completion week or cutoff")
    config = WorldTourFinalsRaceConfiguration(
        run_id=packages.run_id, branch_id=packages.branch_id, target_season_index=cutoff.season_index,
        finals_event_id=final.event_id, calendar_content_fingerprint=calendar.content_fingerprint,
        adopted_by_command_id=transition.command_id,
        eligible_categories=tuple(plan.eligible_categories), best_n=plan.race_best_n,
        cutoff_week=RankingWeek(season_index=cutoff.season_index, week=cutoff.week),
        cutoff_official_ranking_fingerprint=official.fingerprint,
        cutoff_transition_fingerprint=canonical_hash(transition.model_dump(mode="json")),
    )
    return config, calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id=config.run_id, branch_id=config.branch_id, target_season_index=config.target_season_index,
        cutoff_week=config.cutoff_week, cutoff_official_ranking_fingerprint=official.fingerprint,
        eligibility_fingerprint=config.eligibility_fingerprint, policy_id=config.policy_id,
        best_n=config.best_n, players=players, eligible_results=awards,
    ))
