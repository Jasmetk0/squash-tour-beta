"""Managed Portable import retry, durable receipts and recovery after interruption."""

from __future__ import annotations

import errno
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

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


@pytest.mark.parametrize(("mode", "label"), [("new", "Imported"), ("independent_copy", "Copy")])
def test_preview_respects_unpublished_names_until_cancel(tmp_path, manual_archive, mode, label):
    _, raw, _ = manual_archive
    root = tmp_path / "reserved-names"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    initial = service.import_preview(raw, mode=mode)
    assert initial["can_import"]
    for key, name, review in (("held", "Portable Manual", None),
                              ("alternate", f"Portable Manual ({label} 1)", "a" * 64)):
        registry.reserve_imported_storage(command_id=key, name=name, package_key=None, review_fingerprint=review)
    assert registry.list_runs() == ()
    blocked = service.import_preview(raw, mode=mode)
    assert not blocked["can_import"]
    assert [c["code"] for c in blocked["conflicts"]] == ["display_name_conflict"]
    assert blocked["suggested_display_name"] == f"Portable Manual ({label} 2)"
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            raw, command_id="stale", mode=mode, explicit_confirmation=True,
            expected_preview_fingerprint=initial["preview_fingerprint"],
        )
    assert error.value.code == "stale_import_preview"
    assert service.journal.get_by_command("stale") is None
    registry.cancel("held")
    allowed = service.import_preview(raw, mode=mode)
    assert allowed["can_import"] and allowed["suggested_display_name"] is None
    assert allowed["preview_fingerprint"] == initial["preview_fingerprint"]
    assert registry.list_runs() == ()


def test_same_command_resumes_a_reservation_before_journal_write(tmp_path, manual_archive, monkeypatch):
    _, raw, _ = manual_archive
    root = tmp_path / "pre-journal"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    options = dict(command_id="resume", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)

    def interrupted(**kwargs):
        raise _ImportInterrupted()

    with monkeypatch.context() as patch:
        patch.setattr(service.journal, "begin_commit", interrupted)
        with pytest.raises(_ImportInterrupted):
            service.import_confirm(raw, **options)
    assert service.journal.get_by_command("resume") is None
    assert not service.import_preview(raw)["can_import"]
    receipt = service.import_confirm(raw, **options)
    assert [run.run_id for run in registry.list_runs()] == [receipt["run_id"]]
    assert service.import_confirm(raw, **options) == receipt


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


def test_recovery_rejects_mismatched_catalogue_slot_before_restoring(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "mismatched-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    new = service.import_preview(raw)
    service.import_confirm(raw, command_id="seed-target", expected_preview_fingerprint=new["preview_fingerprint"],
                           explicit_confirmation=True)
    other = registry.create(command_id="other-creation", name="Different local career", package_key=None)
    other_storage = registry.get_ready_storage_info(other.run_id)
    other_source = other_storage["path"].read_bytes()
    replacement = service.import_preview(raw, mode="replace_existing")
    command = "interrupted-replace"
    with pytest.raises(_ImportInterrupted):
        service.import_confirm(
            raw, command_id=command, mode="replace_existing", explicit_confirmation=True,
            expected_preview_fingerprint=replacement["preview_fingerprint"],
            fault_hook=_interrupt_on("after_journal_before_swap"),
        )
    with closing(service._receipts.connect()) as db:
        db.execute("UPDATE managed_import_tx SET target_storage_id = ? WHERE command_id = ?",
                   (other_storage["storage_id"], command))
    result = service.recover_startup()
    assert result["needs_attention"][0]["command_id"] == command
    assert other_storage["path"].read_bytes() == other_source
    assert registry.open(other.run_id, other.branch_id).run == other


def test_concurrent_new_import_accepts_same_identity_only_once(tmp_path, manual_archive):
    source, raw, preview = manual_archive
    before = source.read_bytes()
    root = tmp_path / "racing-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    at_commit = Barrier(2, timeout=30)

    def wait_on_commit(stage, current, _total):
        if stage == "committing" and current == 0:
            at_commit.wait()

    def confirm(name):
        reviewed = service.import_preview(raw, target_display_name=name)
        try:
            return service.import_confirm(
                raw, command_id=name, target_display_name=name,
                expected_preview_fingerprint=reviewed["preview_fingerprint"],
                explicit_confirmation=True, progress=wait_on_commit,
            )["run_id"]
        except PortableArchiveError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(confirm, ("first-import", "second-import")))

    assert sorted(results) == sorted([preview["run_id"], "same_run_id"])
    assert len(registry.list_runs()) == len(list((root / "runs").glob("*/career.sqlite"))) == 1
    assert source.read_bytes() == before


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


def test_managed_replace_preserves_a_sidecar_created_at_commit(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "replacement-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    service.import_confirm(
        raw, command_id="first", expected_preview_fingerprint=preview["preview_fingerprint"],
        explicit_confirmation=True,
    )
    target, = (root / "runs").glob("*/career.sqlite")
    before = target.read_bytes()
    sidecar = target.with_name("career.sqlite-wal")
    replacement = service.import_preview(raw, mode="replace_existing")

    def create_sidecar(stage):
        if stage == "after_journal_before_swap":
            sidecar.write_bytes(b"sidecar from a concurrent database owner")

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            raw, command_id="replacement",
            expected_preview_fingerprint=replacement["preview_fingerprint"],
            explicit_confirmation=True, mode="replace_existing", fault_hook=create_sidecar,
        )
    assert error.value.code == "storage_unavailable"
    assert target.read_bytes() == before
    assert sidecar.read_bytes() == b"sidecar from a concurrent database owner"
    assert service.journal.get_by_command("replacement")["state"] == "rolled_back"


def test_managed_replace_cannot_checkpoint_a_database_with_an_active_reader(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "active-reader-install"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    initial = service.import_preview(raw)
    service.import_confirm(
        raw, command_id="first", expected_preview_fingerprint=initial["preview_fingerprint"],
        explicit_confirmation=True,
    )
    target, = (root / "runs").glob("*/career.sqlite")
    with closing(sqlite3.connect(target)) as reader:
        assert reader.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        reader.execute("BEGIN")
        saved = reader.execute("SELECT * FROM l5_revisions").fetchall()
        replacement = service.import_preview(raw, mode="replace_existing")
        decision = {
            "command_id": "replace-after-close",
            "expected_preview_fingerprint": replacement["preview_fingerprint"],
            "explicit_confirmation": True,
            "mode": "replace_existing",
        }
        with pytest.raises(PortableArchiveError) as error:
            service.import_confirm(raw, **decision)
        assert error.value.code == "storage_unavailable"
        assert reader.execute("SELECT * FROM l5_revisions").fetchall() == saved
        assert target.with_name("career.sqlite-wal").is_file()
    assert service.import_confirm(raw, **decision)["run_id"] == initial["run_id"]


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


@pytest.mark.parametrize("interrupt_winner", [False, True])
def test_same_command_is_rechecked_under_lock_after_entering_commit(tmp_path, manual_archive, interrupt_winner):
    _, raw, _ = manual_archive
    root = tmp_path / "same-command"
    registry = make_managed_registry(root)
    first = ManagedPortableArchiveService(registry, root)
    second = ManagedPortableArchiveService(make_managed_registry(root), root)
    preview = first.import_preview(raw)
    options = dict(command_id="shared", expected_preview_fingerprint=preview["preview_fingerprint"],
                   explicit_confirmation=True)
    results = []

    def interleave(stage, current, _total):
        if stage != "committing" or current != 0:
            return
        if interrupt_winner:
            with pytest.raises(_ImportInterrupted):
                second.import_confirm(raw, **options, fault_hook=_interrupt_on("after_journal_before_swap"))
        else:
            results.append(second.import_confirm(raw, **options))

    if interrupt_winner:
        with pytest.raises(PortableArchiveError) as error:
            first.import_confirm(raw, **options, progress=interleave)
        assert error.value.code == "command_id_conflict"
        assert first.journal.get_by_command("shared")["state"] == "committing"
        assert first.recover_startup()["rolled_back"] == ["shared"]
        assert not registry.list_runs()
    else:
        receipt = first.import_confirm(raw, **options, progress=interleave)
        assert results == [receipt]
        assert [run.run_id for run in registry.list_runs()] == [preview["run_id"]]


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


def test_rejected_replace_preserves_a_changed_database_across_restart(tmp_path, manual_archive):
    _, raw, _ = manual_archive
    root = tmp_path / "changed-before-swap"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(raw)
    initial = service.import_confirm(
        raw, command_id="original", explicit_confirmation=True,
        expected_preview_fingerprint=preview["preview_fingerprint"],
    )
    target = registry.get_ready_storage_info(initial["run_id"])["path"]
    replacement = service.import_preview(raw, mode="replace_existing", target_display_name="Not published")
    changed = []

    def rewrite_before_swap(stage):
        if stage == "after_journal_before_swap":
            before = target.read_bytes()
            # A different owner rewrites the valid SQLite file after the safety backup.
            with closing(sqlite3.connect(target, isolation_level=None)) as db:
                db.execute("VACUUM")
            changed.append(target.read_bytes())
            assert changed[0] != before

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            raw, command_id="never-swapped", mode="replace_existing", target_display_name="Not published",
            expected_preview_fingerprint=replacement["preview_fingerprint"], explicit_confirmation=True,
            fault_hook=rewrite_before_swap,
        )
    assert error.value.code == "stale_import_preview"
    assert service.journal.get_by_command("never-swapped")["state"] == "rolled_back"
    restarted = ManagedPortableArchiveService(make_managed_registry(root), root)
    report = restarted.recover_startup()
    assert report["restored_from_backup"] == []
    assert report["reconciled_commits"] == []
    assert report["needs_attention"] == []
    assert changed == [target.read_bytes()]
    assert registry.get_ready_storage_info(initial["run_id"])["display_name"] == initial["display_name"]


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


@pytest.mark.parametrize(
    ("operation", "wrapped", "sqlite_code", "report_code"),
    [
        ("finalize_committed", False, sqlite3.SQLITE_BUSY, "storage_unavailable"),
        ("finalize_committed", True, sqlite3.SQLITE_LOCKED_SHAREDCACHE, "storage_unavailable"),
        ("finalize_committed", False, sqlite3.SQLITE_FULL, "storage_full"),
        ("recovery_rows", True, sqlite3.SQLITE_BUSY, "storage_unavailable"),
        ("recover_unfinished_creations", False, sqlite3.SQLITE_LOCKED, "storage_unavailable"),
    ],
)
def test_recovery_retries_transient_receipt_journal_errors(
    tmp_path, manual_archive, monkeypatch, operation, wrapped, sqlite_code, report_code,
):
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

    def storage_failure(*_args, **_kwargs):
        error = sqlite3.OperationalError("simulated journal SQL failure")
        error.sqlite_errorcode = sqlite_code
        if wrapped:
            raise PortableArchiveError("storage_corrupt", "journal verification interrupted") from error
        raise error

    reopened = ManagedPortableArchiveService(make_managed_registry(root), root)
    with monkeypatch.context() as fault:
        fault.setattr(reopened.journal, operation, storage_failure)
        blocked = reopened.recover_startup(recover_creations=True)
        if operation == "finalize_committed":
            with pytest.raises(PortableArchiveError) as error:
                reopened.import_confirm(raw, **options)
            assert error.value.code == report_code
    assert [row["code"] for row in blocked["needs_attention"]] == [report_code]
    assert blocked["rolled_back"] == []
    if operation != "recover_unfinished_creations":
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
