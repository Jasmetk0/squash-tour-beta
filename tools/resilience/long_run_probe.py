"""EXPERIMENTAL season-boundary probe for long runs (Resilience V3). Wired nowhere.

The goal: catch the operational problems that end a 50-season run before
they end it, at a cost that does not grow the way the run grows. It uses
only probes measured to be cheap on a 29 MB engine database (see
``docs/ENGINE_RESILIENCE_DISASTER_RECOVERY_V3.md`` §5):

=============================  =========  ===============  ===========================
Probe                          Time       Extra peak RSS   WAL effect
=============================  =========  ===============  ===========================
file/WAL sizes, freelist       ~1 ms      <1 MB            none (stat + 2 PRAGMAs)
operational preflight (V2)     ~50 ms     ~4 MB            one short read snapshot
``quick_check``, 5 s budget    ~10 ms     ~3 MB            one bounded read snapshot
=============================  =========  ===============  ===========================

It deliberately leaves out the full Saved lineage verification. That check
took ~3 s and +180 MB peak RSS for one Branch on the same database, because
the largest revision is materialized. It belongs to the verified backup,
run off the simulation path, not to every season boundary.

Each call returns one small JSON-serialisable record. Given the previous
season's record, the probe adds trend findings:

* database growth per season and the projected free space it leaves for
  ``remaining_seasons``, keeping room for one backup and its verification
  copy (2 x the database);
* a WAL that keeps growing between boundaries, which means checkpoints are
  being starved;
* free pages that are not reused.

All findings are advisory. Nothing here blocks or changes the simulation.
"""

from __future__ import annotations

import time
from pathlib import Path

SCHEMA = "engine_long_run_probe.v1"
QUICK_CHECK_BUDGET_SECONDS = 5.0
_WAL_STARVED_BYTES = 256 * 1024 * 1024


def _finding(code, severity, message, **details):
    return {"code": code, "severity": severity, "message": message, "details": details}


def _preflight_codes(database: Path) -> list[dict]:
    from beta_engine.application.operational_preflight import operational_preflight
    from beta_engine.infrastructure.db import DatabaseSettings, create_session_factory, create_sqlite_engine

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    try:
        report = operational_preflight(create_session_factory(engine), None)
    finally:
        engine.dispose()
    return [{"code": f["code"], "severity": f["severity"]} for f in report["findings"]]


def _trend(record: dict, previous: dict | None, remaining_seasons: int) -> list[dict]:
    findings = []
    # Logical size (pages x page size) includes committed pages still in the WAL.
    size, wal, free = record["logical_bytes"], record["wal_bytes"], record["free_bytes"]
    if previous is not None:
        growth = max(0, size - previous["logical_bytes"])
        record["growth_bytes_since_previous"] = growth
        projected = growth * remaining_seasons + 2 * (size + growth * remaining_seasons)
        if projected > free:
            findings.append(_finding(
                "projected_space_shortfall", "warning",
                "At the current growth the volume cannot hold the remaining seasons "
                "plus one backup and its verification copy.",
                projected_bytes=projected, free_bytes=free, remaining_seasons=remaining_seasons,
            ))
        if wal > previous["wal_bytes"] and wal > _WAL_STARVED_BYTES:
            findings.append(_finding(
                "wal_growing_between_boundaries", "warning",
                "The WAL grew since the previous boundary: something holds a long read snapshot.",
                wal_bytes=wal, previous_wal_bytes=previous["wal_bytes"],
            ))
    if record["freelist_pages"] > record["page_count"] // 4 and record["page_count"] > 1024:
        findings.append(_finding(
            "free_pages_not_reused", "info",
            "Over a quarter of the pages are free; an offline VACUUM would return the space.",
            freelist_pages=record["freelist_pages"], page_count=record["page_count"],
        ))
    return findings


def probe(database: Path, *, previous: dict | None = None, remaining_seasons: int = 0,
          include_preflight: bool = True) -> dict:
    """Cheap, read-only, bounded probe; returns ``{"record": ..., "findings": [...]}``."""
    from beta_engine.infrastructure.db.storage_health import inspect_storage

    started = time.perf_counter()
    health = inspect_storage(database, integrity="quick", budget_seconds=QUICK_CHECK_BUDGET_SECONDS)
    sqlite = health["sqlite"] or {}
    record = {
        "schema_version": SCHEMA,
        "database_bytes": health["database"]["database_bytes"],
        "wal_bytes": health["database"]["wal_bytes"],
        "free_bytes": health["volume"]["free_bytes"],
        "page_count": sqlite.get("page_count", 0),
        "logical_bytes": sqlite.get("page_count", 0) * sqlite.get("page_size", 0),
        "freelist_pages": sqlite.get("freelist_count", 0),
        "quick_check_ok": health["integrity"]["ok"],
    }
    findings = [
        {"code": r["code"], "severity": r["severity"], "message": r["message"], "details": {}}
        for r in health["reasons"]
    ]
    if include_preflight and health["database"]["exists"]:
        findings += [{**f, "message": "operational preflight", "details": {}} for f in _preflight_codes(database)]
    findings += _trend(record, previous, remaining_seasons)
    record["probe_seconds"] = round(time.perf_counter() - started, 3)
    return {"record": record, "findings": findings, "advisory_only": True}
