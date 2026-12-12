"""Confirmed selective metadata replacement on real HTTP-generated databases.

The writer is an internal command in this slice. HTTP creates and reads the
actual Runs; independent processes retry commands and reopen their durable
results. No public replacement router or sporting execution is implied.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from contextlib import closing, contextmanager
from dataclasses import dataclass

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.run_restore_preparation_service import (
    PrepareRunRestoreRequest, RunRestorePreparationError, prepare_run_restore,
)
from beta_engine.domain.run_branch_archive import Archive, ArchiveError, digest, encode
from beta_engine.infrastructure.db.full_simulation_invocation_lease import (
    acquire_invocation_lease, release_invocation_lease,
)
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.repositories import (
    RunIdentityConflictError, WorkingDraftIdentityConflictError,
)
from beta_engine.infrastructure.db.run_restore_reservations import TABLE as RESERVATIONS
from tests.api.test_run_restore_preparation_api import _follow, _inventory, _stage_viewer
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.run_archive_copy_http import copy_confirm
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.run_restore_replacement import (
    assert_immutable_nodes_retained, assert_incoming_saved_state,
    assert_only_declared_reservation_schema_added, assert_spent_identity_union, bundle_bytes,
    command_in_fresh_process, command_row, create_replacement_source,
    fixture_allocator, raise_fixture_allocator, run_rows, source_views,
)
from tests.support.sqlite_safety_backup import get_json, read_physical_database, table_column


pytestmark = pytest.mark.pr_critical

REVIEWED_AT = "2026-12-12 09:00:00"
JOURNAL = "run_branch_archive_receipts"


@dataclass(frozen=True)
class ReviewedTarget:
    source: dict
    server: object
    database: object
    operation: object
    prepared: object
    preview: dict
    service: RunRestoreCommandService


@pytest.fixture(scope="module")
def replacement_source(request, tmp_path_factory):
    directory = tmp_path_factory.mktemp("replacement-" + request.param)
    return create_replacement_source(request.param, directory)


@contextmanager
def _reviewed_target(source, directory, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, source["storage"])
    database, operation = directory / "target.db", directory / "operation"
    database.write_bytes(source["database_bytes"])
    raise_fixture_allocator(database, source["run_id"], 101)
    raise_fixture_allocator(database, source["copy_receipt"]["run_id"], 202)
    server = ApiServer(database_url=f"sqlite:///{database}")
    try:
        with server:
            before = read_physical_database(database)
            prepared = prepare_run_restore(
                PrepareRunRestoreRequest(source["raw"], source["run_id"]), database, operation,
            )
            service = RunRestoreCommandService(server.app.state.runtime.repository)
            preview = service.preview(
                operation, preparation_fingerprint=prepared.fingerprint, reviewed_at=REVIEWED_AT,
            )
            assert preview["can_replace"] is True, preview
            assert preview["blockers"] == []
            assert preview["target_fingerprint"] == prepared.to_dict()["target_inventory_fingerprint"]
            assert read_physical_database(database) == before
            assert not source["source_database"].exists()
            yield ReviewedTarget(source, server, database, operation, prepared, preview, service)
    finally:
        server.app.state.runtime.repository._engine.dispose()


def _confirm_arguments(target):
    return {
        "preparation_fingerprint": target.prepared.fingerprint,
        "expected_preview_fingerprint": target.preview["preview_fingerprint"],
        "reviewed_at": target.preview["reviewed_at"],
        "command_id": "replace-reviewed-run",
        "explicit_confirmation": True,
        "operator_label": "Replacement API acceptance",
        "audit_reason": "Replace the reviewed target from its exact Saved archive",
    }


def _return_arguments(target, replacement):
    return {
        "preparation_fingerprint": target.prepared.fingerprint,
        "expected_preview_fingerprint": target.preview["preview_fingerprint"],
        "replacement_command_id": replacement["command_id"],
        "expected_current_fingerprint": replacement["after_fingerprint"],
        "command_id": "return-reviewed-backup",
        "explicit_confirmation": True,
        "operator_label": "Replacement API acceptance",
        "audit_reason": "Return only the reviewed target from its verified backup",
    }


def _confirm(target, **changes):
    return target.service.confirm(target.operation, **{**_confirm_arguments(target), **changes})


def _assert_other_run(before, after, source):
    other = source["copy_receipt"]["run_id"]
    assert run_rows(after, other, excluded={RESERVATIONS}) == run_rows(before, other, excluded={RESERVATIONS})
    assert_spent_identity_union(before, after, other)
    assert command_row(after, JOURNAL, source["copy_preview"]["command_id"]) == command_row(
        before, JOURNAL, source["copy_preview"]["command_id"],
    )


def _assert_copy_retry_readonly(server, target):
    before = read_physical_database(target.database)
    source = target.source
    assert copy_confirm(server, source["raw"], source["copy_preview"]) == (201, source["copy_receipt"])
    assert read_physical_database(target.database) == before


def _assert_returned_rows(before, after, target):
    excluded = {RESERVATIONS, "saved_revision_nodes", "run_package_identity_allocators"}
    run_id = target.source["run_id"]
    assert run_rows(after, run_id, excluded=excluded) == run_rows(before, run_id, excluded=excluded)
    assert_only_declared_reservation_schema_added(before, after)
    assert before["pragmas"] == after["pragmas"]
    assert_immutable_nodes_retained(before, after, run_id)
    assert fixture_allocator(target.database, run_id) >= 101


def _replace_with_lost_return(target):
    class LostReturn(RuntimeError):
        pass

    committed = []
    before = read_physical_database(target.database)
    with pytest.raises(LostReturn):
        committed.append(_confirm(target))
        raise LostReturn("Caller lost the successful return value after commit")
    replacement = committed[0]
    assert replacement["mode"] == "replace_existing_run"
    assert replacement["status"] == "restored"
    assert replacement["before_fingerprint"] == target.preview["target_fingerprint"]
    assert replacement["after_fingerprint"] == _inventory(target.database, target.source["run_id"]).fingerprint
    assert replacement["preparation_fingerprint"] == target.prepared.fingerprint
    assert_incoming_saved_state(target.server, target.source)
    after = read_physical_database(target.database)
    _assert_other_run(before, after, target.source)
    spent = assert_spent_identity_union(before, after, target.source["run_id"])
    assert len(spent) == 11
    assert ("branch_saved_revisions", target.source["newer_saved_revision_id"], target.source["run_id"]) in spent
    _assert_copy_retry_readonly(target.server, target)
    return replacement


def _cold_return_and_verify(target, replacement, before, directory):
    portable = directory / "transported-operation"
    shutil.copytree(target.operation, portable)
    shutil.rmtree(target.operation)
    sealed = bundle_bytes(portable)
    call = {"method": "confirm", "kwargs": _confirm_arguments(target)}
    physical = read_physical_database(target.database)
    assert command_in_fresh_process(target.database, portable, call, directory) == replacement
    assert read_physical_database(target.database) == physical
    with ColdApiServer(database_url=f"sqlite:///{target.database}", directory=directory) as cold:
        assert_incoming_saved_state(cold, target.source)
        other_before = read_physical_database(target.database)
        call = {"method": "return_to_backup", "kwargs": _return_arguments(target, replacement)}
        returned = command_in_fresh_process(target.database, portable, call, directory)
        assert returned["mode"] == "return_run_backup"
        assert returned["status"] == "returned"
        assert returned["before_fingerprint"] == replacement["after_fingerprint"]
        after = read_physical_database(target.database)
        _assert_returned_rows(before, after, target)
        _assert_other_run(other_before, after, target.source)
        spent = assert_spent_identity_union(other_before, after, target.source["run_id"])
        assert len(spent) == 11
        expected = {
            path: value for path, value in target.source["views"].items()
            if f"/{target.source['run_id']}/" in path
        }
        assert source_views(cold, target.source, target.source["run_id"]) == expected
        _assert_copy_retry_readonly(cold, target)
        assert command_in_fresh_process(target.database, portable, call, directory) == returned
        assert read_physical_database(target.database) == after
    assert bundle_bytes(portable) == sealed


@pytest.mark.parametrize("replacement_source", ["v1", "saved_v2"], indirect=True)
def test_confirmed_replace_retry_and_return_preserve_live_unrelated_run(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        before = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        other = replacement_source["copy_receipt"]["run_id"]
        # B changes after review must not make A's review stale.
        _follow(target.server, other, True)
        replacement = _replace_with_lost_return(target)
        assert source_views(target.server, replacement_source, target.source["run_id"])[
            f"/admin/runs/{target.source['run_id']}/follows"
        ] == replacement_source["views"][f"/admin/runs/{target.source['run_id']}/follows"]
        assert fixture_allocator(target.database, target.source["run_id"]) >= 101
        _follow(target.server, other, False)
        raise_fixture_allocator(target.database, other, 303)
        assert bundle_bytes(target.operation) == sealed
    _cold_return_and_verify(target, replacement, before, tmp_path)
    assert fixture_allocator(target.database, other) == 303
    assert not replacement_source["source_database"].exists()


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_target_change_after_preview_rejects_confirmation_without_any_command_write(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        _follow(target.server, target.source["run_id"], True)
        before = read_physical_database(target.database)
        with pytest.raises(ArchiveError) as error:
            _confirm(target)
        assert error.value.code == "stale_restore_preview"
        assert read_physical_database(target.database) == before


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
@pytest.mark.parametrize("case", ["consent", "external_pin", "source_bytes"])
def test_confirmation_is_bound_to_explicit_consent_and_the_actual_prepared_archive(
    replacement_source, tmp_path, monkeypatch, case,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        changes, expected_type, expected_code = {}, ArchiveError, "confirmation_required"
        if case == "consent":
            changes["explicit_confirmation"] = False
        elif case == "external_pin":
            changes["preparation_fingerprint"] = "0" * 64
            expected_type, expected_code = RunRestorePreparationError, "preparation_mismatch"
        else:
            (target.operation / "source.sqbranch").write_bytes(target.source["newer_raw"])
            expected_type, expected_code = RunRestorePreparationError, "source_archive_mismatch"
        before = read_physical_database(target.database)
        with pytest.raises(expected_type) as error:
            _confirm(target, **changes)
        assert error.value.code == expected_code
        assert read_physical_database(target.database) == before


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
@pytest.mark.parametrize(
    "change",
    [
        {"operator_label": "Different operator"},
        {"audit_reason": "Different reason"},
        {"command_id": "recovery-foreign-copy"},
    ],
)
def test_global_command_and_audit_cannot_be_reused_for_another_confirmation(
    replacement_source, tmp_path, monkeypatch, change,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        _confirm(target)
        before = read_physical_database(target.database)
        with pytest.raises(ArchiveError) as error:
            _confirm(target, **change)
        assert error.value.code == "command_id_reused"
        assert read_physical_database(target.database) == before


class InterruptedReceipt(RuntimeError):
    pass


def _command_insert(statement, parameters, command_id):
    normalized = statement.upper().replace('"', "")
    if not normalized.startswith("INSERT INTO " + JOURNAL.upper()):
        return False
    values = parameters.values() if isinstance(parameters, dict) else parameters
    return command_id in values


@contextmanager
def _interrupt_receipt(target, command_id):
    engine, observed = target.server.app.state.runtime.repository._engine, []

    def fail_after_actual_replacement(*event_args):
        connection, _cursor, statement, parameters, _context, _many = event_args
        if not _command_insert(statement, parameters, command_id):
            return
        rows = connection.exec_driver_sql(
            "SELECT revision_id FROM branch_saved_revisions WHERE run_id=? ORDER BY revision_id",
            (target.source["run_id"],),
        ).fetchall()
        observed.append(tuple(row[0] for row in rows))
        raise InterruptedReceipt("injected final durable receipt failure")

    event.listen(engine, "before_cursor_execute", fail_after_actual_replacement)
    try:
        yield observed
    finally:
        event.remove(engine, "before_cursor_execute", fail_after_actual_replacement)


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
@pytest.mark.parametrize("mode", ["replace", "return"])
def test_interrupted_transaction_rolls_back_actual_installed_history_and_all_control_rows(
    replacement_source, tmp_path, monkeypatch, mode,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        arguments = _confirm_arguments(target)
        operation = target.service.confirm
        expected_archive = Archive(target.source["raw"])
        if mode == "return":
            arguments = _return_arguments(target, _confirm(target))
            operation = target.service.return_to_backup
            expected_archive = Archive(target.source["newer_raw"])
        before = read_physical_database(target.database)
        with _interrupt_receipt(target, arguments["command_id"]) as observed:
            with pytest.raises(InterruptedReceipt):
                operation(target.operation, **arguments)
        expected_ids = tuple(sorted(row.revision_id for row in expected_archive.revisions))
        assert observed == [expected_ids]
        assert read_physical_database(target.database) == before
        # The same command remains usable after a genuinely rolled-back failure.
        receipt = operation(target.operation, **arguments)
        assert receipt["command_id"] == arguments["command_id"]
        assert receipt["status"] == {"replace": "restored", "return": "returned"}[mode]


def _save_after_replacement(target):
    run_id, branch_id = target.source["run_id"], target.source["branch_id"]
    archive = Archive(target.source["raw"])
    other = next(branch.branch_id for branch in archive.branches if branch.branch_id != branch_id)
    path = _stage_viewer(target.server, run_id, branch_id, other)
    draft = get_json(target.server, path)
    status, saved = _request(
        "POST", target.server.base_url + path + "/save",
        {"expected_draft_version": draft["draft_version"]},
    )
    assert status == 201, saved


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_new_saved_state_blocks_return_but_not_exact_historical_replace_retry(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        replacement = _confirm(target)
        _save_after_replacement(target)
        before = read_physical_database(target.database)
        assert _confirm(target) == replacement
        assert read_physical_database(target.database) == before
        with pytest.raises(ArchiveError) as error:
            target.service.return_to_backup(target.operation, **_return_arguments(target, replacement))
        assert error.value.code == "stale_restore_target"
        assert read_physical_database(target.database) == before


@contextmanager
def _at_first_live_writer(repository, callback):
    fired = []

    def before_writer(*event_args):
        statement = event_args[2].strip().upper()
        if statement != "BEGIN IMMEDIATE":
            return
        if fired:
            return
        fired.append(True)
        callback()

    event.listen(repository._engine, "before_cursor_execute", before_writer)
    try:
        yield fired
    finally:
        event.remove(repository._engine, "before_cursor_execute", before_writer)


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_target_change_between_preflight_and_writer_lock_is_rechecked(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        repository, changed = target.server.app.state.runtime.repository, []

        def change_target():
            _follow(target.server, target.source["run_id"], True)
            changed.append(read_physical_database(target.database))

        with _at_first_live_writer(repository, change_target) as fired:
            with pytest.raises(ArchiveError) as error:
                _confirm(target)
        assert fired == [True]
        assert error.value.code == "stale_restore_preview"
        assert read_physical_database(target.database) == changed[0]


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_live_invocation_lease_created_after_preflight_fences_the_writer(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        repository, tokens, leased = target.server.app.state.runtime.repository, [], []
        other = target.source["copy_receipt"]

        def acquire_real_lease():
            tokens.append(acquire_invocation_lease(
                repository._session_factory, run_id=other["run_id"],
                branch_id=other["viewer_branch_id"], command_id="real-live-invocation",
            ))
            leased.append(read_physical_database(target.database))

        try:
            with _at_first_live_writer(repository, acquire_real_lease) as fired:
                with pytest.raises(ArchiveError) as error:
                    _confirm(target)
            assert fired == [True]
            assert error.value.code == "target_busy"
            assert read_physical_database(target.database) == leased[0]
        finally:
            for token in tokens:
                release_invocation_lease(repository._session_factory, token=token)


def _forge_return_result(database, command_id):
    with closing(sqlite3.connect(database)) as connection:
        raw = connection.execute(
            "SELECT result_json FROM run_branch_archive_receipts WHERE command_id=?", (command_id,),
        ).fetchone()[0]
        result = json.loads(raw)
        result["review"]["return_fingerprint"] = "0" * 64
        result["after_fingerprint"] = "0" * 64
        result["preview_fingerprint"] = digest(encode(result["review"]))
        connection.execute(
            "UPDATE run_branch_archive_receipts SET result_json=?, preview_fingerprint=? WHERE command_id=?",
            (encode(result).decode(), result["preview_fingerprint"], command_id),
        )
        connection.commit()


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_forged_return_receipt_cannot_change_the_original_confirmed_review(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        replacement = _confirm(target)
        arguments = _return_arguments(target, replacement)
        returned = target.service.return_to_backup(target.operation, **arguments)
        assert returned["after_fingerprint"] != "0" * 64
        _forge_return_result(target.database, arguments["command_id"])
        before = read_physical_database(target.database)
        with pytest.raises(ArchiveError) as error:
            target.service.return_to_backup(target.operation, **arguments)
        assert error.value.code == "invalid_restore_receipt"
        assert read_physical_database(target.database) == before


def _assert_reservation_trigger(error):
    assert isinstance(error.__cause__, IntegrityError)
    assert str(error.__cause__.orig) == "run_restore_identity_reserved"


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_normal_run_creation_cannot_recycle_an_absent_retired_saved_id(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        _confirm(target)
        retired = target.source["newer_saved_revision_id"]
        before = read_physical_database(target.database)
        assert retired not in table_column(before, "branch_saved_revisions", "revision_id")
        service = RunContainerCreationService(
            target.server.app.state.runtime.repository,
            lambda kind: {"saved-revision": retired}.get(kind, "recycled-saved-" + kind),
        )
        with pytest.raises(RunIdentityConflictError) as error:
            service.create_empty_run(display_name="Rejected retired Saved identity")
        _assert_reservation_trigger(error.value)
        assert read_physical_database(target.database) == before


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_normal_working_draft_save_cannot_recycle_an_absent_retired_audit_id(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        _confirm(target)
        retired = Archive(target.source["newer_raw"]).audits[0].audit_event_id
        copied = target.source["copy_receipt"]
        owner = copied["viewer_branch_id"]
        viewer = next(branch for branch in copied["copied_branch_ids"] if branch != owner)
        path = _stage_viewer(target.server, copied["run_id"], owner, viewer)
        draft = get_json(target.server, path)
        before = read_physical_database(target.database)
        assert retired not in table_column(before, "branch_revision_audit_events", "audit_event_id")
        service = RunWorkingDraftService(
            target.server.app.state.runtime.repository,
            lambda kind: {"revision-audit-event": retired}.get(kind, "recycled-audit-" + kind),
        )
        with pytest.raises(WorkingDraftIdentityConflictError) as error:
            service.save(
                run_id=copied["run_id"], branch_id=owner,
                expected_draft_version=draft["draft_version"],
            )
        _assert_reservation_trigger(error.value)
        assert read_physical_database(target.database) == before


@pytest.mark.parametrize("replacement_source", ["v1"], indirect=True)
def test_process_death_after_real_delete_rolls_back_without_python_cleanup(
    replacement_source, tmp_path, monkeypatch,
):
    with _reviewed_target(replacement_source, tmp_path, monkeypatch) as target:
        before = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        call = {
            "method": "confirm", "kwargs": _confirm_arguments(target),
            "fault_after_delete": True,
        }
        with pytest.raises(subprocess.CalledProcessError) as error:
            command_in_fresh_process(target.database, target.operation, call, tmp_path)
        assert error.value.returncode == 73
        assert read_physical_database(target.database) == before
        assert bundle_bytes(target.operation) == sealed
        receipt = _confirm(target)
        assert receipt["status"] == "restored"
        assert_incoming_saved_state(target.server, target.source)
