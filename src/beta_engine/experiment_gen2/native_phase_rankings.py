"""Versioned in-Run entry cuts. Seed publications are first read at Draw."""
from beta_engine.application.native_entry_portfolio_slot import validate_calendar_entry_submissions
from beta_engine.application.native_entry_validation import field_applications
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_tour import effective_policy
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTemplateOrdinals, _resolve_in_run, project_entry_timing_template,
)
from beta_engine.domain.tournaments.phase_rankings import DrawPublications, EntryPublications
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text


def _require_phase_timing(policy, projection):
    ref = projection.edition
    actual = project_entry_timing_template(
        template=projection.template, edition=ref, schedule_fingerprint=ref.schedule_fingerprint,
        first_play=projection.first_play,
    )
    if (projection != actual or policy.timing_template_fingerprint != projection.template.fingerprint
            or projection.blockers != ("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",)):
        raise ValueError("PHASE_RANKING_TIMING")


def _phase_ordinals(policy, projection):
    """Check all date labels without reading any future seed tables."""
    dates = projection.nominal_ordinals
    # In-memory model copies can bypass strict parsing. Equal floats or bools
    # must not alias an integer week in the Saved publication lookup.
    if any(type(getattr(dates, field)) is not int for field in EntryTemplateOrdinals.model_fields):
        raise ValueError("PHASE_RANKING_TIMING")
    main, qualification = policy.main_seed_before_play_weeks, policy.qualification_seed_before_play_weeks
    if type(main) is not int or type(qualification) is not int:
        raise ValueError("PHASE_RANKING_SEED_DATE")
    play = projection.first_play.ordinal
    return dates, (play - main, play - qualification)


def resolve_phase_dates(policy, projection):
    _require_phase_timing(policy, projection)
    dates, seeds = _phase_ordinals(policy, projection)
    if any(not 0 <= day <= dates.draw for day in seeds):
        raise ValueError("PHASE_RANKING_SEED_DATE")
    return _resolve_in_run(projection.template, dates, projection.first_play)


def _at(runtime, spec, tables, command, ordinal):
    season, index = divmod(ordinal, runtime.clock.weeks_per_year)
    week = RunWeekPosition(calendar=runtime.clock, season_index=season, week=index+1)
    table = tables.get(ordinal)
    if table is None or table.policy != effective_policy(runtime.state, week).ranking:
        raise ValueError("PHASE_RANKING_UNAVAILABLE")
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=runtime.run_id, branch_id=runtime.branch_id, event_id=spec.edition_id,
        ranking_week=week, ranking_snapshot=table, adopted_by_command_id=command,
    )


def entry_publications(runtime, spec, command):
    dates, _ = _phase_ordinals(spec.phase_policy, spec.phase_timing)
    pair = dates.main_ranking_publication, dates.qualification_ranking_publication
    tables = runtime.rankings_at(pair)
    main, qualification = (_at(runtime, spec, tables, command, day) for day in pair)
    return EntryPublications(policy=spec.phase_policy, timing=spec.phase_timing,
                             main=main, qualification=qualification)


def draw_publications(runtime, spec, projection, policy, command):
    dates, seeds = _phase_ordinals(policy, projection)
    ordinals = (dates.main_ranking_publication, dates.qualification_ranking_publication, *seeds)
    if any(not 0 <= ordinal <= dates.draw for ordinal in ordinals):
        raise ValueError("PHASE_RANKING_UNAVAILABLE")
    tables = runtime.rankings_at(tuple(sorted(set(ordinals))))

    main, qualification, main_seed, q_seed = (
        _at(runtime, spec, tables, command, day) for day in ordinals
    )
    return DrawPublications(
        entry=EntryPublications(policy=policy, timing=projection, main=main, qualification=qualification),
        main_seed=main_seed, qualification_seed=q_seed,
    )


def record_cutoffs(rt, openings, position, command, info):
    selections = {}
    for spec, _ in openings:
        if not hasattr(spec, "phase_policy"):
            continue
        close = spec.phase_timing.nominal_ordinals.qualification_close
        if position == (close, spec.decision_slots_per_week):
            selections[spec.edition_id] = entry_publications(rt, spec, command).fingerprint
    if selections:
        info["phase_entry_cutoffs"] = selections


def phase_field(spec, schedule, submissions, entry, *, as_of, stage, decision_slot=None):
    from beta_engine.experiment_gen2.native_qmain import build_field

    rows = validate_calendar_entry_submissions(
        schedule, submissions=submissions, as_of=as_of, stage=stage,
        scope=(entry.run_id, entry.branch_id), decision_slot=decision_slot,
    )
    return build_field(spec, entry, field_applications(rows))


def _verify_cutoff(runtime, pilot, spec, portfolio_fingerprint, publications):
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.ordinary_template_publication import _check_entry_slot

    dates = spec.phase_timing.nominal_ordinals
    position = dates.qualification_close, spec.decision_slots_per_week
    command = portfolio.key(position[0], "decide", position[1])
    row = portfolio.receipt(runtime, command)
    if row is None or row.command_id != command:
        raise G2IntegrityError("Missing authenticated phase cutoff")
    rankings = _check_entry_slot(row, pilot, position, portfolio_fingerprint=portfolio_fingerprint)
    entry = publications.entry
    def at_cutoff(snapshot):
        return snapshot.model_copy(update={"adopted_by_command_id": command})
    expected = entry.model_copy(update={"main": at_cutoff(entry.main),
                                        "qualification": at_cutoff(entry.qualification)})
    actual = row.result["entry"].get("phase_entry_cutoffs", {})
    if (not isinstance(actual, dict) or actual.get(spec.edition_id) != expected.fingerprint
            or rankings.get(spec.edition_id) != entry.main.ranking_snapshot_fingerprint):
        raise G2IntegrityError("Ranking publications differ from the signed qualification cutoff")


def for_draw(rt, pilot, spec, command, portfolio_fingerprint):
    pubs = draw_publications(rt, spec, spec.phase_timing, spec.phase_policy, command)
    _verify_cutoff(rt, pilot, spec, portfolio_fingerprint, pubs)
    return pubs


def verify_phase_draw(rt, pilot, spec, binding, receipt, portfolio_fingerprint, *, main=None, qualification=None):
    from beta_engine.experiment_gen2.native_qmain import build_draw_inputs

    try:
        pubs = for_draw(rt, pilot, spec, receipt.command_id, portfolio_fingerprint)
        field = TournamentEntryField.model_validate_json(u_text(receipt.result["approved_field"]))
        expected = build_draw_inputs(spec, receipt.command_id, pubs, field, main, qualification)
        if field.mode != "initial" or expected != binding.draw_input:
            raise ValueError("Phase Draw differs from its frozen field")
    except G2IntegrityError:
        raise
    except (ValueError, KeyError) as error:
        raise G2IntegrityError("Portfolio Draw differs from its signed owned plan") from error
