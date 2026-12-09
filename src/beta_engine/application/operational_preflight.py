"""Advisory operational preflight before continuing a (long) simulation.

Read-only and non-blocking by design: it never refuses, pauses, retries or
repairs anything, so product behaviour is unchanged. It answers the questions
an operator should ask before pressing Start/Resume on a 50-season run:

* is there enough free space for the next commands (storage health);
* is the WAL failing to checkpoint (a long-lived reader keeps it growing);
* does a Full Simulation task need explicit recovery (queued/active without a
  live lease after a crash, or failed on a storage fault);
* is a task record unreadable (fails closed elsewhere; surfaced here);
* did a legacy next-season bootstrap stop before its season state (V1 P2-1:
  the same command completes it).
"""

from __future__ import annotations

import time
from pathlib import Path

from sqlalchemy import select, text

from beta_engine.infrastructure.db.storage_health import inspect_storage

SCHEMA_VERSION = "engine_operational_preflight.v1"
MIB = 1024 * 1024
WAL_ANOMALY_FLOOR = 64 * MIB

_FINDINGS = {
    "wal_not_checkpointing": (
        "warning",
        "The WAL is larger than the database itself: a long-lived reader (for example an "
        "open integrity check or a stuck process) prevents checkpoints, and the WAL keeps "
        "growing with every write.",
        "WAL je větší než samotná databáze: dlouho otevřený čtenář (např. běžící kontrola "
        "integrity nebo zaseknutý proces) brání checkpointu a WAL roste s každým zápisem.",
    ),
    "task_interrupted_requires_recovery": (
        "warning",
        "A Full Simulation task is queued or active without a live execution lease (its "
        "process ended). Earlier committed steps are authoritative; use explicit recovery.",
        "Úloha Full Simulation je ve frontě nebo aktivní bez živého lease (její proces "
        "skončil). Dříve potvrzené kroky platí; použijte explicitní obnovu.",
    ),
    "task_failed_awaiting_recovery": (
        "warning",
        "A Full Simulation task failed and waits for explicit recovery.",
        "Úloha Full Simulation selhala a čeká na explicitní obnovu.",
    ),
    "task_record_unreadable": (
        "critical",
        "A Full Simulation task record fails its schema or fingerprint check.",
        "Záznam úlohy Full Simulation neprošel kontrolou schématu nebo otisku.",
    ),
    "interrupted_season_bootstrap": (
        "warning",
        "A next-season bootstrap stopped before its season state; repeating the same "
        "bootstrap command completes it exactly.",
        "Bootstrap další sezony skončil před uložením stavu sezony; zopakování stejného "
        "příkazu ho přesně dokončí.",
    ),
}


def _finding(code: str, **details) -> dict:
    severity, message, message_cs = _FINDINGS[code]
    return {"code": code, "severity": severity, "message": message, "message_cs": message_cs, "details": details}


def _wal_findings(storage: dict) -> list[dict]:
    database = storage["database"]
    if database["wal_bytes"] > max(WAL_ANOMALY_FLOOR, database["database_bytes"]):
        return [_finding("wal_not_checkpointing", wal_bytes=database["wal_bytes"],
                         database_bytes=database["database_bytes"])]
    return []


def _task_finding(row, lease, now) -> dict | None:
    from beta_engine.application.full_simulation_tasks import _owned, _read

    scope = {"task_id": row.task_id, "run_id": row.run_id, "branch_id": row.branch_id}
    try:
        data = _read(row)
    except (ValueError, KeyError, TypeError) as exc:
        return _finding("task_record_unreadable", **scope, error=str(exc))
    if data["state"] in {"queued", "active"} and not _owned(lease, row, data, now):
        return _finding("task_interrupted_requires_recovery", **scope, state=data["state"])
    if data["state"] == "failed":
        return _finding("task_failed_awaiting_recovery", **scope, error=data.get("error"))
    return None


def _task_findings(session) -> list[dict]:
    from beta_engine.infrastructure.db.full_simulation_invocation_lease import LEASE_SCOPE
    from beta_engine.infrastructure.db.models import (
        FullSimulationExecutionLeaseModel,
        FullSimulationTaskModel,
    )

    lease = session.get(FullSimulationExecutionLeaseModel, LEASE_SCOPE)
    now = int(time.time())
    rows = session.scalars(select(FullSimulationTaskModel).order_by(FullSimulationTaskModel.task_id)).all()
    return [finding for row in rows if (finding := _task_finding(row, lease, now)) is not None]


def _bootstrap_findings(session) -> list[dict]:
    rows = session.execute(text(
        "SELECT r.run_id FROM simulation_runs AS r "
        "LEFT JOIN season_state AS s ON s.run_id = r.run_id "
        "WHERE r.source_type = 'rollover_bootstrap' AND s.run_id IS NULL ORDER BY r.run_id"
    )).all()
    return [_finding("interrupted_season_bootstrap", run_id=row[0]) for row in rows]


def _status(severities) -> str:
    if "critical" in severities:
        return "critical"
    return "warning" if "warning" in severities else "ok"


def operational_preflight(factory, database: Path | str | None) -> dict:
    storage = inspect_storage(database) if database else None
    findings = _wal_findings(storage) if storage else []
    with factory() as session:
        session.execute(text("BEGIN"))  # one consistent read snapshot, no write
        findings += _task_findings(session)
        findings += _bootstrap_findings(session)
    severities = {finding["severity"] for finding in findings}
    if storage:
        severities |= {reason["severity"] for reason in storage["reasons"]}
    return {
        "schema_version": SCHEMA_VERSION,
        "status": _status(severities),
        "advisory_only": True,
        "findings": findings,
        "storage": storage,
    }
