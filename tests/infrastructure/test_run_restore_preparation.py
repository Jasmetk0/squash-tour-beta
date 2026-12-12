"""Preparation trust/publication faults on a real empty-Run SQLite fixture.

The separate API integration owns real HTTP, both Saved storage formats and
cold application reopen. This module does not run a match or fabricate Saved
authority; injected failures surround the actual production archive/SQLite work.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import FrozenInstanceError, replace

import pytest

from beta_engine.application import run_restore_preparation_service as preparation
from beta_engine.application.run_branch_archive_service import RunBranchArchiveService
from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.domain.run_branch_archive import ArchiveError, MAX_ARCHIVE_BYTES, digest, encode
from beta_engine.infrastructure.db import run_restore_preparation_manifest as manifest
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_session_factory, create_sqlite_engine
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
from beta_engine.infrastructure.db.sqlite_safety_backup import BackupControl


pytestmark = pytest.mark.pr_critical


def _export(service, run, *, full_run):
    options = {
        "run_id": run.run_id, "branch_id": run.official_branch_id,
        "full_run": full_run,
    }
    preview = service.export_preview(**options)
    return service.export(
        **options,
        expected_head_revision_id=preview["selected_head_revision_id"],
        expected_archive_digest=preview["archive_digest"],
    )


@pytest.fixture(scope="module")
def archive_source(tmp_path_factory):
    path = tmp_path_factory.mktemp("preparation-source") / "source.db"
    engine = create_sqlite_engine(DatabaseSettings(
        url=f"sqlite:///{path}", new_run_saved_storage="v1",
    ))
    try:
        repository = SimulationPersistenceRepository(
            engine=engine, session_factory=create_session_factory(engine),
        )
        repository.bootstrap_schema()
        run = RunContainerCreationService(
            repository, lambda kind: "preparation-" + kind,
        ).create_empty_run(display_name="Preparation source")
        service = RunBranchArchiveService(repository)
        return {
            "database": path, "run_id": run.run_id,
            "full": _export(service, run, full_run=True),
            "partial": _export(service, run, full_run=False),
        }
    finally:
        engine.dispose()


@pytest.fixture
def prepare_request(archive_source):
    return preparation.PrepareRunRestoreRequest(archive_source["full"], archive_source["run_id"])


@pytest.fixture
def target(archive_source, tmp_path):
    path = tmp_path / "target.db"
    shutil.copyfile(archive_source["database"], path)
    return path


@pytest.fixture(scope="module")
def reviewed_bundle(archive_source, tmp_path_factory):
    directory = tmp_path_factory.mktemp("preparation-review") / "operation"
    request = preparation.PrepareRunRestoreRequest(archive_source["full"], archive_source["run_id"])
    report = preparation.prepare_run_restore(request, archive_source["database"], directory)
    return directory, report


@pytest.fixture
def bundle(reviewed_bundle, tmp_path):
    directory, report = reviewed_bundle
    copy = tmp_path / "portable-operation"
    shutil.copytree(directory, copy)
    return copy, report


def _load(bundle):
    directory, report = bundle
    return preparation.load_run_restore_preparation(directory, expected_fingerprint=report.fingerprint)


def _files(directory):
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*") if path.is_file()
    }


def _write_manifest(directory, data):
    raw = encode(data)
    (directory / manifest.MANIFEST_FILENAME).write_bytes(raw)
    return digest(raw)


def _edit_manifest(bundle, mutation):
    directory, report = bundle
    keys, value = mutation
    data = report.to_dict()
    owner = data
    for key in keys[:-1]:
        owner = owner[key]
    owner[keys[-1]] = value
    return _write_manifest(directory, data)


def test_returned_manifest_is_immutable_and_readonly_load_is_exact(bundle, archive_source):
    directory, report = bundle
    data = report.to_dict()
    assert data["preparation_status"] == "prepared"
    assert data["target_inventory"]["coverage_complete"] is True
    assert data["can_replace"] is False
    assert data["selective_run_rollback"] is False
    assert (directory / manifest.SOURCE_FILENAME).read_bytes() == archive_source["full"]
    assert report.fingerprint == digest(report.manifest_bytes)
    assert type(report.publication_directory_fsynced) is bool
    data["target_inventory"]["tables"].clear()
    assert report.to_dict()["target_inventory"]["tables"]
    with pytest.raises(FrozenInstanceError):
        report.manifest_bytes = b"changed"
    before = _files(directory)
    reopened = _load(bundle)
    assert reopened.to_dict() == report.to_dict()
    assert reopened.fingerprint == report.fingerprint
    assert reopened.snapshot_descriptor == report.snapshot_descriptor
    assert reopened.publication_directory_fsynced is None
    assert _files(directory) == before


@pytest.mark.parametrize(
    "case",
    [
        ("partial", "preparation-run", "source_scope_unsupported"),
        ("full", "foreign-run", "source_run_mismatch"),
    ],
)
def test_source_scope_and_identity_fail_before_target_capture(archive_source, tmp_path, case):
    source_key, target_id, code = case
    request = preparation.PrepareRunRestoreRequest(archive_source[source_key], target_id)
    destination = tmp_path / "operation"
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(request, tmp_path / "missing-target.db", destination)
    assert error.value.code == code
    assert error.value.published is False
    assert list(tmp_path.iterdir()) == []


def test_invalid_archive_cannot_create_a_preparation(target, tmp_path):
    request = preparation.PrepareRunRestoreRequest(b"not an archive", "preparation-run")
    before = target.read_bytes()
    with pytest.raises(ArchiveError):
        preparation.prepare_run_restore(request, target, tmp_path / "operation")
    assert target.read_bytes() == before
    assert not (tmp_path / "operation").exists()


def test_existing_foreign_operation_directory_is_preserved(prepare_request, target, tmp_path):
    directory = tmp_path / "operation"
    directory.mkdir()
    foreign = directory / "foreign.txt"
    foreign.write_bytes(b"belongs to somebody else")
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, directory)
    assert error.value.code == "destination_exists"
    assert error.value.published is False
    assert _files(directory) == {"foreign.txt": b"belongs to somebody else"}


def test_missing_target_run_does_not_publish(prepare_request, tmp_path):
    path = tmp_path / "unrelated.db"
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE unrelated (value TEXT)")
        connection.commit()
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, path, tmp_path / "operation")
    assert error.value.code == "target_missing"
    assert error.value.published is False
    assert not (tmp_path / "operation").exists()


def test_unknown_target_schema_is_persisted_as_blocked(prepare_request, target, tmp_path):
    with closing(sqlite3.connect(target)) as connection:
        connection.execute("CREATE TABLE preparation_extension (value BLOB)")
        connection.execute("INSERT INTO preparation_extension VALUES (?)", (b"unmapped",))
        connection.commit()
    directory = tmp_path / "operation"
    report = preparation.prepare_run_restore(prepare_request, target, directory)
    data = report.to_dict()
    assert data["preparation_status"] == "blocked"
    assert data["target_inventory"]["coverage_complete"] is False
    assert any(item["table"] == "preparation_extension" for item in data["target_inventory"]["blockers"])
    assert data["can_replace"] is False
    assert data["selective_run_rollback"] is False
    assert _load((directory, report)).to_dict() == data


def test_wrong_external_pin_rejects_an_unchanged_bundle(bundle):
    directory, _ = bundle
    before = _files(directory)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.load_run_restore_preparation(directory, expected_fingerprint="0" * 64)
    assert error.value.code == "preparation_mismatch"
    assert _files(directory) == before


def test_modified_manifest_cannot_reuse_the_original_pin(bundle):
    directory, report = bundle
    changed = report.to_dict()
    changed["can_replace"] = True
    _write_manifest(directory, changed)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        _load(bundle)
    assert error.value.code == "preparation_mismatch"


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        ((("can_replace",), 0), "manifest_invalid"),
        ((("can_replace",), True), "manifest_invalid"),
        ((("target_inventory", "coverage_complete"), 1), "inventory_mismatch"),
        ((("target_inventory_fingerprint",), "0" * 64), "manifest_invalid"),
        ((("backup", "descriptor", "sha256"), "0" * 64), "snapshot_mismatch"),
        ((("source", "archive_size_bytes"), 1.0), "manifest_invalid"),
        ((("source", "file"), "../../foreign-source"), "manifest_invalid"),
        ((("backup", "file"), "../../foreign-database"), "manifest_invalid"),
        ((("unexpected",), None), "manifest_invalid"),
    ],
)
def test_a_new_pin_cannot_make_asserted_manifest_facts_true(bundle, mutation, code):
    directory, _ = bundle
    pin = _edit_manifest(bundle, mutation)
    before = _files(directory)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.load_run_restore_preparation(directory, expected_fingerprint=pin)
    assert error.value.code == code
    assert error.value.published is False
    assert _files(directory) == before


@pytest.mark.parametrize("raw", [b'{"repeated":1,"repeated":1}', b'{"value":NaN}', b"[]"])
def test_manifest_json_rejects_duplicates_nonfinite_and_nonobject_values(bundle, raw):
    directory, _ = bundle
    (directory / manifest.MANIFEST_FILENAME).write_bytes(raw)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.load_run_restore_preparation(directory, expected_fingerprint=digest(raw))
    assert error.value.code == "manifest_invalid"


def test_bound_archive_bytes_are_rechecked_before_parsing(bundle):
    directory, _ = bundle
    source = directory / manifest.SOURCE_FILENAME
    source.write_bytes(source.read_bytes() + b"extra")
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        _load(bundle)
    assert error.value.code == "source_archive_mismatch"


def test_independent_restore_rejects_modified_but_valid_sqlite(bundle):
    directory, _ = bundle
    path = directory / manifest.BACKUP_DIRECTORY / "engine.db"
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA user_version=127")
        assert connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        _load(bundle)
    assert error.value.code == "snapshot_mismatch"


@pytest.mark.parametrize("fault", ["stage_only", "foreign_entry", "different_stage"])
def test_only_a_complete_bundle_and_identical_optional_stage_are_accepted(bundle, fault):
    directory, report = bundle
    final = directory / manifest.MANIFEST_FILENAME
    mutations = {
        "stage_only": lambda: final.rename(directory / ".manifest.json.part"),
        "foreign_entry": lambda: (directory / "foreign").write_bytes(b"keep"),
        "different_stage": lambda: (directory / ".manifest.json.part").write_bytes(b"different"),
    }
    mutations[fault]()
    before = _files(directory)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.load_run_restore_preparation(directory, expected_fingerprint=report.fingerprint)
    assert error.value.code == "manifest_invalid"
    assert _files(directory) == before


def test_local_restore_durability_does_not_rewrite_the_original_manifest(bundle, monkeypatch):
    restore = preparation.restore_sqlite_safety_backup

    def different_local_durability(*args, **kwargs):
        result = restore(*args, **kwargs)
        return replace(result, directory_fsynced=not result.directory_fsynced)

    monkeypatch.setattr(preparation, "restore_sqlite_safety_backup", different_local_durability)
    reopened = _load(bundle)
    assert reopened.manifest_bytes == bundle[1].manifest_bytes
    assert reopened.snapshot_descriptor == bundle[1].snapshot_descriptor


def test_cancellation_after_independent_inventory_cleans_only_unpublished_owned_files(prepare_request, target, tmp_path, monkeypatch):
    cancelled = []
    original = preparation._manifest_body

    def cancel_after_inventory(*args):
        body = original(*args)
        cancelled.append(True)
        return body

    monkeypatch.setattr(preparation, "_manifest_body", cancel_after_inventory)
    control = BackupControl(cancelled=lambda: bool(cancelled))
    before = target.read_bytes()
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, tmp_path / "operation", control=control)
    assert error.value.code == "backup_cancelled"
    assert error.value.published is False
    assert target.read_bytes() == before
    assert not (tmp_path / "operation").exists()


@pytest.mark.parametrize("foreign_entry", [False, True])
def test_prepublication_failure_preserves_foreign_entries(prepare_request, target, monkeypatch, foreign_entry):
    directory = target.parent / "operation"

    def fail_before_publication(path):
        assert path == directory
        if foreign_entry:
            (path / "foreign").write_bytes(b"preserve me")
        raise OSError("injected directory fsync failure")

    monkeypatch.setattr(manifest, "_fsync_directory", fail_before_publication)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, directory)
    assert error.value.code == "write_failed"
    assert error.value.published is False
    if foreign_entry:
        assert _files(directory) == {"foreign": b"preserve me"}
    else:
        assert not directory.exists()


def test_cleanup_does_not_delete_a_replaced_stage_inode(prepare_request, target, tmp_path, monkeypatch):
    directory = tmp_path / "operation"

    def replace_owned_stage(path):
        stage = path / ".manifest.json.part"
        stage.rename(tmp_path / "held-original-stage")
        stage.write_bytes(b"foreign replacement")
        raise OSError("injected stage replacement")

    monkeypatch.setattr(manifest, "_fsync_directory", replace_owned_stage)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, directory)
    assert error.value.code == "write_failed"
    assert error.value.published is False
    assert _files(directory) == {".manifest.json.part": b"foreign replacement"}


def test_rename_publication_succeeds_when_the_stage_name_disappears(prepare_request, target, tmp_path, monkeypatch):
    # Exercise the actual rename strategy on this platform; this is not a claim
    # that the test suite ran on Windows.
    monkeypatch.setattr(manifest, "_publish_file", os.rename)
    directory = tmp_path / "operation"
    report = preparation.prepare_run_restore(prepare_request, target, directory)
    assert not (directory / ".manifest.json.part").exists()
    assert _load((directory, report)).fingerprint == report.fingerprint


def test_link_then_raise_preserves_pinned_portable_readonly_recovery(prepare_request, target, tmp_path, monkeypatch):
    directory, externally_pinned = tmp_path / "operation", []

    def link_then_raise(stage, final):
        # The test witness records the candidate before publication, not a
        # self-hash trusted after an editable bundle has been reopened.
        externally_pinned.append(digest(stage.read_bytes()))
        os.link(stage, final)
        raise OSError("injected failure after the actual hardlink")

    monkeypatch.setattr(manifest, "_publish_file", link_then_raise)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, directory)
    assert error.value.code == "publication_uncertain"
    assert error.value.published is True
    assert (directory / manifest.MANIFEST_FILENAME).read_bytes() == (directory / ".manifest.json.part").read_bytes()
    portable = tmp_path / "transported"
    shutil.copytree(directory, portable)  # Deliberately breaks hardlink identity.
    shutil.rmtree(directory)
    target.unlink()
    before = _files(portable)
    restored = preparation.load_run_restore_preparation(portable, expected_fingerprint=externally_pinned[0])
    assert restored.fingerprint == externally_pinned[0]
    assert restored.to_dict()["can_replace"] is False
    assert _files(portable) == before


@pytest.mark.parametrize(
    ("filename", "limit"),
    [
        (manifest.MANIFEST_FILENAME, manifest.MAX_MANIFEST_BYTES),
        (manifest.SOURCE_FILENAME, MAX_ARCHIVE_BYTES),
    ],
)
def test_oversized_input_is_refused_before_read_allocation(bundle, monkeypatch, filename, limit):
    directory, _ = bundle
    with (directory / filename).open("wb") as handle:
        handle.truncate(limit + 1)
    original = manifest._read_chunks

    def bounded_reader(handle, budget, maximum):
        assert os.fstat(handle.fileno()).st_size <= maximum
        return original(handle, budget, maximum)

    monkeypatch.setattr(manifest, "_read_chunks", bounded_reader)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        _load(bundle)
    assert error.value.code == "preparation_size_invalid"


def test_manifest_size_limit_also_applies_before_publication(prepare_request, target, tmp_path, monkeypatch):
    monkeypatch.setattr(manifest, "MAX_MANIFEST_BYTES", 1)
    with pytest.raises(preparation.RunRestorePreparationError) as error:
        preparation.prepare_run_restore(prepare_request, target, tmp_path / "operation")
    assert error.value.code == "preparation_size_invalid"
    assert error.value.published is False
    assert not (tmp_path / "operation").exists()
