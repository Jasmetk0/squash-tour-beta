"""Durable Portable import receipt identity, corruption, and locked reads."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.portable_archive import (
    ManagedPortableArchiveService,
    PortableArchiveError,
)
from tests.support.gen2_portable_support import make_managed_registry
from tests.experiment_gen2.gen2_portable_managed_recovery_checks import _ImportInterrupted, _interrupt_on


@pytest.mark.parametrize("damage", ["not-an-object", "encoding", "unexpected-backup"])
def test_corrupt_portable_receipt_cannot_be_published_by_creation_recovery(tmp_path, manual_archive, damage):
    _, raw, _ = manual_archive
    root = tmp_path / "corrupt-receipt-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    command = "interrupted-corrupt-receipt"
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(
            raw, command_id=command, expected_preview_fingerprint=preview["preview_fingerprint"],
            explicit_confirmation=True, fault_hook=_interrupt_on("after_swap_before_catalogue_commit"),
        )
    tx = service._journal.get_by_command(command)
    staged = root / "runs" / tx["target_storage_id"] / "career.sqlite"
    before = staged.read_bytes()
    with closing(service._receipts.connect()) as db:
        if damage == "unexpected-backup":
            db.execute("UPDATE managed_import_tx SET safety_backup_json = '{}' WHERE command_id = ?", (command,))
        else:
            damaged = "[]" if damage == "not-an-object" else " " + tx["planned_receipt_json"]
            db.execute("UPDATE managed_import_tx SET planned_receipt_json = ? WHERE command_id = ?", (damaged, command))

    for _ in range(2):
        report = service.recover_startup(recover_creations=True)
        assert [issue["command_id"] for issue in report["needs_attention"]] == [command]
        assert service._journal.get_by_command(command)["state"] == "needs_attention"
        assert not registry.list_runs()
        assert staged.read_bytes() == before


def test_committed_import_without_a_receipt_blocks_reuse(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "missing-receipt"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="missing", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    receipt = service.import_confirm(raw, **options)
    with closing(service._receipts.connect()) as db:
        db.execute("DELETE FROM managed_import_receipt WHERE command_id = ?", ("missing",))
        db.commit()
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(raw, **options, enter_commit=lambda: pytest.fail("re-entered commit"))
    assert error.value.code == "storage_corrupt"
    assert service.journal.get_by_command("missing")["state"] == "committed"
    assert [run.run_id for run in registry.list_runs()] == [receipt["run_id"]]


@pytest.mark.parametrize("damaged", ["[]", '{"run_id":"other"}', '{"run_id":"a","run_id":"b"}', "{"])
def test_import_retry_rejects_damaged_receipt_without_changing_career(tmp_path, manual_archive, damaged):
    _, raw, _ = manual_archive
    root = tmp_path / "receipt-retry"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="once", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    receipt = service.import_confirm(raw, **options)
    path = registry.get_ready_storage_info(receipt["run_id"])["path"]
    before = path.read_bytes()
    with closing(service._receipts.connect()) as db:
        db.execute("UPDATE managed_import_receipt SET receipt_json = ? WHERE command_id = 'once'", (damaged,))

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(raw, **options, enter_commit=lambda: pytest.fail("second publication"))
    assert error.value.code == "storage_corrupt"
    assert service.journal.get_by_command("once")["state"] == "committed"
    assert path.read_bytes() == before
    assert len(registry.list_runs()) == 1


def test_receipt_collision_rolls_back_completion_and_blocks_recovery_publication(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "receipt-collision"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(
            raw, command_id="collision", expected_preview_fingerprint=preview["preview_fingerprint"],
            explicit_confirmation=True, fault_hook=_interrupt_on("after_swap_before_catalogue_commit"),
        )
    tx = service.journal.get_by_command("collision")
    planned = json.loads(tx["planned_receipt_json"])
    fields = ("command_id", "archive_digest", "preview_fingerprint", "mode", "target_display_name")
    inputs = {field: tx[field] for field in fields}
    path = root / "runs" / tx["target_storage_id"] / "career.sqlite"
    before = path.read_bytes()
    other = {"run_id": "different"}
    service._receipts.record(**inputs, receipt=other)

    with pytest.raises(PortableArchiveError) as error:
        service.journal.finalize_committed(**inputs, receipt=planned)
    assert error.value.code == "storage_corrupt"
    assert service.journal.get_by_command("collision")["state"] == "committing"
    report = service.recover_startup(recover_creations=True)
    assert report["reconciled_commits"] == []
    assert report["needs_attention"][0]["command_id"] == "collision"
    assert service.journal.get_by_command("collision")["state"] == "needs_attention"
    assert service.journal.list_pending() == []
    assert service.journal.recovery_rows("unrelated") == []
    restarted = ManagedPortableArchiveService(make_managed_registry(root), root)
    repeated = restarted.recover_startup(recovery_fault_hook=lambda stage: pytest.fail(stage))
    assert repeated["needs_attention"] == report["needs_attention"]
    assert not registry.list_runs()
    assert path.read_bytes() == before
    with closing(service._receipts.connect()) as db:
        stored, = db.execute(
            "SELECT receipt_json FROM managed_import_receipt WHERE command_id = 'collision'"
        ).fetchone()
    assert json.loads(stored) == other


@pytest.mark.parametrize("damage", [
    "UPDATE managed_import_tx SET target_run_id = 'another-run'",
    "UPDATE managed_import_tx SET sporting_run_id = 'another-owner'",
    "UPDATE managed_import_tx SET target_branch_id = 'another-branch'",
    "UPDATE managed_import_tx SET package_key = 'another-package'",
    "UPDATE managed_import_tx SET target_display_name = 'Another name'",
    "UPDATE managed_import_tx SET mode = 'independent_copy'",
])
def test_retry_cross_checks_committed_journal_identities(tmp_path, manual_archive, damage):
    _, raw, _ = manual_archive
    root = tmp_path / "receipt-owner"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="bound", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    receipt = service.import_confirm(raw, **options)
    with closing(service._receipts.connect()) as db:
        assert db.execute(damage).rowcount == 1
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(raw, **options)
    assert error.value.code == "storage_corrupt"
    assert [run.run_id for run in registry.list_runs()] == [receipt["run_id"]]


def test_import_retry_reports_a_locked_receipt_database_as_unavailable(tmp_path, manual_archive, monkeypatch):
    _, raw, _ = manual_archive
    root = tmp_path / "receipt-journal-lock"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="locked-journal", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(raw, **options, fault_hook=_interrupt_on("after_swap_before_catalogue_commit"))
    pending = service.journal.get_by_command("locked-journal")
    assert pending["state"] == "committing"

    path = service._receipts.path
    connect = sqlite3.connect

    def without_wait(database, *args, **kwargs):
        if database == path:
            kwargs["timeout"] = 0
        return connect(database, *args, **kwargs)

    with closing(connect(path, isolation_level=None)) as lock:
        assert lock.execute("PRAGMA journal_mode = DELETE").fetchone() == ("delete",)
        lock.execute("BEGIN EXCLUSIVE")
        with monkeypatch.context() as fault:
            fault.setattr(sqlite3, "connect", without_wait)
            with pytest.raises(PortableArchiveError) as error:
                service.import_confirm(raw, **options, enter_commit=lambda: pytest.fail("entered commit"))
            assert error.value.code == "storage_unavailable"
        assert not registry.list_runs()

    assert service.journal.get_by_command("locked-journal") == pending
    receipt = service.import_confirm(raw, **options)
    assert receipt["run_id"] == preview["run_id"]
    assert service.import_confirm(raw, **options) == receipt
    assert [row.run_id for row in registry.list_runs()] == [receipt["run_id"]]
