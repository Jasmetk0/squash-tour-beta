"""Transactional crash recovery, deterministic fault-injection, and concurrency safety tests for Gen II Portable Careers."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import (
    CareerBusyError,
    ManagedPortableArchiveService,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
)
from tests.api.test_gen2_managed_admin import call, serve_managed
from tests.support.gen2_http import save_request
from tests.support.gen2_portable_support import (
    file_sha256,
    make_managed_registry,
    run_replay_audit,
    upload_archive_http,
)
from tools.bench_gen2_portable_archive import build_benchmark_career
# Keep the audited pytest node IDs for these cases.
from tests.experiment_gen2.gen2_portable_job_lifecycle_checks import (
    export_submission as export_submission,
    test_bounded_archive_job_queue as test_bounded_archive_job_queue,
    test_download_refcount_and_graceful_shutdown as test_download_refcount_and_graceful_shutdown,
    test_export_job_locks_before_open_and_unwinds_a_failed_open as test_export_job_locks_before_open_and_unwinds_a_failed_open,
    test_export_job_start_failure_releases_the_lease_once as test_export_job_start_failure_releases_the_lease_once,
    test_export_job_worker_owns_the_lease_through_failure as test_export_job_worker_owns_the_lease_through_failure,
    test_job_commit_boundary_cancel_contract as test_job_commit_boundary_cancel_contract,
    test_late_cancellation_exception_never_reports_a_rolled_back_commit as test_late_cancellation_exception_never_reports_a_rolled_back_commit,
    test_other_shutdown_between_parent_and_workdir_creation as test_other_shutdown_between_parent_and_workdir_creation,
    test_runtime_env_refcount_thread_safety as test_runtime_env_refcount_thread_safety,
    test_shutdown_finalizes_remaining_uploads_before_reporting_close_error as test_shutdown_finalizes_remaining_uploads_before_reporting_close_error,
    test_shutdown_keeps_another_managers_completed_download as test_shutdown_keeps_another_managers_completed_download,
    test_unstarted_download_releases_workdir_on_close as test_unstarted_download_releases_workdir_on_close,
    test_worker_finishing_after_close_timeout_releases_its_own_workdir as test_worker_finishing_after_close_timeout_releases_its_own_workdir,
)
from tests.experiment_gen2.gen2_portable_journal_checks import (
    test_cleanup_retries_failed_removal_without_claiming_success as test_cleanup_retries_failed_removal_without_claiming_success,
    test_cleanup_skips_linked_job_parent as test_cleanup_skips_linked_job_parent,
    test_journal_cleanup_only_removes_direct_confirmation_staging as test_journal_cleanup_only_removes_direct_confirmation_staging,
    test_journal_never_initializes_an_unmarked_database_with_existing_tables as test_journal_never_initializes_an_unmarked_database_with_existing_tables,
    test_receipt_migration_rolls_back_before_retry_and_preserves_receipt as test_receipt_migration_rolls_back_before_retry_and_preserves_receipt,
    test_schema_installation_rechecks_identity_under_the_write_lock as test_schema_installation_rechecks_identity_under_the_write_lock,
    test_second_journal_opener_accepts_a_completed_migration_without_schema_writes as test_second_journal_opener_accepts_a_completed_migration_without_schema_writes,
    test_startup_cleanup_preserves_active_jobs_and_reports_only_matching_directories as test_startup_cleanup_preserves_active_jobs_and_reports_only_matching_directories,
)

pytestmark = pytest.mark.pr_critical


class _InjectedCrash(BaseException):
    """Simulates a sudden process crash bypassing ordinary Exception handlers."""


def _export_all_scopes(src_db: Path, out_dir: Path) -> dict[str, Path]:
    full_prev = preview_full_export(src_db)
    full_path = out_dir / "full.sqg2"
    export_full_archive(
        src_db,
        full_path,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )
    custom_prev = preview_custom_export(src_db, selected_branch_ids=["fork-alt-a2"])
    custom_path = out_dir / "custom.sqg2"
    export_custom_archive(
        src_db,
        custom_path,
        selected_branch_ids=["fork-alt-a2"],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )
    compact_prev = preview_compact_snapshot(src_db)
    compact_path = out_dir / "compact.sqg2"
    export_compact_snapshot(
        src_db,
        compact_path,
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )
    return {"full": full_path, "custom": custom_path, "compact": compact_path}


def _assert_all_branches_replay_clean(db_path: Path, sporting_run_id: str, branch_ids: list[str]) -> None:
    with closing(L5Store(db_path, run_id=sporting_run_id)) as store:
        for bid in branch_ids:
            rep = run_replay_audit(store, sporting_run_id, bid, from_anchor=False)
            assert rep["anchor"] == "not-used"
            audit_checkpoint(store, sporting_run_id, *store.branch_head(sporting_run_id, bid))


def _crash_at(target_point: str):
    def hook(point: str) -> None:
        if point == target_point:
            raise _InjectedCrash(f"Simulated crash at {point}")

    return hook


def test_transactional_crash_recovery_across_all_fault_points_and_scopes(tmp_path: Path):
    """Verify transactional journal recovery for before-swap, mid-swap, post-catalogue, corrupt-replace & cleanup."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=2, weeks_per_season=4, population=16)
    archives = _export_all_scopes(meta["db_path"], tmp_path)
    orig_run_id = meta["run_id"]
    primary = meta["primary_branch_id"]

    root = tmp_path / "managed-root"
    reg = make_managed_registry(root)
    svc = ManagedPortableArchiveService(reg, root)

    # 1. Crash AFTER journal write & reservation, BEFORE file swap -> startup rolls back cleanly!
    p_new = svc.import_preview(archives["full"], mode="new", target_display_name="Before Swap Career")
    assert p_new["can_import"] is True
    with pytest.raises(_InjectedCrash):
        svc.import_confirm(
            archives["full"],
            command_id="tx-before-swap",
            expected_preview_fingerprint=p_new["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
            target_display_name="Before Swap Career",
            fault_hook=_crash_at("after_journal_before_swap"),
        )
    # Simulate fresh process startup recovery:
    reg2 = make_managed_registry(root)
    svc2 = ManagedPortableArchiveService(reg2, root)
    rep1 = svc2.recover_startup()
    assert rep1["rolled_back"] == ["tx-before-swap"]
    assert reg2.list_runs() == ()
    # Recovery must be 100% idempotent:
    rep1_again = svc2.recover_startup()
    assert rep1_again["rolled_back"] == []
    assert rep1_again["reconciled_commits"] == []

    # 2. Crash AFTER file swap, BEFORE catalogue.sqlite COMMIT -> startup reconciles forward!
    p_full = svc2.import_preview(archives["full"], mode="new", target_display_name="Main Recovered Career")
    with pytest.raises(_InjectedCrash):
        svc2.import_confirm(
            archives["full"],
            command_id="tx-mid-swap-new",
            expected_preview_fingerprint=p_full["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
            target_display_name="Main Recovered Career",
            fault_hook=_crash_at("after_swap_before_catalogue_commit"),
        )
    reg3 = make_managed_registry(root)
    svc3 = ManagedPortableArchiveService(reg3, root)
    rep2 = svc3.recover_startup()
    assert rep2["reconciled_commits"] == ["tx-mid-swap-new"]
    assert [r.run_id for r in reg3.list_runs()] == [orig_run_id]
    # Idempotent retry after restart returns the exact committed receipt without conflict!
    retry_rec = svc3.import_confirm(
        archives["full"],
        command_id="tx-mid-swap-new",
        expected_preview_fingerprint=p_full["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Main Recovered Career",
    )
    assert retry_rec["run_id"] == orig_run_id
    opened_main = reg3.open(orig_run_id, primary)
    _assert_all_branches_replay_clean(opened_main.path, orig_run_id, [primary, "fork-alt-a", "fork-alt-a2", "fork-alt-b"])

    # 3. independent_copy (Custom archive): crash AFTER catalogue commit, BEFORE receipt write!
    p_copy = svc3.import_preview(archives["custom"], mode="independent_copy", target_display_name="Custom Copy Crash")
    assert p_copy["can_import"] is True
    with pytest.raises(_InjectedCrash):
        svc3.import_confirm(
            archives["custom"],
            command_id="tx-post-cat-copy",
            expected_preview_fingerprint=p_copy["preview_fingerprint"],
            explicit_confirmation=True,
            mode="independent_copy",
            target_display_name="Custom Copy Crash",
            fault_hook=_crash_at("after_catalogue_before_receipt"),
        )
    # Direct retry WITHOUT calling recover_startup() first must still reconcile & return receipt!
    reg4 = make_managed_registry(root)
    svc4 = ManagedPortableArchiveService(reg4, root)
    active_upload = root / ".gen2-job-up-concurrent"
    active_upload.mkdir()
    uploaded_file = active_upload / "upload.sqg2"
    uploaded_file.write_bytes(b"another operation is still uploading")
    copy_rec = svc4.import_confirm(
        archives["custom"],
        command_id="tx-post-cat-copy",
        expected_preview_fingerprint=p_copy["preview_fingerprint"],
        explicit_confirmation=True,
        mode="independent_copy",
        target_display_name="Custom Copy Crash",
    )
    assert uploaded_file.read_bytes() == b"another operation is still uploading"
    assert copy_rec["run_id"] != orig_run_id
    assert copy_rec["sporting_run_id"] == orig_run_id
    opened_copy = reg4.open(copy_rec["run_id"], primary)
    assert opened_copy.sporting_run_id == orig_run_id
    _assert_all_branches_replay_clean(opened_copy.path, orig_run_id, [primary, "fork-alt-a", "fork-alt-a2"])

    # 4. replace_existing (Compact replacing Full with renamed display name):
    #    Crash AFTER os.replace(staged, dest) and BEFORE catalogue.sqlite COMMIT!
    p_rep = svc4.import_preview(archives["compact"], mode="replace_existing", target_display_name="Compact Replaced Name")
    assert p_rep["can_import"] is True
    with pytest.raises(_InjectedCrash):
        svc4.import_confirm(
            archives["compact"],
            command_id="tx-mid-swap-replace",
            expected_preview_fingerprint=p_rep["preview_fingerprint"],
            explicit_confirmation=True,
            mode="replace_existing",
            target_display_name="Compact Replaced Name",
            fault_hook=_crash_at("after_swap_before_catalogue_commit"),
        )
    reg5 = make_managed_registry(root)
    svc5 = ManagedPortableArchiveService(reg5, root)
    rep_replace = svc5.recover_startup()
    assert rep_replace["reconciled_commits"] == ["tx-mid-swap-replace"]
    opened_replaced = reg5.open(orig_run_id, primary)
    assert opened_replaced.run.display_name == "Compact Replaced Name"
    _assert_all_branches_replay_clean(opened_replaced.path, orig_run_id, [primary])
    # Retry returns exact receipt with verified safety backup!
    rep_receipt = svc5.import_confirm(
        archives["compact"],
        command_id="tx-mid-swap-replace",
        expected_preview_fingerprint=p_rep["preview_fingerprint"],
        explicit_confirmation=True,
        mode="replace_existing",
        target_display_name="Compact Replaced Name",
    )
    assert rep_receipt["safety_backup"] is not None
    backup_id = rep_receipt["safety_backup"]["backup_id"]
    assert (root / "backups" / backup_id / "career.sqlite").is_file()

    # 5. Torn/corrupted career.sqlite during replace_existing -> startup automatically restores verified backup!
    p_rep2 = svc5.import_preview(archives["full"], mode="replace_existing", target_display_name="Restore To Full")
    assert p_rep2["can_import"] is True
    with pytest.raises(_InjectedCrash):
        svc5.import_confirm(
            archives["full"],
            command_id="tx-torn-replace",
            expected_preview_fingerprint=p_rep2["preview_fingerprint"],
            explicit_confirmation=True,
            mode="replace_existing",
            target_display_name="Restore To Full",
            fault_hook=_crash_at("after_journal_before_swap"),
        )
    # Corrupt the target career.sqlite on disk to simulate torn write/storage fault:
    tx_torn = svc5.journal.get_by_command("tx-torn-replace")
    assert tx_torn is not None and tx_torn["safety_backup_json"] is not None
    torn_backup_sha = json.loads(tx_torn["safety_backup_json"])["database_sha256"]
    opened_replaced.path.write_bytes(b"TORN-DISK-SECTOR")
    reg6 = make_managed_registry(root)
    svc6 = ManagedPortableArchiveService(reg6, root)
    rep_restore = svc6.recover_startup()
    assert rep_restore["restored_from_backup"] == ["tx-torn-replace"]
    reopened = reg6.open(orig_run_id, primary)
    assert file_sha256(reopened.path) == torn_backup_sha
    assert reopened.run.display_name == "Compact Replaced Name"
    _assert_all_branches_replay_clean(reopened.path, orig_run_id, [primary])

    # 6. Conservative startup cleanup & untracked-career protection (NEVER delete a real career!).
    stale_temp = root / ".gen2-imp-confirm-stale123"
    stale_temp.mkdir()
    (stale_temp / "partial.sqlite").write_bytes(b"temp")
    stale_backup_tmp = root / "backups" / ".backup-incomplete"
    stale_backup_tmp.mkdir()
    untracked_dir = root / "runs" / ("f" * 32)
    untracked_dir.mkdir(mode=0o700)
    shutil.copy2(reopened.path, untracked_dir / "career.sqlite")

    rep_clean = svc6.recover_startup()
    assert not stale_temp.exists()
    assert not stale_backup_tmp.exists()
    assert (root / "backups" / backup_id / "career.sqlite").is_file()
    assert (untracked_dir / "career.sqlite").is_file()  # NEVER deleted!
    assert ("f" * 32) in rep_clean["storage_audit"]["untracked_run_dirs"]
    assert rep_clean["storage_audit"]["missing_databases"] == []
    # Second run is a clean idempotent no-op:
    rep_clean_2 = svc6.recover_startup()
    assert rep_clean_2["cleaned_temp_dirs"] == []
    assert rep_clean_2["reconciled_commits"] == []


def test_http_concurrent_leases_and_real_subprocess_sigkill_crash_recovery(tmp_path: Path):
    """Test HTTP concurrency leases (replace vs reopen, export vs save) + real OS os._exit(99) crash recovery."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    archives = _export_all_scopes(meta["db_path"], tmp_path)
    orig_run_id = meta["run_id"]
    primary = meta["primary_branch_id"]

    # 1. Real OS subprocess hard crash (os._exit(99)) AFTER os.replace and BEFORE catalogue.sqlite commit!
    root = tmp_path / "managed-crash-http"
    reg = make_managed_registry(root)
    svc = ManagedPortableArchiveService(reg, root)
    prev = svc.import_preview(archives["full"], mode="new", target_display_name="Hard Crash Career")
    assert prev["can_import"] is True

    crash_script = (
        "import os\n"
        "from pathlib import Path\n"
        "from beta_engine.experiment_gen2.portable import ManagedPortableArchiveService\n"
        "from tests.support.gen2_portable_support import make_managed_registry\n"
        f"root = Path({str(root)!r})\n"
        f"arch = Path({str(archives['full'])!r})\n"
        "reg = make_managed_registry(root)\n"
        "svc = ManagedPortableArchiveService(reg, root)\n"
        "svc.import_confirm(\n"
        "    arch,\n"
        "    command_id='hard-kill-cmd-1',\n"
        f"    expected_preview_fingerprint={prev['preview_fingerprint']!r},\n"
        "    explicit_confirmation=True,\n"
        "    mode='new',\n"
        "    target_display_name='Hard Crash Career',\n"
        "    fault_hook=lambda p: os._exit(99) if p == 'after_swap_before_catalogue_commit' else None,\n"
        ")\n"
    )
    proc = subprocess.run([sys.executable, "-c", crash_script], check=False, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 99, f"Expected hard exit 99, got {proc.returncode}: {proc.stderr}"

    # 2. Cold-start real loopback Managed Admin HTTP server -> automatic lifespan startup recovery!
    with serve_managed(root) as (client, _origin, _):
        runs = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert len(runs) == 1
        assert runs[0]["run_id"] == orig_run_id
        assert runs[0]["display_name"] == "Hard Crash Career"

        # Retrying the exact crashed HTTP confirm command returns the idempotent receipt (201) cleanly!
        retry_status, retry_resp = upload_archive_http(
            client,
            f"/admin/gen2/archives/import/confirm?command_id=hard-kill-cmd-1"
            f"&expected_preview_fingerprint={prev['preview_fingerprint']}"
            "&explicit_confirmation=true&mode=new&target_display_name=Hard+Crash+Career",
            archives["full"].read_bytes(),
            201,
        )
        assert retry_status == 201
        assert retry_resp["run_id"] == orig_run_id

        # 3. Verify career opens & can advance + Save cleanly after crash recovery:
        base = f"/admin/gen2/runs/{orig_run_id}/branches/{primary}/calendar-tour"
        tour_resp = call(client, "GET", base, 200)
        snap = tour_resp.headers["x-gen2-managed-snapshot"]
        tour_body = tour_resp.json()
        cmd = {
            "command_id": "post-recovery-w",
            "action": "transition",
            "expected_saved_head": tour_body["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": tour_body["checkpoint_fingerprint"],
            "expected_tour_fingerprint": tour_body["tour_fingerprint"],
            "operator_label": "recovery-test",
            "audit_reason": "post-crash continuation",
        }
        p_step = call(client, "POST", f"{base}/preview", 200, data=cmd, snapshot=snap).json()
        ex_resp = call(
            client,
            "POST",
            f"{base}/execute",
            201,
            data={
                "command": cmd,
                "expected_preview_fingerprint": p_step["preview_fingerprint"],
                "explicit_confirmation": True,
            },
            snapshot=snap,
        )
        snap = ex_resp.headers["x-gen2-managed-snapshot"]
        draft_view = call(client, "GET", base, 200).json()
        call(client, "POST", f"{base}/save", 201, data=save_request(draft_view), snapshot=snap)

    # 4. Verify live HTTP lease enforcement (replace blocks reopen/viewer/export; export blocks save/replace):
    from tests.support.gen2_portable_support import serve_app_inprocess

    with serve_app_inprocess(root) as (app, tc, hdrs):
        assert app.state.recovery_report["reconciled_commits"] == []
        coord = app.state.coordinator

        # Hold exclusive replace lease on orig_run_id:
        coord.acquire_exclusive(orig_run_id, "test-replace-owner")
        try:
            r_tour = tc.request("GET", f"/admin/gen2/runs/{orig_run_id}/branches/{primary}/calendar-tour", headers=hdrs)
            assert r_tour.status_code == 409 and r_tour.json()["code"] == "career_busy"

            r_br = tc.request("GET", f"/admin/gen2/runs/{orig_run_id}/branches", headers=hdrs)
            assert r_br.status_code == 409

            r_view = tc.request("GET", f"/viewer/gen2/runs/{orig_run_id}/players", headers=hdrs)
            assert r_view.status_code == 409

            r_exp = tc.request(
                "POST",
                "/admin/gen2/archives/export/preview",
                headers=hdrs,
                json_data={"run_id": orig_run_id, "mode": "full_run"},
            )
            assert r_exp.status_code == 409 and r_exp.json()["detail"]["code"] == "career_busy"
        finally:
            coord.release_exclusive(orig_run_id, "test-replace-owner")

        # Hold shared export lease on orig_run_id: mutating Save/Execute & Replace are blocked (409),
        # while read-only Viewer STILL succeeds (200)!
        coord.acquire_shared(orig_run_id, "test-export-owner")
        try:
            r_view_ok = tc.request("GET", f"/viewer/gen2/runs/{orig_run_id}/players", headers=hdrs)
            assert r_view_ok.status_code == 200

            r_save_blk = tc.request(
                "POST",
                f"/admin/gen2/runs/{orig_run_id}/branches/{primary}/calendar-tour/save",
                headers=hdrs,
                json_data={"expected_draft_version": 0, "expected_calendar_tour_fingerprint": "0" * 64},
            )
            assert r_save_blk.status_code == 409 and r_save_blk.json()["code"] == "career_busy"

            with pytest.raises(CareerBusyError):
                coord.acquire_exclusive(orig_run_id, "blocked-replace")
        finally:
            coord.release_shared(orig_run_id, "test-export-owner")

    # 5. Final anchor-free replay audit on disk confirms 100% history integrity post-recovery + post-save!
    reg_final = make_managed_registry(root)
    opened_final = reg_final.open(orig_run_id, primary)
    _assert_all_branches_replay_clean(
        opened_final.path, orig_run_id, [b["branch_id"] for b in prev["branches"]]
    )
