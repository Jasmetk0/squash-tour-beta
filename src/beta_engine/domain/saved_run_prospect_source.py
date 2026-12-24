"""Canonical immutable Saved Run prospect source snapshots and epochs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

RUN_PROSPECT_SOURCE_COMPONENT_KEY = "run_prospect_source"


RUN_PROSPECT_SOURCE_SCHEMA = "run_prospect_source_snapshot.v1"


RUN_PROSPECT_EPOCH_SCHEMA = "run_prospect_source_epochs.v2"


RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA = "run_prospect_source_epochs.v3"


@dataclass(frozen=True)
class RunProspectSourceSnapshot:
    schema_version: str
    run_id: str
    records: tuple[dict[str, object], ...]
    fingerprint: str

    def for_week(self, ordinal: int) -> "RunProspectSourceSnapshot":
        if type(ordinal) is not int or ordinal < 0:
            raise ValueError("Invalid source-effective Run ordinal")
        return self


@dataclass(frozen=True)
class RunProspectSourceEpochs:
    """Immutable branch-Saved chain: Run rows remain shared, never branch-copied."""

    schema_version: str
    run_id: str
    epochs: tuple[tuple[int, RunProspectSourceSnapshot], ...]
    fingerprint: str

    @property
    def records(self) -> tuple[dict[str, object], ...]:
        return self.epochs[-1][1].records

    def for_week(self, ordinal: int) -> RunProspectSourceSnapshot:
        if type(ordinal) is not int or ordinal < 0:
            raise ValueError("Invalid source-effective Run ordinal")
        effective = self.epochs[0][1]
        for start, snapshot in self.epochs[1:]:
            if ordinal < start:
                break
            effective = snapshot
        return effective


RunProspectSource = RunProspectSourceSnapshot | RunProspectSourceEpochs


def _absent_source(run_id: str) -> RunProspectSourceSnapshot:
    # Precisely the existing in-memory absence used by global-slot sporting
    # replay. This is NOT a canonical persisted v1 prospect-source snapshot.
    return RunProspectSourceSnapshot(
        "run_prospect_source.v1", run_id, (), hashlib.sha256(b"[]").hexdigest()
    )


def validate_run_prospect_source_extension(
    previous: RunProspectSource | None, current: RunProspectSource | None,
) -> None:
    """Authenticated receipt origins may keep or append exact historical epochs.

    Both inputs must already have passed the strict Saved component parser.
    A newer v1 snapshot alone cannot prove preservation of historical sources.
    Only a v3 initial-absence chain may extend a previously absent source.
    """
    message = "Native source changes require an exact historical source epoch prefix"
    if previous is None:
        if current is None:
            return
        if (
            isinstance(current, RunProspectSourceEpochs)
            and current.schema_version == RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA
            and current.epochs[:1] == ((0, _absent_source(current.run_id)),)
        ):
            return
        raise ValueError(message)
    if current is None:
        raise ValueError(message)
    before = previous.epochs if isinstance(previous, RunProspectSourceEpochs) else ((0, previous),)
    after = current.epochs if isinstance(current, RunProspectSourceEpochs) else ((0, current),)
    if previous.run_id != current.run_id or after[:len(before)] != before:
        raise ValueError(message)


def _snapshot_component(snapshot: RunProspectSourceSnapshot) -> dict:
    return {
        "schema_version": snapshot.schema_version,
        "run_id": snapshot.run_id,
        "records": list(snapshot.records),
        "fingerprint": snapshot.fingerprint,
    }


def _epoch_component(epochs: tuple[tuple[int, RunProspectSourceSnapshot], ...], run_id: str) -> dict:
    absent_first = bool(epochs and epochs[0] == (0, _absent_source(run_id)))
    content = {
        "schema_version": (
            RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA if absent_first else RUN_PROSPECT_EPOCH_SCHEMA
        ),
        "run_id": run_id,
        "epochs": [
            {"effective_from_ordinal": ordinal,
             "source": None if absent_first and index == 0 else _snapshot_component(snapshot)}
            for index, (ordinal, snapshot) in enumerate(epochs)
        ],
    }
    return {**content, "fingerprint": hashlib.sha256(
        _canonical_json(content).encode("utf-8")
    ).hexdigest()}


def _rows_are_immutable_prefix(previous: RunProspectSourceSnapshot, current: RunProspectSourceSnapshot) -> bool:
    earlier = {r["prospect_id"]: r for r in previous.records}
    later = {r["prospect_id"]: r for r in current.records}
    return all(later.get(identity) == row for identity, row in earlier.items())


def _added_records(previous: RunProspectSourceSnapshot, current: RunProspectSourceSnapshot) -> tuple[dict, ...]:
    if not _rows_are_immutable_prefix(previous, current):
        raise ValueError("Previously Saved Run prospects cannot be edited or deleted")
    previous_ids = {row["prospect_id"] for row in previous.records}
    return tuple(row for row in current.records if row["prospect_id"] not in previous_ids)


def _effective_birth_ordinal(row: dict, clock) -> int:
    birth_year, birth_week = row.get("birth_year"), row.get("birth_year_week")
    if type(birth_year) is not int or type(birth_week) is not int:
        raise ValueError("Native prospect has invalid birthday")
    position = clock.calendar_to_season(birth_year + 15, birth_week)
    if position is None:
        raise ValueError("New native prospect birth falls outside Saved Run calendar")
    if (
        row.get("season_start_year") != clock.start_year + position.season_index
        or row.get("season_week") != position.season_week
        or row.get("calendar_year") != position.calendar_year
        or row.get("year_week") != position.year_week
        or row.get("age") != 15
    ):
        raise ValueError("New prospect source disagrees with Saved Run calendar")
    return position.season_index * clock.weeks_per_year + position.season_week - 1


def _canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _fingerprint(*, run_id: str, records: tuple[dict[str, object], ...]) -> str:
    payload = {
        "schema_version": RUN_PROSPECT_SOURCE_SCHEMA,
        "run_id": run_id,
        "records": records,
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _parse_snapshot(raw: dict, *, run_id: str) -> RunProspectSourceSnapshot:
    if set(raw) != {"schema_version", "run_id", "records", "fingerprint"}:
        raise ValueError("Run prospect source component contains unknown fields")
    if raw.get("schema_version") != RUN_PROSPECT_SOURCE_SCHEMA:
        raise ValueError("Run prospect source component schema is unsupported")
    if raw.get("run_id") != run_id:
        raise ValueError("Run prospect source component Run identity mismatch")
    raw_records = raw.get("records")
    if not isinstance(raw_records, list) or any(
        not isinstance(item, dict) for item in raw_records
    ):
        raise ValueError("Run prospect source records must be an object list")
    records = tuple(dict(item) for item in raw_records)
    ids = [item.get("prospect_id") for item in records]
    if any(not isinstance(item, str) or not item for item in ids):
        raise ValueError("Run prospect source contains an invalid prospect identity")
    if ids != sorted(ids) or len(ids) != len(set(ids)):
        raise ValueError("Run prospect source identities are not unique and canonical")
    expected = _fingerprint(run_id=run_id, records=records)
    if raw.get("fingerprint") != expected:
        raise ValueError("Run prospect source component fingerprint mismatch")
    return RunProspectSourceSnapshot(
        schema_version=RUN_PROSPECT_SOURCE_SCHEMA, run_id=run_id,
        records=records, fingerprint=expected,
    )


def load_saved_run_prospect_source(
    payload: dict, *, run_id: str,
) -> RunProspectSource | None:
    content = payload.get("content")
    if not isinstance(content, dict):
        raise ValueError("Saved Revision content must be an object")
    raw = content.get(RUN_PROSPECT_SOURCE_COMPONENT_KEY)
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Run prospect source component must be an object")
    if raw.get("schema_version") == RUN_PROSPECT_SOURCE_SCHEMA:
        return _parse_snapshot(raw, run_id=run_id)
    schema = raw.get("schema_version")
    if schema not in (RUN_PROSPECT_EPOCH_SCHEMA, RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA):
        raise ValueError("Run prospect source component schema is unsupported")
    if set(raw) != {"schema_version", "run_id", "epochs", "fingerprint"} or raw["run_id"] != run_id:
        raise ValueError("Source epochs contain unknown fields or a foreign Run")
    entries = raw["epochs"]
    if not isinstance(entries, list) or len(entries) < 2:
        raise ValueError("Source epochs require an original and a later source")
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
    epochs = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"effective_from_ordinal", "source"}:
            raise ValueError("Invalid Signed prospect epoch entry")
        ordinal = entry["effective_from_ordinal"]
        if type(ordinal) is not int or ordinal < 0 or (epochs and ordinal <= epochs[-1][0]):
            raise ValueError("Prospect source epochs are not strictly chronological")
        if not epochs and ordinal != 0:
            raise ValueError("Original prospect source epoch must begin at zero")
        if not epochs and schema == RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA:
            if entry["source"] is not None:
                raise ValueError("Initial absence epoch must contain only the explicit null source")
            snapshot = _absent_source(run_id)
        else:
            if not isinstance(entry["source"], dict):
                raise ValueError("Prospect epoch source must be immutable snapshot data")
            snapshot = _parse_snapshot(entry["source"], run_id=run_id)
        if epochs:
            additions = _added_records(epochs[-1][1], snapshot)
            if not additions or any(
                _effective_birth_ordinal(row, clock) < ordinal for row in additions
            ):
                raise ValueError("Prospect epoch changes historical players or completed weeks")
        epochs.append((ordinal, snapshot))
    expected = _epoch_component(tuple(epochs), run_id)["fingerprint"]
    if raw["fingerprint"] != expected:
        raise ValueError("Run prospect epoch chain fingerprint mismatch")
    return RunProspectSourceEpochs(
        schema_version=schema, run_id=run_id,
        epochs=tuple(epochs), fingerprint=expected,
    )
