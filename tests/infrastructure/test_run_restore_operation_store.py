"""Real filesystem evidence for the private operation store.

The small bundle fixture tests layout/binding IO only. It is intentionally not
a semantic Run preparation; real archive/SQLite validation belongs to the API
integration tests and is never delegated to this operation record.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from beta_engine.infrastructure.db import run_restore_operation_io as operation_io
from beta_engine.infrastructure.db.run_restore_operation_records import (
    MAX_RECORD_BYTES, OPERATION_FILENAME, REQUEST_FILENAME, encode_record,
)
from beta_engine.infrastructure.db.run_restore_operation_store import (
    OperationHandle, OperationReview, OperationStoreError, ReadyOperation,
    RunRestoreOperationStore, operation_id_for,
)
from beta_engine.infrastructure.db.sqlite_safety_backup import BackupControl

pytestmark = pytest.mark.pr_critical
SOURCE = b"operation-store layout fixture; no semantic authority"
SOURCE_DIGEST = hashlib.sha256(SOURCE).hexdigest()
REVIEWED_AT = "2026-12-12 12:00:00"


@pytest.fixture
def store(tmp_path):
    return RunRestoreOperationStore(tmp_path / "operations")


def _reserve(store, nonce="prepare-1"):
    return store.reserve(nonce, SOURCE_DIGEST, "Run-A")


def _layout_only_bundle(handle):
    path = handle.bundle_path
    path.mkdir(mode=0o700)
    (path / "source.sqbranch").write_bytes(SOURCE)
    backup = path / "backup"
    backup.mkdir(mode=0o700)
    with sqlite3.connect(backup / "engine.db") as connection:
        connection.execute("CREATE TABLE evidence(value TEXT)")
        connection.execute("INSERT INTO evidence VALUES ('preserve me')")
    raw = encode_record({
        "schema_version": "run_restore_preparation.v1",
        "target_run_id": handle.target_run_id,
        "source": {"archive_digest": handle.source_archive_digest},
    })
    (path / "manifest.json").write_bytes(raw)
    return OperationReview(
        preparation_fingerprint=hashlib.sha256(raw).hexdigest(),
        reviewed_at=REVIEWED_AT, preview_fingerprint="a" * 64,
    )


def _ready(store):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    return handle, review, store.complete(handle, review)


def _tree(root):
    if not root.exists():
        return None
    return {
        str(path.relative_to(root)): (
            path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes(),
        )
        for path in root.rglob("*") if path.is_file()
    }


def _error_code(error, expected):
    assert error.value.code == expected
    return error.value


def test_read_and_bundle_path_never_create_the_root(store):
    operation_id = operation_id_for("missing")
    path = store.bundle_path(operation_id)
    assert path == store.root / operation_id / "preparation"
    assert not store.root.exists()
    with pytest.raises(OperationStoreError) as error:
        store.read(operation_id)
    assert _error_code(error, "operation_not_found").operation_id == operation_id
    assert not store.root.exists()


@pytest.mark.parametrize("nonce", ("", " ", "../outside", "a/b", "a\\b", "é", "x" * 129, None, 1, True))
def test_invalid_nonce_is_refused_before_any_directory(store, nonce):
    with pytest.raises(OperationStoreError) as error:
        store.reserve(nonce, SOURCE_DIGEST, "Run-A")
    _error_code(error, "invalid_prepare_request_id")
    assert not store.root.exists()


@pytest.mark.parametrize("operation_id", ("", "../outside", "A" * 64, "a" * 63, "a" * 65, None))
def test_nonopaque_operation_ids_never_become_paths(store, operation_id):
    with pytest.raises(OperationStoreError) as error:
        store.bundle_path(operation_id)
    _error_code(error, "invalid_operation_id")
    assert not store.root.exists()


def test_reservation_publishes_exact_binding_before_bundle_work(store):
    handle = _reserve(store)
    assert type(handle) is OperationHandle
    assert handle.operation_id == operation_id_for("prepare-1")
    assert handle.prepare_request_id == "prepare-1"
    assert handle.source_archive_digest == SOURCE_DIGEST
    assert handle.target_run_id == "Run-A"
    operation = store.root / handle.operation_id
    assert {path.name for path in operation.iterdir()} == {REQUEST_FILENAME}
    assert not handle.bundle_path.exists()
    request = json.loads((operation / REQUEST_FILENAME).read_bytes())
    assert request == handle.binding.to_dict()
    assert str(store.root) not in (operation / REQUEST_FILENAME).read_text()
    if os.name != "nt":
        assert operation.stat().st_mode & 0o777 == 0o700
        assert (operation / REQUEST_FILENAME).stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("changed", ("source", "target"))
@pytest.mark.parametrize("completed", (False, True))
def test_nonce_cannot_be_rebound_even_before_completion(store, changed, completed):
    handle = _reserve(store)
    if completed:
        store.complete(handle, _layout_only_bundle(handle))
    before = _tree(store.root)
    digest = "f" * 64 if changed == "source" else SOURCE_DIGEST
    target = "Run-B" if changed == "target" else "Run-A"
    with pytest.raises(OperationStoreError) as error:
        store.reserve("prepare-1", digest, target)
    refused = _error_code(error, "prepare_request_id_reused")
    assert refused.operation_id == handle.operation_id
    assert refused.published is True
    assert _tree(store.root) == before


def test_ready_retry_reopens_original_frozen_review_without_rewriting(store):
    handle, review, ready = _ready(store)
    before = _tree(store.root)
    restarted = RunRestoreOperationStore(store.root)
    actual = restarted.reserve("prepare-1", SOURCE_DIGEST, "Run-A")
    assert type(actual) is ReadyOperation
    assert actual.to_dict() == ready.to_dict()
    assert actual.reviewed_at == REVIEWED_AT
    assert actual.bundle_path == handle.bundle_path
    assert restarted.read(handle.operation_id).to_dict() == ready.to_dict()
    assert store.complete(handle, review).to_dict() == ready.to_dict()
    assert _tree(store.root) == before
    assert {path.name for path in handle.bundle_path.iterdir()} == {
        "source.sqbranch", "backup", "manifest.json",
    }
    detached = actual.to_dict()
    detached["review"]["reviewed_at"] = "changed"
    assert actual.reviewed_at == REVIEWED_AT
    with pytest.raises(FrozenInstanceError):
        actual.binding.target_run_id = "Run-B"


def test_completed_bundle_without_final_record_stays_incomplete_and_intact(store):
    handle = _reserve(store)
    _layout_only_bundle(handle)
    before = _tree(store.root)
    for operation in (
        lambda: RunRestoreOperationStore(store.root).reserve("prepare-1", SOURCE_DIGEST, "Run-A"),
        lambda: store.read(handle.operation_id),
    ):
        with pytest.raises(OperationStoreError) as error:
            operation()
        assert _error_code(error, "operation_incomplete").published is True
    assert _tree(store.root) == before
    assert (handle.bundle_path / "backup" / "engine.db").exists()


def test_empty_crash_reservation_is_not_silently_adopted(store):
    store.root.mkdir(mode=0o700)
    path = store.root / operation_id_for("prepare-1")
    path.mkdir(mode=0o700)
    with pytest.raises(OperationStoreError) as error:
        _reserve(store)
    assert _error_code(error, "operation_incomplete").published is False
    assert list(path.iterdir()) == []


@pytest.mark.parametrize("replacement", ("target", "preparation", "time"))
def test_final_record_cannot_be_replaced_by_another_review(store, replacement):
    handle, review, _ready_record = _ready(store)
    values = review.to_dict()
    if replacement == "time":
        values["reviewed_at"] = "2026-12-12 12:00:01"
    else:
        key = "preview_fingerprint" if replacement == "target" else "preparation_fingerprint"
        values[key] = "b" * 64
    before = _tree(store.root)
    with pytest.raises(OperationStoreError) as error:
        store.complete(handle, OperationReview(**values))
    _error_code(error, "operation_record_conflict")
    assert _tree(store.root) == before


@pytest.mark.parametrize("mutation", (
    {"unknown": "field"},
    {"state": "committed"},
    {"schema_version": "future.v9"},
    {"request": False},
    {"review": {"preparation_fingerprint": "a" * 64, "reviewed_at": False, "preview_fingerprint": "b" * 64}},
))
def test_unknown_or_coerced_record_fields_fail_closed(store, mutation):
    handle, _review, ready = _ready(store)
    path = store.root / handle.operation_id / OPERATION_FILENAME
    changed = ready.to_dict()
    changed.update(mutation)
    path.write_bytes(encode_record(changed))
    before = _tree(store.root)
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    _error_code(error, "operation_record_invalid")
    assert _tree(store.root) == before


@pytest.mark.parametrize("raw", (
    b'{"a":1,"a":2}', b'{"a":NaN}', b"not-json",
    b"[" * 1500 + b"0" + b"]" * 1500,
))
def test_corrupt_json_is_an_explicit_error_and_is_not_repaired(store, raw):
    handle, _review, _ready_record = _ready(store)
    path = store.root / handle.operation_id / OPERATION_FILENAME
    path.write_bytes(raw)
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    _error_code(error, "operation_record_invalid")
    assert path.read_bytes() == raw


def test_record_read_is_bounded_before_decoding(store):
    handle, _review, _ready_record = _ready(store)
    path = store.root / handle.operation_id / OPERATION_FILENAME
    raw = b" " * (MAX_RECORD_BYTES + 1)
    path.write_bytes(raw)
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    _error_code(error, "preparation_size_invalid")
    assert path.read_bytes() == raw


@pytest.mark.parametrize("entry", ("request.json", "operation.json", "preparation"))
def test_symlink_entry_is_never_followed_or_removed(store, tmp_path, entry):
    handle, _review, _ready_record = _ready(store)
    path = store.root / handle.operation_id / entry
    foreign = tmp_path / "preserved"
    path.rename(foreign)
    path.symlink_to(foreign, target_is_directory=entry == "preparation")
    before = _tree(foreign) if foreign.is_dir() else foreign.read_bytes()
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    assert error.value.code in {"unsafe_path", "unsafe_operation_path"}
    assert path.is_symlink()
    assert (_tree(foreign) if foreign.is_dir() else foreign.read_bytes()) == before


def test_hardlinked_control_record_is_not_a_private_server_record(store, tmp_path):
    handle, _review, _ready_record = _ready(store)
    path = store.root / handle.operation_id / REQUEST_FILENAME
    external = tmp_path / "external-request"
    os.link(path, external)
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    _error_code(error, "unsafe_operation_path")
    assert external.read_bytes() == path.read_bytes()


@pytest.mark.skipif(os.name == "nt", reason="POSIX no-overwrite publication leaves a hard-link stage until unlink")
def test_exact_publication_residue_is_readable_without_cleanup(store):
    handle, _review, ready = _ready(store)
    final = store.root / handle.operation_id / OPERATION_FILENAME
    stage = final.with_name("." + OPERATION_FILENAME + ".part")
    os.link(final, stage)
    before = _tree(store.root)
    assert store.read(handle.operation_id).to_dict() == ready.to_dict()
    assert _tree(store.root) == before


def test_foreign_operation_entry_is_preserved_and_refused(store):
    handle = _reserve(store)
    foreign = store.root / handle.operation_id / "foreign.txt"
    foreign.write_bytes(b"do not delete")
    with pytest.raises(OperationStoreError) as error:
        store.read(handle.operation_id)
    _error_code(error, "operation_store_changed")
    assert foreign.read_bytes() == b"do not delete"


def _fail_directory_sync(monkeypatch, predicate):
    actual = operation_io._fsync_directory

    def fsync(path):
        if predicate(Path(path)):
            raise OSError("injected directory fsync failure")
        return actual(path)

    monkeypatch.setattr(operation_io, "_fsync_directory", fsync)


def test_failed_unpublished_request_cleans_only_its_stage_and_can_retry(store, monkeypatch):
    op_path = store.root / operation_id_for("prepare-1")
    with monkeypatch.context() as patch:
        _fail_directory_sync(patch, lambda path: path == op_path and (path / ".request.json.part").exists())
        with pytest.raises(OperationStoreError) as error:
            _reserve(store)
        assert _error_code(error, "operation_write_failed").published is False
    assert not op_path.exists()
    assert type(_reserve(store)) is OperationHandle


def test_failed_final_stage_preserves_the_published_request_and_backup(store, monkeypatch):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    before = _tree(store.root)
    operation = store.root / handle.operation_id
    with monkeypatch.context() as patch:
        _fail_directory_sync(patch, lambda path: path == operation and (path / ".operation.json.part").exists())
        with pytest.raises(OperationStoreError) as error:
            store.complete(handle, review)
        assert _error_code(error, "operation_write_failed").published is False
    assert _tree(store.root) == before
    with pytest.raises(OperationStoreError) as error:
        _reserve(store)
    _error_code(error, "operation_incomplete")


@pytest.mark.parametrize("publication", ("request", "operation"))
def test_publish_succeeded_then_error_preserves_record_and_reports_uncertainty(store, monkeypatch, publication):
    handle = None
    review = None
    if publication == "operation":
        handle = _reserve(store)
        review = _layout_only_bundle(handle)
    actual = operation_io._publish_file

    def publish_then_fail(stage, target):
        actual(stage, target)
        raise OSError("injected after atomic publication")

    with monkeypatch.context() as patch:
        patch.setattr(operation_io, "_publish_file", publish_then_fail)
        with pytest.raises(OperationStoreError) as error:
            store.complete(handle, review) if handle else _reserve(store)
        assert _error_code(error, "operation_publication_uncertain").published is True
    operation_id = operation_id_for("prepare-1")
    if handle:
        ready = store.read(operation_id)
        assert ready.review == review
        assert ready.publication_directory_fsynced is None
    else:
        assert (store.root / operation_id / REQUEST_FILENAME).exists()
        with pytest.raises(OperationStoreError) as error:
            _reserve(store)
        _error_code(error, "operation_incomplete")


def test_postpublication_directory_fsync_failure_keeps_final_review_and_backup(store, monkeypatch):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    operation = store.root / handle.operation_id
    snapshot = (handle.bundle_path / "backup" / "engine.db").read_bytes()
    with monkeypatch.context() as patch:
        _fail_directory_sync(patch, lambda path: path == operation and (path / OPERATION_FILENAME).exists())
        with pytest.raises(OperationStoreError) as error:
            store.complete(handle, review)
        assert _error_code(error, "operation_publication_uncertain").published is True
    assert store.read(handle.operation_id).review == review
    assert (handle.bundle_path / "backup" / "engine.db").read_bytes() == snapshot


def test_foreign_publication_target_is_never_overwritten_or_claimed_as_ours(store, monkeypatch):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    actual = operation_io._publish_file

    def collide(stage, target):
        target.write_bytes(b"foreign final record")
        actual(stage, target)

    with monkeypatch.context() as patch:
        patch.setattr(operation_io, "_publish_file", collide)
        with pytest.raises(OperationStoreError) as error:
            store.complete(handle, review)
        assert _error_code(error, "destination_exists").published is False
    final = store.root / handle.operation_id / OPERATION_FILENAME
    assert final.read_bytes() == b"foreign final record"
    assert not final.with_name(".operation.json.part").exists()
    assert (handle.bundle_path / "backup" / "engine.db").exists()


def test_cancel_after_actual_staged_write_never_publishes_a_request(tmp_path, monkeypatch):
    cancelled = False
    store = RunRestoreOperationStore(
        tmp_path / "cancelled-operations", control=BackupControl(cancelled=lambda: cancelled),
    )
    actual = operation_io.write_new

    def write_then_cancel(*args):
        nonlocal cancelled
        result = actual(*args)
        cancelled = True
        return result

    monkeypatch.setattr(operation_io, "write_new", write_then_cancel)
    with pytest.raises(OperationStoreError) as error:
        _reserve(store)
    assert _error_code(error, "backup_cancelled").published is False
    assert not (store.root / operation_id_for("prepare-1")).exists()


def test_foreign_store_or_replaced_directory_cannot_use_an_old_handle(store, tmp_path):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    with pytest.raises(OperationStoreError) as error:
        RunRestoreOperationStore(tmp_path / "another").complete(handle, review)
    _error_code(error, "unsafe_operation_path")
    operation = store.root / handle.operation_id
    moved = store.root / "preserved-original"
    operation.rename(moved)
    operation.mkdir(mode=0o700)
    with pytest.raises(OperationStoreError) as error:
        store.complete(handle, review)
    _error_code(error, "source_changed")
    assert (moved / "preparation" / "backup" / "engine.db").exists()
    assert list(operation.iterdir()) == []


def _child(code, arguments):
    return subprocess.run(
        [sys.executable, "-c", code, *map(str, arguments)], capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}, timeout=20,
    )


def test_actual_process_exit_after_request_publication_preserves_incomplete_nonce(store):
    code = (
        "import os,sys; from pathlib import Path; "
        "from beta_engine.infrastructure.db.run_restore_operation_store import RunRestoreOperationStore; "
        "RunRestoreOperationStore(Path(sys.argv[1])).reserve('prepare-1',sys.argv[2],'Run-A'); os._exit(73)"
    )
    child = _child(code, (store.root, SOURCE_DIGEST))
    assert child.returncode == 73, child.stderr
    before = _tree(store.root)
    with pytest.raises(OperationStoreError) as error:
        _reserve(store)
    assert _error_code(error, "operation_incomplete").published is True
    assert _tree(store.root) == before


def test_new_process_reads_the_same_ready_record_and_original_time(store):
    handle, _review, ready = _ready(store)
    code = (
        "import json,sys; from pathlib import Path; "
        "from beta_engine.infrastructure.db.run_restore_operation_store import RunRestoreOperationStore; "
        "print(json.dumps(RunRestoreOperationStore(Path(sys.argv[1])).read(sys.argv[2]).to_dict(),sort_keys=True))"
    )
    child = _child(code, (store.root, handle.operation_id))
    assert child.returncode == 0, child.stderr
    assert json.loads(child.stdout) == ready.to_dict()


def test_foreign_entry_created_during_actual_publication_reports_uncertainty(store, monkeypatch):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    actual = operation_io._publish_file

    def publish_and_add_foreign(stage, target):
        actual(stage, target)
        (target.parent / "foreign.txt").write_bytes(b"retain this foreign file")

    monkeypatch.setattr(operation_io, "_publish_file", publish_and_add_foreign)
    with pytest.raises(OperationStoreError) as error:
        store.complete(handle, review)
    assert _error_code(error, "operation_publication_uncertain").published is True
    operation = store.root / handle.operation_id
    assert (operation / OPERATION_FILENAME).exists()
    assert (operation / "foreign.txt").read_bytes() == b"retain this foreign file"
    assert (handle.bundle_path / "backup" / "engine.db").exists()


def test_final_record_replaced_during_directory_sync_is_not_advertised_ready(store, tmp_path, monkeypatch):
    handle = _reserve(store)
    review = _layout_only_bundle(handle)
    foreign = tmp_path / "foreign-final"
    foreign.write_bytes(b"new foreign inode")
    final = store.root / handle.operation_id / OPERATION_FILENAME
    actual = operation_io._fsync_directory

    def sync_then_replace(path):
        result = actual(path)
        if Path(path) == final.parent and final.exists() and foreign.exists():
            os.replace(foreign, final)
        return result

    monkeypatch.setattr(operation_io, "_fsync_directory", sync_then_replace)
    with pytest.raises(OperationStoreError) as error:
        store.complete(handle, review)
    assert _error_code(error, "operation_publication_uncertain").published is True
    assert final.read_bytes() == b"new foreign inode"
    assert (handle.bundle_path / "backup" / "engine.db").exists()


def test_corrupt_bound_manifest_returns_typed_store_error_and_preserves_backup(store):
    handle = _reserve(store)
    _layout_only_bundle(handle)
    raw = b"invalid manifest JSON"
    (handle.bundle_path / "manifest.json").write_bytes(raw)
    review = OperationReview(hashlib.sha256(raw).hexdigest(), REVIEWED_AT, "a" * 64)
    before = _tree(store.root)
    with pytest.raises(OperationStoreError) as error:
        store.complete(handle, review)
    refused = _error_code(error, "operation_record_invalid")
    assert refused.operation_id == handle.operation_id
    assert _tree(store.root) == before
