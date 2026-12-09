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


def inspect_storage(database: Path | str, *, integrity: str = "none") -> dict:
    if integrity not in INTEGRITY_MODES:
        raise ValueError(f"integrity must be one of {', '.join(INTEGRITY_MODES)}")
    path = Path(database).resolve()
    wal, shm = Path(str(path) + "-wal"), Path(str(path) + "-shm")
    usage = shutil.disk_usage(_existing_parent(path))
    report = {
        "schema_version": SCHEMA_VERSION,
        "database": {
            "path": str(path),
            "exists": path.is_file(),
            "database_bytes": _size(path),
            "wal_bytes": _size(wal),
            "shared_memory_present": shm.exists(),
        },
        "volume": {"free_bytes": usage.free, "total_bytes": usage.total},
        "sqlite": None,
        "integrity": {"mode": integrity, "ok": None, "messages": []},
        "durability": {"journal_mode_expected": "wal", "synchronous_pinned": SYNCHRONOUS_FULL},
        "thresholds": {
            "critical_free_bytes": None, "warning_free_bytes": None, "provisional": True,
        },
        "reasons": [],
        "status": "ok",
    }
    reasons = report["reasons"]
    footprint = report["database"]["database_bytes"] + report["database"]["wal_bytes"]
    critical = max(CRITICAL_FREE_FLOOR, footprint // 2)
    warning = max(WARNING_FREE_FLOOR, footprint * 2)
    report["thresholds"].update(critical_free_bytes=critical, warning_free_bytes=warning)

    if not report["database"]["exists"]:
        reasons.append(_reason("database_missing", "critical"))
    else:
        try:
            with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=5)) as connection:
                pragma = lambda name: connection.execute(f"PRAGMA {name}").fetchone()[0]  # noqa: E731
                report["sqlite"] = {
                    "library_version": sqlite3.sqlite_version,
                    "page_size": pragma("page_size"),
                    "page_count": pragma("page_count"),
                    "freelist_count": pragma("freelist_count"),
                    "journal_mode": pragma("journal_mode"),
                }
                if integrity != "none":
                    statement = "PRAGMA quick_check" if integrity == "quick" else "PRAGMA integrity_check"
                    rows = [row[0] for row in connection.execute(statement).fetchmany(MAX_INTEGRITY_MESSAGES)]
                    report["integrity"].update(ok=rows == ["ok"], messages=rows)
                    if rows != ["ok"]:
                        reasons.append(_reason("integrity_failed", "critical"))
        except sqlite3.Error as exc:
            fault = classify_storage_error(exc)
            report["integrity"].update(ok=False if integrity != "none" else None, messages=[str(exc)])
            reasons.append(_reason(
                "integrity_failed" if fault is not None and fault.kind == "storage_corrupt" else "database_unreadable",
                "critical",
            ))

    if usage.free < critical:
        reasons.append(_reason("free_space_critical", "critical"))
    elif usage.free < warning:
        reasons.append(_reason("free_space_low", "warning"))
    severities = {reason["severity"] for reason in reasons}
    report["status"] = "critical" if "critical" in severities else "warning" if severities else "ok"
    return report
