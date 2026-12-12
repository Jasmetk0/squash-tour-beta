"""The small physical write surface used by metadata replacement and return."""

from __future__ import annotations

from sqlalchemy import delete, select

from beta_engine.application.run_saved_revision_recovery_activity_service import (
    RunSavedRevisionRecoveryActivityService,
)
from beta_engine.infrastructure.db.models import (
    BranchRevisionAuditEventModel, BranchSavedRevisionCheckpointModel,
    BranchSavedRevisionModel, BranchStateModel, BranchWorkingDraftModel, RunBranchModel,
)
from beta_engine.infrastructure.db.run_branch_archive import _TransactionHistory
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    canonical_bytes, no_check, quote_identifier,
)
from beta_engine.infrastructure.db.run_restore_projection import (
    PREFERENCE_TABLES, require_metadata,
)

_DELETED_MODELS = (
    BranchRevisionAuditEventModel, BranchSavedRevisionCheckpointModel,
    BranchWorkingDraftModel, BranchStateModel, BranchSavedRevisionModel, RunBranchModel,
)
_INSERT_ORDER = (
    "run_branches", "branch_saved_revisions", "branch_states",
    "branch_working_drafts", "branch_revision_audit_events", "branch_saved_revision_checkpoints",
    *PREFERENCE_TABLES,
)


def raw_connection(session):
    connection = session.connection().connection.driver_connection
    require_metadata(connection.in_transaction, "runs", "An explicit SQLite writer transaction is required")
    require_metadata(not (session.new or session.dirty or session.deleted),
                     "runs", "Recovery needs a clean ORM unit of work")
    return connection


def delete_metadata(session, run_id: str, check=no_check) -> None:
    for model in _DELETED_MODELS:
        check()
        session.execute(
            delete(model).where(model.run_id == run_id),
            execution_options={"synchronize_session": "fetch"},
        )


def stamp_clean_drafts(session, run_id: str, timestamp: str) -> None:
    session.connection().exec_driver_sql(
        "UPDATE main.branch_working_drafts SET updated_at=? WHERE run_id=?", (timestamp, run_id),
    )
    session.expire_all()


def _insert_raw(session, table, check) -> None:
    columns = ", ".join(quote_identifier(name) for name in table.columns)
    parameters = ", ".join("?" for _ in table.columns)
    statement = f"INSERT INTO main.{quote_identifier(table.name)} ({columns}) VALUES ({parameters})"
    for row in table.rows:
        check()
        session.connection().exec_driver_sql(statement, row)


def _restore_run(session, projection) -> None:
    row = next(projection.table("runs").dictionaries())
    names = [name for name in row if name != "run_id"]
    assignment = ", ".join(quote_identifier(name) + "=?" for name in names)
    values = tuple(row[name] for name in names) + (projection.run_id,)
    session.connection().exec_driver_sql(f"UPDATE main.runs SET {assignment} WHERE run_id=?", values)


def _restore_nodes(session, projection, check) -> None:
    for row in projection.table("saved_revision_nodes").dictionaries():
        check()
        actual = session.connection().exec_driver_sql(
            "SELECT body FROM main.saved_revision_nodes WHERE run_id=? AND digest=?",
            (projection.run_id, row["digest"]),
        ).first()
        if actual is None:
            session.connection().exec_driver_sql(
                "INSERT INTO main.saved_revision_nodes(run_id,digest,body) VALUES(?,?,?)",
                (projection.run_id, row["digest"], row["body"]),
            )
        else:
            require_metadata(type(actual[0]) is str and actual[0] == row["body"],
                             "saved_revision_nodes", "An immutable node differs from the verified backup")


def _storage_unchanged(current, original) -> None:
    before = original.table("run_saved_storage_formats")
    after = current.table("run_saved_storage_formats")
    require_metadata(canonical_bytes(before.evidence("format")) == canonical_bytes(after.evidence("format")),
                     "run_saved_storage_formats", "A Run's recorded Saved format cannot change")


def _raise_allocator(session, projection) -> None:
    original = list(projection.table("run_package_identity_allocators").dictionaries())
    floor = original[0]["next_run_local_id"] if original else 1
    current = session.connection().exec_driver_sql(
        "SELECT next_run_local_id FROM main.run_package_identity_allocators WHERE run_id=?", (projection.run_id,),
    ).first()
    if current is None:
        session.connection().exec_driver_sql(
            "INSERT INTO main.run_package_identity_allocators(run_id,next_run_local_id) VALUES(?,?)",
            (projection.run_id, floor),
        )
        return
    session.connection().exec_driver_sql(
        "UPDATE main.run_package_identity_allocators SET next_run_local_id=? WHERE run_id=?",
        (max(current[0], floor), projection.run_id),
    )


def restore_projection_rows(session, current, original, *, check=no_check) -> None:
    """The immutable format/nodes and every allocator floor are monotonic."""
    _storage_unchanged(current, original)
    _restore_nodes(session, original, check)
    _restore_run(session, original)
    for table in PREFERENCE_TABLES:
        session.connection().exec_driver_sql(
            f"DELETE FROM main.{quote_identifier(table)} WHERE run_id=?", (original.run_id,),
        )
    for table in _INSERT_ORDER:
        _insert_raw(session, original.table(table), check)
    _raise_allocator(session, original)
    session.expire_all()


def validate_installed_history(repository, session, run_id: str, *, check=no_check) -> None:
    branches = session.scalars(select(RunBranchModel).where(RunBranchModel.run_id == run_id)).all()
    history = _TransactionHistory(repository, session)
    for branch in branches:
        check()
        repository._validated_branch_revision_lineage_in_session(session=session, branch=branch)
        RunSavedRevisionRecoveryActivityService(history).get_activity(
            run_id=run_id, branch_id=branch.branch_id,
        )
