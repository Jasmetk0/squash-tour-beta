"""Disk-space guard and Manual/Empty CLI roundtrip tests for Gen II Portable Archives."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import zipfile
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.l5store import L5Store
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
