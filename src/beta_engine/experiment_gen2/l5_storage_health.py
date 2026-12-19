"""Read-only diagnostics and Merkle/blob/draft integrity check for Gen II-L5 stores.

CLI entrypoint::

    python -m beta_engine.experiment_gen2.l5_storage_health DATABASE \\
        [--integrity none|quick|full] [--verify-blobs | --no-verify-blobs] \\
        [--run-id RUN_ID] [--budget-seconds FLOAT]

Exit codes match ``beta_engine.storage_check``: ``0`` ok, ``1`` warning,
``2`` critical, ``3`` invalid invocation. Strictly read-only (SQLite ``mode=ro``),
pure stdlib + ``beta_engine.experiment_gen2`` (zero ``sqlalchemy`` imports).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

from beta_engine.experiment_gen2.l5_storage_health_blobs import check_blobs
from beta_engine.experiment_gen2.l5_storage_health_blobs import (
    inflate_blob as _inflate_blob,
)
from beta_engine.experiment_gen2.l5_storage_health_graph import (
    check_branches_and_revisions,
    check_drafts,
    check_locator_index,
    check_meta_and_schema,
)
from beta_engine.experiment_gen2.l5_storage_health_types import (
    CRITICAL_FREE_FLOOR,
    EXIT_CODES,
    INTEGRITY_MODES,
    MAX_INTEGRITY_MESSAGES,
    SCHEMA_VERSION,
    SQLITE_BUSY_CODES,
    SQLITE_CORRUPT_CODES,
    SQLITE_OPEN_TIMEOUT_SECONDS,
    WARNING_FREE_FLOOR,
    GraphRefs,
    InspectionConfig,
    InspectionState,
    append_unique_reason,
    compute_status,
    reason_entry,
)

__all__ = [
    "EXIT_CODES",
    "INTEGRITY_MODES",
    "SCHEMA_VERSION",
    "_inflate_blob",
    "inspect_l5_storage",
    "main",
]

_CORRUPT_MARKERS = ("not a database", "malformed")
_BUSY_MARKERS = ("database is locked", "table is locked")


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _existing_parent(path: Path) -> Path:
    for candidate in (path.parent, *path.parents):
        if candidate.exists():
            return candidate
    return Path.cwd()


def _space_reason(free: int, critical: int, warning: int) -> dict[str, str] | None:
    if free < critical:
        return reason_entry("free_space_critical", "critical")
    if free < warning:
        return reason_entry("free_space_low", "warning")
    return None


_SQLITE_RULES = (
    (SQLITE_CORRUPT_CODES, _CORRUPT_MARKERS, "integrity_failed"),
    (SQLITE_BUSY_CODES, _BUSY_MARKERS, "database_busy"),
)


def _classify_sqlite_reason(exc: sqlite3.Error) -> str:
    code = getattr(exc, "sqlite_errorcode", None)
    primary = (code & 0xFF) if isinstance(code, int) else None
    text = str(exc).lower()
    for codes, markers, reason in _SQLITE_RULES:
        if primary in codes or any(marker in text for marker in markers):
            return reason
    return "database_unreadable"


def _install_budget(connection: sqlite3.Connection, budget_seconds: float | None) -> dict[str, bool]:
    budget = {"expired": False}
    if budget_seconds is None:
        return budget
    deadline = time.monotonic() + budget_seconds

    def over_budget() -> int:
        budget["expired"] = time.monotonic() >= deadline
        return 1 if budget["expired"] else 0

    connection.set_progress_handler(over_budget, 1000)
    return budget


def _sqlite_facts(connection: sqlite3.Connection) -> dict[str, Any]:
    def pragma(name: str) -> Any:
        return connection.execute(f"PRAGMA {name}").fetchone()[0]

    return {
        "library_version": sqlite3.sqlite_version,
        "page_size": pragma("page_size"),
        "page_count": pragma("page_count"),
        "freelist_count": pragma("freelist_count"),
        "journal_mode": pragma("journal_mode"),
    }


def _check_integrity(connection: sqlite3.Connection, config: InspectionConfig, state: InspectionState) -> None:
    budget = _install_budget(connection, config.budget_seconds)
    statement = "PRAGMA quick_check" if config.integrity == "quick" else "PRAGMA integrity_check"
    try:
        rows = [row[0] for row in connection.execute(statement).fetchmany(MAX_INTEGRITY_MESSAGES)]
    except sqlite3.OperationalError:
        if not budget["expired"]:
            raise
        state.report["integrity"].update(ok=None, messages=[f"stopped after the {config.budget_seconds:g} s budget"])
        state.reasons.append(reason_entry("integrity_check_incomplete", "warning"))
        return
    finally:
        connection.set_progress_handler(None, 0)
    state.report["integrity"].update(ok=rows == ["ok"], messages=rows)
    if rows != ["ok"]:
        append_unique_reason(state.reasons, "integrity_failed", "critical")


def _record_sqlite_failure(exc: sqlite3.Error, config: InspectionConfig, state: InspectionState) -> None:
    integrity = state.report["integrity"]
    if config.integrity != "none" and integrity["ok"] is None:
        integrity.update(ok=False, messages=[str(exc)])
    elif not integrity["messages"]:
        integrity["messages"] = [str(exc)]
    append_unique_reason(state.reasons, _classify_sqlite_reason(exc), "critical")


def _run_l5_checks(connection: sqlite3.Connection, config: InspectionConfig, state: InspectionState) -> None:
    schema_info, has_full_schema = check_meta_and_schema(connection, config.run_id, state.reasons)
    state.report["l5_schema"] = schema_info
    if not has_full_schema:
        return
    branches_info, revisions_info, graph = check_branches_and_revisions(
        connection, schema_info.get("run_id"), state.reasons,
    )
    blob_graph = GraphRefs(
        graph.stored_run_id, graph.branch_heads, graph.header_refs,
        graph.summaries, graph.manifests, verify_blobs=config.verify_blobs,
    )
    state.report["branches"], state.report["revisions"] = branches_info, revisions_info
    state.report["blobs"] = check_blobs(connection, blob_graph, state.reasons)
    state.report["drafts"] = check_drafts(connection, blob_graph.stored_run_id, blob_graph.branch_heads, state.reasons)
    state.report["locator_index"] = check_locator_index(connection, state.reasons)


def _inspect_sqlite(path: Path, config: InspectionConfig, state: InspectionState) -> None:
    uri = f"{path.as_uri()}?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True, timeout=SQLITE_OPEN_TIMEOUT_SECONDS)) as connection:
            state.report["sqlite"] = _sqlite_facts(connection)
            if str(state.report["sqlite"]["journal_mode"]).lower() != "wal":
                append_unique_reason(state.reasons, "journal_mode_not_wal", "warning")
            if config.integrity != "none":
                _check_integrity(connection, config, state)
            _run_l5_checks(connection, config, state)
    except sqlite3.Error as exc:
        _record_sqlite_failure(exc, config, state)


def _initial_state(path: Path, config: InspectionConfig, usage: Any) -> InspectionState:
    wal, shm = Path(str(path) + "-wal"), Path(str(path) + "-shm")
    database_bytes, wal_bytes = _size(path), _size(wal)
    footprint = database_bytes + wal_bytes
    critical = max(CRITICAL_FREE_FLOOR, footprint // 2)
    warning = max(WARNING_FREE_FLOOR, footprint * 2)
    reasons: list[dict[str, str]] = []
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "database": {
            "path": str(path), "exists": path.is_file(),
            "database_bytes": database_bytes, "wal_bytes": wal_bytes,
            "shared_memory_present": shm.exists(),
        },
        "volume": {"free_bytes": usage.free, "total_bytes": usage.total},
        "sqlite": None, "integrity": {"mode": config.integrity, "ok": None, "messages": []},
        "thresholds": {"critical_free_bytes": critical, "warning_free_bytes": warning, "provisional": True},
        "l5_schema": None, "branches": None, "revisions": None, "blobs": None,
        "drafts": None, "locator_index": None, "reasons": reasons, "status": "ok",
    }
    return InspectionState(report=report, reasons=reasons)


def _validate_config(config: InspectionConfig) -> None:
    if config.integrity not in INTEGRITY_MODES:
        raise ValueError(f"integrity must be one of {', '.join(INTEGRITY_MODES)}")
    if config.budget_seconds is not None and config.budget_seconds <= 0:
        raise ValueError("budget_seconds must be positive")


def _finalize_inspection(state: InspectionState, free_bytes: int) -> dict[str, Any]:
    thresholds = state.report["thresholds"]
    space = _space_reason(free_bytes, thresholds["critical_free_bytes"], thresholds["warning_free_bytes"])
    if space is not None:
        state.reasons.append(space)
    state.report["status"] = compute_status(state.reasons)
    return state.report


def inspect_l5_storage_configured(database: Path | str, config: InspectionConfig) -> dict[str, Any]:
    """Read-only diagnostic inspection configured via ``InspectionConfig``."""
    _validate_config(config)
    path = Path(database).resolve()
    usage = shutil.disk_usage(_existing_parent(path))
    state = _initial_state(path, config, usage)
    if state.report["database"]["exists"]:
        _inspect_sqlite(path, config, state)
    else:
        state.reasons.append(reason_entry("database_missing", "critical"))
    return _finalize_inspection(state, usage.free)


def inspect_l5_storage(
    database: Path | str,
    *,
    integrity: str = "full",
    verify_blobs: bool = True,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Read-only diagnostic inspection of a Gen II-L5 SQLite store."""
    config = InspectionConfig(integrity, verify_blobs, run_id, None)
    return inspect_l5_storage_configured(database, config)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only Gen II-L5 storage health check")
    parser.add_argument("database", help="Path to the Gen II-L5 SQLite store file")
    parser.add_argument("--integrity", choices=INTEGRITY_MODES, default="full", help="SQLite integrity check depth (default: full)")
    parser.add_argument("--verify-blobs", action=argparse.BooleanOptionalAction, default=True, help="Decompress and SHA-256 verify all blobs and closed sequences (default: enabled)")
    parser.add_argument("--run-id", default=None, help="Verify that l5_meta.run_id matches this Run identifier")
    parser.add_argument("--budget-seconds", type=float, default=None, help="Optional time budget in seconds for the SQLite integrity check")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning ``storage_check``-compatible exit codes."""
    args = _build_parser().parse_args(argv)
    config = InspectionConfig(args.integrity, args.verify_blobs, args.run_id, args.budget_seconds)
    try:
        report = inspect_l5_storage_configured(args.database, config)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 3
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
