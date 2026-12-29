"""Restore interrupted Portable transactions across restart and storage errors."""

from __future__ import annotations

import errno
import sqlite3
from typing import NamedTuple

import pytest

from beta_engine.experiment_gen2.portable_archive import (
    ManagedPortableArchiveService,
    PortableArchiveError,
)
from tests.support.gen2_portable_support import make_managed_registry


class _ImportInterrupted(BaseException):
    pass


def _interrupt_on(point):
    def hook(reached):
        if reached == point:
            raise _ImportInterrupted(point)
    return hook


def test_pending_import_requires_matching_archive_before_recovery(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "pending-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="interrupted-import", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(raw, **options, fault_hook=_interrupt_on("after_swap_before_catalogue_commit"))
    def unexpected_commit():
        pytest.fail("Retry entered the commit boundary")

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(b"different upload", **options, enter_commit=unexpected_commit)
    assert error.value.code == "command_id_conflict"
    pending = service.journal.get_by_command(options["command_id"])
    assert pending["state"] == "committing"

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(raw, **options, cancel_check=lambda: True, enter_commit=unexpected_commit)
    assert error.value.code == "operation_cancelled"
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(raw, **options, enter_commit=lambda: False)
    assert error.value.code == "operation_cancelled"
    assert service.journal.get_by_command(options["command_id"]) == pending
    assert service._receipts.lookup(
        command_id=options["command_id"], archive_digest=preview["archive_digest"],
        preview_fingerprint=preview["preview_fingerprint"], mode="new", target_display_name=None,
    ) is None
    assert not registry.list_runs()

    gates = []

    def approve_commit():
        gates.append(True)
        return True

    receipt = service.import_confirm(raw, **options, enter_commit=approve_commit)
    assert receipt["run_id"] == preview["run_id"]
    assert gates == [True]
    assert service.import_confirm(raw, **options, enter_commit=unexpected_commit) == receipt
    assert len(registry.list_runs()) == 1


def test_unreadable_recovery_target_stays_pending_until_retry(tmp_path, manual_archive, monkeypatch):
    from beta_engine.experiment_gen2.portable import tx_journal

    class Interrupted(BaseException):
        pass

    _, raw, _ = manual_archive
    root = tmp_path / "recover-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    decision = {
        "command_id": "read-retry",
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }

    def crash(stage):
        if stage == "after_swap_before_catalogue_commit":
            raise Interrupted

    with pytest.raises(Interrupted):
        service.import_confirm(raw, **decision, fault_hook=crash)
    published, = (root / "runs").glob("*/career.sqlite")
    before = published.read_bytes()

    def unavailable(path):
        assert path == published
        raise PermissionError(errno.EACCES, "career file is temporarily busy")

    with monkeypatch.context() as change:
        change.setattr(tx_journal, "sha256_file", unavailable)
        with pytest.raises(PortableArchiveError) as error:
            service.import_confirm(raw, **decision)
        assert error.value.code == "storage_unavailable"
    assert service.journal.get_by_command("read-retry")["state"] == "committing"
    assert published.read_bytes() == before
    receipt = service.import_confirm(raw, **decision)
    assert receipt["run_id"] == preview["run_id"]
    assert service.journal.get_by_command("read-retry")["state"] == "committed"
    assert published.read_bytes() == before


@pytest.mark.parametrize("at_startup", [False, True])
def test_rolled_back_import_requires_a_fresh_command(tmp_path, manual_archive, at_startup):
    _, raw, _ = manual_archive
    root = tmp_path / "rolled-back"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(
            raw, command_id="interrupted", **options, fault_hook=_interrupt_on("after_journal_before_swap"),
        )
    if at_startup:
        assert service.recover_startup()["rolled_back"] == ["interrupted"]
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            raw, command_id="interrupted", **options, enter_commit=lambda: pytest.fail("re-entered commit"),
        )
    assert error.value.code == "command_id_conflict"
    assert service.journal.get_by_command("interrupted")["state"] == "rolled_back"
    assert not registry.list_runs()
    receipt = service.import_confirm(raw, command_id="fresh", **options)
    assert receipt["run_id"] == preview["run_id"]
    assert service.import_confirm(raw, command_id="fresh", **options) == receipt
    assert len(registry.list_runs()) == 1


@pytest.mark.parametrize("terminal_busy", [False, True])
def test_recovery_reports_published_career_whose_database_is_missing(
    tmp_path, manual_archive, monkeypatch, terminal_busy,
):
    _, raw, _ = manual_archive
    root = tmp_path / "lost-publication"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="missing-storage", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(raw, **options, fault_hook=_interrupt_on("after_catalogue_before_receipt"))
    run, = registry.list_runs()
    assert run.run_id == preview["run_id"]
    registry.open(run.run_id, run.branch_id).path.unlink()

    reopened = ManagedPortableArchiveService(make_managed_registry(root), root)
    if terminal_busy:
        def storage_busy(*_args, **_kwargs):
            error = sqlite3.OperationalError("simulated journal SQL failure")
            error.sqlite_errorcode = sqlite3.SQLITE_BUSY
            raise error

        with monkeypatch.context() as fault:
            fault.setattr(reopened.journal, "mark_terminal", storage_busy)
            blocked = reopened.recover_startup()
        assert [row["code"] for row in blocked["needs_attention"]] == ["storage_unavailable"]
        assert blocked["rolled_back"] == blocked["reconciled_commits"] == []
        assert reopened.journal.get_by_command("missing-storage")["state"] == "committing"

    for _ in range(2):
        report = reopened.recover_startup()
        assert report["rolled_back"] == report["reconciled_commits"] == []
        assert [row["command_id"] for row in report["needs_attention"]] == ["missing-storage"]
        assert report["storage_audit"]["missing_databases"] == [run.run_id]
        assert reopened.journal.get_by_command("missing-storage")["state"] == "needs_attention"
    assert reopened._receipts.lookup(
        command_id="missing-storage", archive_digest=preview["archive_digest"],
        preview_fingerprint=preview["preview_fingerprint"], mode="new", target_display_name=None,
    ) is None


def test_import_remains_recoverable_when_publication_and_cleanup_both_fail(tmp_path, manual_archive, monkeypatch):
    from beta_engine.experiment_gen2.managed_registry import ManagedStorageError

    _, raw, _ = manual_archive
    root = tmp_path / "retry-cancellation"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="retry-cancel", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)

    def prevent_publication(**_kwargs):
        raise OSError("publication interrupted")

    def storage_busy(_command_id):
        raise ManagedStorageError("Managed catalogue storage is unavailable") from OSError(errno.ENOSPC, "disk full")

    with monkeypatch.context() as fault:
        fault.setattr(registry, "publish_reserved_import", prevent_publication)
        fault.setattr(registry, "cancel", storage_busy)
        with pytest.raises(OSError, match="publication interrupted"):
            service.import_confirm(raw, **options)
        assert service.journal.get_by_command("retry-cancel")["state"] == "committing"
        blocked = service.recover_startup()
        assert blocked["rolled_back"] == []
        assert [row["code"] for row in blocked["needs_attention"]] == ["storage_full"]
        assert service.journal.get_by_command("retry-cancel")["state"] == "committing"

    reopened = ManagedPortableArchiveService(make_managed_registry(root), root)
    report = reopened.recover_startup()
    assert report["rolled_back"] == ["retry-cancel"]
    assert report["needs_attention"] == []
    receipt = reopened.import_confirm(raw, **{**options, "command_id": "retry-fresh"})
    assert receipt["run_id"] == preview["run_id"]


class _JournalFault(NamedTuple):
    operation: str
    wrapped: bool
    sqlite_code: int
    report_code: str

    def interrupt(self, *_args, **_kwargs):
        error = sqlite3.OperationalError("simulated journal SQL failure")
        error.sqlite_errorcode = self.sqlite_code
        if self.wrapped:
            raise PortableArchiveError("storage_corrupt", "journal verification interrupted") from error
        raise error


_JOURNAL_FAULTS = (
    _JournalFault("finalize_committed", False, sqlite3.SQLITE_BUSY, "storage_unavailable"),
    _JournalFault("finalize_committed", True, sqlite3.SQLITE_LOCKED_SHAREDCACHE, "storage_unavailable"),
    _JournalFault("finalize_committed", False, sqlite3.SQLITE_FULL, "storage_full"),
    _JournalFault("recovery_rows", True, sqlite3.SQLITE_BUSY, "storage_unavailable"),
    _JournalFault("recover_unfinished_creations", False, sqlite3.SQLITE_LOCKED, "storage_unavailable"),
)


@pytest.mark.parametrize("journal_fault", _JOURNAL_FAULTS, ids=lambda case: "-".join(map(str, case)))
def test_recovery_retries_transient_receipt_journal_errors(tmp_path, manual_archive, monkeypatch, journal_fault):
    _, raw, _ = manual_archive
    root = tmp_path / "receipt-retry"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="receipt-retry", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(raw, **options, fault_hook=_interrupt_on("after_catalogue_before_receipt"))
    run, = registry.list_runs()
    assert run.run_id == preview["run_id"]

    reopened = ManagedPortableArchiveService(make_managed_registry(root), root)
    with monkeypatch.context() as fault:
        fault.setattr(reopened.journal, journal_fault.operation, journal_fault.interrupt)
        blocked = reopened.recover_startup(recover_creations=True)
        if journal_fault.operation == "finalize_committed":
            with pytest.raises(PortableArchiveError) as error:
                reopened.import_confirm(raw, **options)
            assert error.value.code == journal_fault.report_code
    assert [row["code"] for row in blocked["needs_attention"]] == [journal_fault.report_code]
    assert blocked["rolled_back"] == []
    if journal_fault.operation != "recover_unfinished_creations":
        assert blocked["reconciled_commits"] == []
        assert reopened.journal.get_by_command("receipt-retry")["state"] == "committing"
        assert reopened._receipts.lookup(
            command_id="receipt-retry", archive_digest=preview["archive_digest"],
            preview_fingerprint=preview["preview_fingerprint"], mode="new", target_display_name=None,
        ) is None
        recovered = reopened.recover_startup(recover_creations=True)
        assert recovered["reconciled_commits"] == ["receipt-retry"]
        assert recovered["needs_attention"] == []
    else:
        assert blocked["reconciled_commits"] == ["receipt-retry"]
    receipt = reopened.import_confirm(raw, **options)
    assert receipt["run_id"] == run.run_id
    assert reopened.journal.get_by_command("receipt-retry")["state"] == "committed"
    assert [row.run_id for row in registry.list_runs()] == [run.run_id]
