"""Disk-space guard and Manual/Empty CLI roundtrip tests for Gen II Portable Archives."""

from __future__ import annotations

import errno
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import archive_input, peek_archive_run_id
from beta_engine.experiment_gen2.portable.archive_input import open_archive_input
from beta_engine.experiment_gen2.portable_archive import (
    ManagedPortableArchiveService,
    PortableArchiveError,
    export_full_archive,
    import_standalone_archive,
    preview_full_export,
    validate_archive_file,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeScenario
from tests.support.gen2_portable_support import make_managed_registry

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def manual_archive(tmp_path):
    root = tmp_path / "source"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    created = registry.create(command_id="create-manual", name="Portable Manual", package_key=None)
    source = registry.open(created.run_id, created.branch_id).path
    preview = service.export_preview(created.run_id)
    _, raw = service.export_bytes(
        created.run_id,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    return source, raw, preview


def test_local_input_rejects_replaced_regular_file_and_closes_descriptor(tmp_path, monkeypatch):
    chosen = tmp_path / "chosen.sqg2"
    other = tmp_path / "other.sqg2"
    chosen.write_bytes(b"first")
    other.write_bytes(b"other")
    descriptors = []
    closed = []

    def replace_before_open(path, flags):
        assert path == chosen
        other.replace(chosen)
        fd = os.open(path, flags)
        descriptors.append(fd)
        return fd

    def record_close(fd):
        os.close(fd)
        closed.append(fd)

    with monkeypatch.context() as patch:
        local_os = SimpleNamespace(**vars(os))
        local_os.open, local_os.close = replace_before_open, record_close
        patch.setattr(archive_input, "os", local_os)
        with pytest.raises(PortableArchiveError) as error:
            with open_archive_input(chosen):
                pytest.fail("A replacement file reached the archive reader")
    assert error.value.code == "invalid_archive_source"
    assert len(descriptors) == 1
    assert closed == descriptors
    with open_archive_input(chosen) as stream:
        assert stream.read() == b"other"


def test_explicit_local_archive_accepts_regular_paths_and_rejects_directories(tmp_path, manual_archive):
    _, raw, preview = manual_archive
    sibling = tmp_path / "operator files"
    sibling.mkdir()
    chosen = sibling / "career.sqg2"
    chosen.write_bytes(raw)
    assert peek_archive_run_id(chosen) == preview["run_id"]
    assert validate_archive_file(sibling / ".." / sibling.name / chosen.name) == preview
    with pytest.raises(PortableArchiveError) as error:
        validate_archive_file(sibling)
    assert error.value.code == "invalid_archive_source"


@pytest.mark.parametrize("name", ["archive/../ignored", "C:/local-only", "archive\\ignored", "archive/./ignored"])
def test_archive_rejects_noncanonical_member_paths(tmp_path, manual_archive, name):
    _, raw, _ = manual_archive
    input_zip = io.BytesIO(raw)
    stored_name = name.replace("\\", "~")
    with zipfile.ZipFile(input_zip, "a") as archive:
        archive.writestr(stored_name, b"ignored")
    # ZipInfo normalizes backslashes on Windows when writing. Check the on-wire spelling.
    input_zip = io.BytesIO(input_zip.getvalue().replace(stored_name.encode(), name.encode()))
    target = tmp_path / "must-not-be-published.sqlite"
    with pytest.raises(PortableArchiveError) as error:
        import_standalone_archive(input_zip, target)
    assert error.value.code == "unsafe_archive_path"
    assert not target.exists()
    assert not input_zip.closed


def test_large_member_stream_preserves_imported_blob_bytes(tmp_path, manual_archive, monkeypatch):
    from beta_engine.experiment_gen2.portable import staging

    source, raw, preview = manual_archive
    monkeypatch.setattr(staging, "_STREAM_PACKED_BLOB_BYTES", 1)
    assert validate_archive_file(raw) == preview
    target = tmp_path / "streamed-career.sqlite"
    receipt = import_standalone_archive(raw, target)
    assert receipt["archive_digest"] == preview["archive_digest"]

    def stored_blobs(path):
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute("SELECT digest, body FROM l5_blobs ORDER BY digest").fetchall()

    assert stored_blobs(target) == stored_blobs(source)


@pytest.mark.parametrize("required,present,code", [
    ({"a", "b"}, {"a"}, "missing_dependency"),
    ({"a"}, {"a", "b"}, "orphan_content"),
    ({"a"}, {"b"}, "missing_dependency"),
])
def test_staged_blob_mismatch_prioritizes_missing_dependencies(required, present, code):
    from beta_engine.experiment_gen2.portable.staging import _verify_staged_blobs

    refs = SimpleNamespace(walk=lambda store, cancel_check: (required, set()))
    manifest = SimpleNamespace(blobs=[SimpleNamespace(digest=value) for value in present])
    with pytest.raises(PortableArchiveError) as error:
        _verify_staged_blobs(None, manifest, refs, None)
    assert error.value.code == code


def test_cancel_after_blob_walk_prevents_branch_verification_and_publication(tmp_path, manual_archive, monkeypatch):
    from threading import Event

    from beta_engine.experiment_gen2.portable import staging
    from beta_engine.experiment_gen2.portable.blobs import BlobReferences

    _, raw, preview = manual_archive
    target = tmp_path / "cancelled.sqlite"
    cancelled = Event()
    stages = []
    walk = BlobReferences.walk

    def cancel_after_walk(self, store, *, cancel_check=None):
        result = walk(self, store, cancel_check=cancel_check)
        cancelled.set()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(BlobReferences, "walk", cancel_after_walk)
        with pytest.raises(PortableArchiveError) as error:
            import_standalone_archive(
                raw, target, progress=lambda stage, current, total: stages.append(stage), cancel_check=cancelled.is_set,
            )
    assert cancelled.is_set()
    assert error.value.code == "operation_cancelled"
    assert "verifying_runtime" not in stages and "committing" not in stages
    assert not target.exists()
    assert not list(tmp_path.glob(".gen2-import-*"))
    assert not staging._RUNTIME_VALIDATION_SLOT.locked()
    assert import_standalone_archive(raw, target)["archive_digest"] == preview["archive_digest"]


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


def test_restore_rejects_an_invalid_backup_storage_identifier(tmp_path):
    from beta_engine.experiment_gen2.portable.backups import restore_verified_safety_backup

    target = tmp_path / "existing-career.sqlite"
    target.write_bytes(b"career preserved")
    with pytest.raises(PortableArchiveError) as error:
        restore_verified_safety_backup(
            tmp_path / "backups", {"backup_id": "../other", "database_sha256": "0" * 64}, target,
        )
    assert error.value.code == "backup_corrupt"
    assert target.read_bytes() == b"career preserved"


@pytest.mark.parametrize("operation", ["export", "import"])
def test_standalone_publication_preserves_a_target_created_at_commit(tmp_path, manual_archive, operation):
    source, raw, preview = manual_archive
    target = tmp_path / "concurrent-target"
    before = source.read_bytes()

    def create_target(stage, _current, _total):
        if stage == "committing":
            target.write_bytes(b"created by a concurrent operation")

    with pytest.raises(PortableArchiveError, match="already exists") as error:
        if operation == "import":
            import_standalone_archive(raw, target, progress=create_target)
        else:
            export_full_archive(
                source, target,
                expected_branch_heads=preview["expected_branch_heads"],
                expected_archive_digest=preview["archive_digest"],
                progress=create_target,
            )
    assert error.value.code == "destination_exists"
    assert target.read_bytes() == b"created by a concurrent operation"
    assert source.read_bytes() == before


@pytest.mark.parametrize("operation", ["export", "import"])
def test_unsupported_publication_preserves_source_and_leaves_no_target(
    tmp_path, manual_archive, monkeypatch, operation
):
    from beta_engine.experiment_gen2.portable import standalone

    source, raw, preview = manual_archive
    before = source.read_bytes()
    target = tmp_path / "unsupported-destination"

    def unsupported(staged, destination):
        assert staged.is_file() and destination == target
        raise OSError(errno.ENOTSUP, "filesystem has no create-only primitive")

    monkeypatch.setattr(standalone, "_create_only", unsupported)
    with pytest.raises(PortableArchiveError) as error:
        if operation == "import":
            import_standalone_archive(raw, target)
        else:
            export_full_archive(
                source, target,
                expected_branch_heads=preview["expected_branch_heads"],
                expected_archive_digest=preview["archive_digest"],
            )
    assert error.value.code == "publication_unsupported"
    assert not target.exists()
    assert not list(tmp_path.glob(".gen2-*"))
    assert source.read_bytes() == before


def test_import_refuses_a_sidecar_created_at_commit(tmp_path, manual_archive):
    source, raw, _ = manual_archive
    before = source.read_bytes()
    target = tmp_path / "imported.sqlite"
    sidecar = tmp_path / "imported.sqlite-wal"

    def create_sidecar(stage, _current, _total):
        if stage == "committing":
            sidecar.write_bytes(b"concurrent sidecar")

    with pytest.raises(PortableArchiveError) as error:
        import_standalone_archive(raw, target, progress=create_sidecar)
    assert error.value.code == "destination_exists"
    assert not target.exists()
    assert sidecar.read_bytes() == b"concurrent sidecar"
    assert source.read_bytes() == before


def test_directory_sync_failure_after_publication_leaves_verified_file(tmp_path, manual_archive, monkeypatch):
    from beta_engine.experiment_gen2.portable import standalone

    source, raw, preview = manual_archive
    before = source.read_bytes()
    target = tmp_path / "published.sqlite"
    sync = standalone.sync_path

    def fail_after_publication(path, *, directory=False):
        if directory and target.is_file():
            raise OSError(errno.EIO, "directory could not be synced")
        return sync(path, directory=directory)

    monkeypatch.setattr(standalone, "sync_path", fail_after_publication)
    with pytest.raises(PortableArchiveError) as error:
        import_standalone_archive(raw, target)
    assert error.value.code == "publication_sync_failed"
    with closing(L5Store(target, run_id=preview["run_id"])) as store:
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert source.read_bytes() == before


def test_v1_zip_directory_budget_applies_to_reader_and_writer(manual_archive, monkeypatch):
    from beta_engine.experiment_gen2.portable import archive_reader, container

    source, raw, _ = manual_archive
    monkeypatch.setattr(archive_reader, "MAX_ZIP_DIRECTORY_BYTES", 128)
    monkeypatch.setattr(container, "MAX_ZIP_DIRECTORY_BYTES", 128)
    for action, value in ((validate_archive_file, raw), (preview_full_export, source)):
        with pytest.raises(PortableArchiveError, match="ZIP directory") as error:
            action(value)
        assert error.value.code == "archive_too_large"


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


@pytest.mark.parametrize(
    "field,replacement",
    [("run_calendar", {}), ("package_provenance", {}), ("rng_contract", {}), ("blob_count", 10000)],
)
def test_import_preview_rejects_metadata_that_disagrees_with_saved_state(manual_archive, field, replacement):
    _, raw, preview = manual_archive
    assert validate_archive_file(raw) == preview
    rewritten = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as original, zipfile.ZipFile(rewritten, "w") as archive:
        for info in original.infolist():
            contents = original.read(info)
            if info.filename == "manifest.json":
                manifest = json.loads(contents)
                manifest[field] = replacement
                contents = json.dumps(manifest).encode()
            archive.writestr(info, contents)
    with pytest.raises(PortableArchiveError, match=field) as error:
        validate_archive_file(rewritten.getvalue())
    assert error.value.code == "invalid_manifest"


def test_disk_full_during_export_and_import_fails_closed_without_corrupting_target(tmp_path, monkeypatch):
    """Low free space fails closed without publishing partial files."""
    scenario = NativeScenario(name="Disk Guard Career", population=8, seed=802, year=2030, width=52, offset=1, seasons=2)
    career = scenario.create(tmp_path / "disk-src.sqlite")
    preview = preview_full_export(career.database)
    archive_path = tmp_path / "disk-ok.sqg2"
    export_full_archive(
        career.database,
        archive_path,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )

    Usage = shutil.disk_usage(tmp_path).__class__
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: Usage(total=10**9, used=10**9 - 1024, free=1024))
    with pytest.raises(PortableArchiveError) as exc_exp:
        export_full_archive(
            career.database,
            tmp_path / "no-space.sqg2",
            expected_branch_heads=preview["expected_branch_heads"],
            expected_archive_digest=preview["archive_digest"],
        )
    assert exc_exp.value.code == "storage_full"
    assert not (tmp_path / "no-space.sqg2").exists()

    with pytest.raises(PortableArchiveError) as exc_imp:
        import_standalone_archive(archive_path, tmp_path / "no-space.sqlite")
    assert exc_imp.value.code == "storage_full"
    assert not (tmp_path / "no-space.sqlite").exists()


def test_sqlite_write_limit_during_import_leaves_no_partial_file(tmp_path, manual_archive):
    pytest.importorskip("resource")
    _, raw, _ = manual_archive
    archive_path = tmp_path / "disk-ok.sqg2"
    archive_path.write_bytes(raw)
    target_db = tmp_path / "rlimit-target.sqlite"
    script = (
        "import resource, sys\n"
        "from pathlib import Path\n"
        "from beta_engine.experiment_gen2.portable_archive import import_standalone_archive, PortableArchiveError\n"
        "resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))\n"
        "try:\n"
        f"    import_standalone_archive(Path({str(archive_path)!r}), Path({str(target_db)!r}))\n"
        "except PortableArchiveError as exc:\n"
        "    print(exc.code)\n"
        "    sys.exit(0)\n"
        "sys.exit(2)\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], check=False, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert proc.stdout.strip() == "storage_full"
    assert not target_db.exists()


def test_manual_empty_career_and_cli_archive_roundtrip(tmp_path):
    """Manual/Empty Gen II runs (EMPTY_SCHEMA) and CLI export/validate/import roundtrip cleanly."""
    from beta_engine.experiment_gen2.native_empty import ManualRuntime

    src_root = tmp_path / "manual-src"
    dst_root = tmp_path / "manual-dst"
    src_reg = make_managed_registry(src_root)
    dst_reg = make_managed_registry(dst_root)
    src_svc = ManagedPortableArchiveService(src_reg, src_root)
    dst_svc = ManagedPortableArchiveService(dst_reg, dst_root)

    created = src_reg.create(command_id="create-manual-1", name="Empty Manual Career", package_key=None)
    src_opened = src_reg.open(created.run_id, created.branch_id)
    assert src_opened.run.package_key is None

    cli_archive = tmp_path / "manual-cli.sqg2"
    cli_prev = run_cli("export-archive", src_opened.path)
    assert cli_prev["preview_only"] is True
    cli_exp = run_cli("export-archive", src_opened.path, cli_archive, "--confirm-digest", cli_prev["archive_digest"])
    assert cli_exp["preview_only"] is False
    assert cli_exp["run_id"] == created.run_id
    assert cli_exp["payload_schema_version"] == "gen2.native_manual_run.v1"

    cli_val = run_cli("validate-archive", cli_archive)
    assert cli_val["archive_digest"] == cli_exp["archive_digest"]

    cli_db = tmp_path / "manual-cli-imported.sqlite"
    cli_imp = run_cli("import-archive", cli_archive, cli_db, "--confirm-digest", cli_exp["archive_digest"])
    assert cli_imp["run_id"] == created.run_id

    with closing(L5Store(cli_db, run_id=created.run_id)) as store:
        rt = ManualRuntime(store, created.run_id, created.branch_id)
        assert rt.head[0] == cli_exp["branches"][0]["head_revision_id"]

    exp_preview = src_svc.export_preview(created.run_id)
    exp_receipt, raw = src_svc.export_bytes(
        created.run_id,
        expected_branch_heads=exp_preview["expected_branch_heads"],
        expected_archive_digest=exp_preview["archive_digest"],
    )
    shutil.rmtree(src_root)

    imp_preview = dst_svc.import_preview(raw, mode="new", target_display_name="Empty Manual Career Imported")
    assert imp_preview["can_import"] is True

    confirmed = dst_svc.import_confirm(
        raw,
        command_id="manual-import-1",
        expected_preview_fingerprint=imp_preview["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Empty Manual Career Imported",
    )
    assert confirmed["profile_key"] == profiles.IMPORTED_MANUAL
    assert confirmed["display_name"] == "Empty Manual Career Imported"
    dst_opened = dst_reg.open(created.run_id, created.branch_id)
    with closing(L5Store(dst_opened.path, run_id=created.run_id)) as store:
        rt = ManualRuntime(store, created.run_id, created.branch_id)
        assert rt.head[0] == exp_receipt["branches"][0]["head_revision_id"]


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


def test_import_rejects_unknown_modes_before_reading_or_creating_files(tmp_path):
    root = tmp_path / "invalid-mode"
    service = ManagedPortableArchiveService(make_managed_registry(root), root)
    with pytest.raises(PortableArchiveError) as preview_error:
        service.import_preview(b"", mode="copy")
    assert preview_error.value.code == "invalid_import_mode"
    with pytest.raises(PortableArchiveError) as confirm_error:
        service.import_confirm(
            b"", mode="copy", explicit_confirmation=True,
            command_id="invalid", expected_preview_fingerprint="a" * 64,
        )
    assert confirm_error.value.code == "invalid_import_mode"
    target = tmp_path / "standalone" / "career.sqlite"
    with pytest.raises(PortableArchiveError) as standalone_error:
        import_standalone_archive(b"", target, mode="replace_existing")
    assert standalone_error.value.code == "invalid_import_mode"
    assert not target.parent.exists()


@pytest.mark.parametrize("confirmation", ["false", 1, None, False])
def test_direct_import_requires_boolean_true(tmp_path, confirmation):
    root = tmp_path / "confirmation"
    service = ManagedPortableArchiveService(make_managed_registry(root), root)
    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            b"", command_id="unconfirmed", expected_preview_fingerprint="b" * 64,
            explicit_confirmation=confirmation,
        )
    assert error.value.code == "confirmation_required"
    assert service.journal.get_by_command("unconfirmed") is None


@pytest.mark.parametrize("to_file", [False, True])
def test_export_rechecks_reviewed_metadata_even_when_heads_match(tmp_path, manual_archive, to_file):
    source, _, _ = manual_archive
    target = tmp_path / "metadata.sqg2" if to_file else None
    preview = preview_full_export(source, display_name="Reviewed name")
    assert preview["display_name"] == "Reviewed name"
    evidence = dict(expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=preview["archive_digest"])
    stages = []
    with pytest.raises(PortableArchiveError) as error:
        export_full_archive(
            source, target, display_name="Changed name", progress=lambda stage, i, n: stages.append(stage), **evidence,
        )
    assert error.value.code == "stale_export_preview"
    if preview["blob_count"]:
        assert "packaging" in stages
    assert "committing" not in stages
    assert target is None or not target.exists()
    assert not list(tmp_path.glob(".gen2-export-*"))
    receipt, raw = export_full_archive(source, target, display_name="Reviewed name", **evidence)
    assert receipt == preview
    assert (raw is None) == to_file
    assert validate_archive_file(target if to_file else raw) == preview


def test_managed_stream_and_memory_use_the_same_reviewed_source(tmp_path, manual_archive):
    _, raw, preview = manual_archive
    root = tmp_path / "source"
    service = ManagedPortableArchiveService(make_managed_registry(root), root)
    target = tmp_path / "streamed.sqg2"
    stages = []
    receipt = service.export_to_file(
        preview["run_id"], target,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
        progress=lambda stage, i, n: stages.append(stage),
    )
    assert stages[-1] == "committing"
    assert receipt == preview
    assert target.read_bytes() == raw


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


def _fail_archive_launch(monkeypatch, *faults):
    import threading

    from beta_engine.experiment_gen2.portable import jobs

    failures = iter(faults)
    launched = []

    def create(**kwargs):
        fault = next(failures, None)
        if fault == "constructor":
            raise RuntimeError("private constructor detail")
        thread = threading.Thread(**kwargs)
        if fault is None:
            return thread
        launch = thread.start

        def fail_start():
            if fault == "after_start":
                launch()
                launched.append(thread)
            raise RuntimeError("private launch detail")

        thread.start = fail_start
        return thread

    # Limit injection to the manager. Test coordination still uses real threads.
    monkeypatch.setattr(jobs, "threading", SimpleNamespace(
        Thread=create, Event=threading.Event, current_thread=threading.current_thread,
    ))
    return launched


@pytest.mark.parametrize("fault", ["constructor", "start", "after_start"])
def test_failed_archive_worker_is_terminal_before_return_and_releases_capacity(tmp_path, monkeypatch, fault):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1, max_queued=0)
    launched = _fail_archive_launch(monkeypatch, fault)
    calls = []
    completed = Event()

    def finalize():
        if manager._lock.acquire(timeout=2):
            manager._lock.release()
            calls.append("release")
        else:
            calls.append("lock held")
        raise OSError("private close detail")

    try:
        job = manager.start("export", lambda ctx: calls.append("ran"), on_finalize=finalize)
        for thread in launched:
            thread.join(timeout=5)
            assert not thread.is_alive()
        assert job["status"] == job["stage"] == "failed"
        assert job["error"]["code"] == "archive_failed"
        assert "private" not in job["error"]["message"]
        assert not job["cancellable"] and not job["commit_entered"]
        assert manager.get(job["job_id"]) == manager.cancel(job["job_id"]) == job
        assert not manager._threads and manager._active_count == 0
        assert not manager.active_workdirs()
        assert not list((tmp_path / ".archive-jobs").iterdir())
        fresh = manager.start("import_preview", lambda ctx: {"fresh": True}, on_finalize=completed.set)
        assert completed.wait(5)
        assert manager.get(fresh["job_id"])["result"] == {"fresh": True}
    finally:
        manager.close()
    assert calls == ["release"]
    assert not (tmp_path / ".archive-jobs").exists()


def test_queued_archive_launch_failures_do_not_strand_later_jobs_or_leases(tmp_path, monkeypatch):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1, max_queued=3)
    release, finished = Event(), Event()
    calls = []

    def hold(ctx):
        return {"released": release.wait(10)}

    def broken_finalizer():
        calls.append("first")
        raise OSError("failed upload close")

    try:
        first = manager.start("export", hold)
        worker = manager._threads[first["job_id"]]
        _fail_archive_launch(monkeypatch, "start", "constructor")
        a = manager.start("export", lambda ctx: calls.append("ran-a"), on_finalize=broken_finalizer)
        b = manager.start(
            "import_confirm", lambda ctx: calls.append("ran-b"), on_finalize=lambda: calls.append("second"),
        )
        c = manager.start("import_preview", lambda ctx: {"done": True}, on_finalize=finished.set)
        assert a["status"] == b["status"] == c["status"] == "queued"
        release.set()
        worker.join(timeout=5)
        assert not worker.is_alive() and finished.wait(5)
        for job in (a, b):
            failed = manager.get(job["job_id"])
            assert failed["status"] == "failed" and failed["error"]["code"] == "archive_failed"
            assert not failed["commit_entered"]
            assert not list((tmp_path / ".archive-jobs").glob(job["job_id"] + "-*"))
        assert manager.get(c["job_id"])["result"] == {"done": True}
    finally:
        release.set()
        manager.close()
    assert calls == ["first", "second"]
    assert not manager._threads and manager._active_count == 0
    assert not (tmp_path / ".archive-jobs").exists()


def test_shutdown_waits_for_failed_launch_finalization_outside_manager_lock(tmp_path, monkeypatch):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path)
    _fail_archive_launch(monkeypatch, "start")
    entered, finish, waiting = Event(), Event(), Event()
    releases = []

    def finalize():
        entered.set()
        releases.append(finish.wait(10))

    with ThreadPoolExecutor(max_workers=2) as workers:
        try:
            submit = workers.submit(manager.start, "export", lambda ctx: {}, on_finalize=finalize)
            assert entered.wait(5)
            assert not manager.active_workdirs()
            (_, done), = manager._dispatch_cleanup.values()
            wait = done.wait

            def observe_wait(timeout):
                waiting.set()
                return wait(timeout)

            monkeypatch.setattr(done, "wait", observe_wait)
            shutdown = workers.submit(manager.close, timeout=5)
            assert waiting.wait(3)
            assert not shutdown.done()
            finish.set()
            assert submit.result(timeout=5)["status"] == "failed"
            shutdown.result(timeout=5)
        finally:
            finish.set()
            manager.close()
    assert releases == [True] and not manager._dispatch_cleanup
    assert not (tmp_path / ".archive-jobs").exists()


@pytest.mark.parametrize("operation", ["cancel", "shutdown"])
def test_shutdown_waits_for_another_call_to_release_queued_upload(tmp_path, monkeypatch, operation):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1)
    finish_worker, entered, release_upload, waiting = Event(), Event(), Event(), Event()
    calls = []

    def hold_worker(_ctx):
        assert finish_worker.wait(10)
        return {}

    def finalize():
        entered.set()
        assert release_upload.wait(10)
        calls.append("released")

    real_wait = manager._wait_for_shutdown

    def observe_wait(threads, cleanups, timeout):
        if cleanups:
            waiting.set()
        real_wait(threads, cleanups, timeout)

    monkeypatch.setattr(manager, "_wait_for_shutdown", observe_wait)
    with ThreadPoolExecutor(max_workers=2) as workers:
        try:
            manager.start("export", hold_worker)
            queued = manager.start("import_preview", lambda _ctx: {}, on_finalize=finalize)
            assert queued["status"] == "queued"
            if operation == "cancel":
                first = workers.submit(manager.cancel, queued["job_id"])
            else:
                first = workers.submit(manager.close, timeout=5)
            assert entered.wait(5)
            finish_worker.set()
            second = workers.submit(manager.close, timeout=5)
            assert waiting.wait(3)
            assert not second.done()
            release_upload.set()
            first.result(timeout=5)
            second.result(timeout=5)
        finally:
            release_upload.set()
            finish_worker.set()
            manager.close()
    assert calls == ["released"]
    assert not (tmp_path / ".archive-jobs").exists()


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
