"""Actual SQLite ownership distinctions; no claim of sporting authenticity."""

from __future__ import annotations

import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.run_restore_native_prospects import OWNERSHIP
from tests.infrastructure.test_run_restore_inventory import (
    _codes, _insert, _legacy_run, _read, _table, database, template,
)

pytestmark = pytest.mark.pr_critical


def _native_row(connection, run_id="A", **changes):
    clock = RunCalendar(7, 1, 2030, 3)
    connection.execute(
        "UPDATE runs SET metadata_json=?, timeline_start_season=2030, timeline_end_season=2032 WHERE run_id=?",
        (json.dumps({"run_calendar": clock.to_metadata()}), run_id),
    )
    row = {
        "run_id": run_id, "prospect_id": "native-p1", "world_id": "fixture",
        "season_start_year": 2030, "season_label": "2030", "season_week": 3,
        "calendar_year": 2030, "year_week": 3, "birth_year": 2015, "birth_year_week": 3,
        "age": 15, "country_code": "CZE", "display_name": "Native prospect",
        "status": "prospect", "source_type": "native_calendar_15yo_cohort",
        "cohort_policy_version": "native_calendar_15yo_cohort_v1",
        "profile_version": "prospect_profile_v1", "identity_seed": "identity",
        "profile_seed": "profile", "development_seed": "development",
        "potential_seed": "potential", "trait_seed": "trait",
        "profile_json": "{}", "development_json": "{}", "potential_json": "{}", "trait_json": "{}",
    }
    _insert(connection, "run_prospects", {**row, **changes})


def test_explicit_native_prospect_rows_bind_physical_inventory(database):
    connection, _ = database
    before = _read(connection)
    _native_row(connection)
    native = _read(connection)
    assert native.coverage_complete, native.to_dict()["blockers"]
    assert native.fingerprint != before.fingerprint
    proof = _table(native, "run_prospects")
    assert proof["row_count"] == 1 and proof["ownership"] == OWNERSHIP
    assert not any(row["table"] == "run_prospects" for row in native.to_dict()["dependencies"])
    assert "run_prospects" not in {row["table"] for row in _read(connection, "B").to_dict()["tables"]}
    connection.execute("UPDATE run_prospects SET profile_json='{\"changed\":true}' WHERE run_id='A'")
    changed = _read(connection)
    assert changed.coverage_complete and changed.fingerprint != native.fingerprint


@pytest.mark.parametrize("changes", [
    {"source_type": "weekly_15yo_cohort"},
    {"cohort_policy_version": "unknown"},
    {"profile_version": "unknown"},
    {"status": "unknown"},
    {"age": 16},
    {"birth_year_week": 4},
    {"season_start_year": 2031},
    {"year_week": 4},
])
def test_unknown_or_inconsistent_prospect_is_still_mixed(database, changes):
    connection, _ = database
    _native_row(connection, **changes)
    result = _read(connection)
    assert not result.coverage_complete
    assert "legacy_or_mixed_namespace" in _codes(result)
    assert not any(row["table"] == "run_prospects" for row in result.to_dict()["tables"])


def test_native_marker_cannot_override_same_string_legacy_owner(database):
    connection, _ = database
    _native_row(connection)
    assert _read(connection).coverage_complete
    _legacy_run(connection, "A")
    result = _read(connection)
    assert not result.coverage_complete
    assert "legacy_or_mixed_namespace" in _codes(result)
    assert any(row["table"] == "run_prospects" for row in result.to_dict()["dependencies"])


def test_native_marker_cannot_override_legacy_mapping_or_mixed_rows(database):
    connection, _ = database
    _native_row(connection)
    _native_row(connection, prospect_id="legacy-p2", source_type="weekly_15yo_cohort")
    assert not _read(connection).coverage_complete
    connection.execute("DELETE FROM run_prospects WHERE prospect_id='legacy-p2'")
    assert _read(connection).coverage_complete
    _legacy_run(connection, "legacy-a")
    _insert(connection, "legacy_simulation_run_mappings", {
        "simulation_run_id": "legacy-a", "run_id": "A", "mapping_kind": "legacy_single_attempt",
        "metadata_json": "{}",
    })
    assert not _read(connection).coverage_complete


@pytest.mark.parametrize("sql", [
    "UPDATE runs SET metadata_json='{}' WHERE run_id='A'",
    "UPDATE runs SET read_only=1 WHERE run_id='A'",
    "UPDATE runs SET world_id='legacy' WHERE run_id='A'",
])
def test_native_owner_requires_explicit_unprotected_local_calendar(database, sql):
    connection, _ = database
    _native_row(connection)
    connection.execute(sql)
    result = _read(connection)
    assert not result.coverage_complete
    assert "legacy_or_mixed_namespace" in _codes(result)
