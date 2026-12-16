"""Saved Revision snapshot for Run-scoped prospect source metadata.

Run prospects are intentionally shared at Run scope rather than Branch scope.  A
historical Branch restore must therefore never delete or rewrite this table.  Saved
Revisions instead capture an immutable reference snapshot and restore validates that
the shared Run source still matches before any Branch mutation can occur.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from beta_engine.infrastructure.db.models import (
    PlayerLifecycleWeekStateModel,
    RunProspectModel,
)

RUN_PROSPECT_SOURCE_COMPONENT_KEY = "run_prospect_source"
RUN_PROSPECT_SOURCE_SCHEMA = "run_prospect_source_snapshot.v1"
RUN_PROSPECT_EPOCH_SCHEMA = "run_prospect_source_epochs.v2"
RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA = "run_prospect_source_epochs.v3"


def native_birth_requires_source_epochs(session, *, run_id):
    """Run-shared source changes cannot invalidate another Branch's birth proof."""
    for row in session.scalars(
        select(PlayerLifecycleWeekStateModel).where(
            PlayerLifecycleWeekStateModel.run_id == run_id
        )
    ):
        if (
            json.loads(row.payload_json).get("schema_version")
            == "player_lifecycle_calendar_state.v4"
        ):
            from beta_engine.infrastructure.db.player_lifecycle_state import _load

            _load(row, run_id, row.branch_id, row.week_ordinal)
            return True
    return False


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


def highest_authenticated_run_week(session: Session, *, run_id: str, branch_id: str | None = None) -> int:
    """Reject corrupted sibling ownership instead of trusting an aggregate MAX."""
    from beta_engine.infrastructure.db.player_lifecycle_state import _load

    query = select(PlayerLifecycleWeekStateModel).where(
        PlayerLifecycleWeekStateModel.run_id == run_id
    )
    if branch_id is not None:
        query = query.where(PlayerLifecycleWeekStateModel.branch_id == branch_id)
    highest = 0
    for row in session.scalars(query):
        _load(row, run_id, row.branch_id, row.week_ordinal)
        highest = max(highest, row.week_ordinal)
    return highest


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


def _record_payload(model: RunProspectModel) -> dict[str, object]:
    return {
        "prospect_id": model.prospect_id,
        "world_id": model.world_id,
        "season_start_year": model.season_start_year,
        "season_label": model.season_label,
        "season_week": model.season_week,
        "calendar_year": model.calendar_year,
        "year_week": model.year_week,
        "birth_year": model.birth_year,
        "birth_year_week": model.birth_year_week,
        "age": model.age,
        "country_code": model.country_code,
        "country_name": model.country_name,
        "status": model.status,
        "source_type": model.source_type,
        "cohort_policy_version": model.cohort_policy_version,
        "profile_version": model.profile_version,
        "first_name": model.first_name,
        "last_name": model.last_name,
        "display_name": model.display_name,
        "short_name": model.short_name,
        "identity_seed": model.identity_seed,
        "profile_seed": model.profile_seed,
        "development_seed": model.development_seed,
        "potential_seed": model.potential_seed,
        "trait_seed": model.trait_seed,
        "profile": json.loads(model.profile_json),
        "development": json.loads(model.development_json),
        "potential": json.loads(model.potential_json),
        "traits": json.loads(model.trait_json),
    }


def capture_run_prospect_source_snapshot(
    session: Session,
    *,
    run_id: str,
) -> RunProspectSourceSnapshot | None:
    models = (
        session.execute(
            select(RunProspectModel)
            .where(RunProspectModel.run_id == run_id)
            .order_by(RunProspectModel.prospect_id.asc())
        )
        .scalars()
        .all()
    )
    if not models:
        return None

    records: list[dict[str, object]] = []
    for model in models:
        try:
            record = _record_payload(model)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Run prospect {model.prospect_id!r} contains malformed persisted JSON"
            ) from exc
        if not isinstance(record["profile"], dict):
            raise ValueError(
                f"Run prospect {model.prospect_id!r} profile must be an object"
            )
        if not isinstance(record["development"], dict):
            raise ValueError(
                f"Run prospect {model.prospect_id!r} development must be an object"
            )
        if not isinstance(record["potential"], dict):
            raise ValueError(
                f"Run prospect {model.prospect_id!r} potential must be an object"
            )
        if not isinstance(record["traits"], dict):
            raise ValueError(
                f"Run prospect {model.prospect_id!r} traits must be an object"
            )
        records.append(record)

    frozen = tuple(records)
    return RunProspectSourceSnapshot(
        schema_version=RUN_PROSPECT_SOURCE_SCHEMA,
        run_id=run_id,
        records=frozen,
        fingerprint=_fingerprint(run_id=run_id, records=frozen),
    )


def capture_saved_run_prospect_source(
    session: Session, payload: dict, *, run_id: str,
    branch_id: str | None = None, allow_append: bool = False,
) -> RunProspectSource | None:
    """An ordinary Save/restore preserves its exact Signed source binding.

    Only the explicit reviewed prospect-source Save may append an epoch. No
    historical Saved bytes or Run-shared prospect rows are rewritten.
    """
    content = payload.setdefault("content", {})
    if not isinstance(content, dict):
        raise ValueError("Saved Revision content must be an object")
    old = load_saved_run_prospect_source(payload, run_id=run_id)
    if not allow_append:
        return old
    live = capture_run_prospect_source_snapshot(session, run_id=run_id)
    if live is None:
        raise ValueError("Cannot publish an empty Run prospect source")
    if old is None:
        # A first source before global Tour authority exists retains the
        # original v1 contract. Once v5 already has Saved origins, its
        # historical commands and empty birth events bind the absent source.
        # A v1 snapshot effective from zero would retroactively rewrite that
        # authority even if every newly signed player is due in the future.
        tour = content.get("calendar_tour_authority")
        state = tour.get("state") if isinstance(tour, dict) else None
        if not (isinstance(state, dict) and state.get("schema_version") == "calendar_tour_authority.v5"):
            content[RUN_PROSPECT_SOURCE_COMPONENT_KEY] = _snapshot_component(live)
            return live
        if (state.get("run_id"), state.get("branch_id")) != (run_id, branch_id) or branch_id is None:
            raise ValueError("First late source requires its exact Saved global Tour owner")
        old = _absent_source(run_id)
    earlier = old.epochs[-1][1] if isinstance(old, RunProspectSourceEpochs) else old
    additions = _added_records(earlier, live)
    if not additions:
        raise ValueError("Run prospect source has no new immutable records")
    if branch_id is None:
        raise ValueError("Source epoch Save requires an explicit Branch")
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
    activation = highest_authenticated_run_week(
        session, run_id=run_id, branch_id=branch_id,
    ) + 1
    # Authenticated sibling histories are independent owners of past birthdays.
    furthest = highest_authenticated_run_week(session, run_id=run_id)
    for row in additions:
        birth = _effective_birth_ordinal(row, clock)
        if birth < activation or birth <= furthest:
            raise ValueError("New Run prospect would retroactively admit a player")
    if isinstance(old, RunProspectSourceEpochs):
        if activation <= old.epochs[-1][0]:
            raise ValueError("New source epoch does not advance historical Run time")
        epochs = (*old.epochs, (activation, live))
    else:
        epochs = ((0, old), (activation, live))
    component = _epoch_component(epochs, run_id)
    content[RUN_PROSPECT_SOURCE_COMPONENT_KEY] = component
    return RunProspectSourceEpochs(
        schema_version=component["schema_version"], run_id=run_id,
        epochs=epochs, fingerprint=component["fingerprint"],
    )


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


def validate_live_run_prospect_source_against_saved(
    session: Session, payload: dict, *, run_id: str,
) -> RunProspectSource | None:
    saved = load_saved_run_prospect_source(payload, run_id=run_id)
    live = capture_run_prospect_source_snapshot(session, run_id=run_id)
    if saved is None and live is None:
        return None
    if saved is None:
        raise ValueError("Saved Revision does not capture the live Run prospect source")
    if live is None:
        raise ValueError("Saved Revision prospect source is missing from the live Run")
    signed = saved.epochs[-1][1] if isinstance(saved, RunProspectSourceEpochs) else saved
    if not _rows_are_immutable_prefix(signed, live):
        raise ValueError("Live Run prospect source differs from historically Signed records")
    # New live records belong to the shared Run, not implicitly to this Branch.
    # A Branch selects them only through an explicit, separately Saved epoch.
    return saved
