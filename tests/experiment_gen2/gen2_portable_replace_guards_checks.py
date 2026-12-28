"""Managed Portable replacement guards for the catalogue and live database."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.portable_archive import (
    ManagedPortableArchiveService,
    PortableArchiveError,
)
from tests.support.gen2_portable_support import make_managed_registry
from tests.experiment_gen2.gen2_portable_managed_recovery_checks import _ImportInterrupted, _interrupt_on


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
