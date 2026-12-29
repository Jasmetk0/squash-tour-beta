"""End-to-end 9-step Managed Admin HTTP & Viewer acceptance for Gen II Portable Careers."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, serve_managed
from tests.support.gen2_portable_support import (
    download_url_http,
    file_sha256,
    upload_archive_http,
)
from tools.gen2_managed_auto_runner import command_for, position, select

pytestmark = pytest.mark.pr_critical


def _advance_and_save_http(client, branch_url: str, *, seed: int = 231) -> dict[str, Any]:
    inspected = call(client, "GET", branch_url, 200)
    snap = inspected.headers["X-Gen2-Managed-Snapshot"]
    view = inspected.json()
    ordinal, last_week, _ = position(view)
    choice = select(view, ordinal=ordinal, last_week=last_week, confirm_results=True)
    cmd = command_for(view, choice, seed, ordinal)
    preview = call(client, "POST", branch_url + "/preview", 200, data=cmd, snapshot=snap)
    call(
        client,
        "POST",
        branch_url + "/execute",
        201,
        data={
            "command": cmd,
            "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=preview.headers["X-Gen2-Managed-Snapshot"],
    )
    after_exec = call(client, "GET", branch_url, 200)
    return call(
        client,
        "POST",
        branch_url + "/save",
        201,
        data=save_request(after_exec.json()),
        snapshot=after_exec.headers["X-Gen2-Managed-Snapshot"],
    ).json()


def _poll_job(client, job_id: str, timeout: float = 60.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = call(client, "GET", f"/admin/gen2/archives/jobs/{job_id}", 200).json()
        if snap["status"] in ("completed", "failed", "cancelled"):
            return snap
        time.sleep(0.05)
    raise AssertionError(f"Archive job {job_id} did not finish within {timeout}s")


def _create_managed_tour(client, name: str, command_id: str) -> dict[str, Any]:
    profile_id = "synthetic-w52-entry-portfolio-v1"
    prev = call(client, "POST", "/admin/gen2/runs/preview", 200, data={"display_name": name, "profile_id": profile_id}).json()
    return call(
        client,
        "POST",
        "/admin/gen2/runs/confirm",
        201,
        data={
            "display_name": name,
            "profile_id": profile_id,
            "preview_fingerprint": prev["preview_fingerprint"],
            "command_id": command_id,
        },
    ).json()


def _export_via_job_and_download(client, run_id: str) -> tuple[dict[str, Any], bytes]:
    preview = call(
        client,
        "POST",
        "/admin/gen2/archives/export/preview",
        200,
        data={"run_id": run_id, "mode": "full_run"},
    ).json()
    started = call(
        client,
        "POST",
        "/admin/gen2/archives/jobs/export",
        202,
        data={
            "run_id": run_id,
            "mode": "full_run",
            "expected_branch_heads": preview["expected_branch_heads"],
            "expected_archive_digest": preview["archive_digest"],
        },
    ).json()
    done = _poll_job(client, started["job_id"])
    assert done["status"] == "completed", done
    assert done["download_ready"] is True
    raw = download_url_http(client, f"/admin/gen2/archives/jobs/{started['job_id']}/download")
    assert len(raw) == preview["archive_size_bytes"]
    return preview, raw


class _ImportTarget(NamedTuple):
    mode: str
    command_id: str
    target_display_name: str


def _import_via_job(client, raw: bytes, target: _ImportTarget) -> dict[str, Any]:
    mode, command_id, target_display_name = target
    _, prev = upload_archive_http(
        client,
        "/admin/gen2/archives/import/preview",
        raw,
        200,
        query={"mode": mode, "target_display_name": target_display_name},
    )
    assert prev["can_import"] is True, prev
    _, started = upload_archive_http(
        client,
        "/admin/gen2/archives/jobs/import/confirm",
        raw,
        202,
        query={
            "command_id": command_id,
            "expected_preview_fingerprint": prev["preview_fingerprint"],
            "explicit_confirmation": "true",
            "mode": mode,
            "target_display_name": target_display_name,
        },
    )
    done = _poll_job(client, started["job_id"])
    assert done["status"] == "completed", done
    return done["result"]


def _fork_via_admin(client, base: str, fork_name: str, command_id: str) -> dict[str, Any]:
    inspected = call(client, "GET", base, 200)
    snap = inspected.headers["X-Gen2-Managed-Snapshot"]
    view = inspected.json()
    fork_cmd = {
        "command_id": command_id,
        "target_revision_id": view["saved_head_revision_id"],
        "display_name": fork_name,
    }
    prev = call(client, "POST", f"{base}/fork/preview", 200, data=fork_cmd, snapshot=snap)
    return call(
        client,
        "POST",
        f"{base}/fork/execute",
        201,
        data={
            "command": fork_cmd,
            "expected_preview_fingerprint": prev.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=prev.headers["X-Gen2-Managed-Snapshot"],
    ).json()


class _SourceArchives(NamedTuple):
    run_id: str
    branch_id: str
    head: str
    first: bytes
    second: bytes


class _Reexports(NamedTuple):
    fork_id: str
    head: str
    player_count: int
    original: bytes
    copy_archive: bytes


def test_full_nine_step_managed_admin_and_viewer_acceptance(tmp_path: Path):
    """Execute the complete 9-step operator lifecycle across separate installations and restarts."""
    src_root = tmp_path / "install-source"
    dst_root = tmp_path / "install-target"
    re_root = tmp_path / "install-reimport"

    source = _prepare_archives(src_root)
    copy_run_id = _import_copy_and_replace(dst_root, source)
    exported = _restart_and_reexport(dst_root, source, copy_run_id)
    _check_reimport(re_root, source, copy_run_id, exported)


def _prepare_archives(src_root: Path) -> _SourceArchives:
    # Steps 1 & 2: Open career in source installation, advance + Save, Export & download archive v1.
    with serve_managed(src_root) as (src_client, _origin, _):
        created = _create_managed_tour(src_client, "Acceptance Tour", "acc-create-1")
        orig_run_id = created["run_id"]
        orig_branch = created["branch_id"]
        src_base = f"/admin/gen2/runs/{orig_run_id}/branches/{orig_branch}/calendar-tour"
        _advance_and_save_http(src_client, src_base)
        _prev_v1, archive_v1 = _export_via_job_and_download(src_client, orig_run_id)

        # Advance source further + Save and export archive v2 for Step 5 (Replace Existing).
        v2_saved = _advance_and_save_http(src_client, src_base)
        v2_head = v2_saved["saved_revision"]["revision_id"]
        _prev_v2, archive_v2 = _export_via_job_and_download(src_client, orig_run_id)
    return _SourceArchives(orig_run_id, orig_branch, v2_head, archive_v1, archive_v2)


def _import_copy_and_replace(dst_root: Path, source: _SourceArchives) -> str:
    orig_run_id, archive_v1, archive_v2 = source.run_id, source.first, source.second
    # Steps 3, 4 & 5: Import into separate installation -> Independent Copy -> Backup & Replace Existing.
    with serve_managed(dst_root) as (dst_client, _origin, _):
        # Verify clear, safe error message on invalid/corrupt archive upload (no internal path leak!).
        err_status, err_body = upload_archive_http(
            dst_client, "/admin/gen2/archives/import/preview", b"not-a-valid-zip", 409
        )
        assert err_status == 409
        assert err_body["detail"]["code"] == "corrupt_archive"
        assert str(dst_root) not in str(err_body)

        # Step 3: Fresh import into separate empty installation.
        imp_v1 = _import_via_job(
            dst_client, archive_v1, _ImportTarget("new", "acc-imp-v1", "Acceptance Tour"),
        )
        assert imp_v1["run_id"] == orig_run_id

        # Step 4: Independent Copy (same archive -> distinct local run_id, immutable sporting_run_id).
        copy_rec = _import_via_job(
            dst_client, archive_v1, _ImportTarget("independent_copy", "acc-copy-v1", "Acceptance Tour (Copy)"),
        )
        copy_run_id = copy_rec["run_id"]
        assert copy_run_id != orig_run_id
        assert copy_rec["sporting_run_id"] == orig_run_id
        assert copy_rec["independent_copy_provenance"]["schema_version"] == "gen2_l5_independent_copy.v1"

        # Step 5: Backup & Replace Existing with archive v2.
        assert len(list((dst_root / "runs").glob("*/career.sqlite"))) == 2
        rep_rec = _import_via_job(
            dst_client, archive_v2, _ImportTarget("replace_existing", "acc-replace-v2", "Acceptance Tour"),
        )
        backup = rep_rec["safety_backup"]
        assert backup is not None
        backup_db = dst_root / "backups" / backup["backup_id"] / "career.sqlite"
        assert backup_db.is_file()
        assert file_sha256(backup_db) == backup["database_sha256"]
        assert inspect_l5_storage(backup_db, integrity="full", verify_blobs=True, run_id=orig_run_id)["integrity"]["ok"]
    return copy_run_id


def _restart_and_reexport(dst_root: Path, source: _SourceArchives, copy_run_id: str) -> _Reexports:
    orig_run_id, orig_branch, v2_head = source.run_id, source.branch_id, source.head
    # Step 6: Cold app restart -> automatic startup recovery -> Steps 7, 8 & 9!
    with serve_managed(dst_root) as (dst_restarted, _origin, _):
        listed = call(dst_restarted, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert {r["run_id"] for r in listed} == {orig_run_id, copy_run_id}

        # Step 7: Continue simulation, Save & Fork on the replaced career!
        dst_base = f"/admin/gen2/runs/{orig_run_id}/branches/{orig_branch}/calendar-tour"
        assert call(dst_restarted, "GET", dst_base, 200).json()["saved_head_revision_id"] == v2_head
        after_step7 = _advance_and_save_http(dst_restarted, dst_base)
        post_restart_head = after_step7["saved_revision"]["revision_id"]
        forked = _fork_via_admin(dst_restarted, dst_base, "Post-Restart Branch", "acc-fork-1")
        fork_branch_id = forked["branch_id"]

        br_list = call(dst_restarted, "GET", f"/admin/gen2/runs/{orig_run_id}/branches", 200).json()["branches"]
        assert {b["branch_id"] for b in br_list} == {orig_branch, fork_branch_id}

        # Step 8: Verify history via Viewer on BOTH replaced career AND Independent Copy!
        v_orig = call(dst_restarted, "GET", f"/viewer/gen2/runs/{orig_run_id}/players", 200).json()
        assert v_orig["run_id"] == orig_run_id and v_orig["total_rows"] == 72 and len(v_orig["rows"]) == 30
        v_rank = call(dst_restarted, "GET", f"/viewer/gen2/runs/{orig_run_id}/ranking", 200).json()
        assert v_rank["run_id"] == orig_run_id and v_rank["revision_id"] == post_restart_head
        v_copy = call(dst_restarted, "GET", f"/viewer/gen2/runs/{copy_run_id}/players", 200).json()
        assert v_copy["run_id"] == copy_run_id
        assert v_copy["sporting_run_id"] == orig_run_id
        assert v_copy["total_rows"] == v_orig["total_rows"]

        # Step 9a: Re-export the evolved 2-branch career AND the Independent Copy!
        re_prev, re_archive = _export_via_job_and_download(dst_restarted, orig_run_id)
        assert len(re_prev["branches"]) == 2
        copy_prev, copy_archive = _export_via_job_and_download(dst_restarted, copy_run_id)
        assert copy_prev["sporting_run_id"] == orig_run_id
    return _Reexports(fork_branch_id, post_restart_head, v_orig["total_rows"], re_archive, copy_archive)


def _check_reimport(re_root: Path, source: _SourceArchives, copy_run_id: str, exported: _Reexports):
    orig_run_id, orig_branch = source.run_id, source.branch_id
    fork_branch_id, post_restart_head, player_count, re_archive, copy_archive = exported
    # Step 9b: Re-import both archives into a clean 3rd installation & verify Viewer + Admin parity!
    with serve_managed(re_root) as (re_client, _origin, _):
        re_imp = _import_via_job(
            re_client, re_archive, _ImportTarget("new", "acc-reimp-1", "Reimported Tour"),
        )
        assert set(re_imp["restored_branch_ids"]) == {orig_branch, fork_branch_id}
        re_copy = _import_via_job(
            re_client, copy_archive, _ImportTarget("new", "acc-reimp-copy", "Reimported Copy"),
        )
        assert re_copy["run_id"] == copy_run_id
        assert re_copy["sporting_run_id"] == orig_run_id
        re_view = call(
            re_client, "GET", f"/admin/gen2/runs/{orig_run_id}/branches/{orig_branch}/calendar-tour", 200
        ).json()
        assert re_view["saved_head_revision_id"] == post_restart_head
        re_viewer = call(re_client, "GET", f"/viewer/gen2/runs/{orig_run_id}/players", 200).json()
        assert re_viewer["total_rows"] == player_count
        assert re_viewer["revision_id"] == post_restart_head
