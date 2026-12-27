"""Synthetic timing and one-snapshot field contracts on the native domain."""
from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingPlayer, CalendarRankingResult, CalendarRankingWeek,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import (
    entry_window_at, resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingTemplate, EntryTimingEditionRef, project_entry_timing_template,
    resolve_announced_live_entry, verify_template_ranking_candidate,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority

pytestmark = pytest.mark.pr_critical


def make_template(**changes):
    values = dict(
        template_id="synthetic:ordinary-entry", revision=1,
        announcement_before_play_weeks=8, first_operation_before_play_weeks=7,
        main_open_before_play_weeks=7, main_duration_weeks=2,
        qualification_duration_weeks=1, final_commitment_before_play_weeks=3,
        draw_before_play_weeks=1, ranking_reference_rule="single-main-close.v1",
        main_ranking_publication_before_play_weeks=None,
        qualification_ranking_publication_before_play_weeks=None,
    )
    values.update(changes)
    return EntryTimingTemplate(**values)


def position(clock, season=0, week=20):
    return RunWeekPosition(calendar=clock, season_index=season, week=week)


def bind(t, *, edition_id="synthetic:edition-2090", fmt=None):
    return EntryTimingEditionRef(
        edition_id=edition_id,
        schedule_fingerprint=fmt or canonical_hash({"synthetic": "schedule"}),
        template_id=t.template_id, template_revision=t.revision,
        template_fingerprint=t.fingerprint,
    )


def project(t=None, first_play=None, *, edition=None, **changes):
    t = t if t is not None else make_template()
    first_play = first_play if first_play is not None else position(
        RunCalendar.earth_default(start_year=2090, season_count=2)
    )
    edition = edition or bind(t)
    values = dict(template=t, first_play=first_play, edition=edition,
                  schedule_fingerprint=edition.schedule_fingerprint)
    values.update(changes)
    return project_entry_timing_template(**values)


def assert_window_ordinals(p, resolved, anchor):
    assert p.nominal_ordinals.announcement == anchor-8
    assert p.nominal_ordinals.main_open == anchor-7
    assert p.nominal_ordinals.main_close == anchor-6
    assert p.nominal_ordinals.qualification_open == anchor-5
    assert p.nominal_ordinals.qualification_close == anchor-5
    assert p.nominal_ordinals.final_commitment == anchor-3
    assert p.nominal_ordinals.draw == anchor-1
    assert resolved["default_ranking_completed_week"].ordinal == anchor-7
    assert resolved["ranking_publication_week"].ordinal == anchor-6


def assert_entry_windows(clock, resolved, anchor):
    def at(ordinal):
        return position(clock,ordinal//clock.weeks_per_year,ordinal%clock.weeks_per_year+1)
    assert entry_window_at(resolved,at(anchor-8)) == "not_open"
    assert entry_window_at(resolved,at(anchor-7)) == "main"
    assert entry_window_at(resolved,at(anchor-6)) == "main"
    assert entry_window_at(resolved,at(anchor-5)) == "qualification"
    assert entry_window_at(resolved,at(anchor-4)) == "all_entries_closed"


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2090, season_count=2),
    RunCalendar.fax_default(start_year=2090, season_count=2),
], ids=["W52", "W61"])
@pytest.mark.parametrize(("season","week"), [(0,20),(1,3)], ids=["same-season","previous-season"])
def test_relative_timing_through_actual_week_resolver(clock, season, week):
    p = project(first_play=position(clock,season,week))
    assert p.blockers == ()
    assert p.initial_timing is not None
    assert p.ranking_publication_week is not None
    anchor = p.first_play.ordinal
    resolved = resolve_entry_timing(p.initial_timing,p.first_play)
    assert_window_ordinals(p, resolved, anchor)
    assert_entry_windows(clock, resolved, anchor)
    if season == 1:
        assert resolved["main_open"].season_index == 0
    assert p.sporting_execution_ready is False


def test_changed_durations_use_existing_two_window_rules():
    t = make_template(main_duration_weeks=3,qualification_duration_weeks=2,
                      final_commitment_before_play_weeks=2)
    p = project(t)
    assert p.initial_timing is not None
    assert p.nominal_ordinals.main_close-p.nominal_ordinals.main_open == 2
    assert p.nominal_ordinals.qualification_close-p.nominal_ordinals.qualification_open == 1
    assert p.nominal_ordinals.qualification_close == p.first_play.ordinal-3


def test_allowed_explicit_earlier_publication_is_not_latest_ranking():
    t = make_template(ranking_reference_rule="single-explicit-publication.v1",
                      main_ranking_publication_before_play_weeks=7)
    p = project(t)
    assert p.blockers == ()
    assert p.initial_timing is not None
    assert p.ranking_publication_week.ordinal == p.first_play.ordinal-7
    assert p.nominal_ordinals.main_ranking_publication == p.nominal_ordinals.qualification_ranking_publication
    assert resolve_entry_timing(p.initial_timing,p.first_play)["ranking_source"] == "explicit_publication_override"


@pytest.mark.parametrize("week",[1,8])
def test_prestart_requires_existing_historical_evidence_adapter(week):
    clock = RunCalendar.earth_default(start_year=2090,season_count=2)
    p=project(first_play=position(clock,0,week))
    assert "PRESTART_BINDING_REQUIRED" in p.blockers
    assert p.nominal_ordinals.announcement < 0
    assert p.initial_timing is None and p.ranking_publication_week is None


@pytest.mark.parametrize("q_offset",[5,7])
def test_separate_main_and_q_references_are_not_an_authorized_second_snapshot(q_offset):
    t=make_template(ranking_reference_rule="separate-reference-proposal.v1",
                    main_ranking_publication_before_play_weeks=7,
                    qualification_ranking_publication_before_play_weeks=q_offset)
    p=project(t)
    assert p.blockers == ("SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY",)
    assert p.nominal_ordinals.qualification_ranking_publication == p.first_play.ordinal-q_offset
    assert p.initial_timing is None and p.ranking_publication_week is None


def test_explicit_future_to_cut_publication_is_blocked():
    t=make_template(ranking_reference_rule="single-explicit-publication.v1",
                    main_ranking_publication_before_play_weeks=5)
    p=project(t)
    assert p.blockers == ("RANKING_NOT_AVAILABLE_AT_INITIAL_CUT",)
    assert p.initial_timing is None


@pytest.mark.parametrize(("changes","expected"), [
    ({"qualification_duration_weeks":6},"ENTRY_MUST_FINISH_BEFORE_PLAY"),
    ({"first_operation_before_play_weeks":6},"FIRST_OPERATION_AFTER_ENTRY_OPEN"),
    ({"announcement_before_play_weeks":7},"PUBLIC_NOTICE_FULL_WEEK_REQUIRED"),
    ({"final_commitment_before_play_weeks":8},"COMMITMENT_OUTSIDE_ENTRY_PROCESS"),
    ({"draw_before_play_weeks":6},"DRAW_BEFORE_ENTRY_OR_COMMITMENT"),
    ({"ranking_reference_rule":"single-explicit-publication.v1"},"RANKING_REFERENCE_EXPLICIT_SHAPE"),
    ({"main_ranking_publication_before_play_weeks":7},"RANKING_REFERENCE_EXPLICIT_SHAPE"),
    ({"ranking_reference_rule":"separate-reference-proposal.v1","main_ranking_publication_before_play_weeks":7},"RANKING_REFERENCE_EXPLICIT_SHAPE"),
    ({"main_duration_weeks":True},"int_type"),
    ({"main_ranking_publication_before_play_weeks":0},"greater_than_equal"),
])
def test_invalid_or_incomplete_timing_does_not_get_a_default(changes,expected):
    with pytest.raises(ValueError,match=expected):
        make_template(**changes)


def test_same_template_across_editions_and_calendar_clocks():
    t=make_template()
    a=project(t)
    b=project(t,edition=bind(t,edition_id="synthetic:edition-2091"))
    c=project(t,first_play=position(RunCalendar.fax_default(start_year=2090,season_count=2)))
    assert a.template.fingerprint == b.template.fingerprint == c.template.fingerprint
    assert len({a.fingerprint,b.fingerprint,c.fingerprint}) == 3
    assert a == project(t)
    assert EntryTimingTemplate.model_validate_json(t.model_dump_json()).fingerprint == t.fingerprint
    with pytest.raises(ValueError,match="ENTRY_TIMING_BINDING_MISMATCH"):
        project(make_template(revision=2),edition=a.edition)
    with pytest.raises(ValueError,match="ENTRY_TIMING_BINDING_MISMATCH"):
        project(make_template(draw_before_play_weeks=0),edition=a.edition)
    with pytest.raises(ValueError,match="ENTRY_TIMING_BINDING_MISMATCH"):
        project(t,edition=a.edition,schedule_fingerprint=canonical_hash({"wrong":True}))


def test_model_copy_cannot_bypass_timing_validation():
    t=make_template().model_copy(update={"announcement_before_play_weeks":7})
    with pytest.raises(ValueError,match="PUBLIC_NOTICE_FULL_WEEK_REQUIRED"):
        project(t)


def ranking_authority(p, *, week=None, event_id=None, order="ABCDEFG"):
    publication=week or p.ranking_publication_week
    assert publication is not None
    points={pid:100 - 10 * index for index, pid in enumerate(order)}
    snapshot=calculate_calendar_official_ranking(
        run_id="run",branch_id="branch",run_calendar=publication.calendar,
        week=CalendarRankingWeek(season_index=publication.season_index,week=publication.week),
        policy=OfficialRankingPolicy(policy_id="synthetic",best_n=1),
        players=tuple(CalendarRankingPlayer(player_id=pid,tie_break_token=pid,
            tour_entry_week=CalendarRankingWeek(season_index=0,week=1)) for pid in points),
        results=tuple(CalendarRankingResult(
            edition_id=f"synthetic-prior-{pid}",player_id=pid,source_fingerprint=f"source-{pid}",
            completed_week=CalendarRankingWeek(season_index=0,week=1),
            first_publication_week=CalendarRankingWeek(season_index=0,week=2),
            main_points=score,
        ) for pid,score in points.items()),
    )
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id="run",branch_id="branch",event_id=event_id or p.edition.edition_id,
        ranking_week=publication,ranking_snapshot=snapshot,adopted_by_command_id="synthetic-ranking",
    )


def check(p,a,**scope):
    return verify_template_ranking_candidate(
        projection=p,authority=a,run_id=scope.get("run_id","run"),branch_id=scope.get("branch_id","branch"),
    )


def assert_repaired_field(repaired, initial):
    assert repaired.direct_main_player_ids==("A","B","C")
    assert repaired.qualification_player_ids==("E","F")
    assert repaired.below_qualification_cut_player_ids==("G",)
    assert repaired.base_field_fingerprint==initial.fingerprint


def field_applications(p, resolved):
    def app(pid,key):
        current=resolved[key]
        return TournamentEntryApplication(
            application_id=f"synthetic-app-{pid}",run_id="run",branch_id="branch",
            event_id=p.edition.edition_id,player_id=pid,
            entry_window=entry_window_at(resolved,current), decision_slot_ordinal=current.ordinal+1,
            nr_tie_break_token=f"synthetic-entry-{pid}",eligible=True,
        )
    return tuple(app(pid,"main_open") for pid in ("A","C","D"))+tuple(
        app(pid,"qualification_open") for pid in ("B","E","F","G")
    )


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2090,season_count=2),
    RunCalendar.fax_default(start_year=2090,season_count=2),
],ids=["W52","W61"])
def test_projected_timing_and_single_snapshot_enter_real_field_and_repair(clock):
    p=project(first_play=position(clock))
    assert p.initial_timing is not None
    resolved=resolve_entry_timing(p.initial_timing,p.first_play)
    auth=ranking_authority(p)
    before=auth.model_dump_json()
    verified=check(p,auth)
    assert verified.fingerprint==auth.fingerprint
    applications = field_applications(p, resolved)
    capacity=TournamentEntryFieldCapacity(main_draw_size=4,qualification_draw_size=2,qualifier_spots=1)
    initial=TournamentEntryFieldResolver.build_initial(authority=verified,applications=applications,capacity=capacity)
    assert initial.direct_main_player_ids==("A","C","D")
    assert initial.qualification_player_ids==("B","E")
    assert initial.below_qualification_cut_player_ids==("F","G")
    repaired=TournamentEntryFieldResolver.repair_pre_draw(
        authority=verified,applications=applications,previous=initial,withdrawn_player_ids=("D",),
    )
    assert_repaired_field(repaired, initial)
    assert auth.model_dump_json()==before


@pytest.mark.parametrize("scope",[{"run_id":"other"},{"branch_id":"other"}])
def test_wrong_run_or_branch_rejected(scope):
    p=project()
    with pytest.raises(ValueError,match="ENTRY_RANKING_CANDIDATE_MISMATCH"):
        check(p,ranking_authority(p),**scope)


def test_later_ranking_and_wrong_edition_cannot_replace_frozen_candidate():
    p=project()
    with pytest.raises(ValueError,match="ENTRY_RANKING_CANDIDATE_MISMATCH"):
        check(p,ranking_authority(p,event_id="synthetic:wrong"))
    later=position(p.first_play.calendar,0,15)
    with pytest.raises(ValueError,match="ENTRY_RANKING_CANDIDATE_MISMATCH"):
        check(p,ranking_authority(p,week=later))


def test_forged_or_blocked_projection_rejects_ranking_candidate():
    p=project()
    a=ranking_authority(p)
    bad=p.model_copy(update={"ranking_publication_week":position(p.first_play.calendar,0,15)})
    with pytest.raises(ValueError,match="ENTRY_PROJECTION_MISMATCH"):
        check(bad,a)
    blocked=project(make_template(ranking_reference_rule="separate-reference-proposal.v1",
                    main_ranking_publication_before_play_weeks=7,
                    qualification_ranking_publication_before_play_weeks=5))
    with pytest.raises(ValueError,match="ENTRY_TIMING_BLOCKED"):
        check(blocked,a)


def _opening_boundary(clock, play_week, *, initial=False):
    from beta_engine.domain.tournaments.opening_template_package import project_opening_timing

    options = dict(final_commitment_before_play_weeks=5)
    if initial:
        options.update(ranking_reference_rule="single-explicit-publication.v1",
                       main_ranking_publication_before_play_weeks=6)
    plan = project(make_template(**options), first_play=position(clock, week=play_week))
    notice = project_opening_timing(
        template=plan.template, edition=plan.edition,
        schedule_fingerprint=plan.edition.schedule_fingerprint, first_play=plan.first_play,
    )
    return plan, notice


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2090, season_count=2),
    RunCalendar.fax_default(start_year=2090, season_count=2),
], ids=["W52", "W61"])
def test_opening_main_closing_in_w1_requires_an_explicit_snapshot_without_live_results(clock):
    plan, notice = _opening_boundary(clock, 7, initial=True)
    assert plan.nominal_ordinals.main_open == -1
    assert plan.nominal_ordinals.default_ranking_completed_week == -1
    timing, publication = resolve_announced_live_entry(plan, notice, archived_main=True)
    assert timing.main_open == publication == position(clock, week=1)
    assert timing.main_duration_weeks == 1
    assert resolve_entry_timing(timing, plan.first_play)["default_ranking_completed_week"] is None
    changed = plan.nominal_ordinals.model_copy(update={"default_ranking_completed_week": 0})
    forged = plan.model_copy(update={"nominal_ordinals": changed})
    with pytest.raises(ValueError, match="^ENTRY_SHARED_TIMING_MISMATCH$"):
        resolve_announced_live_entry(forged, notice, archived_main=True)


def test_opening_without_w1_override_reports_missing_completed_week_before_cutoff_mismatch():
    clock = RunCalendar.earth_default(start_year=2090, season_count=2)
    plan, notice = _opening_boundary(clock, 7)
    bad = plan.nominal_ordinals.model_copy(update={"qualification_open": 3, "main_ranking_publication": 1})
    for candidate in (plan, plan.model_copy(update={"nominal_ordinals": bad})):
        with pytest.raises(ValueError, match="^ENTRY_LIVE_COMPLETED_WEEK_REQUIRED$"):
            resolve_announced_live_entry(candidate, notice, archived_main=True)


def test_opening_w2_publication_uses_w1_results_and_checks_timing_before_publication():
    clock = RunCalendar.fax_default(start_year=2090, season_count=2)
    plan, notice = _opening_boundary(clock, 8)
    timing, publication = resolve_announced_live_entry(plan, notice)
    assert publication == position(clock, week=2)
    assert resolve_entry_timing(timing, plan.first_play)["default_ranking_completed_week"] == position(clock, week=1)
    stale = plan.nominal_ordinals.model_copy(update={"main_ranking_publication": 0})
    both = stale.model_copy(update={"qualification_open": 3})
    with pytest.raises(ValueError, match="^ENTRY_SHARED_TIMING_MISMATCH$"):
        resolve_announced_live_entry(plan.model_copy(update={"nominal_ordinals": both}), notice)
    with pytest.raises(ValueError, match="^ENTRY_SHARED_RANKING_WEEK_MISMATCH$"):
        resolve_announced_live_entry(plan.model_copy(update={"nominal_ordinals": stale}), notice)


def assert_matrix_ordinals(p, ordinal):
    assert p.nominal_ordinals.announcement==ordinal-8
    assert p.nominal_ordinals.main_close==ordinal-6
    assert p.nominal_ordinals.qualification_close==ordinal-5
    assert p.nominal_ordinals.draw==ordinal-1


@pytest.mark.parametrize("clock", [
    RunCalendar.earth_default(start_year=2000,season_count=27),
    RunCalendar.fax_default(start_year=2000,season_count=27),
],ids=["27-W52-seasons","27-W61-seasons"])
def test_every_first_play_week_across_27_synthetic_seasons(clock):
    template=make_template()
    blocked=compatible=0
    for ordinal in range(clock.weeks_per_year*clock.season_count):
        play=position(clock,ordinal//clock.weeks_per_year,ordinal%clock.weeks_per_year+1)
        p=project(template,first_play=play,edition=bind(template,edition_id=f"synthetic:week-{ordinal}",
            fmt=canonical_hash({"synthetic_first_play":play.model_dump(mode="json")})))
        assert_matrix_ordinals(p, ordinal)
        if ordinal<8:
            assert p.blockers==("PRESTART_BINDING_REQUIRED",)
            assert p.initial_timing is None
            blocked+=1
        else:
            assert p.blockers==()
            assert p.initial_timing is not None
            assert p.ranking_publication_week.ordinal==ordinal-6
            compatible+=1
    assert (blocked,compatible)==(8,clock.weeks_per_year*27-8)
