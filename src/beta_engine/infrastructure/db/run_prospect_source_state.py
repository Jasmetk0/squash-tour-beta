"""Saved Revision snapshot for Run-scoped prospect source metadata.

Run prospects are intentionally shared at Run scope rather than Branch scope.  A
historical Branch restore must therefore never delete or rewrite this table.  Saved
Revisions instead capture an immutable reference snapshot and restore validates that
the shared Run source still matches before any Branch mutation can occur.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from beta_engine.domain.saved_run_prospect_source import (  # noqa: F401 - legacy exports
    RUN_PROSPECT_ABSENCE_EPOCH_SCHEMA,
    RUN_PROSPECT_EPOCH_SCHEMA,
    RUN_PROSPECT_SOURCE_COMPONENT_KEY,
    RUN_PROSPECT_SOURCE_SCHEMA,
    RunProspectSource,
    RunProspectSourceEpochs,
    RunProspectSourceSnapshot,
    _absent_source,
    _added_records,
    _canonical_json,
    _effective_birth_ordinal,
    _epoch_component,
    _fingerprint,
    _parse_snapshot,
    _rows_are_immutable_prefix,
    _snapshot_component,
    load_saved_run_prospect_source,
    validate_run_prospect_source_extension,
)
from beta_engine.infrastructure.db.models import (
    PlayerLifecycleWeekStateModel,
    RunProspectModel,
)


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
