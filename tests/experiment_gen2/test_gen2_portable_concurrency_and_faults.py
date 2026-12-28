"""Targeted concurrency, multi-process lock, runtime_env, journal-corruption, and recovery-fault tests."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.api.gen2_managed_archives import _iter_file_and_cleanup
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import (
    CAREER_BUSY_PUBLIC_MESSAGE,
    CareerBusyError,
    CareerOperationCoordinator,
    ManagedPortableArchiveService,
    PortableArchiveError,
    PortableArchiveJobManager,
    export_full_archive,
    portable_storage_lock,
    preview_full_export,
)
from beta_engine.experiment_gen2.portable import runtime_env as portable_runtime_env
from tests.support.gen2_native import NativeScenario, RankedMain
from tests.support.gen2_portable_support import (
    file_sha256,
    make_managed_registry,
    run_replay_audit,
    serve_app_inprocess,
)
from tools.bench_gen2_portable_archive import build_benchmark_career

pytestmark = pytest.mark.pr_critical


def _export_full_file(db_path: Path, out_path: Path) -> dict:
    preview = preview_full_export(db_path)
    export_full_archive(
        db_path,
        out_path,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    return preview


def _assert_branches_replay_clean(db_path: Path, sporting_run_id: str, branches: list[str]) -> None:
    with closing(L5Store(db_path, run_id=sporting_run_id)) as store:
        for branch_id in branches:
            report = run_replay_audit(store, sporting_run_id, branch_id, from_anchor=False)
            assert report["head"] is not None


def test_read_lease_blocks_replace_existing_during_active_reads_and_sanitizes_errors(tmp_path: Path, monkeypatch):
    """Scoped read_lease prevents replace_existing TOCTOU during Viewer, Admin GET, and import_preview."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    archive_path = tmp_path / "full.sqg2"
    _export_full_file(meta["db_path"], archive_path)
    run_id = meta["run_id"]
    primary = meta["primary_branch_id"]

    root = tmp_path / "managed-leases"
    reg = make_managed_registry(root)
    coord = CareerOperationCoordinator()
    svc = ManagedPortableArchiveService(reg, root, coordinator=coord)
    prev = svc.import_preview(archive_path, mode="new", target_display_name="Lease Career")
    svc.import_confirm(
        archive_path,
        command_id="seed-lease-1",
        expected_preview_fingerprint=prev["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Lease Career",
    )

    # 1. Pause INSIDE import_preview same-run DB inspection -> exclusive replace_existing MUST be blocked!
    entered_inspect = threading.Event()
    release_inspect = threading.Event()
    from beta_engine.experiment_gen2.portable import managed as managed_mod

    orig_read_summary = managed_mod.read_existing_run_summary

    def paused_read_summary(*args, **kwargs):
        entered_inspect.set()
        assert release_inspect.wait(timeout=10)
        return orig_read_summary(*args, **kwargs)

    monkeypatch.setattr(managed_mod, "read_existing_run_summary", paused_read_summary)
    preview_result: dict = {}

    def run_preview() -> None:
        preview_result["value"] = svc.import_preview(archive_path, mode="new")

    t_prev = threading.Thread(target=run_preview)
    t_prev.start()
    assert entered_inspect.wait(timeout=10)
    with pytest.raises(CareerBusyError) as exc_excl:
        coord.acquire_exclusive(run_id, "racer-replace")
    assert exc_excl.value.code == "career_busy"
    release_inspect.set()
    t_prev.join(timeout=15)
    assert preview_result["value"]["can_import"] is False
    monkeypatch.undo()

    # 2. Pause INSIDE Viewer read -> exclusive lease MUST be blocked across full read lifetime!
    #    Also verify HTTP CareerBusyError never leaks raw exception text (CodeQL #85 regression).
    import beta_engine.api.gen2_managed_admin as admin_mod

    viewer_entered = threading.Event()
    viewer_release = threading.Event()
    orig_viewer_players = admin_mod.viewer_players

    def paused_viewer_players(opened, **kwargs):
        viewer_entered.set()
        assert viewer_release.wait(timeout=10)
        return orig_viewer_players(opened, **kwargs)

    monkeypatch.setattr(admin_mod, "viewer_players", paused_viewer_players)
    with serve_app_inprocess(root) as (app, tc, hdrs):
        viewer_resp: dict = {}

        def do_viewer() -> None:
            viewer_resp["r"] = tc.request("GET", f"/viewer/gen2/runs/{run_id}/players", headers=hdrs)

        tv = threading.Thread(target=do_viewer)
        tv.start()
        assert viewer_entered.wait(timeout=10)
        with pytest.raises(CareerBusyError):
            app.state.coordinator.acquire_exclusive(run_id, "racer-viewer-replace")
        viewer_release.set()
        tv.join(timeout=15)
        assert viewer_resp["r"].status_code == 200

        # Holding exclusive lease with an internal detail string must still return ONLY the static public message!
        app.state.coordinator.acquire_exclusive(run_id, "internal-secret-path-/var/private")
        try:
            r_busy = tc.request("GET", f"/admin/gen2/runs/{run_id}/branches/{primary}/calendar-tour", headers=hdrs)
            assert r_busy.status_code == 409
            assert r_busy.json() == {"detail": CAREER_BUSY_PUBLIC_MESSAGE, "code": "career_busy"}
            assert "internal-secret-path" not in r_busy.text
        finally:
            app.state.coordinator.release_exclusive(run_id, "internal-secret-path-/var/private")


def test_streamed_export_and_job_download_cleanup_on_early_client_close(tmp_path: Path):
    """Closing streaming archive responses early releases temp dirs and download refcounts cleanly."""
    # 1. Sync StreamingResponse iterator cleans temp dir immediately on early generator close.
    temp_dir = tmp_path / ".gen2-http-exp-test"
    temp_dir.mkdir()
    sample = temp_dir / "export.sqg2"
    sample.write_bytes(b"A" * (256 * 1024))
    gen = _iter_file_and_cleanup(sample, temp_dir)
    assert len(next(gen)) > 0
    assert temp_dir.exists()
    gen.close()
    assert not temp_dir.exists()

    # 2. Job download stream decrements active_downloads on early close so shutdown cleans workdir.
    mgr = PortableArchiveJobManager(tmp_path)
    job = mgr.start(
        "export",
        lambda ctx: (
            (ctx.workdir / "export.sqg2").write_bytes(b"B" * (256 * 1024)),
            {"ok": True, "_download_path": str(ctx.workdir / "export.sqg2")},
        )[1],
        download_filename="early.sqg2",
    )
    deadline = time.monotonic() + 10
    while mgr.get(job["job_id"])["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(0.01)
    stream, _fname, _size = mgr.open_download_stream(job["job_id"])
    assert len(next(stream)) > 0
    stream.close()
    mgr.close(timeout=5.0)
    assert not list(tmp_path.glob(".gen2-job-*"))


def test_multiprocess_storage_lock_contention_and_recovery_serialization(tmp_path: Path):
    """OS advisory lock rejects contention across real processes and serializes concurrent recovery."""
    root = tmp_path / "mp-root"
    root.mkdir(mode=0o700)

    # 1. Real child OS process holds lock -> parent fails closed with storage_locked until child exits.
    holder_code = (
        "import sys\n"
        "from pathlib import Path\n"
        "from beta_engine.experiment_gen2.portable import portable_storage_lock\n"
        f"with portable_storage_lock(Path({str(root)!r}), timeout=5.0):\n"
        "    print('LOCKED', flush=True)\n"
        "    sys.stdin.readline()\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", holder_code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None and proc.stdout.readline().strip() == "LOCKED"
        with pytest.raises(PortableArchiveError) as exc_lock, portable_storage_lock(root, timeout=0.15):
            pass
        assert exc_lock.value.code == "storage_locked"
        assert proc.stdin is not None
        proc.stdin.write("release\n")
        proc.stdin.flush()
        assert proc.wait(timeout=10) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    # Lock is cleanly acquirable after holder exits.
    with portable_storage_lock(root, timeout=1.0):
        pass

    # 2. Two real OS child processes racing recover_startup() on the same root serialize cleanly.
    racer_code = (
        "from pathlib import Path\n"
        "from beta_engine.experiment_gen2.portable import ManagedPortableArchiveService\n"
        "from tests.support.gen2_portable_support import make_managed_registry\n"
        f"root = Path({str(root)!r})\n"
        "svc = ManagedPortableArchiveService(make_managed_registry(root), root)\n"
        "rep = svc.recover_startup()\n"
        "assert rep['needs_attention'] == []\n"
    )
    p1 = subprocess.Popen([sys.executable, "-c", racer_code], stderr=subprocess.PIPE, text=True)
    p2 = subprocess.Popen([sys.executable, "-c", racer_code], stderr=subprocess.PIPE, text=True)
    assert p1.wait(timeout=30) == 0, p1.stderr.read() if p1.stderr else ""
    assert p2.wait(timeout=30) == 0, p2.stderr.read() if p2.stderr else ""


def test_configured_l5_verification_env_late_import_and_init_failure(monkeypatch):
    """Late module imports inside context and initialization failures both restore global flags cleanly."""
    # 1. Real fresh child process where runtime_l2/runtime_l5 are imported ONLY inside the context!
    child_code = (
        "import os, sys\n"
        "os.environ['G2_INCR'] = '0'\n"
        "os.environ['G2_CHECK'] = '1'\n"
        "env_before = dict(os.environ)\n"
        "assert 'beta_engine.experiment_gen2.runtime_l2' not in sys.modules\n"
        "from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env\n"
        "with configured_l5_verification_env():\n"
        "    from beta_engine.experiment_gen2 import runtime_l2\n"
        "    assert runtime_l2.INCR is True and runtime_l2.CHECK is False\n"
        "assert dict(os.environ) == env_before\n"
        "assert runtime_l2.INCR is False and runtime_l2.CHECK is True\n"
    )
    proc = subprocess.run([sys.executable, "-c", child_code], check=False, capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr

    # 2. Exception during configure_internal_runtime() restores baseline & clears _ACTIVE_COUNT.
    import beta_engine.experiment_gen2.internal as gen2_internal

    prev_incr = os.environ.get("G2_INCR")
    os.environ["G2_INCR"] = "0"
    try:
        env_before = dict(os.environ)
        monkeypatch.setattr(
            gen2_internal,
            "configure_internal_runtime",
            lambda: (_ for _ in ()).throw(RuntimeError("init boom")),
        )
        with pytest.raises(RuntimeError, match="init boom"), portable_runtime_env.configured_l5_verification_env():
            pass
        assert dict(os.environ) == env_before
        assert portable_runtime_env._ACTIVE_COUNT == 0
        assert portable_runtime_env._SAVED_BASELINE is None
        monkeypatch.undo()
        with portable_runtime_env.configured_l5_verification_env():
            assert os.environ.get("G2_INCR") == "1"
        assert dict(os.environ) == env_before
    finally:
        if prev_incr is None:
            os.environ.pop("G2_INCR", None)
        else:
            os.environ["G2_INCR"] = prev_incr


def test_repeated_crash_during_startup_recovery_converges_cleanly(tmp_path: Path):
    """Repeated crashes INSIDE startup recovery itself (both new commit & backup restore) still converge."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    arch1 = tmp_path / "full-1.sqg2"
    _export_full_file(meta["db_path"], arch1)
    run_id = meta["run_id"]
    primary = meta["primary_branch_id"]

    # Part A: Crash new import after file swap -> crash recovery TWICE mid-reconcile -> 3rd recovery succeeds!
    root = tmp_path / "rec-crash-root"
    reg = make_managed_registry(root)
    svc = ManagedPortableArchiveService(reg, root)
    prev = svc.import_preview(arch1, mode="new", target_display_name="Resilient Career")
    with pytest.raises(RuntimeError, match="swap-crash"):
        svc.import_confirm(
            arch1,
            command_id="rec-new-1",
            expected_preview_fingerprint=prev["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
            target_display_name="Resilient Career",
            fault_hook=lambda p: (_ for _ in ()).throw(RuntimeError("swap-crash"))
            if p == "after_swap_before_catalogue_commit"
            else None,
        )
    with pytest.raises(RuntimeError, match="before_reconcile_tx"):
        svc.recover_startup(
            recovery_fault_hook=lambda p: (_ for _ in ()).throw(RuntimeError("before_reconcile_tx"))
            if p == "before_reconcile_tx"
            else None
        )
    with pytest.raises(RuntimeError, match="after_reconcile_tx"):
        svc.recover_startup(
            recovery_fault_hook=lambda p: (_ for _ in ()).throw(RuntimeError("after_reconcile_tx"))
            if p == "after_reconcile_tx"
            else None
        )
    # 3rd recovery converges cleanly (already reconciled on disk & catalogue, idempotent no-op):
    rep_ok = svc.recover_startup()
    assert rep_ok["needs_attention"] == []
    opened = reg.open(run_id, primary)
    _assert_branches_replay_clean(opened.path, run_id, [primary])

    # Part B: Torn replace_existing -> crash recovery AFTER backup file restored BEFORE catalogue restored!
    prev_rep = svc.import_preview(arch1, mode="replace_existing", target_display_name="Replaced Name")

    def torn_replace_fault(point: str) -> None:
        if point == "after_journal_before_swap":
            opened.path.write_bytes(b"corrupt-partial-write")
            raise RuntimeError("torn-write")

    with pytest.raises(RuntimeError, match="torn-write"):
        svc.import_confirm(
            arch1,
            command_id="rec-rep-1",
            expected_preview_fingerprint=prev_rep["preview_fingerprint"],
            explicit_confirmation=True,
            mode="replace_existing",
            target_display_name="Replaced Name",
            fault_hook=torn_replace_fault,
        )
    with pytest.raises(RuntimeError, match="after_backup_restore_before_catalogue_restore"):
        svc.recover_startup(
            recovery_fault_hook=lambda p: (_ for _ in ()).throw(
                RuntimeError("after_backup_restore_before_catalogue_restore")
            )
            if p == "after_backup_restore_before_catalogue_restore"
            else None
        )
    # Next startup recovery detects disk_sha == backup_sha and finishes catalogue restoration cleanly!
    rep_restore = svc.recover_startup()
    assert rep_restore["restored_from_backup"] == ["rec-rep-1"]
    assert rep_restore["needs_attention"] == []
    reopened = reg.open(run_id, primary)
    assert reopened.run.display_name == "Resilient Career"
    _assert_branches_replay_clean(reopened.path, run_id, [primary])


def test_corrupt_transaction_journal_fails_closed_without_deleting_careers(tmp_path: Path):
    """Corrupt import_receipts.sqlite reports needs_attention and blocks writes without harming live careers."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    arch = tmp_path / "full.sqg2"
    _export_full_file(meta["db_path"], arch)
    run_id = meta["run_id"]
    primary = meta["primary_branch_id"]

    root = tmp_path / "corrupt-journal-root"
    reg = make_managed_registry(root)
    svc = ManagedPortableArchiveService(reg, root)
    p1 = svc.import_preview(arch, mode="new", target_display_name="Protected Career")
    svc.import_confirm(
        arch,
        command_id="cj-new",
        expected_preview_fingerprint=p1["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Protected Career",
    )
    p2 = svc.import_preview(arch, mode="replace_existing", target_display_name="Protected Career")
    rep_rec = svc.import_confirm(
        arch,
        command_id="cj-rep",
        expected_preview_fingerprint=p2["preview_fingerprint"],
        explicit_confirmation=True,
        mode="replace_existing",
        target_display_name="Protected Career",
    )
    career_path = reg.open(run_id, primary).path
    backup_path = root / "backups" / rep_rec["safety_backup"]["backup_id"] / "career.sqlite"
    career_sha = file_sha256(career_path)
    backup_sha = file_sha256(backup_path)

    # Corrupt import_receipts.sqlite with garbage bytes!
    (root / "import_receipts.sqlite").write_bytes(b"NOT-A-VALID-SQLITE-JOURNAL-FILE" * 64)

    report = svc.recover_startup()
    assert any(item.get("code") == "storage_corrupt" for item in report["needs_attention"])
    assert career_path.is_file() and file_sha256(career_path) == career_sha
    assert backup_path.is_file() and file_sha256(backup_path) == backup_sha

    # Existing career STILL opens & audits cleanly despite corrupt journal; new import fails closed!
    _assert_branches_replay_clean(reg.open(run_id, primary).path, run_id, [primary])
    with pytest.raises(PortableArchiveError) as exc_imp:
        svc.import_confirm(
            arch,
            command_id="cj-after-corrupt",
            expected_preview_fingerprint=p2["preview_fingerprint"],
            explicit_confirmation=True,
            mode="replace_existing",
            target_display_name="Protected Career",
        )
    assert exc_imp.value.code == "storage_corrupt"


def test_multi_branch_replace_existing_preserves_all_branches_hashes_and_backup(tmp_path: Path):
    """Replacing a 3-branch career with an evolved 4-branch archive preserves all branches, hashes, and backup."""
    src_dir = tmp_path / "mb-src"
    src_dir.mkdir()
    scenario = NativeScenario(
        name="Multi Branch Career",
        population=16,
        seed=802,
        year=2030,
        width=52,
        offset=1,
        seasons=2,
        main=RankedMain(edition_id="mb-cup", name="MB Cup", announcement_week=2, week=3, size=4),
    )
    career = scenario.create(src_dir / "source.sqlite")
    with career.serve() as tour:
        tour.step("transition", "open-w2")
        tour.save()
    career.fork(branch="fork-alpha", revision="rev-fork-alpha")
    career.fork(branch="fork-beta", revision="rev-fork-beta")
    arch_3br = tmp_path / "three-branches.sqg2"
    prev_3br = _export_full_file(career.database, arch_3br)

    # Import 3-branch career into Managed root.
    root = tmp_path / "mb-managed"
    reg = make_managed_registry(root)
    svc = ManagedPortableArchiveService(reg, root)
    p_init = svc.import_preview(arch_3br, mode="new", target_display_name="Multi Branch Career")
    svc.import_confirm(
        arch_3br,
        command_id="mb-init-1",
        expected_preview_fingerprint=p_init["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Multi Branch Career",
    )

    # Evolve source on fork-alpha and create a 4th branch fork-gamma, then export 4-branch archive.
    with career.serve(branch="fork-alpha") as fork_tour:
        fork_tour.step("transition", "alpha-w3")
        fork_tour.save()
    career.fork(branch="fork-gamma", revision="rev-fork-gamma")
    arch_4br = tmp_path / "four-branches.sqg2"
    prev_4br = _export_full_file(career.database, arch_4br)
    assert len(prev_4br["branches"]) == 4

    # Replace existing 3-branch career with 4-branch archive!
    p_rep = svc.import_preview(arch_4br, mode="replace_existing", target_display_name="Multi Branch Career")
    assert p_rep["can_import"] is True
    receipt = svc.import_confirm(
        arch_4br,
        command_id="mb-replace-4br",
        expected_preview_fingerprint=p_rep["preview_fingerprint"],
        explicit_confirmation=True,
        mode="replace_existing",
        target_display_name="Multi Branch Career",
    )
    expected_branches = {career.source, "fork-alpha", "fork-beta", "fork-gamma"}
    assert set(receipt["restored_branch_ids"]) == expected_branches

    # Safety backup holds verified pre-replace 3-branch database with matching manifest SHA-256 and heads!
    backup = receipt["safety_backup"]
    backup_db = root / "backups" / backup["backup_id"] / "career.sqlite"
    assert file_sha256(backup_db) == backup["database_sha256"]
    assert preview_full_export(backup_db)["expected_branch_heads"] == prev_3br["expected_branch_heads"]
    _assert_branches_replay_clean(backup_db, career.run, sorted({career.source, "fork-alpha", "fork-beta"}))

    # Replaced target holds exact 4-branch heads & every single branch passes anchor-free replay audit!
    replaced_db = reg.open(career.run, career.source).path
    assert preview_full_export(replaced_db)["expected_branch_heads"] == prev_4br["expected_branch_heads"]
    _assert_branches_replay_clean(replaced_db, career.run, sorted(expected_branches))


def _interrupt_manual_replacement(root: Path, archive: Path, *, stop_at="after_journal_before_swap"):
    registry = make_managed_registry(root)
    career = registry.create(command_id="manual", name="Original", package_key=None)
    target = registry.open(career.run_id, career.branch_id).path
    _export_full_file(target, archive)
    service = ManagedPortableArchiveService(registry, root)
    preview = service.import_preview(archive, mode="replace_existing", target_display_name="Replacement")

    def interrupt(point):
        if point == stop_at:
            raise RuntimeError("interrupted replacement")

    with pytest.raises(RuntimeError, match="interrupted replacement"):
        service.import_confirm(
            archive, command_id="restore", mode="replace_existing", target_display_name="Replacement",
            expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True,
            fault_hook=interrupt,
        )
    return service, target


@pytest.mark.parametrize("during_restore", [False, True])
def test_recovery_preserves_newer_database_after_published_replacement(tmp_path, monkeypatch, during_restore):
    from beta_engine.experiment_gen2.portable import backups

    root = tmp_path / "published-replacement"
    service, target = _interrupt_manual_replacement(
        root, tmp_path / "original.sqg2", stop_at="after_catalogue_before_receipt",
    )
    tx = service.journal.get_by_command("restore")
    backup = json.loads(tx["safety_backup_json"])
    source = root / "backups" / backup["backup_id"] / "career.sqlite"
    with closing(sqlite3.connect(target, isolation_level=None)) as db:
        db.execute("CREATE TABLE saved_sentinel(id INTEGER)")
    newer = target.read_bytes()
    assert file_sha256(target) not in {tx["staged_sha256"], tx["previous_sha256"], backup["database_sha256"]}

    if during_restore:
        target.write_bytes(b"partial")
        copy = backups._copy_and_verify_sqlite

        def publish_during_copy(*args, **kwargs):
            copy(*args, **kwargs)
            target.write_bytes(newer)

        monkeypatch.setattr(backups, "_copy_and_verify_sqlite", publish_during_copy)

    for _ in range(2):
        registry = make_managed_registry(root)
        restarted = ManagedPortableArchiveService(registry, root)
        report = restarted.recover_startup()
        assert [row["command_id"] for row in report["needs_attention"]] == ["restore"]
        assert report["restored_from_backup"] == report["reconciled_commits"] == []
        assert restarted.journal.get_by_command("restore")["state"] == "needs_attention"
        assert target.read_bytes() == newer
        assert registry.get_ready_storage_info(tx["target_run_id"])["display_name"] == "Replacement"
        assert file_sha256(source) == backup["database_sha256"]


@pytest.mark.parametrize("damage", ["wrong-command", "missing-digest", "inconsistent-copy"])
def test_restore_needs_the_verified_backup_of_this_exact_replacement(tmp_path, damage):
    root = tmp_path / "backup-identity"
    service, target = _interrupt_manual_replacement(root, tmp_path / "original.sqg2")
    tx = service.journal.get_by_command("restore")
    backup = json.loads(tx["safety_backup_json"])
    planned = json.loads(tx["planned_receipt_json"])
    source = root / "backups" / backup["backup_id"] / "career.sqlite"
    original_digest = file_sha256(source)
    if damage == "wrong-command":
        backup["command_id"] = "previous-replacement"
        planned["safety_backup"] = backup
    elif damage == "missing-digest":
        del backup["database_sha256"]
        planned["safety_backup"] = backup
    else:
        planned["safety_backup"]["display_name"] = "Unrelated"
    with closing(service._receipts.connect()) as db:
        db.execute(
            "UPDATE managed_import_tx SET safety_backup_json = ?, planned_receipt_json = ? WHERE command_id = ?",
            (json.dumps(backup, sort_keys=True, separators=(",", ":")),
             json.dumps(planned, sort_keys=True, separators=(",", ":")), "restore"),
        )
    target.write_bytes(b"interrupted write")
    report = service.recover_startup()
    assert report["restored_from_backup"] == []
    assert [row["command_id"] for row in report["needs_attention"]] == ["restore"]
    assert service.journal.get_by_command("restore")["state"] == "needs_attention"
    assert target.read_bytes() == b"interrupted write"
    assert file_sha256(source) == original_digest


@pytest.mark.parametrize(
    "lease, contender",
    [
        (CareerOperationCoordinator.read_lease, CareerOperationCoordinator.exclusive_lease),
        (CareerOperationCoordinator.shared_lease, CareerOperationCoordinator.admin_write_lease),
        (CareerOperationCoordinator.admin_write_lease, CareerOperationCoordinator.shared_lease),
        (CareerOperationCoordinator.exclusive_lease, CareerOperationCoordinator.read_lease),
    ],
)
def test_nested_lease_survives_inner_exception_until_outer_exit(lease, contender):
    coordinator = CareerOperationCoordinator()

    def attempt(run_id):
        with contender(coordinator, run_id, "competitor"):
            return run_id

    with ThreadPoolExecutor(max_workers=1) as worker:
        with lease(coordinator, "career", "operation"):
            with pytest.raises(RuntimeError, match="nested failure"):
                with lease(coordinator, "career", "operation"):
                    raise RuntimeError("nested failure")
            assert worker.submit(attempt, "other-career").result(timeout=5) == "other-career"
            with pytest.raises(CareerBusyError) as busy:
                worker.submit(attempt, "career").result(timeout=5)
            assert busy.value.code == "career_busy"
        assert worker.submit(attempt, "career").result(timeout=5) == "career"


def test_export_job_finalizer_releases_only_its_own_acquisition():
    coordinator = CareerOperationCoordinator()
    with coordinator.shared_lease("career", "export"):
        coordinator.acquire_shared("career", "export")
        with ThreadPoolExecutor(max_workers=1) as worker:
            worker.submit(coordinator.release_shared, "career", "export").result(timeout=5)
        coordinator.release_shared("career", "unknown")
        with coordinator.read_lease("career", "viewer"), coordinator.shared_lease("career", "second-export"):
            with pytest.raises(CareerBusyError):
                coordinator.acquire_exclusive("career", "replacement")
        with pytest.raises(CareerBusyError):
            coordinator.acquire_admin_write("career", "save")
    with coordinator.exclusive_lease("career", "replacement"):
        coordinator.release_exclusive("career", "unknown")
        with pytest.raises(CareerBusyError):
            coordinator.acquire_exclusive("career", "second-replacement")
