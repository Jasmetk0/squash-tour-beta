from __future__ import annotations

from copy import deepcopy

import pytest

pytestmark = pytest.mark.pr_critical

from scripts.build_fifa_country_evidence_index import build_index
from scripts.build_fifa_structural_dimension_evidence import build_summary


@pytest.fixture(scope="module")
def _summary_source():
    return build_summary()


@pytest.fixture
def result(_summary_source):
    """Use a private copy for assertions over the same read-only evidence."""
    return deepcopy(_summary_source)


def test_structural_dimension_summary_covers_all_earth_countries_without_scores(result) -> None:
    sources = build_index()["countries"]

    assert result["schema_version"] == "fifa_structural_dimension_evidence.v1"
    assert result["country_count"] == 250
    assert result["held_out_validation_event_count"] == 14
    assert result["structural_event_count"] == (
        result["review_event_count"] + result["held_out_validation_event_count"]
    )
    assert "mar-mohammed-vi-academy-timing" in result["conflict_groups"]
    assert result["rating_ready"] is False

    dimension_counts = {"development_quality": 0, "squash_tradition": 0}
    total_events = 0
    for code, country in result["countries"].items():
        events = [
            fact for fact in sources.get(code, [])
            if fact["measurement_type"] == "football_structural_event"
        ]
        assert set(country["structural_observation_ids"]) == {
            event["observation_id"] for event in events
        }
        assert country["structural_event_count"] == len(events)
        total_events += len(events)
        assert country["rating_ready"] is False
        assert country["dimensions"].keys() == dimension_counts.keys()
        for name, dimension in country["dimensions"].items():
            expected_ids = {
                event["observation_id"] for event in events
                if f"supports_{name}" in event["quality_flags"]
            }
            assert set(dimension["observation_ids"]) == expected_ids
            assert dimension["event_count"] == len(expected_ids)
            dimension_counts[name] += len(expected_ids)
            assert dimension["rating_ready"] is False
            assert "score" not in dimension
            assert "rating" not in dimension
    assert result["structural_event_count"] == total_events
    assert result["dimension_event_counts"] == dimension_counts


def test_missing_structural_seed_is_unknown_not_zero_quality(result) -> None:
    for code in ("ATA", "ATF"):
        country = result["countries"][code]
        assert country["structural_event_count"] == 0
        assert country["structural_observation_ids"] == []
        assert country["held_out_validation_event_count"] == 0
        for dimension in country["dimensions"].values():
            assert dimension["evidence_present"] is False
            assert dimension["event_count"] == 0
            assert dimension["first_event_year"] is None
            assert dimension["last_event_year"] is None
            assert dimension["events"] == []


def test_japan_summary_keeps_pre_game_tradition_and_separate_development_fact(result) -> None:
    japan = result["countries"]["JPN"]

    development = japan["dimensions"]["development_quality"]
    tradition = japan["dimensions"]["squash_tradition"]

    assert development["event_count"] == 1
    assert development["first_event_year"] == 1977
    assert development["last_event_year"] == 1977
    assert development["pre_1955_event_count"] == 0

    assert tradition["event_count"] == 3
    assert tradition["first_event_year"] == 1921
    assert tradition["last_event_year"] == 1993
    assert tradition["pre_1955_event_count"] == 1


def test_usa_development_summary_is_timeline_not_weighted_score(result) -> None:
    usa = result["countries"]["USA"]

    development = usa["dimensions"]["development_quality"]
    assert development["event_count"] == 4
    assert development["first_event_year"] == 2003
    assert development["last_event_year"] == 2024
    assert [
        event["observation_year"] for event in development["events"]
    ] == [2003, 2007, 2018, 2024]

    tradition = usa["dimensions"]["squash_tradition"]
    assert tradition["event_count"] == 1
    assert tradition["first_event_year"] == 1913
    assert tradition["pre_1955_event_count"] == 1


def test_morocco_conflicting_academy_dates_remain_visible_in_development_summary(result) -> None:
    development = result["countries"]["MAR"]["dimensions"]["development_quality"]

    assert development["event_count"] == 2
    assert development["first_event_year"] == 2009
    assert development["last_event_year"] == 2019
    assert development["conflict_groups"] == [
        "mar-mohammed-vi-academy-timing"
    ]
    assert {
        event["observation_year"] for event in development["events"]
    } == {2009, 2019}
    assert all(
        "source_timing_conflict" in event["quality_flags"]
        for event in development["events"]
    )


def test_summary_limitations_forbid_event_count_as_quality_proxy(result) -> None:
    assert any(
        "Event count is documentation coverage" in limitation
        for limitation in result["limitations"]
    )
    assert any(
        "Absence of an event" in limitation
        for limitation in result["limitations"]
    )



def test_heldout_structural_countries_are_labelled_and_not_mixed_with_review_events(result) -> None:
    expected_counts = {
        "DEU": 3,
        "BRA": 3,
        "ISL": 2,
        "SMR": 6,
    }
    for code, expected in expected_counts.items():
        country = result["countries"][code]
        assert country["structural_event_count"] == expected
        assert country["review_event_count"] == 0
        assert country["held_out_validation_event_count"] == expected
        assert all(
            "held_out_validation_country" in event["quality_flags"]
            for dimension in country["dimensions"].values()
            for event in dimension["events"]
        )


def test_heldout_dimension_timelines_preserve_official_milestones(result) -> None:
    germany = result["countries"]["DEU"]
    assert germany["dimensions"]["development_quality"]["event_count"] == 1
    assert germany["dimensions"]["development_quality"]["first_event_year"] == 2022
    assert germany["dimensions"]["squash_tradition"]["event_count"] == 2
    assert germany["dimensions"]["squash_tradition"]["pre_1955_event_count"] == 2

    brazil = result["countries"]["BRA"]
    assert [
        event["observation_year"]
        for event in brazil["dimensions"]["development_quality"]["events"]
    ] == [1987, 2026]
    assert brazil["dimensions"]["squash_tradition"]["first_event_year"] == 1914

    iceland = result["countries"]["ISL"]
    assert iceland["dimensions"]["development_quality"]["event_count"] == 0
    assert iceland["dimensions"]["squash_tradition"]["event_count"] == 2
    assert iceland["dimensions"]["squash_tradition"]["pre_1955_event_count"] == 2

    san_marino = result["countries"]["SMR"]
    assert san_marino["dimensions"]["development_quality"]["event_count"] == 1
    assert san_marino["dimensions"]["development_quality"]["first_event_year"] == 1963
    assert san_marino["dimensions"]["squash_tradition"]["event_count"] == 4
    assert san_marino["dimensions"]["squash_tradition"]["first_event_year"] == 1928


def test_summary_explicitly_forbids_using_heldout_events_for_model_fit(result) -> None:
    assert any(
        "Held-out validation events" in limitation
        and "must not be used to fit" in limitation
        for limitation in result["limitations"]
    )
