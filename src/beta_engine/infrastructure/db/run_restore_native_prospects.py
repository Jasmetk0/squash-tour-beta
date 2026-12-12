"""Closed physical ownership and independent Signed prospect retention proof.

The table remains mixed in the general registry. A matching string Run ID is
not sufficient. Native-only rows in an explicit custom calendar may be counted
as physically owned only when the legacy dependency scan has found no
ambiguity. This is not permission to replace any sporting data.
"""

from __future__ import annotations

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_prospect_birth import (
    NATIVE_POLICY_VERSION, NATIVE_SOURCE_TYPE,
)
from beta_engine.domain.run_branch_archive import decode, encode, fail
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    RawTable, SnapshotReader, no_check,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS

TABLE = "run_prospects"
OWNERSHIP = "native_run_prospect_source"
_JSON_FIELDS = {
    "profile_json": "profile", "development_json": "development",
    "potential_json": "potential", "trait_json": "traits",
}
_GLOBAL_RUN_FIELDS = (
    "world_id", "world_package_fingerprint", "config_version",
    "config_fingerprint", "global_seed",
)


def _clock(reader, run_id):
    if "runs" not in reader.columns:
        return None
    rows = list(reader.owned("runs", "run_id", run_id).dictionaries())
    if len(rows) != 1:
        return None
    row = rows[0]
    if row["storage_kind"] != "custom_local" or row["read_only"] != 0:
        return None
    if any(row[key] is not None for key in _GLOBAL_RUN_FIELDS):
        return None
    return RunCalendar.from_metadata(decode(row["metadata_json"])["run_calendar"])


def _is_native_row(row, clock, run_id):
    if (
        row["run_id"] != run_id
        or row["source_type"] != NATIVE_SOURCE_TYPE
        or row["cohort_policy_version"] != NATIVE_POLICY_VERSION
        or row["profile_version"] != "prospect_profile_v1"
        or row["status"] != "prospect"
        or type(row["age"]) is not int or row["age"] != 15
        or type(row["id"]) is not int or row["id"] < 1
        or type(row["prospect_id"]) is not str or not row["prospect_id"].strip()
        or type(row["birth_year"]) is not int
    ):
        return False
    position = clock.calendar_to_season(row["birth_year"] + 15, row["birth_year_week"])
    return position is not None and (
        row["season_start_year"], row["season_week"], row["calendar_year"], row["year_week"],
    ) == (
        clock.start_year + position.season_index, position.season_week,
        position.calendar_year, position.year_week,
    )


def native_prospect_ownership(reader, rows: RawTable, run_id: str) -> bool:
    """Only call after the complete legacy scan has excluded ambiguity."""
    if not rows.rows or rows.columns != TABLE_COLUMNS[TABLE]:
        return False
    try:
        clock = _clock(reader, run_id)
        if clock is None:
            return False
        for row in rows.dictionaries():
            reader.check()
            if not _is_native_row(row, clock, run_id):
                return False
    except (ValueError, KeyError, TypeError):
        return False
    return True


def _logical_record(row):
    # The physical surrogate remains bound by the inventory and is never
    # allocated or rewritten by this proof. All portable fields must match.
    logical = {key: value for key, value in row.items()
               if key not in {"id", "run_id", *_JSON_FIELDS}}
    for field, key in _JSON_FIELDS.items():
        value = row[field]
        if type(value) is not str:
            fail("native_prospect_source_mismatch", "Native prospect JSON must be stored as text.")
        parsed = decode(value)
        if type(parsed) is not dict:
            fail("native_prospect_source_mismatch", "Native prospect source JSON must be an object.")
        logical[key] = parsed
    return logical


def require_retained_native_prospects(connection, archive, *, check=no_check):
    """Match the actual catalog to the already independently validated archive.

    This second gate is deliberately separate from physical ownership. The
    original archive must have passed the production isolated installer first.
    No extra unsigned, changed, missing or conflicting prospect may be retained.
    """
    from beta_engine.infrastructure.db.run_branch_archive_components import prospect_records

    if not connection.in_transaction:
        fail("native_prospect_source_mismatch", "A pinned read transaction is required.")
    reader = SnapshotReader(connection, {TABLE: TABLE_COLUMNS[TABLE]}, check)
    rows = reader.owned(TABLE, "run_id", archive.run.run_id)
    actual = {}
    for row in rows.dictionaries():
        check()
        record = _logical_record(row)
        identity = record["prospect_id"]
        if identity in actual:
            fail("native_prospect_source_mismatch", "Duplicate actual native prospect identity.")
        actual[identity] = record
    expected = prospect_records(archive.revisions)
    check()
    if encode(actual) != encode(expected):
        fail("native_prospect_source_mismatch", "Native Run prospect rows differ from the original Signed archive catalog.")
    return rows.evidence(OWNERSHIP, check)
