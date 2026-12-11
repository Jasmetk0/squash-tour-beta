"""Read-only physical health of the engine's SQLite storage.

Answers two operational questions before (or after) a long simulation: is there
enough free space on the database volume, and is the SQLite file physically
intact? It opens its own read-only connection (``mode=ro``): it never writes,
checkpoints, vacuums or repairs, and in WAL mode it does not block a writer.

The free-space thresholds are provisional operational defaults, not product
rules. A long native Run rewrites rows of up to a few hundred MB per command and
the WAL can temporarily grow by about twice that, so headroom is measured
relative to the current database plus WAL size with an absolute floor.
"""

from __future__ import annotations

import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from beta_engine.infrastructure.db.sqlite_durability import SYNCHRONOUS_FULL
from beta_engine.infrastructure.db.storage_faults import classify_storage_error

SCHEMA_VERSION = "engine_storage_health.v1"
MIB = 1024 * 1024
CRITICAL_FREE_FLOOR = 512 * MIB
WARNING_FREE_FLOOR = 2048 * MIB
INTEGRITY_MODES = ("none", "quick", "full")
MAX_INTEGRITY_MESSAGES = 20

_REASONS = {
    "database_missing": (
        "The engine database file does not exist at this path.",
        "Soubor databáze enginu na této cestě neexistuje.",
    ),
    "database_unreadable": (
        "The engine database cannot be opened or read; it may be damaged or locked by the OS.",
        "Databázi enginu nelze otevřít ani číst; může být poškozená nebo zamčená systémem.",
    ),
    "integrity_failed": (
        "SQLite reported physical damage. Stop writing and restore a verified backup.",
        "SQLite nahlásil fyzické poškození. Nezapisujte a obnovte ověřenou zálohu.",
    ),
    "free_space_critical": (
        "Free disk space is critically low; a Save, Execute or simulation step may stop with storage_full.",
        "Volné místo na disku je kriticky nízké; Save, Execute nebo krok simulace může skončit chybou storage_full.",
    ),
    "integrity_check_incomplete": (
        "The integrity check exceeded its time budget and was stopped so it would not hold "
        "a read snapshot (which keeps the WAL growing). Run the offline storage check.",
        "Kontrola integrity překročila časový limit a byla zastavena, aby nedržela čtecí "
        "snímek (ten nechává WAL růst). Spusťte offline kontrolu úložiště.",
    ),
    "free_space_low": (
        "Free disk space is low for a long simulation; free space before continuing.",
        "Volného místa na disku je pro dlouhou simulaci málo; před pokračováním místo uvolněte.",
    ),
}


def _reason(code: str, severity: str) -> dict:
    message, message_cs = _REASONS[code]
    return {"code": code, "severity": severity, "message": message, "message_cs": message_cs}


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


def _install_budget(connection: sqlite3.Connection, budget_seconds: float | None) -> dict:
    """Interrupt SQLite itself once the budget is spent (releases the snapshot)."""
    state = {"expired": False}
    if budget_seconds is None:
        return state
    deadline = time.monotonic() + budget_seconds

    def over_budget() -> int:
        state["expired"] = time.monotonic() >= deadline
        return 1 if state["expired"] else 0

    connection.set_progress_handler(over_budget, 1000)
    return state


def _check_integrity(connection, integrity, budget_seconds, report, reasons) -> None:
    budget = _install_budget(connection, budget_seconds)
    try:
        rows = _integrity_rows(connection, integrity)
    except sqlite3.OperationalError:
        if not budget["expired"]:
            raise
        report["integrity"].update(ok=None, messages=[f"stopped after the {budget_seconds:g} s budget"])
        reasons.append(_reason("integrity_check_incomplete", "warning"))
        return
    finally:
        connection.set_progress_handler(None, 0)
    report["integrity"].update(ok=rows == ["ok"], messages=rows)
    if rows != ["ok"]:
        reasons.append(_reason("integrity_failed", "critical"))


def _inspect_sqlite(path: Path, integrity: str, report: dict, reasons: list, budget_seconds=None) -> None:
    """Fill the SQLite section through one read-only connection."""
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=5)) as connection:
            report["sqlite"] = _sqlite_facts(connection)
            if integrity != "none":
                _check_integrity(connection, integrity, budget_seconds, report, reasons)
    except sqlite3.Error as exc:
        fault = classify_storage_error(exc)
        corrupt = fault is not None and fault.kind == "storage_corrupt"
        report["integrity"].update(ok=False if integrity != "none" else None, messages=[str(exc)])
        reasons.append(_reason("integrity_failed" if corrupt else "database_unreadable", "critical"))


def _sqlite_facts(connection: sqlite3.Connection) -> dict:
    def pragma(name: str):
        return connection.execute(f"PRAGMA {name}").fetchone()[0]

    return {
        "library_version": sqlite3.sqlite_version,
        "page_size": pragma("page_size"),
        "page_count": pragma("page_count"),
        "freelist_count": pragma("freelist_count"),
        "journal_mode": pragma("journal_mode"),
    }


def _integrity_rows(connection: sqlite3.Connection, integrity: str) -> list:
    statement = "PRAGMA quick_check" if integrity == "quick" else "PRAGMA integrity_check"
    return [row[0] for row in connection.execute(statement).fetchmany(MAX_INTEGRITY_MESSAGES)]


def _space_reason(free: int, critical: int, warning: int) -> dict | None:
    if free < critical:
        return _reason("free_space_critical", "critical")
    if free < warning:
        return _reason("free_space_low", "warning")
    return None


def _status(reasons: list) -> str:
    severities = {reason["severity"] for reason in reasons}
    if "critical" in severities:
        return "critical"
    return "warning" if severities else "ok"


def inspect_storage(
    database: Path | str, *, integrity: str = "none", budget_seconds: float | None = None,
) -> dict:
    """``budget_seconds`` bounds the integrity check (None: unbounded, offline use)."""
    if integrity not in INTEGRITY_MODES:
        raise ValueError(f"integrity must be one of {', '.join(INTEGRITY_MODES)}")
    path = Path(database).resolve()
    wal, shm = Path(str(path) + "-wal"), Path(str(path) + "-shm")
    usage = shutil.disk_usage(_existing_parent(path))
    database_bytes, wal_bytes = _size(path), _size(wal)
    footprint = database_bytes + wal_bytes
    critical = max(CRITICAL_FREE_FLOOR, footprint // 2)
    warning = max(WARNING_FREE_FLOOR, footprint * 2)
    reasons: list = []
    report = {
        "schema_version": SCHEMA_VERSION,
        "database": {
            "path": str(path),
            "exists": path.is_file(),
            "database_bytes": database_bytes,
            "wal_bytes": wal_bytes,
            "shared_memory_present": shm.exists(),
        },
        "volume": {"free_bytes": usage.free, "total_bytes": usage.total},
        "sqlite": None,
        "integrity": {"mode": integrity, "ok": None, "messages": []},
        "durability": {"journal_mode_expected": "wal", "synchronous_pinned": SYNCHRONOUS_FULL},
        "thresholds": {
            "critical_free_bytes": critical, "warning_free_bytes": warning, "provisional": True,
        },
        "reasons": reasons,
        "status": "ok",
    }

    if report["database"]["exists"]:
        _inspect_sqlite(path, integrity, report, reasons, budget_seconds)
    else:
        reasons.append(_reason("database_missing", "critical"))
    space = _space_reason(usage.free, critical, warning)
    if space is not None:
        reasons.append(space)
    report["status"] = _status(reasons)
    return report
