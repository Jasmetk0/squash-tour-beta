"""Structural rows are reported without creating sporting authority."""

from types import SimpleNamespace

import pytest

from tools.inventory_gen2_fax_saved_calendar_cut import (
    CALENDAR,
    DRAWS,
    HISTORY,
    _inventory,
)


def _entity(source, edition, kind, payload, *, overlay=False):
    return SimpleNamespace(
        source_package_id=source, source_entity_id=edition, entity_kind=kind, payload=payload,
        provenance="manual" if overlay else "package",
        content_fingerprint="overlay" if overlay else "bound", source_baseline_fingerprint="bound",
    )


def _calendar(edition, week):
    return _entity(CALENDAR, edition, "calendar.event.v1", {
        "event_id": edition, "start_season_week": week, "category": "SYNTHETIC",
        "main_draw_size": 24, "qualification_draw_size": 16,
    })


def _state(*entities):
    return SimpleNamespace(run_id="r", branch_id="b", entities=entities)


def test_separates_calendar_only_from_untouched_and_overlaid_owner_rows():
    notice = _entity(HISTORY, "notice-e3", "prestart_public_announcement.v1",
                     {"event_id": "e3", "run_id": "r", "branch_id": "b"})
    decision = _entity(HISTORY, "decision-e3", "prestart_participation.v1",
                       {"event_id": "e3", "run_id": "r", "branch_id": "b"}, overlay=True)
    field = _entity(DRAWS, "field-e3", "fax_following_field.v1", {"event_id": "e3"})
    a, b = _inventory(_state(_calendar("e3", 3), _calendar("e4", 4), notice, decision, field), 3, 4)
    assert a["saved_row_counts"]["participation"] == 1
    assert a["untouched_source_row_counts"]["participation"] == 0
    assert a["untouched_source_row_counts"]["following_field"] == 1
    assert b["no_listed_sporting_package_rows"] and not any(b["saved_row_counts"].values())


def test_refuses_foreign_history_and_misbound_calendar():
    foreign = _entity(HISTORY, "notice-e3", "prestart_public_announcement.v1",
                      {"event_id": "e3", "run_id": "r", "branch_id": "other"})
    with pytest.raises(ValueError, match="Foreign"):
        _inventory(_state(_calendar("e3", 3), foreign), 3, 4)
    altered = _calendar("e3", 4)
    altered.payload["event_id"] = "e4"
    with pytest.raises(ValueError, match="Unexpected"):
        _inventory(_state(altered), 3, 4)
