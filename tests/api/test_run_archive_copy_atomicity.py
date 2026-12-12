"""Actual writer races and atomic receipts for confirmed archive copies."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from functools import partial

import pytest
from sqlalchemy import event

from beta_engine.application import run_archive_copy_command_service as copy_commands
from beta_engine.domain.run_archive_copy_identity import plan_archive_copy_identities
from beta_engine.domain.run_archive_copy_origin import copy_boundary_ids
from beta_engine.domain.run_branch_archive import Archive, decode, encode, fail
from beta_engine.domain.run_revisions import RUN_WORKING_DRAFT_SCHEMA_VERSION
from beta_engine.infrastructure.db.models import RunContainerModel
from beta_engine.infrastructure.db.run_branch_archive import RunBranchArchiveReceiptModel
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import confirm, upload_preview
from tests.api.test_saved_revision_history_api import ApiServer
from tests.application.test_run_archive_copy_planning_service import _full_metadata_archive
from tests.support.run_archive_copy_http import CREATED_AT, copy_confirm, copy_preview

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module")
def copy_archive(tmp_path_factory):
    path = tmp_path_factory.mktemp("copy-atomicity-source") / "source.db"
    with pytest.MonkeyPatch.context() as environment:
        raw = _full_metadata_archive(path, "v1", environment)
    path.unlink()
    return raw


def _plan(raw, preview):
    return plan_archive_copy_identities(
        raw, command_id=preview["command_id"],
        target_display_name=preview["target_display_name"],
    )


def _name_reservation(plan, _source):
    return "runs", {
        "run_id": "concurrent-reservation",
        "display_name": plan.target_display_name,
        "storage_kind": "custom_local", "read_only": 0,
        "timeline_start_season": 2000, "timeline_end_season": 2049,
        "status": "working", "metadata_json": "{}",
    }


def _draft_reservation(plan, _source):
    return "branch_working_drafts", {
        "draft_id": next(iter(plan.mapping_for("draft").values())),
        "run_id": "concurrent-reservation", "branch_id": "concurrent-branch",
        "base_revision_id": "concurrent-saved", "status": "clean",
        "change_count": 0, "draft_version": 0,
        "draft_schema_version": RUN_WORKING_DRAFT_SCHEMA_VERSION,
        "changes_json": "[]",
    }


def _revision_reservation(plan, source):
    revision_id, _ = copy_boundary_ids(plan)
    return "branch_saved_revisions", {
        **source.revisions[0].model_dump(),
        "revision_id": revision_id,
        "run_id": "concurrent-reservation", "branch_id": "concurrent-branch",
    }


def _audit_reservation(plan, _source):
    _, audit_id = copy_boundary_ids(plan)
    return "branch_revision_audit_events", {
        "audit_event_id": audit_id,
        "run_id": "concurrent-reservation", "branch_id": "concurrent-branch",
        "saved_revision_id": "concurrent-saved",
        "event_kind": "saved_revision_created", "payload_json": "{}",
    }


RESERVATIONS = {
    "name": _name_reservation,
    "historical_draft": _draft_reservation,
    "boundary_revision": _revision_reservation,
    "boundary_audit": _audit_reservation,
}


def _commit_reservation(path, plan, source, kind):
    table, values = RESERVATIONS[kind](plan, source)
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    # A separate raw SQLite writer represents another process. Orphan rows
    # reserve namespaces too; their payloads are never authority for a copy.
    with sqlite3.connect(path) as connection:
        connection.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            tuple(values.values()),
        )
    return _dump(path)


@pytest.mark.parametrize("kind", tuple(RESERVATIONS))
def test_copy_rechecks_names_and_all_new_identities_after_real_preflight(
    tmp_path, monkeypatch, copy_archive, kind,
):
    target = tmp_path / "raced.db"
    source = Archive(copy_archive)
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        preview = copy_preview(server, copy_archive, created_at=CREATED_AT)
        plan = _plan(copy_archive, preview)
        validate = copy_commands._validate_copy_before_write
        competing_commits = []

        def validate_then_compete(command):
            validate(command)
            competing_commits.append(_commit_reservation(target, plan, source, kind))

        with monkeypatch.context() as guarded:
            guarded.setattr(copy_commands, "_validate_copy_before_write", validate_then_compete)
            status, rejected = copy_confirm(server, copy_archive, preview)
        assert len(competing_commits) == 1
        assert status == 409, rejected
        assert rejected["detail"]["code"] == "stale_copy_preview"
        assert _dump(target) == competing_commits[0]


@contextmanager
def _interrupt_after_install(_repository, expected_run_id):
    observed = []
    install = copy_commands.install_archive

    def interrupted(repository, session, archive):
        install(repository, session, archive)
        assert archive.run.run_id == expected_run_id
        assert session.get(RunContainerModel, expected_run_id) is not None
        observed.append(expected_run_id)
        fail("test_copy_interruption", "Interrupted after actual copy activation")

    with pytest.MonkeyPatch.context() as guarded:
        guarded.setattr(copy_commands, "install_archive", interrupted)
        yield observed


@contextmanager
def _interrupt_receipt_flush(repository, expected_run_id):
    observed = []

    def refuse_receipt(connection, _cursor, statement, *_details):
        if statement.lstrip().startswith("INSERT INTO run_branch_archive_receipts"):
            installed = connection.exec_driver_sql(
                "SELECT run_id FROM runs WHERE run_id = ?", (expected_run_id,),
            ).scalar_one()
            observed.append(installed)
            fail("test_copy_interruption", "Interrupted at the final copy receipt insert")

    event.listen(repository._engine, "before_cursor_execute", refuse_receipt)
    try:
        yield observed
    finally:
        event.remove(repository._engine, "before_cursor_execute", refuse_receipt)


@pytest.mark.parametrize("interrupt", [
    pytest.param(_interrupt_after_install, id="after-activation"),
    pytest.param(_interrupt_receipt_flush, id="receipt-flush"),
])
def test_copy_failure_rolls_back_original_and_copy_rows_then_exact_retry_succeeds(
    tmp_path, copy_archive, interrupt,
):
    target = tmp_path / "interrupted.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        original = upload_preview(server, copy_archive)
        status, original_receipt = confirm(
            server, copy_archive, original, command_id="original-import",
        )
        assert status == 201, original_receipt
        preview = copy_preview(server, copy_archive, created_at=CREATED_AT)
        target_run_id = _plan(copy_archive, preview).target_run_id
        repository = server.app.state.runtime.repository
        before = _dump(target)
        with interrupt(repository, target_run_id) as observed:
            status, failed = copy_confirm(server, copy_archive, preview)
        assert observed == [target_run_id]
        assert status == 409, failed
        assert failed["detail"]["code"] == "test_copy_interruption"
        # Covers every original/copy row, Draft, allocator, audit and receipt.
        assert _dump(target) == before
        status, receipt = copy_confirm(server, copy_archive, preview)
        assert status == 201, receipt
        after_success = _dump(target)
        assert copy_confirm(server, copy_archive, preview) == (201, receipt)
        assert _dump(target) == after_success


def test_exact_copy_retry_rejects_a_corrupt_durable_receipt(tmp_path, copy_archive):
    target = tmp_path / "receipt.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        preview = copy_preview(server, copy_archive, created_at=CREATED_AT)
        status, result = copy_confirm(server, copy_archive, preview)
        assert status == 201, result
        repository = server.app.state.runtime.repository
        with repository._session_factory.begin() as session:
            receipt = session.get(RunBranchArchiveReceiptModel, preview["command_id"])
            changed = decode(receipt.result_json)
            changed["run_id"] = "foreign-result-run"
            receipt.result_json = encode(changed).decode()
        before = _dump(target)
        status, rejected = copy_confirm(server, copy_archive, preview)
        assert status == 409, rejected
        assert rejected["detail"]["code"] == "invalid_copy_receipt"
        assert _dump(target) == before


@pytest.mark.parametrize("first_mode", ("cold", "copy"))
def test_copy_and_cold_import_cannot_reuse_one_durable_command_id(
    tmp_path, copy_archive, first_mode,
):
    target = tmp_path / "mode-reuse.db"
    command_id = "one-command-across-modes"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        original = upload_preview(server, copy_archive)
        preview = copy_preview(
            server, copy_archive, command_id=command_id, created_at=CREATED_AT,
        )
        commands = {
            "cold": partial(confirm, server, copy_archive, original, command_id=command_id),
            "copy": partial(copy_confirm, server, copy_archive, preview),
        }
        status, result = commands[first_mode]()
        assert status == 201, result
        before = _dump(target)
        other_mode = "copy" if first_mode == "cold" else "cold"
        status, rejected = commands[other_mode]()
        assert status == 409, rejected
        assert rejected["detail"]["code"] == "command_id_reused"
        assert _dump(target) == before
