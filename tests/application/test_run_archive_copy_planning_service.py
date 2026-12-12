"""Real archive/SQLite boundaries for identity planning; no copy activation."""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from sqlalchemy import event

from beta_engine.application.run_archive_copy_planning_service import (
    RunArchiveCopyPlanningService,
)
from beta_engine.application.run_saved_revision_recovery_activity_service import (
    RunSavedRevisionRecoveryActivityConflictError,
)
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_branch_archive import Archive, decode, encode
from beta_engine.domain.run_revisions import RUN_WORKING_DRAFT_SCHEMA_VERSION
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings,
    create_session_factory,
    create_sqlite_engine,
)
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
from beta_engine.infrastructure.db.models import (
    BranchStateModel,
    BranchWorkingDraftModel,
)
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_full_run_archive_api import create_branch, full_preview, stage_viewer
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import (
    archive_root,
    confirm,
    raw_request,
    upload_preview,
)
from tests.api.test_run_branch_archive_boundaries import rewrite
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical


def _save_viewer(server, run_id, owner, viewer):
    draft, version = stage_viewer(server, run_id, owner, viewer)
    status, saved = _request(
        "POST", draft + "/save", {"expected_draft_version": version},
    )
    assert status == 201, saved


def _full_metadata_archive(path, storage, monkeypatch):
    if storage == "saved_v2":
        monkeypatch.setenv(ENVIRONMENT_VARIABLE, storage)
    else:
        monkeypatch.delenv(ENVIRONMENT_VARIABLE, raising=False)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        status, run = _request(
            "POST", server.base_url + "/run-containers",
            {"display_name": "Copy planning source"},
        )
        assert status == 201, run
        run_id, main = run["run_id"], run["viewer_branch_id"]
        initial, _ = full_preview(server, run_id, main)
        root = initial["selected_head_revision_id"]
        fork = create_branch(server, run_id, main, root)
        other = create_branch(server, run_id, main, root)
        _save_viewer(server, run_id, fork, fork)
        _save_viewer(server, run_id, main, other)
        _, command = full_preview(server, run_id, main)
        before = _dump(path)
        status, raw = raw_request(archive_root(server) + "/export", encode(command))
        assert status == 200, raw
        assert _dump(path) == before
    server.app.state.runtime.repository._engine.dispose()
    return raw


@contextmanager
def _target_reads_only(repository, path):
    before, writes = _dump(path), []

    def track(_connection, _cursor, statement, _parameters, _context, _many):
        verb = statement.lstrip().split(None, 1)[0].upper()
        if verb in {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP"}:
            writes.append(statement)

    event.listen(repository._engine, "before_cursor_execute", track)
    try:
        yield
    finally:
        event.remove(repository._engine, "before_cursor_execute", track)
        assert writes == []
        assert _dump(path) == before


@contextmanager
def _target_repository(path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    try:
        yield SimulationPersistenceRepository(
            engine=engine, session_factory=create_session_factory(engine),
        )
    finally:
        engine.dispose()


def _preview(service, raw, *, name="Independent copy", command="copy-request-1"):
    return service.preview(raw, command_id=command, target_display_name=name)


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_real_archive_copy_plan_is_read_only_and_survives_target_restart(
    tmp_path, monkeypatch, storage,
):
    source, target = tmp_path / "source.db", tmp_path / "target.db"
    raw = _full_metadata_archive(source, storage, monkeypatch)
    original = Archive(raw)
    assert len(original.branches) == 3
    assert len(original.revisions) == 3
    assert len(original.audits) == 2
    # The source no longer exists while planning and target verification run.
    source.unlink()
    directory = tmp_path / "cold-installation"
    directory.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=directory) as server:
        reviewed = upload_preview(server, raw)
        assert reviewed["can_restore"]
        status, receipt = confirm(server, raw, reviewed)
        assert status == 201, receipt

    # ColdApiServer is a separate process. Open its persisted database through
    # the production repository only after that process has shut down.
    with _target_repository(target) as repository:
        service = RunArchiveCopyPlanningService(repository)
        with _target_reads_only(repository, target):
            first = _preview(service, raw)
            repeat = _preview(service, raw)
        assert first.to_dict() == repeat.to_dict()
        assert first.target_conflicts == ()
        assert first.plan.source_raw == raw
        assert first.plan.source_run_id == original.run.run_id
        assert first.plan.target_run_id != original.run.run_id
        assert first.plan.mapping_for("branch").keys() == {
            branch.branch_id for branch in original.branches
        }
        assert first.plan.mapping_for("revision").keys() == {
            revision.revision_id for revision in original.revisions
        }
        assert len(first.plan.mapping_for("audit")) == 2
        assert len(first.plan.mapping_for("draft")) == 2
        assert first.to_dict()["confirmation_available"] is False
        assert first.to_dict()["stage"] == "identity_planning_only"
        assert "source_raw" not in first.to_dict()["plan"]
        persisted = first.to_dict()

    with ColdApiServer(database_url=f"sqlite:///{target}", directory=directory) as server:
        assert _request(
            "GET", server.base_url + f"/run-containers/{original.run.run_id}"
            + f"/branches/{original.envelope.selected_branch_id}/saved-revisions",
        )[0] == 200
    with _target_repository(target) as repository:
        with _target_reads_only(repository, target):
            reopened = _preview(RunArchiveCopyPlanningService(repository), raw)
        assert reopened.to_dict() == persisted


def test_copy_plan_reports_name_orphan_namespace_and_historical_draft_collisions(
    tmp_path, monkeypatch,
):
    raw = _full_metadata_archive(tmp_path / "source.db", "v1", monkeypatch)
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        repository = server.app.state.runtime.repository
        service = RunArchiveCopyPlanningService(repository)
        with _target_reads_only(repository, target):
            free = _preview(service, raw)
        assert free.target_conflicts == ()
        status, named = _request(
            "POST", server.base_url + "/run-containers",
            {"display_name": "Independent copy"},
        )
        assert status == 201, named
        with _target_reads_only(repository, target):
            name_conflict = _preview(service, raw)
        assert {item.code for item in name_conflict.target_conflicts} == {"run_name_exists"}
        assert name_conflict.fingerprint != free.fingerprint
        assert name_conflict.plan.fingerprint == free.plan.fingerprint

        planned_draft = next(iter(free.plan.mapping_for("draft").values()))
        with repository._session_factory.begin() as session:
            session.add(BranchStateModel(
                branch_id="orphan-planned-run", run_id=free.plan.target_run_id,
            ))
            session.add(BranchWorkingDraftModel(
                draft_id=planned_draft, run_id="unrelated-run",
                branch_id="unrelated-branch", base_revision_id="unrelated-revision",
                draft_schema_version=RUN_WORKING_DRAFT_SCHEMA_VERSION,
            ))
        with _target_reads_only(repository, target):
            blocked = _preview(service, raw)
        evidence = {
            (item.code, item.identity, item.area) for item in blocked.target_conflicts
        }
        assert ("run_identity_exists", free.plan.target_run_id, "branch_states") in evidence
        assert (
            "planned_draft_identity_exists", planned_draft, "branch_working_drafts",
        ) in evidence
        assert blocked.fingerprint != name_conflict.fingerprint
        with _target_reads_only(repository, target):
            changed_request = _preview(service, raw, name="Another copy", command="copy-request-2")
        assert changed_request.target_conflicts == ()
        assert changed_request.plan.target_run_id != free.plan.target_run_id


def test_physical_source_validation_fails_before_target_namespace_reads(
    tmp_path, monkeypatch,
):
    raw = _full_metadata_archive(tmp_path / "source.db", "v1", monkeypatch)

    def wrong_viewer_audit(rows):
        rows[0]["payload_json"] = encode({
            **decode(rows[0]["payload_json"]), "saved_draft_version": "not-an-integer",
        }).decode()

    forged = rewrite(raw, "audits", wrong_viewer_audit)
    # Transport, original Saved hashes and the declared identity inventory
    # alone do not prove that the copied source's audit is replayable.
    plan_archive_copy_identities(
        forged, command_id="copy-request-1", target_display_name="Independent copy",
    )
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        repository = server.app.state.runtime.repository
        service = RunArchiveCopyPlanningService(repository)
        with monkeypatch.context() as guarded:
            def unexpected_target_session():
                pytest.fail("Invalid source reached the target database")
            guarded.setattr(repository, "_session_factory", unexpected_target_session)
            with pytest.raises(
                RunSavedRevisionRecoveryActivityConflictError,
                match="invalid saved Draft version",
            ):
                _preview(service, forged)
