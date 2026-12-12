"""Audit the two opening Editions after signed restart. W2 is a read-only projection."""

import json
from collections import Counter

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.finals import (
    WorldTourFinalsRaceInput, WorldTourFinalsRacePlayer, WorldTourFinalsRaceResult,
    WorldTourFinalsRaceSnapshot, calculate_world_tour_finals_race,
)
from beta_engine.domain.players.calendar_lifecycle import CalendarInitialProfessionalIdentity
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.test_pre_alpha_fax_reference_finals_api import _check_exact_schedule
from tests.support.fax_reference import fax_finals_plan, fax_opening_plan


def _model(cls, data):
    return cls.model_validate_json(json.dumps(data))


def check_finals_calendar(revision, scope):
    state = load_saved_run_package_state(revision.payload, **scope)
    clock = RunCalendar.from_metadata(revision.payload["run"]["run_calendar"])
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    package_id = CalendarPackageRunAdapter.package_id_for_season(plan.season)
    version, = (v for v in state.package_versions if v.package_id == package_id)
    assert version.provenance["fax_reference_finals"] == fax_finals_plan()
    assert version.provenance["fax_reference_opening"] == fax_opening_plan()
    projection = CalendarPackageRunAdapter.project_calendar(state, package_id=package_id)
    plan.validate_calendar(projection.calendar.events)
    _check_exact_schedule(projection, clock, fax_finals_plan())
    return projection


def check_opening_race(revision, scope, saved):
    assert saved["saved_revision_id"] == revision.revision_id
    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    projection = check_finals_calendar(revision, scope)
    life, = load_saved_lifecycle(revision.payload, **scope)
    entrants = tuple(
        WorldTourFinalsRacePlayer(player_id=p.player_id, tie_break_token=p.tie_break_token)
        for p in life.players if isinstance(p, CalendarInitialProfessionalIdentity)
    )
    ids = {p.player_id for p in entrants}
    w1 = _model(CalendarOfficialRankingSnapshot, saved["week_one"])
    w2 = _model(CalendarOfficialRankingSnapshot, saved["official"])
    initial = _model(WorldTourFinalsRaceSnapshot, saved["opening_finals_race"])
    for snapshot in (w1, w2, initial):
        assert (snapshot.run_id, snapshot.branch_id) == (scope["run_id"], scope["branch_id"])
        assert {r.player_id for r in snapshot.rows} == ids
    assert (w1.week.season_index, w1.week.week) == (0, 1)
    assert (w2.week.season_index, w2.week.week) == (0, 2)
    assert w2.previous_fingerprint == w1.fingerprint
    assert w2.fingerprint == saved["official_fingerprint"]
    assert initial.cutoff_official_ranking_fingerprint == w1.fingerprint
    assert (initial.cutoff_week.season_index, initial.cutoff_week.week) == (0, 1)
    assert initial.eligible_result_count == 0
    assert all(not row.counted_results and row.race_points == 0 for row in initial.rows)
    assert {r.player_id: r.tie_break_token for r in initial.rows} == {
        p.player_id: p.tie_break_token for p in entrants
    }
    calendar = {e.event_id: e for e in projection.calendar.events}
    expected = set(fax_opening_plan()["edition_ids"])
    assert len(saved["editions"]) == 2 and {e["event_id"] for e in saved["editions"]} == expected
    assert not expected.intersection(plan.direct_entry_event_ids)
    awards = {}
    counts = Counter()
    qualifiers = 0
    for played in saved["editions"]:
        event = calendar[played["event_id"]]
        assert event.category in plan.eligible_categories and event.tour_level == "WORLD_TOUR"
        assert event.ranking_status == "ranked" and event.end_season_week == 1
        assert event.event_id != plan.finals_event_id
        for item in played["stages"]:
            a = _model(TournamentPlayerPointAwardAuthority, item)
            key = (event.event_id, a.player_id)
            assert key not in awards and a.player_id in ids
            assert a.race_points_awarded == a.ranking_points_awarded
            awards[key] = a
            counts[event.category] += 1
            qualifiers += int(bool(a.qualification_points_awarded))
    assert counts == {"GOLD": 36, "PLATINUM": 52} and qualifiers == 8
    results = []
    observed = set()
    for row in w2.rows:
        for record in row.counted_results:
            key = (record.edition_id, record.player_id)
            assert record.player_id == row.player_id and key not in observed
            observed.add(key)
            assert record.completed_week == w1.week and record.first_publication_week == w2.week
            award = awards[key]
            assert record.points == award.race_points_awarded
            results.append(WorldTourFinalsRaceResult(
                **scope, edition_id=record.edition_id, event_id=record.edition_id, player_id=row.player_id,
                completed_week=RankingWeek(season_index=0, week=1),
                race_points=award.race_points_awarded, source_award_fingerprint=award.award_fingerprint,
            ))
    assert observed == set(awards) and len(results) == 88

    # One explicit provisional calculation. Never write W2 into the W60 authority.
    def project(entries):
        return calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
            **scope, target_season_index=0, cutoff_week=RankingWeek(season_index=0, week=2),
            cutoff_official_ranking_fingerprint=w2.fingerprint,
            eligibility_fingerprint=canonical_hash({
                "calendar": projection.content_fingerprint, "eligible": plan.eligible_categories,
                "editions": sorted(expected),
            }),
            policy_id="diagnostic-001-002-w2", best_n=plan.race_best_n, players=entrants,
            eligible_results=tuple(entries),
        ))

    race = project(results)
    assert race == project(reversed(results))
    assert race.eligible_result_count == 88 and race.best_n == 15
    with pytest.raises(ValueError, match="duplicated"):
        project([*results, results[0]])
    with pytest.raises(ValueError, match="another Run/Branch"):
        project([results[0].model_copy(update={"branch_id": "foreign"})])
    actual = {(r.event_id, row.player_id): (r.race_points, r.source_award_fingerprint)
              for row in race.rows for r in row.counted_results}
    assert len(actual) == sum(len(r.counted_results) for r in race.rows) == 88
    assert actual == {k: (a.race_points_awarded, a.award_fingerprint) for k, a in awards.items()}
    assert {r.player_id: r.race_points for r in race.rows} == {r.player_id: r.points for r in w2.rows}
    assert [r.player_id for r in race.rows] == [
        r.player_id for r in sorted(race.rows, key=lambda x: (-x.race_points, x.tie_break_token))
    ]
    assert plan.cutoff_week == 60 and initial.eligible_result_count == 0
    assert len({pid for _, pid in awards}) == 88
    assert sum(a.qualification_points_awarded or 0 for a in awards.values()) == 4 * (40 + 70)
    for category in sorted(counts):
        group = [a for (event, _), a in awards.items() if calendar[event].category == category]
        print("W2_CATEGORY", category, "awards", len(group),
              "points", sum(a.race_points_awarded for a in group),
              "qualification_bonuses", sum(a.qualification_points_awarded or 0 for a in group), flush=True)
    print("OPENING_RACE_W2", "revision", revision.revision_id, "roster", len(race.rows),
          "W1", initial.eligible_result_count, "W2", race.eligible_result_count, dict(counts),
          "qualification_bonuses", qualifiers, "total", sum(r.race_points for r in race.rows),
          "race", race.fingerprint, "official", w2.fingerprint, "W60_cutoff", plan.cutoff_week, flush=True)
