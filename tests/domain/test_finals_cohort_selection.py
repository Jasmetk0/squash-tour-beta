"""No historical age thresholds or player records."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.finals.cohort_selection import (
    FinalsCohortBinding, FinalsCohortEvidence, FinalsCohortTemplate, review_finals_cohort,
)
from tests.domain.test_world_tour_finals_participant_selection import configuration, race

pytestmark = pytest.mark.pr_critical


def case(maximum=21, revision=1, clock=None):
    snapshot = race()
    config = configuration(snapshot, participant_capacity=3)
    policy = FinalsCohortTemplate(
        schema_version="max-age-in-cutoff-calendar-year.v1", template_id="synthetic:young",
        revision=revision, maximum_age=maximum,
    )
    binding = FinalsCohortBinding(
        template_fingerprint=policy.fingerprint, configuration_fingerprint=config.fingerprint,
        cutoff=RunWeekPosition(calendar=clock or RunCalendar.earth_default(start_year=2090),
                               season_index=0, week=10),
    )
    evidence = FinalsCohortEvidence(
        binding=binding, birth_years=tuple((f"p{i}", 2067+i) for i in range(1,7)),
        unavailable=("p3",), winners=(("DIRECT-A", "p1"), ("DIRECT-B", "p6")),
    )
    return dict(template=policy, configuration=config, race=snapshot, evidence=evidence,
                expected_binding=binding)


def test_age_boundary_champion_and_retiree_preserve_race():
    inputs = case()
    original = inputs["race"].fingerprint
    review = review_finals_cohort(**inputs)
    assert review.earliest_birth_year == 2069 and review.outside_cohort == ("p1",)
    assert [(p.player_id, p.race_rank, p.seed) for p in review.selection.participants] == [
        ("p2", 2, 1), ("p4", 4, 2), ("p6", 6, 3),
    ]
    assert review.selection.participants[-1].direct_entry_event_ids == ("DIRECT-B",)
    later = review_finals_cohort(**case(20, 2))
    assert [p.player_id for p in later.selection.participants] == ["p4", "p5", "p6"]
    assert inputs["race"].fingerprint == original
    assert review_finals_cohort(**inputs).fingerprint == review.fingerprint != later.fingerprint


def test_cutoff_year_uses_calendar_not_season_label():
    # W10 in a W61 Run beginning in year week 58 is in the next calendar year.
    inputs = case(clock=RunCalendar(61, 58, 2090, 2))
    assert review_finals_cohort(**inputs).earliest_birth_year == 2070
    inputs["expected_binding"] = case()["expected_binding"]
    with pytest.raises(ValueError, match="FINALS_COHORT_BINDING"):
        review_finals_cohort(**inputs)


def test_incomplete_or_stale_evidence_and_unfilled_field_fail_closed():
    inputs = case()
    original = inputs["evidence"]
    for change, code in [
        ({"birth_years": original.birth_years[1:]}, "EXACT_RACE"),
        ({"unavailable": ("other",)}, "UNAVAILABILITY"),
        ({"birth_years": original.birth_years[:-1]+(("p6", 2091),)}, "BIRTH_YEAR"),
    ]:
        inputs["evidence"] = original.model_copy(update=change)
        with pytest.raises(ValueError, match=code):
            review_finals_cohort(**inputs)
    with pytest.raises(ValueError, match="BINDING"):
        review_finals_cohort(**{**case(), "template": case(20, 2)["template"]})
    with pytest.raises(ValueError, match="enough players"):
        review_finals_cohort(**case(18, 3))
