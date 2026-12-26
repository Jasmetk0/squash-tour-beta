"""Source-neutral native Entry slot: schedule, eligibility, decisions and evidence.

Package adapters supply actual reviewed edition timing, saved public identities
and the preference policy. No package ID, sport code, host, or Week constant
belongs to the common lifecycle.
"""
from dataclasses import dataclass

from beta_engine.application.native_entry_validation import NativeEntryResolution, validate_native_decisions
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.tournaments.application_submission_authority import TournamentApplicationSubmissionBatchAuthority
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, PrestartEntryTiming, entry_window_at, resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_portfolio import (
    EntryOpening, EntryPortfolioResult, FrozenEntryPortfolio, FrozenEntryPortfolioV2, resolve_entry_portfolio,
)
from beta_engine.domain.tournaments.run_entry_decision_slot import EntryDecisionEvidence


@dataclass(frozen=True, slots=True)
class NativeEntrySchedule:
    edition_id: str
    source_fingerprint: str
    timing: EditionEntryTiming | PrestartEntryTiming
    first_play: RunWeekPosition
    decision_slots_per_week: int = 1
    # A reviewed cross-week source may require eligibility through its last play.
    eligibility_at: RunWeekPosition | None = None

    def opening_at(self, week, slot):
        if type(slot) is not int or slot < 1:
            raise ValueError("Entry decision slot must be a positive integer")
        if type(self.decision_slots_per_week) is not int or self.decision_slots_per_week < 1:
            raise ValueError("Entry schedule requires a positive decision slot count")
        dates = resolve_entry_timing(self.timing, self.first_play)
        window = entry_window_at(dates, week)
        if window not in ("main", "qualification") or slot > self.decision_slots_per_week:
            return None
        return EntryOpening(
            edition_id=self.edition_id, window=window, source_fingerprint=self.source_fingerprint,
            final_commitment=(week == dates["final_commitment"] and slot == self.decision_slots_per_week),
        )


def eligible_native_identities(life, *, calendar_year, year_week):
    """Actual active Turn Pro identities, excluding known retirement by play."""
    for identity in life.players:
        pro = getattr(identity, "tour_entry_week", None)
        if identity.status != "active" or pro is None or pro.ordinal > life.week.ordinal:
            continue
        age = age_at_calendar_position(
            birth_year=identity.birth_year, birth_year_week=identity.birth_year_week,
            calendar_year=calendar_year, year_week=year_week,
            weeks_per_calendar_year=life.week.calendar.weeks_per_year,
        )
        if age < life.policy.automatic_retirement_age:
            yield identity


def freeze_calendar_entry_slot(life, schedules, *, slot, public_ids, prior=(),
                               obligations=(), travel=(), closed_history=None):
    """Derive all currently due windows on any Run clock from reviewed timing.

    Publication IDs must be obtained from the Saved announcement authority by
    the caller. A future/non-due Edition is never included merely because it
    is in the package. A due but unpublished Edition fails closed.
    ``closed_history`` is ``(occupied priorities, closed lists)`` of a career
    with the v2 result; ``prior`` then contains only its live Editions.
    """
    schedules = tuple(sorted(schedules, key=lambda row: row.edition_id))
    ids = tuple(row.edition_id for row in schedules)
    if ids != tuple(sorted(set(ids))):
        raise ValueError("Entry schedules must have unique Edition identities")
    if type(slot) is not int or slot < 1:
        raise ValueError("Entry decision slot must be a positive integer")
    public = set(public_ids)
    openings = []
    eligible = []
    for schedule in schedules:
        opening = schedule.opening_at(life.week, slot)
        if opening is None:
            continue
        if opening.edition_id not in public:
            raise ValueError("Native Entry requires actual Saved public announcements")
        openings.append(opening)
        eligibility_at = schedule.eligibility_at or schedule.first_play
        if (eligibility_at.calendar != schedule.first_play.calendar
                or eligibility_at.ordinal < schedule.first_play.ordinal):
            raise ValueError("Entry eligibility must use the reviewed Run play interval")
        date = eligibility_at.calendar_position
        eligible.extend((p.player_id, schedule.edition_id) for p in eligible_native_identities(
            life, calendar_year=date.calendar_year, year_week=date.year_week,
        ))
    if not openings:
        raise ValueError("No reviewed Entry window is due at this decision slot")
    model, history = FrozenEntryPortfolio, {}
    if closed_history is not None:
        model = FrozenEntryPortfolioV2
        history = dict(zip(("occupied_priorities", "closed"), closed_history, strict=True))
    return model(
        run_id=life.run_id, branch_id=life.branch_id, week=life.week, slot=slot,
        eligible=tuple(sorted(eligible)), openings=tuple(openings), applications=prior,
        obligations=obligations, travel=travel, **history,
    )


@dataclass(frozen=True, slots=True)
class NativePortfolioSlot:
    portfolio: EntryPortfolioResult
    resolution: NativeEntryResolution
    batch: TournamentApplicationSubmissionBatchAuthority | None
    ineligible_withdrawals: tuple[tuple[str, str], ...] = ()


USE_FROZEN_FINGERPRINT = object()


def resolve_native_portfolio_slot(life, frozen, preferences, *, context, policy_id,
                                  withdraw_ineligible_open=False):
    """Resolve the entire slot and validate only genuinely new applications.

    Retaining an earlier Main application in a Qualification window never
    issues a new submission or destroys its original ranking eligibility.
    A withdrawn application that re-enters obtains a new origin. The optional
    eligibility-loss policy applies only to unlocked, provisional applications
    in currently open, unallocated fields; existing locks/frozen fields keep
    their established semantics.
    """
    if (frozen.run_id, frozen.branch_id, frozen.week) != (life.run_id, life.branch_id, life.week):
        raise ValueError("Entry portfolio and Lifecycle scope/time differ")
    preferences = tuple(preferences)
    result = resolve_entry_portfolio(frozen, preferences)
    ineligible = ()
    if withdraw_ineligible_open:
        eligible = set(frozen.eligible)
        openings = {row.edition_id: row for row in frozen.openings}
        ineligible = tuple(row.key for row in frozen.applications if row.status == "provisional"
                           and row.key not in eligible and row.edition_id in openings
                           and not openings[row.edition_id].field_frozen
                           and (row.locked_through is None or frozen.position > row.locked_through))
        if ineligible:
            forced = set(ineligible)
            before = {row.key: row for row in frozen.applications}
            after = tuple(row.model_copy(update={"status": "withdrawn"}) if row.key in forced else row
                          for row in result.applications)
            result = result.model_copy(update={"applications": after,
                                                "changed": tuple(row.key for row in after if row != before.get(row.key))})
    evidence = {row.key: row.evidence for row in preferences}
    decisions = tuple(sorted((EntryDecisionEvidence(
        event_id=row.edition_id, player_id=row.player_id, target=row.origin.upper(),
        source_decision_fingerprint=evidence[row.key],
    ) for row in result.applications if row.origin_position == frozen.position and row.status != "withdrawn"),
        key=lambda row: (row.event_id, row.player_id, row.target)))
    resolution, batch = validate_native_decisions(
        life, decisions, slot_ordinal=frozen.slot, batch_fp=result.preferences_fingerprint,
        # The default context is the fingerprint just computed by the
        # resolver over the entire frozen list, including older applications.
        context=result.frozen_fingerprint if context is USE_FROZEN_FINGERPRINT else context,
        policy_id=policy_id,
    )
    # validate_native_decisions already built the validated slot and emitted
    # exactly one submission per valid application (None for the empty slot).
    if (len(batch.submissions) if batch is not None else 0) != len(decisions):
        raise ValueError("Portfolio application lacks real sporting eligibility")
    return NativePortfolioSlot(result, resolution, batch, ineligible)


def origin_submissions(position, resolution):
    """Submissions of one original native decision slot by Edition, player and window."""
    if resolution is None or resolution.slot.decision_position != position:
        raise ValueError("Portfolio application has a missing or foreign original decision slot")
    batch = resolution.to_validated_entry_slot().to_submission_batch()
    return {(s.event_id, s.player_id, s.entry_window): s for s in batch.submissions} if batch else {}


def resolve_origin_submissions(applications, resolution_for_position, *, cache=None, scope=None):
    """Recover each surviving application from its original native decision slot.

    The caller supplies authenticated historic resolutions, optionally including
    the just-computed current slot. A new ranking or current lifecycle cannot
    manufacture old submission evidence. Cache is scoped to the caller's single
    inspection, so it cannot survive a changed Saved head.
    """
    origins = {} if cache is None else cache
    rows = []
    for app in applications:
        position = app.origin_position
        if position not in origins:
            origins[position] = origin_submissions(position, resolution_for_position(position))
        row = origins[position].get((app.edition_id, app.player_id, app.origin))
        if row is None or row.decision_position != position:
            raise ValueError("Portfolio field applicant lacks original eligibility evidence")
        if scope is not None and (row.run_id, row.branch_id) != scope:
            raise ValueError("Portfolio application origin belongs to a foreign Run or Branch")
        rows.append(row)
    return tuple(rows)


def _matches_archived_cut(binding, schedule, dates):
    close = dates["qualification_close"].ordinal
    cut = (close, dates["final_commitment"].ordinal, schedule.timing.draw.ordinal)
    boundary_draw = cut == (-1, -1, 0) or (cut == (-2, -2, -1) and schedule.first_play.ordinal == 0)
    return (binding.timing == schedule.timing and dates["main_close"].ordinal < 0
            and (close >= 0 or boundary_draw))


def _original_window(schedule, dates, row, archived_main):
    if isinstance(row.submission_week, RunWeekPosition):
        return entry_window_at(dates, row.submission_week)
    if not isinstance(row.submission_week, PrestartWeek) or archived_main is None:
        raise ValueError("Native calendar cutoff requires real Run weeks")
    binding, origins = archived_main
    binding.verify(run_id=row.run_id, branch_id=row.branch_id, event_id=schedule.edition_id,
                   version=schedule.source_fingerprint, play=schedule.first_play)
    if isinstance(schedule.timing, PrestartEntryTiming):
        if not _matches_archived_cut(binding, schedule, dates):
            raise ValueError("Native cutoff differs from the original historical schedule")
        original = dates
    else:
        original = binding.timing.resolve(schedule.first_play)
    window = entry_window_at(original, row.submission_week)
    key = row.event_id, row.player_id, window
    if ((not isinstance(schedule.timing, PrestartEntryTiming) and dates["main_open"].ordinal != 0)
            or any(original[k] != dates[k] for k in ("main_close", "qualification_close", "ranking_publication_week"))
            or origins.get(row.decision_position, {}).get(key) != row
            or window != row.entry_window
            or (window != "main" and not isinstance(schedule.timing, PrestartEntryTiming))):
        raise ValueError("Native cutoff lacks the exact archived Main or qualification submission")
    return window


def validate_calendar_entry_submissions(schedule, *, submissions, as_of, stage, scope, decision_slot=None,
                                        archived_main=None):
    """Check original window, Run scope and cutoff before any field is resolved.

    Source adapters supply reviewed dates, not a calendar-specific collection
    of accepted players. Earlier Main applications remain Main during Q.
    """
    dates = resolve_entry_timing(schedule.timing, schedule.first_play)
    if as_of.calendar != schedule.first_play.calendar:
        raise ValueError("Entry cutoff clock differs from Edition schedule")
    slot_count = schedule.decision_slots_per_week
    if type(slot_count) is not int or slot_count < 1:
        raise ValueError("Entry schedule requires a positive decision slot count")
    if stage == "main_close":
        valid_time = (as_of == dates["main_close"] and type(decision_slot) is int
                      and decision_slot == schedule.decision_slots_per_week)
    elif stage == "final_commitment":
        valid_time = (as_of == dates["final_commitment"] and type(decision_slot) is int
                      and decision_slot == schedule.decision_slots_per_week)
    elif stage == "draw":
        valid_time = decision_slot is None and dates["final_commitment"].ordinal < as_of.ordinal < schedule.first_play.ordinal
    else:
        raise ValueError("Unknown Entry cutoff stage")
    if not valid_time:
        raise ValueError("Entry cutoff is outside its reviewed calendar position")
    rows = tuple(submissions)
    if len({s.player_id for s in rows}) != len(rows):
        raise ValueError("Entry cutoff contains duplicate active player applications")
    for row in rows:
        if (row.run_id, row.branch_id, row.event_id) != (*scope, schedule.edition_id):
            raise ValueError("Entry submission belongs to a foreign Run, Branch or Edition")
        window = _original_window(schedule, dates, row, archived_main)
        if (window not in ("main", "qualification") or window != row.entry_window
                or type(row.decision_slot_ordinal) is not int
                or not 1 <= row.decision_slot_ordinal <= slot_count
                or row.submission_week.ordinal > as_of.ordinal
                or (stage == "main_close" and row.entry_window != "main")):
            raise ValueError("Entry submission origin is outside its reviewed window or cutoff")
    return rows


def resolve_calendar_entry_field(schedule, *, ranking, submissions, capacity, as_of, stage, decision_slot=None,
                                 archived_main=None, main_release=None, main_offer=None):
    """One canonical Main/Q admission cut over original validated applications.

    The caller must obtain the historical snapshot from authenticated Saved
    ranking publication (and compare its frozen receipt fingerprint at Draw).
    This boundary additionally prevents a later or foreign ranking from being
    substituted even when a caller has an internally valid ranking authority.
    """
    from beta_engine.application.native_entry_validation import field_applications
    from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldResolver

    dates = resolve_entry_timing(schedule.timing, schedule.first_play)
    if isinstance(schedule.timing, PrestartEntryTiming):
        from beta_engine.domain.tournaments.prestart_entry import PrestartBinding

        if (not isinstance(ranking, PrestartBinding) or not archived_main or archived_main[0] != ranking
                or not _matches_archived_cut(ranking, schedule, dates)):
            raise ValueError("Entry field requires its exact archived Main binding")
        ranking.verify(run_id=ranking.run_id, branch_id=ranking.branch_id, event_id=schedule.edition_id,
                       version=schedule.source_fingerprint, play=schedule.first_play)
    if ranking.event_id != schedule.edition_id or ranking.ranking_week != dates["ranking_publication_week"]:
        raise ValueError("Entry field requires its exact reviewed ranking publication")
    rows = validate_calendar_entry_submissions(
        schedule, submissions=submissions, as_of=as_of, stage=stage,
        scope=(ranking.run_id, ranking.branch_id), decision_slot=decision_slot, archived_main=archived_main,
    )
    applications = field_applications(rows)
    field = TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=applications, capacity=capacity,
    )
    from beta_engine.domain.tournaments.main_reservation_offer import reservation_plan

    plan = reservation_plan(main_offer, main_release)
    return plan.resolve(authority=ranking, applications=applications, ordinary=field) if plan else field
