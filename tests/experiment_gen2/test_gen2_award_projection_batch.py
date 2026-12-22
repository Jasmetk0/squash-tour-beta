"""Local batch contract; no persistent cache or simulated career timing claim."""
import json
from statistics import median
import time
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import CalendarRankingResult, CalendarRankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourEdition, canonical_award_result, canonical_award_results,
)
from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority


def fixture():
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    edition = CalendarTourEdition(
        schema_version="calendar_tournament_edition.v4",
        edition_id="component-awards", name="Component award test",
        week=RunWeekPosition(calendar=clock, season_index=1, week=2),
        announcement_week=RunWeekPosition(calendar=clock, season_index=1, week=1),
        start_slot=1, main_entrant_count=128, validity_weeks=61,
        point_table={"champion": 1000, "finalist": 500},
    )
    # This is a projection component fixture only, not a played Draw/authority.
    authority = SimpleNamespace(edition=edition, tournament_fingerprint="e" * 64)
    awards = tuple(TournamentPlayerPointAwardAuthority(
        player_id=f"component-{i:03d}",
        reached_stage="qualification_final" if i % 3 == 0 else "finalist",
        qualification_points_awarded=5 if i % 3 == 1 else None,
        ranking_points_awarded=20 + i, race_points_awarded=20 + i,
        source_player_result_fingerprint="a" * 64,
        award_fingerprint=canonical_hash({"synthetic": i}),
    ) for i in range(128))
    kwargs = dict(edition_id=edition.edition_id,
                  completed=CalendarRankingWeek(season_index=1, week=2),
                  published=CalendarRankingWeek(season_index=1, week=3))
    return authority, awards, kwargs


def prior(authority, award, *, edition_id, completed, published):
    # Frozen reference formula predating the batch change.
    qualification = (award.ranking_points_awarded
                     if award.reached_stage.startswith("qualification_")
                     else (award.qualification_points_awarded or 0))
    return CalendarRankingResult(
        edition_id=edition_id, player_id=award.player_id,
        source_fingerprint=canonical_hash({
            "edition": authority.edition.fingerprint,
            "played": authority.tournament_fingerprint, "award": award.award_fingerprint,
        }),
        completed_week=completed, first_publication_week=published,
        qualification_points=qualification,
        main_points=award.ranking_points_awarded - qualification,
        validity_weeks=authority.edition.validity_weeks,
    )


def test_order_bytes_points_and_reference_formula():
    authority, awards, kwargs = fixture()
    expected = tuple(prior(authority, a, **kwargs) for a in awards)
    assert canonical_award_results(authority, awards, **kwargs) == expected
    assert tuple(canonical_award_result(authority, a, **kwargs) for a in awards) == expected
    assert [r.model_dump_json() for r in canonical_award_results(authority, awards, **kwargs)] == [
        r.model_dump_json() for r in expected
    ]
    assert [r.player_id for r in canonical_award_results(authority, awards[::-1], **kwargs)] == [
        a.player_id for a in awards[::-1]
    ]


def test_fingerprint_once_per_batch_and_none_for_empty(monkeypatch):
    authority, awards, kwargs = fixture()
    original = CalendarTourEdition.fingerprint.fget
    calls = []

    def counted(edition):
        calls.append(edition.edition_id)
        return original(edition)

    monkeypatch.setattr(CalendarTourEdition, "fingerprint", property(counted))
    before = tuple(prior(authority, a, **kwargs) for a in awards)
    assert len(calls) == 128
    calls.clear()
    assert canonical_award_results(authority, awards, **kwargs) == before
    assert len(calls) == 1
    calls.clear()
    assert canonical_award_results(authority, (), **kwargs) == ()
    assert not calls


def test_mutated_nested_edition_data_is_not_cached_across_calls():
    authority, awards, kwargs = fixture()
    before = canonical_award_results(authority, awards, **kwargs)
    authority.edition.point_table["champion"] += 1
    after = canonical_award_results(authority, awards, **kwargs)
    assert after == tuple(prior(authority, a, **kwargs) for a in awards)
    assert all(x.source_fingerprint != y.source_fingerprint for x, y in zip(before, after))


def test_invalid_award_still_fails_full_result_validation():
    authority, awards, kwargs = fixture()
    bad = awards[1].model_copy(update={"qualification_points_awarded": 100000})
    with pytest.raises(ValueError):
        prior(authority, bad, **kwargs)
    with pytest.raises(ValueError):
        canonical_award_results(authority, (awards[0], bad), **kwargs)


def test_same_process_component_abba():
    authority, awards, kwargs = fixture()
    reference = tuple(prior(authority, a, **kwargs) for a in awards)
    assert canonical_award_results(authority, awards, **kwargs) == reference
    samples = []
    for mode in ("A", "B", "B", "A"):
        wall, cpu = time.perf_counter(), time.process_time()
        for _ in range(60):
            if mode == "A":
                result = tuple(prior(authority, a, **kwargs) for a in awards)
            else:
                result = canonical_award_results(authority, awards, **kwargs)
        samples.append(dict(mode=mode, wall_s=time.perf_counter()-wall,
                            cpu_s=time.process_time()-cpu))
        assert result == reference
    summary = {mode: {key: median(s[key] for s in samples if s["mode"] == mode)
                      for key in ("wall_s", "cpu_s")} for mode in ("A", "B")}
    print("AWARD_BATCH_ABBA " + json.dumps(dict(
        projections_per_leg=60*128, edition_fingerprints_A=60*128, edition_fingerprints_B=60,
        samples=samples, medians=summary, scope="projection component only, not season timing",
    ), sort_keys=True))
