"""Transactional crash recovery, deterministic fault-injection, and concurrency safety tests for Gen II Portable Careers."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from beta_engine.experiment_gen2 import runtime_l2
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import (
    CareerBusyError,
    JobContext,
    ManagedPortableArchiveService,
    PortableArchiveError,
    PortableArchiveJobManager,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
)
from beta_engine.experiment_gen2.portable.backups import ImportReceiptStore
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from beta_engine.experiment_gen2.portable.tx_journal import _cleanup_ephemeral_path, _cleanup_stale_ephemeral_dirs
from tests.api.test_gen2_managed_admin import call, serve_managed
from tests.support.gen2_http import save_request
from tests.support.gen2_portable_support import (
    file_sha256,
    make_managed_registry,
    run_replay_audit,
    upload_archive_http,
)
from tools.bench_gen2_portable_archive import build_benchmark_career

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


def _wait_job_done(mgr: PortableArchiveJobManager, job_id: str, timeout: float = 10.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while mgr.get(job_id)["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(0.01)
    return mgr.get(job_id)


def test_runtime_env_refcount_thread_safety():
    """Reference-counted configured_l5_verification_env keeps flags stable across concurrent threads."""
    saved_env = (os.environ.get("G2_INCR"), os.environ.get("G2_CHECK"))
    saved_flags = (runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK)
    try:
        os.environ["G2_INCR"] = "0"
        os.environ["G2_CHECK"] = "1"
        runtime_l2.INCR = False
        runtime_l2.CHECK = True

        all_entered = threading.Barrier(4)
        first_exited = threading.Event()
        observed_after_first_exit: list[tuple[bool, bool]] = []

        def worker(idx: int) -> None:
            with configured_l5_verification_env():
                all_entered.wait(timeout=10)
                if idx == 0:
                    return
                first_exited.wait(timeout=10)
                observed_after_first_exit.append((runtime_l2.INCR, runtime_l2.CHECK))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        threads[0].join(timeout=10)
        first_exited.set()
        for t in threads[1:]:
            t.join(timeout=10)

        assert observed_after_first_exit == [(True, False), (True, False), (True, False)]
        assert runtime_l2.INCR is False
        assert runtime_l2.CHECK is True
    finally:
        if saved_env[0] is None:
            os.environ.pop("G2_INCR", None)
        else:
            os.environ["G2_INCR"] = saved_env[0]
        if saved_env[1] is None:
            os.environ.pop("G2_CHECK", None)
        else:
            os.environ["G2_CHECK"] = saved_env[1]
        runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK = saved_flags


def test_job_commit_boundary_cancel_contract(tmp_path: Path):
    """Cancel succeeds before enter_commit() and fails closed past the commit boundary."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    try:
        in_validation = threading.Event()
        proceed_validation = threading.Event()

        def pre_commit_runner(ctx: JobContext) -> dict[str, Any]:
            ctx.progress("validating", 1, 2)
            in_validation.set()
            proceed_validation.wait(timeout=10)
            if not ctx.enter_commit():
                raise PortableArchiveError("operation_cancelled", "Cancelled before commit")
            return {"published": True}

        j1 = mgr.start("import_confirm", pre_commit_runner)
        assert in_validation.wait(timeout=10)
        assert mgr.get(j1["job_id"])["cancellable"] is True
        assert mgr.cancel(j1["job_id"])["cancel_requested"] is True
        proceed_validation.set()
        assert _wait_job_done(mgr, j1["job_id"])["status"] == "cancelled"

        entered_commit = threading.Event()
        finish_commit = threading.Event()

        def post_commit_runner(ctx: JobContext) -> dict[str, Any]:
            assert ctx.enter_commit() is True
            entered_commit.set()
            finish_commit.wait(timeout=10)
            return {"published": True}

        j2 = mgr.start("import_confirm", post_commit_runner)
        assert entered_commit.wait(timeout=10)
        snap2 = mgr.get(j2["job_id"])
        assert snap2["commit_entered"] is True and snap2["cancellable"] is False
        with pytest.raises(PortableArchiveError) as past_exc:
            mgr.cancel(j2["job_id"])
        assert past_exc.value.code == "cancel_past_commit_point"
        finish_commit.set()
        done2 = _wait_job_done(mgr, j2["job_id"])
        assert done2["status"] == "completed" and done2["result"] == {"published": True}
        with pytest.raises(PortableArchiveError) as done_exc:
            mgr.cancel(j2["job_id"])
        assert done_exc.value.code == "cancel_already_completed"
    finally:
        mgr.close(timeout=5.0)


def test_bounded_archive_job_queue(tmp_path: Path):
    """Bounded worker pool + queue rejects overflow cleanly and frees cancelled queued slots."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    try:
        hold_slot = threading.Event()
        started_slots = threading.Barrier(2)

        def blocker(ctx: JobContext) -> dict[str, Any]:
            started_slots.wait(timeout=10)
            hold_slot.wait(timeout=10)
            return {"ok": True}

        b1 = mgr.start("import_preview", blocker)
        b2 = mgr.start("import_preview", blocker)
        finalized = []
        b3 = mgr.start(
            "import_preview", lambda _ctx: {"queued": True}, on_finalize=lambda: finalized.append("queued")
        )
        assert mgr.get(b3["job_id"])["status"] == "queued"
        with pytest.raises(PortableArchiveError) as full_exc:
            mgr.start("import_preview", lambda _ctx: {"overflow": True})
        assert full_exc.value.code == "too_many_archive_jobs"
        assert mgr.cancel(b3["job_id"])["status"] == "cancelled"
        assert mgr.cancel(b3["job_id"])["status"] == "cancelled"
        assert finalized == ["queued"]
        hold_slot.set()
        for jid in (b1["job_id"], b2["job_id"]):
            assert _wait_job_done(mgr, jid)["status"] == "completed"
    finally:
        mgr.close(timeout=5.0)


def test_download_refcount_and_graceful_shutdown(tmp_path: Path):
    """Active download stream survives pruning and shutdown; close() waits for in-commit jobs."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    payload_bytes = b"PK\x05\x06" + (b"0123456789abcdef" * 8192)
    expected_sha = hashlib.sha256(payload_bytes).hexdigest()

    def export_runner(ctx: JobContext) -> dict[str, Any]:
        out = ctx.workdir / "export.sqg2"
        out.write_bytes(payload_bytes)
        return {"ok": True, "_download_path": str(out)}

    dl_job = mgr.start("export", export_runner, download_filename="dl.sqg2")
    assert _wait_job_done(mgr, dl_job["job_id"])["status"] == "completed"
    stream, fname, size = mgr.open_download_stream(dl_job["job_id"])
    assert fname == "dl.sqg2" and size == len(payload_bytes)
    first_chunk = next(stream)
    assert first_chunk

    for _ in range(3):
        extra = mgr.start("import_preview", lambda _ctx: {"ok": True})
        _wait_job_done(mgr, extra["job_id"])

    in_commit_shutdown = threading.Event()
    release_shutdown_commit = threading.Event()
    commit_finished = threading.Event()

    def shutdown_commit_runner(ctx: JobContext) -> dict[str, Any]:
        assert ctx.enter_commit() is True
        in_commit_shutdown.set()
        release_shutdown_commit.wait(timeout=10)
        commit_finished.set()
        return {"committed_before_exit": True}

    mgr.start("import_confirm", shutdown_commit_runner)
    assert in_commit_shutdown.wait(timeout=10)

    close_done = threading.Event()
    closer = threading.Thread(target=lambda: (mgr.close(timeout=10.0), close_done.set()))
    closer.start()
    time.sleep(0.05)
    assert not close_done.is_set()
    release_shutdown_commit.set()
    closer.join(timeout=10)
    assert commit_finished.is_set() and close_done.is_set()

    rest = b"".join(stream)
    assert hashlib.sha256(first_chunk + rest).hexdigest() == expected_sha
    assert not (tmp_path / ".archive-jobs").exists()


def test_unstarted_download_releases_workdir_on_close(tmp_path):
    manager = PortableArchiveJobManager(tmp_path, max_retained=1)

    def export(ctx):
        destination = ctx.workdir / "export.sqg2"
        destination.write_bytes(b"download")
        return {"_download_path": str(destination)}

    job = manager.start("export", export)
    assert _wait_job_done(manager, job["job_id"])["status"] == "completed"
    stream, _, _ = manager.open_download_stream(job["job_id"])
    with pytest.raises(PortableArchiveError) as error:
        manager.start("export", export)
    assert error.value.code == "too_many_archive_jobs"
    manager.close()
    stream.close()
    stream.close()
    assert not (tmp_path / ".archive-jobs").exists()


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


def test_journal_cleanup_only_removes_direct_confirmation_staging(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    live = root / ".archive-jobs" / "active"
    live.mkdir(parents=True)
    (live / "upload").write_bytes(b"unfinished")
    stage = root / ".gen2-imp-confirm-staging"
    nested = stage / "nested"
    nested.mkdir(parents=True)
    other = root / ".archive-jobs-other"
    other.mkdir()
    for path in (live.parent, live, other, nested, root / ".gen2-imp-confirm-invalid\x00"):
        assert not _cleanup_ephemeral_path(str(path), root=root)
    assert (live / "upload").read_bytes() == b"unfinished"
    assert other.is_dir() and nested.is_dir()
    with monkeypatch.context() as patch:
        patch.setattr(shutil, "rmtree", lambda path, ignore_errors: None)
        assert not _cleanup_ephemeral_path(str(stage), root=root)
    assert _cleanup_ephemeral_path(str(stage), root=root)
    assert not stage.exists()


def test_startup_cleanup_preserves_active_jobs_and_reports_only_matching_directories(tmp_path: Path):
    root = tmp_path.resolve()
    active = root / ".archive-jobs" / "active"
    active.mkdir(parents=True)
    (active / "upload.sqg2").write_bytes(b"pending")
    (root / "runs").mkdir()
    (root / ".gen2-http-imp-file").write_bytes(b"keep")
    expected = [".gen2-http-exp-a", ".gen2-job-up-z", "backups/.backup-partial", ".archive-jobs/idle"]
    for name in reversed(expected):
        (root / name).mkdir(parents=True)

    jobs = frozenset({active})
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=jobs) == expected
    assert all(not (root / name).exists() for name in expected)
    assert (active / "upload.sqg2").read_bytes() == b"pending"
    assert (root / "runs").is_dir()
    assert (root / ".gen2-http-imp-file").read_bytes() == b"keep"
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=jobs) == []


def test_cleanup_retries_failed_removal_without_claiming_success(tmp_path: Path, monkeypatch):
    root = tmp_path.resolve()
    locked = root / ".gen2-http-imp-a"
    idle = root / ".gen2-http-imp-b"
    locked.mkdir()
    idle.mkdir()
    remove = shutil.rmtree

    def simulate_busy_directory(path, *, ignore_errors):
        assert ignore_errors
        if path != locked:
            remove(path, ignore_errors=ignore_errors)

    with monkeypatch.context() as patch:
        patch.setattr(shutil, "rmtree", simulate_busy_directory)
        assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == [idle.name]
    assert locked.is_dir() and not idle.exists()
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == [locked.name]
    assert not locked.exists()


def test_cleanup_skips_linked_job_parent(tmp_path: Path):
    root = tmp_path.resolve()
    retained = root / "retained"
    (retained / "job").mkdir(parents=True)
    try:
        (root / ".archive-jobs").symlink_to(retained, target_is_directory=True)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        pytest.skip("This Windows account lacks the privilege to create symbolic links")
    assert _cleanup_stale_ephemeral_dirs(root, active_job_dirs=frozenset()) == []
    assert (retained / "job").is_dir()


def test_late_cancellation_exception_never_reports_a_rolled_back_commit(tmp_path):
    manager = PortableArchiveJobManager(tmp_path)

    def commit(ctx):
        assert ctx.enter_commit()
        raise PortableArchiveError("operation_cancelled", "late cancellation")

    try:
        job = manager.start("import_confirm", commit)
        done = _wait_job_done(manager, job["job_id"])
        assert done["commit_entered"] and not done["cancellable"]
        assert done["status"] == "failed"
        assert done["error"]["code"] == "archive_failed"
        assert manager.cancel(job["job_id"]) == done
    finally:
        manager.close()


def test_shutdown_keeps_another_managers_completed_download(tmp_path):
    exporter = PortableArchiveJobManager(tmp_path)
    other = PortableArchiveJobManager(tmp_path)

    def export(ctx):
        destination = ctx.workdir / "export.sqg2"
        destination.write_bytes(b"still available")
        return {"_download_path": str(destination)}

    try:
        job = exporter.start("export", export)
        assert _wait_job_done(exporter, job["job_id"])["download_ready"]
        other.close()
        stream, _, _ = exporter.open_download_stream(job["job_id"])
        with closing(stream):
            assert b"".join(stream) == b"still available"
    finally:
        other.close()
        exporter.close()
    assert not (tmp_path / ".archive-jobs").exists()


def test_worker_finishing_after_close_timeout_releases_its_own_workdir(tmp_path):
    manager = PortableArchiveJobManager(tmp_path)
    entered, finish = threading.Event(), threading.Event()

    def commit(ctx):
        assert ctx.enter_commit()
        entered.set()
        assert finish.wait(timeout=10)
        return {"published": True}

    job = manager.start("import_confirm", commit)
    try:
        assert entered.wait(timeout=10)
        worker = manager._threads[job["job_id"]]
        manager.close(timeout=0.1)
        assert manager.get(job["job_id"])["commit_entered"]
        assert worker.is_alive()
    finally:
        finish.set()
    worker.join(timeout=10)
    assert not worker.is_alive()
    assert not (tmp_path / ".archive-jobs").exists()
    with pytest.raises(KeyError):
        manager.get(job["job_id"])


def test_other_shutdown_between_parent_and_workdir_creation(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.portable import jobs

    manager = PortableArchiveJobManager(tmp_path)
    other = PortableArchiveJobManager(tmp_path)
    create = jobs.mkdtemp
    attempts = []

    def interleave(**kwargs):
        attempts.append(kwargs["dir"])
        if len(attempts) == 1:
            other.close()
        return create(**kwargs)

    monkeypatch.setattr(jobs, "mkdtemp", interleave)
    try:
        job = manager.start("import_preview", lambda ctx: {"ready": ctx.workdir.is_dir()})
        done = _wait_job_done(manager, job["job_id"])
        assert done["status"] == "completed" and done["result"] == {"ready": True}
        assert len(attempts) == 2
    finally:
        manager.close()
        other.close()


def test_shutdown_finalizes_remaining_uploads_before_reporting_close_error(tmp_path):
    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1)
    finish = threading.Event()
    calls = []

    def hold_worker(ctx):
        assert finish.wait(timeout=10)
        return {}

    def first():
        calls.append("first")
        raise OSError("upload close failed")

    def second():
        calls.append("second")
        finish.set()

    try:
        manager.start("import_preview", hold_worker)
        manager.start("import_preview", lambda ctx: {}, on_finalize=first)
        manager.start("import_preview", lambda ctx: {}, on_finalize=second)
        with pytest.raises(OSError, match="upload close failed"):
            manager.close(timeout=2)
        assert not (tmp_path / ".archive-jobs").exists()
    finally:
        finish.set()
        manager.close()
    assert calls == ["first", "second"]


def test_receipt_migration_rolls_back_before_retry_and_preserves_receipt(tmp_path: Path):
    store = ImportReceiptStore(tmp_path)
    inputs = dict(command_id="prior", archive_digest="a" * 64, preview_fingerprint="b" * 64,
                  mode="independent_copy", target_display_name="Prior")
    receipt = {"run_id": "existing"}
    store.record(**inputs, receipt=receipt)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as db:
        db.execute("DROP TABLE managed_import_tx")
        db.execute("PRAGMA user_version = 1")

        def deny_version_write(action, name, value, _database, _source):
            if action == sqlite3.SQLITE_PRAGMA and name == "user_version" and value is not None:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        db.set_authorizer(deny_version_write)
        with pytest.raises(sqlite3.DatabaseError):
            store._install_schema_v2(db)
        assert not db.in_transaction

    with closing(sqlite3.connect(store.path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name='managed_import_tx'").fetchone() is None
    assert store.lookup(**inputs) == receipt
    with closing(store.connect()) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert db.execute("SELECT count(*) FROM managed_import_tx").fetchone()[0] == 0


def test_journal_never_initializes_an_unmarked_database_with_existing_tables(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(sqlite3.connect(store.path, isolation_level=None)) as writer:
            writer.execute("CREATE TABLE l5_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            writer.execute("INSERT INTO l5_meta VALUES ('run_id', 'preserve')")
        before = store.path.read_bytes()
        with pytest.raises(PortableArchiveError) as error:
            store._install_schema_v2(reader)
        assert error.value.code == "storage_corrupt"
        assert not reader.in_transaction
        with pytest.raises(PortableArchiveError) as error, closing(store.connect()):
            pytest.fail("A foreign database cannot be opened as an import journal")
        assert error.value.code == "storage_corrupt"
        assert store.path.read_bytes() == before


def test_schema_installation_rechecks_identity_under_the_write_lock(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(sqlite3.connect(store.path, isolation_level=None)) as writer:
            writer.execute("PRAGMA application_id = 123")
            writer.execute("PRAGMA user_version = 1")
        with pytest.raises(PortableArchiveError) as error:
            store._install_schema_v2(reader)
        assert error.value.code == "storage_corrupt"
        assert not reader.in_transaction
        assert reader.execute("PRAGMA application_id").fetchone() == (123,)
        assert reader.execute("PRAGMA user_version").fetchone() == (1,)
        assert reader.execute("SELECT count(*) FROM sqlite_master").fetchone() == (0,)


def test_second_journal_opener_accepts_a_completed_migration_without_schema_writes(tmp_path):
    store = ImportReceiptStore(tmp_path)
    with closing(sqlite3.connect(store.path, isolation_level=None)) as reader:
        assert store._schema_version(reader) == 0
        with closing(store.connect()) as writer:
            assert not writer.in_transaction

        def reject_reinitialization(action, name, value, _database, _source):
            if action == sqlite3.SQLITE_CREATE_TABLE or (action == sqlite3.SQLITE_PRAGMA and value is not None):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        reader.set_authorizer(reject_reinitialization)
        store._install_schema_v2(reader)
        assert store._schema_version(reader) == 2
        assert not reader.in_transaction


@pytest.fixture
def export_submission(tmp_path, monkeypatch):
    from tests.support.gen2_portable_support import serve_app_inprocess

    root = tmp_path / "export-submission"
    run = make_managed_registry(root).create(command_id="create-export", name="Export lease")
    with serve_app_inprocess(root) as (app, client, headers):
        released = []
        release = app.state.coordinator.release_shared

        def track_release(run_id, owner):
            release(run_id, owner)
            released.append(run_id)

        monkeypatch.setattr(app.state.coordinator, "release_shared", track_release)

        def submit():
            return client.request(
                "POST", "/admin/gen2/archives/jobs/export", headers=headers,
                json_data={"run_id": run.run_id, "expected_branch_heads": {}, "expected_archive_digest": "a" * 64},
            )

        yield app.state, run.run_id, submit, released


def test_export_job_locks_before_open_and_unwinds_a_failed_open(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission
    opened = []

    def fail_open(rid, *_args, **_kwargs):
        opened.append(rid)
        raise OSError("injected open failure")

    monkeypatch.setattr(state.archive_service._registry, "open", fail_open)
    with state.coordinator.exclusive_lease(run_id, "replacement"):
        blocked = submit()
        assert blocked.status_code == 409 and blocked.json()["detail"]["code"] == "career_busy"
        assert opened == released == []

    failed = submit()
    assert failed.status_code == 409 and failed.json()["detail"]["code"] == "archive_failed"
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert opened == released == [run_id]


def test_export_job_start_failure_releases_the_lease_once(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission

    def reject_start(*_args, **_kwargs):
        raise PortableArchiveError("too_many_archive_jobs", "injected queue rejection")

    monkeypatch.setattr(state.job_manager, "start", reject_start)
    rejected = submit()
    assert rejected.status_code == 429 and rejected.json()["detail"]["code"] == "too_many_archive_jobs"
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert released == [run_id]


def test_export_job_worker_owns_the_lease_through_failure(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission
    entered, finish = threading.Event(), threading.Event()

    def hold_worker(*_args, **_kwargs):
        entered.set()
        assert finish.wait(timeout=10)
        raise OSError("injected export failure")

    monkeypatch.setattr(state.archive_service, "export_to_file", hold_worker)
    try:
        started = submit()
        assert started.status_code == 202
        assert entered.wait(timeout=5)
        assert not released
        with pytest.raises(CareerBusyError):
            state.coordinator.acquire_exclusive(run_id, "replacement")
    finally:
        finish.set()
    assert _wait_job_done(state.job_manager, started.json()["job_id"])["status"] == "failed"
    state.job_manager.close()
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert released == [run_id]
