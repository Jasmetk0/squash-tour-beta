"""Fresh physical checks while reusing only pure expected copy records.

One real v2 history fixture is shared by this module. The copied SQLite database
is installed once; every adversarial case uses a rolled-back transaction. No
test fabricates a sporting source or reruns the engine for a mutation.
"""
from __future__ import annotations

import pytest
from sqlalchemy import text

from beta_engine.domain import run_archive_copy_origin as origin
from beta_engine.domain.run_branch_archive import Archive, decode, encode
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings, create_session_factory, create_sqlite_engine,
)
from beta_engine.infrastructure.db.models import Base, RunBranchModel
from beta_engine.infrastructure.db.native_fork_runtime_state import native_read_proof_scope
from beta_engine.infrastructure.db.repositories import (
    BranchRevisionStateConflictError, SimulationPersistenceRepository,
)
from beta_engine.infrastructure.db.run_branch_archive import install_archive
from tests.application.test_run_archive_standalone_history_copy_proof import (
    history_copy as history_copy,
    history_sources as history_sources,
)

pytestmark = pytest.mark.pr_critical


def _target_context(repository, copy, source):
    original = Archive(source["archives"]["shared_viewer"])
    sibling = next(row for row in original.revisions
                   if row.branch_id == source["saved_branch_id"] and row.kind == "viewer_branch_selection")
    audit = next(row for row in original.audits if row.saved_revision_id == sibling.revision_id)
    plan = copy.plan
    branches = tuple(plan.target_id("branch", source[key]) for key in (
        "match_branch_id", "empty_branch_id", "saved_branch_id",
    ))
    return {
        "repository": repository, "branches": branches,
        "sibling_revision_id": plan.target_id("revision", sibling.revision_id),
        "sibling_audit_id": plan.target_id("audit", audit.audit_event_id),
        "boundary_revision_id": copy.candidate.boundary_revision_id,
    }


@pytest.fixture(scope="module")
def copy_database(tmp_path_factory, history_copy, history_sources):
    database = tmp_path_factory.mktemp("copy-origin-snapshot") / "copy.db"
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    repository = SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine),
    )
    try:
        Base.metadata.create_all(engine)
        with repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            install_archive(repository, session, Archive(history_copy.candidate.raw))
        yield _target_context(repository, history_copy, history_sources)
    finally:
        engine.dispose()


def _read_branch(session, target, branch_id):
    branch = session.get(RunBranchModel, branch_id)
    return target["repository"]._validated_branch_revision_lineage_in_session(
        session=session, branch=branch,
    )


def _read_match_branch(session, target):
    return _read_branch(session, target, target["branches"][0])


def _count_derivations(monkeypatch):
    calls = []
    derive = origin._derive_expected_copy

    def counted(boundary):
        calls.append(1)
        return derive(boundary)

    monkeypatch.setattr(origin, "_derive_expected_copy", counted)
    return calls


def _count_physical_scans(session, monkeypatch):
    reads = {"branch_saved_revisions": 0, "branch_revision_audit_events": 0}
    execute = session.execute

    def recorded(statement, *args, **kwargs):
        sql = " ".join(str(statement).lower().split())
        for table in reads:
            if f"from {table}" in sql and f"where {table}.run_id =" in sql:
                reads[table] += 1
        return execute(statement, *args, **kwargs)

    monkeypatch.setattr(session, "execute", recorded)
    return reads


def test_one_snapshot_reuses_expected_derivation_but_reloads_all_physical_records(
    copy_database, monkeypatch,
):
    target = copy_database
    calls = _count_derivations(monkeypatch)
    with target["repository"]._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN"))
        reads = _count_physical_scans(session, monkeypatch)
        _read_match_branch(session, target)
        first = dict(reads)
        assert all(count > 0 for count in first.values())
        for branch_id in target["branches"]:
            _read_branch(session, target, branch_id)
        assert all(reads[table] > first[table] for table in reads)
        assert len(calls) == 1


def test_pure_derivations_do_not_survive_the_existing_operation_scope(copy_database, monkeypatch):
    target = copy_database
    calls = _count_derivations(monkeypatch)
    with target["repository"]._session_factory() as session:
        session.execute(text("BEGIN"))
        _read_match_branch(session, target)
        _read_match_branch(session, target)
    assert len(calls) == 2


def _alter_sibling_time(session, target):
    session.execute(text(
        "UPDATE branch_saved_revisions SET created_at=:value WHERE revision_id=:revision_id"
    ), {"value": "2026-12-12 00:00:00", "revision_id": target["sibling_revision_id"]})


def _alter_sibling_audit(session, target):
    payload = decode(session.execute(text(
        "SELECT payload_json FROM branch_revision_audit_events WHERE audit_event_id=:audit_id"
    ), {"audit_id": target["sibling_audit_id"]}).scalar_one())
    payload["saved_draft_version"] += 1
    session.execute(text(
        "UPDATE branch_revision_audit_events SET payload_json=:payload WHERE audit_event_id=:audit_id"
    ), {"payload": encode(payload).decode(), "audit_id": target["sibling_audit_id"]})


def _delete_sibling(session, target):
    session.execute(text(
        "DELETE FROM branch_revision_audit_events WHERE audit_event_id=:audit_id"
    ), {"audit_id": target["sibling_audit_id"]})
    session.execute(text(
        "DELETE FROM branch_saved_revisions WHERE revision_id=:revision_id"
    ), {"revision_id": target["sibling_revision_id"]})


def _alter_boundary_time(session, target):
    session.execute(text(
        "UPDATE branch_saved_revisions SET created_at=:value WHERE revision_id=:revision_id"
    ), {"value": "2026-12-12 00:00:00", "revision_id": target["boundary_revision_id"]})


@pytest.mark.parametrize("mutate", [
    pytest.param(_alter_sibling_time, id="sibling-outside-requested-lineage"),
    pytest.param(_alter_sibling_audit, id="unhashed-sibling-audit"),
    pytest.param(_delete_sibling, id="deleted-sibling-revision-and-audit"),
    pytest.param(_alter_boundary_time, id="changed-origin-boundary"),
])
def test_warm_match_history_rejects_actual_changes_in_the_same_transaction(copy_database, mutate):
    target = copy_database
    with target["repository"]._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN IMMEDIATE"))
        _read_match_branch(session, target)
        mutate(session, target)
        with pytest.raises(BranchRevisionStateConflictError):
            _read_match_branch(session, target)
        session.rollback()


def test_savepoint_rollback_reconstructs_expectations_and_rechecks_restored_rows(
    copy_database, monkeypatch,
):
    target = copy_database
    calls = _count_derivations(monkeypatch)
    with target["repository"]._session_factory() as session, native_read_proof_scope():
        session.execute(text("BEGIN IMMEDIATE"))
        original = _read_match_branch(session, target)
        session.execute(text("SAVEPOINT copy_derivation_test"))
        _alter_sibling_audit(session, target)
        with pytest.raises(BranchRevisionStateConflictError):
            _read_match_branch(session, target)
        session.execute(text("ROLLBACK TO SAVEPOINT copy_derivation_test"))
        session.execute(text("RELEASE SAVEPOINT copy_derivation_test"))
        restored = _read_match_branch(session, target)
        assert [row.revision_id for row in restored] == [row.revision_id for row in original]
        assert len(calls) == 3
        _read_match_branch(session, target)
        assert len(calls) == 3
        session.rollback()
