"""Year spans must be bounded even when called outside FastAPI."""

from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from beta_engine.application.country_history_validation import country_history_errors
from beta_engine.application.world_talent_preview_service import WorldTalentPreviewService
from beta_engine.domain.countries.rating_history import RATING_SCALE_V2


@pytest.mark.pr_critical
@pytest.mark.parametrize("years", [True, False, 0, -1, 101, 10**12, 1.0, "10", None])
def test_invalid_span_rejected_before_io_or_planning(years):
    countries, planner = Mock(), Mock()
    service = WorldTalentPreviewService(countries_service=countries, planner=planner)
    with pytest.raises(ValueError, match="years"):
        service.summary(year_start=2000, years=years, seed=3)
    assert not countries.mock_calls and not planner.mock_calls


@pytest.mark.pr_critical
@pytest.mark.parametrize("years", [1, 100])
def test_inclusive_span_limits_preserve_order_and_seed(years):
    countries, planner = Mock(), Mock()
    countries.get_config.return_value = SimpleNamespace(countries=[])
    countries.get_metadata.return_value = SimpleNamespace(
        dataset_status="test", country_count=0, source_path="fixture",
    )
    planner.plan.return_value = SimpleNamespace(allocations=(), total_talents=0)
    service = WorldTalentPreviewService(countries_service=countries, planner=planner)
    result = service.summary(year_start=2000, years=years, seed=3)
    assert result.years == years
    assert planner.plan.call_args_list == [
        call(year=year, seed=3, countries=[]) for year in range(2000, 2000 + years)
    ]


@pytest.mark.pr_critical
@pytest.mark.parametrize("interval_case", [
    (1955, 2026, False), (1955, 1955, False), (2026, 2026, False),
    (1954, 2026, True), (1955, 2027, True), (2001, 2000, True),
    (True, 2026, True), (1955, 2026.0, True), (1955, 10**12, True),
])
def test_history_interval_is_checked_inside_validator(tmp_path, monkeypatch, interval_case):
    from beta_engine.application import country_history_validation as validation

    start, end, invalid = interval_case

    def checked_range(first, stop):
        assert not invalid and (first, stop) == (start, end + 1)
        return range(first, stop)

    monkeypatch.setattr(validation, "range", checked_range, raising=False)
    metadata = {"rating_years": {"from": start, "to": end}, "rating_scale": RATING_SCALE_V2}
    errors = country_history_errors(tmp_path, metadata, [])
    # Missing catalogue diagnostics are independent of the year declaration.
    assert any(msg.startswith("rating_years ") for msg in errors) is invalid
