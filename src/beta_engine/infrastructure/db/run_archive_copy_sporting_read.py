"""Bind copied immutable match evidence to actual live rows during reads.

Only Runs carrying archive-copy Saved evidence pay for origin reconstruction.
A completed copied slot/group/command remains immutable; later mutable player
state and new simulation identities are deliberately outside this comparison.
"""

from __future__ import annotations

import json

from sqlalchemy import select, text

from beta_engine.domain.run_archive_copy_origin import validate_copy_origin_records
from beta_engine.domain.run_archive_copy_receipt import validate_archive_copy_command_receipt
from beta_engine.domain.run_branch_archive import encode
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_SAVED_REVISION_KIND,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
)
from beta_engine.infrastructure.db.models import (
    AuthoritativeSimulationCommandModel,
    BranchRevisionAuditEventModel,
    BranchSavedRevisionModel,
    SimulationEventGroupModel,
    SimulationSlotModel,
)

IMMUTABLE_FAMILIES = (
    ("slots", SimulationSlotModel),
    ("groups", SimulationEventGroupModel),
    ("commands", AuthoritativeSimulationCommandModel),
)


def _begin_read_snapshot(session):
    connection = session.connection().connection.driver_connection
    if not connection.in_transaction:
        session.execute(text("BEGIN"))


def _has_copy_origin(session, run_id):
    return session.scalar(
        select(BranchSavedRevisionModel.revision_id).where(
            BranchSavedRevisionModel.run_id == run_id,
            (BranchSavedRevisionModel.payload_schema_version
             == ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION)
            | (BranchSavedRevisionModel.kind == ARCHIVE_COPY_SAVED_REVISION_KIND),
        ).limit(1)
    ) is not None


def _physical_records(session, model, run_id):
    # Explicit columns bypass the identity map and preserve authenticated logical
    # Saved v2 text through SavedPayloadText's existing column expression.
    return [
        dict(row)
        for row in session.execute(
            select(*model.__table__.c).where(model.run_id == run_id)
        ).mappings()
    ]


def _copied_standalone_component(revision, branch_id):
    if revision["branch_id"] != branch_id:
        return None
    if revision["payload_schema_version"] != ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION:
        return None
    payload = json.loads(revision["payload_json"])
    component = payload["content"].get("simulation_slot_match_state")
    if component is None:
        return None
    receipts = [
        validate_archive_copy_command_receipt(row)
        for row in component.get("commands", ())
    ]
    return component if any(receipt is not None for receipt in receipts) else None


def _record_key(model, row):
    return tuple(row[column.name] for column in model.__table__.primary_key)


def _remember_baseline(records, model, row):
    key = (model, _record_key(model, row))
    previous = records.get(key)
    if previous is not None and encode(previous) != encode(row):
        raise ValueError("Copied Saved histories disagree about immutable match evidence")
    records[key] = row


def _copied_standalone_components(revisions, branch_id):
    for revision in revisions:
        component = _copied_standalone_component(revision, branch_id)
        if component is not None:
            yield component


def _remember_component_baselines(records, component):
    for family, model in IMMUTABLE_FAMILIES:
        for row in component.get(family, ()):
            _remember_baseline(records, model, row)


def _standalone_baselines(revisions, branch_id):
    records = {}
    for component in _copied_standalone_components(revisions, branch_id):
        _remember_component_baselines(records, component)
    return records


def _actual_record(session, model, expected):
    conditions = [
        getattr(model, column.name) == expected[column.name]
        for column in model.__table__.primary_key
    ]
    row = session.execute(
        select(*model.__table__.c).where(*conditions)
    ).mappings().one_or_none()
    return dict(row) if row is not None else None


def _verify_baselines(session, baselines, scope):
    for (model, _), expected in baselines.items():
        if (expected["run_id"], expected["branch_id"]) != scope:
            raise ValueError("Copied immutable match evidence has a foreign owner")
        actual = _actual_record(session, model, expected)
        if encode(actual) != encode(expected):
            raise ValueError("Live copied match evidence differs from its sealed Saved origin")


def validate_live_archive_copy_sporting(session, *, run_id, branch_id):
    """Prove copied slots/groups/receipts in the caller's SQLite snapshot.

    Complete deletion is a conflict too. Current Saved restore explicitly rejects
    archive-copy schemas, so absence has no supported pre-match restore meaning.
    No baseline is inferred from ID spelling, and no positive proof is cached.
    """
    _begin_read_snapshot(session)
    if not _has_copy_origin(session, run_id):
        return
    revisions = _physical_records(session, BranchSavedRevisionModel, run_id)
    audits = _physical_records(session, BranchRevisionAuditEventModel, run_id)
    validate_copy_origin_records(
        revisions=revisions, audits=audits, require_complete=True,
    )
    baselines = _standalone_baselines(revisions, branch_id)
    _verify_baselines(session, baselines, (run_id, branch_id))
