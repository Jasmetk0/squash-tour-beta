"""Pure compatibility validation for Calendar event imports against a Run clock.

Master §6.11 forbids silent clamping, modulo wrapping, or proportional rescaling
when importing Calendar events whose week coordinates exceed or violate the
target Run's fixed weeks-per-year ``W``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    RunPackageState,
)

CALENDAR_EVENT_ENTITY_KIND = "calendar.event.v1"

_BOUND_WEEK_REASONS: Mapping[str, str] = {
    "start_season_week": "start_season_week_out_of_range",
    "end_season_week": "end_season_week_out_of_range",
    "year_week": "year_week_out_of_range",
}


@dataclass(frozen=True)
class _WeekCheckContext:
    weeks_per_year: int
    reasons: set[str]


def _is_strict_int(value: Any) -> bool:
    return type(value) is int


def _is_positive_int(value: Any) -> bool:
    if not _is_strict_int(value):
        return False
    return value >= 1


def _validate_week_value(
    value: Any,
    reason: str,
    context: _WeekCheckContext,
) -> int | None:
    if not _is_strict_int(value):
        context.reasons.add(reason)
        return None
    if not 1 <= value <= context.weeks_per_year:
        context.reasons.add(reason)
    return value


def _validate_primary_week(
    payload: Mapping[str, Any],
    weeks_per_year: int,
    reasons: set[str],
) -> Any:
    context = _WeekCheckContext(weeks_per_year, reasons)
    season_week_raw = payload.get("season_week")
    if season_week_raw is not None:
        return _validate_week_value(season_week_raw, "season_week_out_of_range", context)
    week_raw = payload.get("week")
    if week_raw is not None:
        return _validate_week_value(week_raw, "season_week_out_of_range", context)
    if "season_week" in payload:
        reasons.add("invalid_calendar_event_payload")
        return None
    if "week" in payload:
        reasons.add("invalid_calendar_event_payload")
    return None


def _validate_bound_week(
    payload: Mapping[str, Any],
    key: str,
    context: _WeekCheckContext,
) -> int | None:
    raw = payload.get(key)
    if raw is None:
        return None
    return _validate_week_value(raw, _BOUND_WEEK_REASONS[key], context)


def _validate_range_order(
    start_raw: Any,
    end_raw: Any,
    reasons: set[str],
) -> None:
    if not _is_strict_int(start_raw):
        return
    if not _is_strict_int(end_raw):
        return
    if start_raw > end_raw:
        reasons.add("invalid_week_range")


def _validate_duration(
    payload: Mapping[str, Any],
    start_fallback: Any,
    weeks_per_year: int,
    reasons: set[str],
) -> None:
    duration_raw = payload.get("duration_in_season_weeks")
    if duration_raw is None:
        return
    if not _is_positive_int(duration_raw):
        reasons.add("invalid_calendar_event_payload")
        return
    if not _is_strict_int(start_fallback):
        return
    if start_fallback + duration_raw - 1 > weeks_per_year:
        reasons.add("duration_overflows_run_calendar")


def calendar_event_incompatibilities(
    payload: Mapping[str, Any],
    target_calendar: RunCalendar,
) -> tuple[str, ...]:
    """Return sorted incompatibility reason codes for one Calendar event payload.

    Inspects:
    - ``season_week``, or legacy ``week`` when ``season_week`` is absent/None
    - ``start_season_week``
    - ``end_season_week``
    - ``year_week``
    - ``start_season_week + duration_in_season_weeks - 1 > W`` (falling back to
      ``season_week`` when ``start_season_week`` is absent/None)

    Every present week field must be a strict ``int`` (not ``bool``) in
    ``[1, target_calendar.weeks_per_year]``. When both ``start_season_week`` and
    ``end_season_week`` are strict ints, ``start_season_week <= end_season_week``
    must hold. Never clamps, wraps, or rescales values.
    """
    if not isinstance(payload, Mapping):
        return ("invalid_calendar_event_payload",)

    weeks = target_calendar.weeks_per_year
    reasons: set[str] = set()
    context = _WeekCheckContext(weeks, reasons)

    primary_raw = _validate_primary_week(payload, weeks, reasons)
    start_raw = _validate_bound_week(payload, "start_season_week", context)
    end_raw = _validate_bound_week(payload, "end_season_week", context)
    _validate_bound_week(payload, "year_week", context)
    _validate_range_order(start_raw, end_raw, reasons)

    has_start = payload.get("start_season_week") is not None
    start_fallback = start_raw if has_start else primary_raw
    _validate_duration(payload, start_fallback, weeks, reasons)
    return tuple(sorted(reasons))


def validate_calendar_entity_for_run_calendar(
    entity: PackageEntity,
    target_calendar: RunCalendar,
) -> tuple[str, ...]:
    """Validate one Package entity against a target Run calendar.

    Only ``calendar.event.v1`` entities are checked. ``calendar.metadata.v1`` is
    intentionally left untouched so explicit exclusion of out-of-range events
    succeeds cleanly when metadata + compatible events are selected.
    """
    if entity.entity_kind != CALENDAR_EVENT_ENTITY_KIND:
        return ()
    return calendar_event_incompatibilities(entity.payload, target_calendar)


def validate_calendar_document_for_run_calendar(
    document: CanonicalPackageDocument,
    target_calendar: RunCalendar,
) -> dict[str, tuple[str, ...]]:
    """Return incompatible ``calendar.event.v1`` labels and reasons across a document."""
    issues: dict[str, tuple[str, ...]] = {}
    for leaf in document.leaf_documents():
        for entity in leaf.entities:
            reasons = validate_calendar_entity_for_run_calendar(entity, target_calendar)
            if reasons:
                issues[f"{leaf.package_id}/{entity.source_entity_id}"] = reasons
    return issues


def saved_calendar_incompatibilities(
    state: RunPackageState | None,
    target_calendar: RunCalendar,
) -> dict[str, tuple[str, ...]]:
    """Return already Saved ``calendar.event.v1`` rows outside their own Run clock.

    A Run saved before import validation existed may still own such rows. This is
    read-only evidence: it never repairs, drops or reinterprets a Saved event.
    """
    issues: dict[str, tuple[str, ...]] = {}
    for entity in state.entities if state is not None else ():
        if entity.entity_kind != CALENDAR_EVENT_ENTITY_KIND:
            continue
        reasons = calendar_event_incompatibilities(entity.payload, target_calendar)
        if reasons:
            issues[f"{entity.source_package_id}/{entity.source_entity_id}"] = reasons
    return issues
