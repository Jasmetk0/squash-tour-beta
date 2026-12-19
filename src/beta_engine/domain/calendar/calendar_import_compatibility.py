"""Pure compatibility validation for Calendar event imports against a Run clock.

Master §6.11 forbids silent clamping, modulo wrapping, or proportional rescaling
when importing Calendar events whose week coordinates exceed or violate the
target Run's fixed weeks-per-year ``W``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity

CALENDAR_EVENT_ENTITY_KIND = "calendar.event.v1"


def _is_strict_int(value: Any) -> bool:
    return type(value) is int


def _validate_week_value(
    value: Any,
    *,
    weeks_per_year: int,
    reason: str,
    reasons: set[str],
) -> int | None:
    if not _is_strict_int(value) or not 1 <= value <= weeks_per_year:
        reasons.add(reason)
        return None
    return value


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

    has_season_week = "season_week" in payload
    season_week_raw = payload.get("season_week")
    week_raw = payload.get("week")

    effective_season_week_raw: Any = None
    if has_season_week and season_week_raw is not None:
        effective_season_week_raw = season_week_raw
        _validate_week_value(
            season_week_raw,
            weeks_per_year=weeks,
            reason="season_week_out_of_range",
            reasons=reasons,
        )
    elif "week" in payload and week_raw is not None:
        effective_season_week_raw = week_raw
        _validate_week_value(
            week_raw,
            weeks_per_year=weeks,
            reason="season_week_out_of_range",
            reasons=reasons,
        )
    elif (has_season_week and season_week_raw is None) or ("week" in payload and week_raw is None):
        reasons.add("invalid_calendar_event_payload")

    has_start = "start_season_week" in payload and payload["start_season_week"] is not None
    start_raw = payload.get("start_season_week") if has_start else None
    if has_start:
        _validate_week_value(
            start_raw,
            weeks_per_year=weeks,
            reason="start_season_week_out_of_range",
            reasons=reasons,
        )

    has_end = "end_season_week" in payload and payload["end_season_week"] is not None
    end_raw = payload.get("end_season_week") if has_end else None
    if has_end:
        _validate_week_value(
            end_raw,
            weeks_per_year=weeks,
            reason="end_season_week_out_of_range",
            reasons=reasons,
        )

    if _is_strict_int(start_raw) and _is_strict_int(end_raw) and start_raw > end_raw:
        reasons.add("invalid_week_range")

    if "year_week" in payload and payload["year_week"] is not None:
        _validate_week_value(
            payload["year_week"],
            weeks_per_year=weeks,
            reason="year_week_out_of_range",
            reasons=reasons,
        )

    if (
        "duration_in_season_weeks" in payload
        and payload["duration_in_season_weeks"] is not None
    ):
        duration_raw = payload["duration_in_season_weeks"]
        if not _is_strict_int(duration_raw) or duration_raw < 1:
            reasons.add("invalid_calendar_event_payload")
        else:
            duration_start = start_raw if has_start else effective_season_week_raw
            if _is_strict_int(duration_start) and duration_start + duration_raw - 1 > weeks:
                reasons.add("duration_overflows_run_calendar")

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
