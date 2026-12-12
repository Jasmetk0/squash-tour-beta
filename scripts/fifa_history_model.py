"""Materialize reviewed FIFA Earth anchor series and annual evidence."""
from __future__ import annotations

from bisect import bisect_left
from decimal import Decimal, ROUND_HALF_UP
from math import floor

from beta_engine.domain.countries.rating_history import CountryRatingHistory, GAME_ATTRIBUTE_NAMES
from scripts.audit_fifa_history import citation_timing


def _annual_evidence(policy, candidates, prior, year, conflicts):
    # A disputed event can supply context only once both accounts are eligible.
    snapshot = policy.get("snapshot_only", ())
    # A model can retire a predecessor as annual context before a successor
    # takes over. The last citation year is not a legal dissolution date.
    through = policy.get("cited_through", {})
    eligible = {
        obs.observation_id: obs for obs in candidates
        if (year == 2026 or obs.observation_id not in snapshot)
        and year <= through.get(obs.observation_id, 2026)
        and citation_timing(obs, year) in {"dated_context", "report_by_year"}
    }
    for first, second in conflicts:
        if first not in eligible or second not in eligible:
            eligible.pop(first, None)
            eligible.pop(second, None)
    available = list(eligible.values())
    if not available:
        if prior is None:
            raise ValueError(f"Missing evidence and project prior for {year}")
        return [prior], "low", (
            "Low-confidence project backcast. No eligible local observation supports "
            "this dimension for this year."
        )
    start = policy["medium_from"]
    medium = (
        start is not None
        and start <= year <= policy.get("medium_until", 2026)
        and year not in policy["low_years"]
    )
    note_year = max(int(y) for y in policy["notes"] if int(y) <= year)
    return available, "medium" if medium else "low", policy["notes"][str(note_year)]


def _anchor_series(model, spec):
    # Some batches share dates across all six dimensions. The Samoa, Tonga
    # and Vanuatu histories have independent years even within one country.
    series = {}
    for index, name in enumerate(GAME_ATTRIBUTE_NAMES):
        if "anchor_values" in spec:
            raw = {year: row[index] for year, row in spec["anchor_values"].items()}
        else:
            raw = spec["ratings"][name]["anchors"]
        anchors = {int(year): value for year, value in raw.items()}
        knots = sorted(anchors)
        if not knots or (knots[0], knots[-1]) != (1955, 2026):
            raise ValueError(f"{model['model_id']}: incomplete anchors for {name}")
        series[name] = (anchors, knots)
    return series


def _interpolate(series, year, mode):
    anchors, knots = series
    right = bisect_left(knots, year)
    if knots[right] == year:
        return float(anchors[year]), [year]
    lo, hi = knots[right - 1:right + 1]
    if mode == "carry_forward":
        return float(anchors[lo]), [lo]
    if mode == "binary64_linear_nearest_tenth":
        # Preserve the order of operations needed to match the old values.
        # Decimal half-up instead changes VUT 1989 and WSM 2001 by 0.1.
        left = float(anchors[lo])
        value = left + (float(anchors[hi]) - left) * ((year - lo) / (hi - lo))
        return floor(value * 10 + 0.5) / 10, [lo, hi]
    if mode != "decimal_half_up":
        raise ValueError(f"Unknown interpolation mode: {mode}")
    left, right = Decimal(str(anchors[lo])), Decimal(str(anchors[hi]))
    value = (left * (hi - year) + right * (year - lo)) / (hi - lo)
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)), [lo, hi]


def model_histories(model, observations, direct, check_input):
    """Resolve dated annual evidence with the calibration family’s validation rules."""
    if tuple(model["dimensions"]) != GAME_ATTRIBUTE_NAMES:
        raise ValueError("Unexpected FIFA anchor vector order")
    histories = {}
    for code, spec in model["histories"].items():
        conflicts = spec.get("conflicting_dates", [])
        prior = observations[spec["prior"]] if spec["prior"] else None
        if prior is not None and (
            prior.earth_country_code != code
            or prior.measurement_type != "project_authored_assumption"
            or prior.numeric_value is not None
            or prior.observation_year is not None
            or prior.period_start_year is not None or prior.period_end_year is not None
            or prior.is_direct_observation is not False
        ):
            raise ValueError(f"{code}: invalid project prior")
        candidates = {}
        for name, policy in spec["ratings"].items():
            ids = policy["observation_ids"]
            if any((first in ids) != (second in ids) for first, second in conflicts):
                raise ValueError(f"{code}: incomplete pair of disputed dates")
            if not set(policy.get("snapshot_only", ())).issubset(ids):
                raise ValueError(f"{code}: unknown snapshot observation")
            for key, end in policy.get("cited_through", {}).items():
                if key not in ids or not isinstance(end, int) or not 1955 <= end <= 2026:
                    raise ValueError(f"{code}: invalid final citation for {name}")
            candidates[name] = [observations[key] for key in ids]
            for obs in candidates[name]:
                check_input(code, name, obs, direct)

        series = _anchor_series(model, spec)
        mode = model.get("interpolation", "decimal_half_up")
        changes = spec.get("entity_changes", {})
        frame = spec
        years = {}
        for year in range(1955, 2027):
            frame = changes.get(str(year), frame)
            ratings = {}
            for name in GAME_ATTRIBUTE_NAMES:
                value, endpoints = _interpolate(series[name], year, mode)
                evidence, confidence, rationale = _annual_evidence(
                    spec["ratings"][name], candidates[name], prior, year, conflicts
                )
                ratings[name] = {
                    "value": value,
                    "method": "derived_estimate",
                    "confidence": confidence,
                    "source_ids": list(dict.fromkeys(obs.source_id for obs in evidence)),
                    "observation_ids": [obs.observation_id for obs in evidence],
                    "rationale": rationale,
                    "anchor_years": endpoints,
                    "calibration_model_id": model["model_id"],
                }
            years[year] = {
                "historical_entity": frame["entity"],
                "territory_mapping_note": frame["territory_note"],
                "ratings": ratings,
            }
        histories[code] = CountryRatingHistory(
            reference_year=2026, data_cutoff=model["data_cutoff"], years=years
        )
    return histories
