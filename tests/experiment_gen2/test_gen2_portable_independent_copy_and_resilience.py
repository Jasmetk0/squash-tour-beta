"""Tests for Fast CI L5 config sync, versioned independent_copy lifecycle, and failure/cancel resilience."""

from __future__ import annotations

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
    INDEPENDENT_COPY_SCHEMA,
    ManagedPortableArchiveService,
    PortableArchiveError,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)
from tests.api.test_gen2_managed_admin import call, serve_managed
from tests.support.gen2_http import save_request
from tests.support.gen2_portable_support import (
    download_url_http,
    file_sha256,
    make_managed_registry,
    run_replay_audit,
    upload_archive_http,
)
from tools.bench_gen2_portable_archive import build_benchmark_career

pytestmark = pytest.mark.pr_critical


def _poll_job_done(client, job_id: str, timeout: float = 60.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = call(client, "GET", f"/admin/gen2/archives/jobs/{job_id}", 200).json()
        if snap["status"] in ("completed", "cancelled", "failed"):
            return snap
        time.sleep(0.05)
    raise AssertionError(f"Archive job {job_id} did not finish within {timeout}s")


def _advance_week_http(client, run_id: str, branch_id: str, cmd_id: str) -> dict[str, Any]:
    base = f"/admin/gen2/runs/{run_id}/branches/{branch_id}/calendar-tour"
    view_resp = call(client, "GET", base, 200)
    view = view_resp.json()
    snap = view_resp.headers["X-Gen2-Managed-Snapshot"]
    cmd = {
        "action": "transition",
        "command_id": cmd_id,
        "edition_id": None,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 412,
        "operator_label": "CopyTest",
        "audit_reason": "Independent copy parity check",
        "data": {},
    }
    prev = call(client, "POST", f"{base}/preview", 200, data=cmd, snapshot=snap).json()
    exec_resp = call(
        client,
        "POST",
        f"{base}/execute",
        201,
        data={
            "command": prev["command"],
            "expected_preview_fingerprint": prev["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=snap,
    )
    snap2 = exec_resp.headers["X-Gen2-Managed-Snapshot"]
    after_view = call(client, "GET", base, 200).json()
    save_resp = call(
        client,
        "POST",
        f"{base}/save",
        201,
        data=save_request(after_view),
        snapshot=snap2,
    )
    post_view = call(client, "GET", base, 200).json()
    return save_resp.json(), post_view


def test_l5_archive_verification_succeeds_even_when_runtime_l2_imported_without_incr(tmp_path):
    """Fast CI shard regression: stale runtime_l2.INCR=False / CHECK=True must not break validation or import."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    prev = preview_full_export(meta["db_path"])
    archive = tmp_path / "full.sqg2"
    export_full_archive(
        meta["db_path"],
        archive,
        expected_branch_heads=prev["expected_branch_heads"],
        expected_archive_digest=prev["archive_digest"],
    )

    saved_flags = (runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK)
    try:
        runtime_l2.SHARE = False
        runtime_l2.INCR = False
        runtime_l2.CHECK = True

        validated = validate_archive_file(archive)
        assert validated["archive_digest"] == prev["archive_digest"]
        assert (runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK) == (False, False, True)

        target_db = tmp_path / "imported.sqlite"
        receipt = import_standalone_archive(archive, target_db, expected_archive_digest=prev["archive_digest"])
        assert receipt["run_id"] == meta["run_id"]
        assert (runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK) == (False, False, True)
    finally:
        runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK = saved_flags


def test_independent_copy_across_full_custom_compact_preserves_hashes_rng_isolation_fork_restore_and_reexport(tmp_path):
    """Master §24.2 independent_copy: new local_run_id, immutable sporting_run_id, Fork, Restore, Replay & RNG parity."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    src_db: Path = meta["db_path"]
    orig_run_id: str = meta["run_id"]
    primary: str = meta["primary_branch_id"]

    full_prev = preview_full_export(src_db)
    full_arch = tmp_path / "full.sqg2"
    export_full_archive(
        src_db,
        full_arch,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )
    custom_prev = preview_custom_export(src_db, selected_branch_ids=["fork-alt-a2"])
    custom_arch = tmp_path / "custom.sqg2"
    export_custom_archive(
        src_db,
        custom_arch,
        selected_branch_ids=["fork-alt-a2"],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )
    compact_prev = preview_compact_snapshot(src_db, branch_id=primary)
    compact_arch = tmp_path / "compact.sqg2"
    export_compact_snapshot(
        src_db,
        compact_arch,
        branch_id=primary,
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )

    root = tmp_path / "managed-root"
    registry = make_managed_registry(root)
    svc = ManagedPortableArchiveService(registry, root)

    # First import original career normally.
    orig_prev = svc.import_preview(full_arch, mode="new", target_display_name="Original Career")
    assert orig_prev["can_import"] is True
    orig_rec = svc.import_confirm(
        full_arch,
        command_id="imp-orig-1",
        expected_preview_fingerprint=orig_prev["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name="Original Career",
    )
    assert orig_rec["run_id"] == orig_run_id

    # Same run_id preview shows independent_copy IS supported, and rejects duplicate display name.
    dup_prev = svc.import_preview(full_arch, mode="independent_copy", target_display_name="Original Career")
    assert dup_prev["can_import"] is False
    assert dup_prev["same_run_diff"]["available_resolutions"]["independent_copy"]["supported"] is True
    assert any(c["code"] == "display_name_conflict" for c in dup_prev["conflicts"])

    # Import independent copies for ALL THREE archive scopes alongside the original!
    copy_full_prev = svc.import_preview(full_arch, mode="independent_copy", target_display_name="Independent Full Copy")
    assert copy_full_prev["can_import"] is True
    copy_full_rec = svc.import_confirm(
        full_arch,
        command_id="imp-copy-full-1",
        expected_preview_fingerprint=copy_full_prev["preview_fingerprint"],
        explicit_confirmation=True,
        mode="independent_copy",
        target_display_name="Independent Full Copy",
    )
    copy_run_id = copy_full_rec["run_id"]
    assert copy_run_id != orig_run_id
    assert copy_full_rec["sporting_run_id"] == orig_run_id
    prov = copy_full_rec["independent_copy_provenance"]
    assert prov["schema_version"] == INDEPENDENT_COPY_SCHEMA
    assert prov["local_run_id"] == copy_run_id
    assert prov["sporting_run_id"] == orig_run_id
    assert prov["rng_identity_policy"] == "preserve_sporting_run_id_no_implicit_reseed"

    # Idempotent retry of independent_copy returns identical local_run_id without duplicating career.
    copy_retry = svc.import_confirm(
        full_arch,
        command_id="imp-copy-full-1",
        expected_preview_fingerprint=copy_full_prev["preview_fingerprint"],
        explicit_confirmation=True,
        mode="independent_copy",
        target_display_name="Independent Full Copy",
    )
    assert copy_retry == copy_full_rec

    # Custom & Compact independent copies also coexist cleanly!
    for idx, (arch, label) in enumerate([(custom_arch, "Independent Custom Copy"), (compact_arch, "Independent Compact Copy")], start=1):
        p = svc.import_preview(arch, mode="independent_copy", target_display_name=label)
        assert p["can_import"] is True
        r = svc.import_confirm(
            arch,
            command_id=f"imp-copy-extra-{idx}",
            expected_preview_fingerprint=p["preview_fingerprint"],
            explicit_confirmation=True,
            mode="independent_copy",
            target_display_name=label,
        )
        assert r["run_id"] != orig_run_id
        assert r["sporting_run_id"] == orig_run_id

    # Verify anchor-free replay_audit on copy's untouched sporting history (0 rewritten hashes!).
    opened_copy = registry.open(copy_run_id, primary)
    assert opened_copy.sporting_run_id == orig_run_id
    with closing(L5Store(opened_copy.path, run_id=orig_run_id)) as store:
        for bid in (primary, "fork-alt-a", "fork-alt-a2"):
            rep = run_replay_audit(store, orig_run_id, bid, from_anchor=False)
            assert rep["anchor"] == "not-used"
            audit_checkpoint(store, orig_run_id, *store.branch_head(orig_run_id, bid))

    # Exercise real Managed Admin HTTP on BOTH Original and Independent Full Copy side-by-side!
    with serve_managed(root) as (client, _origin, _):
        # Verify identical step produces identical RNG/sporting fingerprints (no implicit reseed!).
        orig_saved, orig_view = _advance_week_http(client, orig_run_id, primary, "same-rng-cmd-1")
        copy_saved, copy_view = _advance_week_http(client, copy_run_id, primary, "same-rng-cmd-1")
        assert orig_saved["run_id"] == orig_run_id
        assert copy_saved["run_id"] == copy_run_id
        assert copy_saved["sporting_run_id"] == orig_run_id
        assert copy_view["tour_fingerprint"] == orig_view["tour_fingerprint"]
        assert copy_view["checkpoint_fingerprint"] == orig_view["checkpoint_fingerprint"]
        assert copy_view["players"] == orig_view["players"]

        # Snapshot original DB SHA before mutating copy with Fork + Restore to prove 100% isolation!
        orig_db_path = registry.open(orig_run_id, primary).path
        orig_sha_before = file_sha256(orig_db_path)

        # Fork the independent copy over HTTP!
        copy_base = f"/admin/gen2/runs/{copy_run_id}/branches/{primary}/calendar-tour"
        copy_view_resp = call(client, "GET", copy_base, 200)
        copy_view = copy_view_resp.json()
        snap = copy_view_resp.headers["X-Gen2-Managed-Snapshot"]
        fork_cmd = {
            "command_id": "copy-fork-1",
            "display_name": "Copy Timeline Alt",
            "target_revision_id": copy_view["saved_head_revision_id"],
        }
        fprev = call(client, "POST", f"{copy_base}/fork/preview", 200, data=fork_cmd, snapshot=snap).json()
        fexec = call(
            client,
            "POST",
            f"{copy_base}/fork/execute",
            201,
            data={
                "command": fork_cmd,
                "expected_preview_fingerprint": fprev["preview_fingerprint"],
                "explicit_confirmation": True,
            },
            snapshot=snap,
        ).json()
        assert fexec["run_id"] == copy_run_id

        # Restore an earlier Saved revision on the copy over HTTP!
        revs = call(client, "GET", f"{copy_base}/saved-revisions", 200).json()["saved_revisions"]
        earlier_rev_id = revs[-2]["revision_id"]
        preflight_resp = call(client, "GET", f"{copy_base}/saved-revisions/{earlier_rev_id}/restore-preflight", 200)
        preflight = preflight_resp.json()
        assert preflight["run_id"] == copy_run_id
        restore_res = call(
            client,
            "POST",
            f"{copy_base}/saved-revisions/{earlier_rev_id}/restore",
            201,
            data={**preflight["review"], "explicit_confirmation": True},
            snapshot=preflight_resp.headers["X-Gen2-Managed-Snapshot"],
        ).json()
        assert restore_res["run_id"] == copy_run_id
        assert restore_res["saved_revision"]["run_id"] == copy_run_id

        # Original career bytes are 100% untouched!
        assert file_sha256(orig_db_path) == orig_sha_before

        # Re-export the independent copy via streaming job endpoint & re-import into a fresh installation!
        reexp_prev = call(
            client, "POST", "/admin/gen2/archives/export/preview", 200, data={"run_id": copy_run_id, "mode": "full_run"}
        ).json()
        assert reexp_prev["run_id"] == copy_run_id
        assert reexp_prev["sporting_run_id"] == orig_run_id
        assert reexp_prev["independent_copy_provenance"]["local_run_id"] == copy_run_id

        job_start = call(
            client,
            "POST",
            "/admin/gen2/archives/jobs/export",
            202,
            data={
                "run_id": copy_run_id,
                "mode": "full_run",
                "expected_branch_heads": reexp_prev["expected_branch_heads"],
                "expected_archive_digest": reexp_prev["archive_digest"],
            },
        ).json()
        done_job = _poll_job_done(client, job_start["job_id"])
        assert done_job["status"] == "completed"
        assert done_job["download_ready"] is True
        dl_bytes = download_url_http(client, f"/admin/gen2/archives/jobs/{job_start['job_id']}/download")
        assert len(dl_bytes) == reexp_prev["archive_size_bytes"]

        # Re-import into a brand-new empty Managed Admin installation!
        root2 = tmp_path / "fresh-target"
        reg2 = make_managed_registry(root2)
        svc2 = ManagedPortableArchiveService(reg2, root2)
        p2 = svc2.import_preview(dl_bytes, mode="new")
        assert p2["can_import"] is True
        assert p2["run_id"] == copy_run_id
        assert p2["sporting_run_id"] == orig_run_id
        r2 = svc2.import_confirm(
            dl_bytes,
            command_id="reimp-copy-1",
            expected_preview_fingerprint=p2["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
        )
        assert r2["run_id"] == copy_run_id
        assert r2["sporting_run_id"] == orig_run_id


def test_cooperative_cancellation_and_concurrent_import_resilience(tmp_path):
    """Verify safe cooperative cancellation (export & import) and concurrent upload lock safety."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=1, weeks_per_season=4, population=16)
    src_db: Path = meta["db_path"]

    prev = preview_full_export(src_db)
    archive = tmp_path / "full.sqg2"
    export_full_archive(
        src_db,
        archive,
        expected_branch_heads=prev["expected_branch_heads"],
        expected_archive_digest=prev["archive_digest"],
    )

    # 1. Cooperative cancellation mid-export leaves zero partial file at destination!
    cancelled_out = tmp_path / "cancelled-export.sqg2"
    export_calls = 0

    def cancel_mid_export() -> bool:
        nonlocal export_calls
        export_calls += 1
        return export_calls >= 3

    with pytest.raises(PortableArchiveError) as exc_exp:
        export_full_archive(
            src_db,
            cancelled_out,
            expected_branch_heads=prev["expected_branch_heads"],
            expected_archive_digest=prev["archive_digest"],
            cancel_check=cancel_mid_export,
        )
    assert exc_exp.value.code == "operation_cancelled"
    assert not cancelled_out.exists()

    # 2. Cooperative cancellation mid-import leaves zero target file and zero live mutation!
    cancelled_db = tmp_path / "cancelled-import.sqlite"
    import_calls = 0

    def cancel_mid_import() -> bool:
        nonlocal import_calls
        import_calls += 1
        return import_calls >= 4

    with pytest.raises(PortableArchiveError) as exc_imp:
        import_standalone_archive(
            archive,
            cancelled_db,
            expected_archive_digest=prev["archive_digest"],
            cancel_check=cancel_mid_import,
        )
    assert exc_imp.value.code == "operation_cancelled"
    assert not cancelled_db.exists()

    # 3. Concurrent HTTP imports of the same archive: exactly one wins, second gets clean conflict, zero corruption!
    root = tmp_path / "concurrent-root"
    raw_bytes = archive.read_bytes()
    with serve_managed(root) as (client, _, _):
        _, preview_body = upload_archive_http(client, "/admin/gen2/archives/import/preview", raw_bytes, 200, query={"mode": "new"})
        preview_fp = preview_body["preview_fingerprint"]

        outcomes: list[int] = []
        lock = threading.Lock()

        def worker(cmd_id: str) -> None:
            status, _ = upload_archive_http(
                client,
                "/admin/gen2/archives/import/confirm",
                raw_bytes,
                None,
                query={
                    "command_id": cmd_id,
                    "expected_preview_fingerprint": preview_fp,
                    "explicit_confirmation": "true",
                    "mode": "new",
                },
            )
            with lock:
                outcomes.append(status)

        t1 = threading.Thread(target=worker, args=("conc-imp-1",))
        t2 = threading.Thread(target=worker, args=("conc-imp-2",))
        t1.start()
        t2.start()
        t1.join(timeout=60)
        t2.join(timeout=60)
        assert sorted(outcomes) == [201, 409]
        runs = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert len(runs) == 1


def _reviewed_full_archive(path: Path) -> bytes:
    preview = preview_full_export(path)
    _, raw = export_full_archive(
        path, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert raw is not None
    return raw


def test_local_id_collision_cannot_replace_an_unrelated_sporting_history(tmp_path):
    from beta_engine.experiment_gen2 import managed_profiles as profiles

    root = tmp_path / "identity-collision"
    registry = make_managed_registry(root)
    service = ManagedPortableArchiveService(registry, root)
    target = registry.create(command_id="target", name="Local career", package_key=None)
    source = registry.create(command_id="source", name="Source Tour", package_key=profiles.TOUR)
    target_path = registry.open(target.run_id, target.branch_id).path
    source_path = registry.open(source.run_id, source.branch_id).path
    before = file_sha256(target_path)

    # A legitimate copy from another installation can already use the same local ID.
    copied = tmp_path / "copy.sqlite"
    import_standalone_archive(
        _reviewed_full_archive(source_path), copied, mode="independent_copy", local_run_id=target.run_id,
    )
    archive = _reviewed_full_archive(copied)
    for mode in ("new", "replace_existing"):
        preview = service.import_preview(archive, mode=mode, target_display_name=target.display_name)
        assert preview["run_id"] == target.run_id
        assert preview["sporting_run_id"] == source.run_id
        assert preview["can_import"] is False
        assert preview["conflicts"][0]["code"] == "sporting_identity_conflict"
        choices = preview["same_run_diff"]["available_resolutions"]
        assert choices["replace_existing"]["supported"] is False
        assert choices["independent_copy"]["supported"] is True

    with pytest.raises(PortableArchiveError) as error:
        service.import_confirm(
            archive, command_id="blocked", mode="replace_existing", target_display_name=target.display_name,
            expected_preview_fingerprint=preview["preview_fingerprint"], explicit_confirmation=True,
            enter_commit=lambda: pytest.fail("unrelated replacement reached commit"),
        )
    assert error.value.code == "sporting_identity_conflict"
    assert service.journal.get_by_command("blocked") is None
    assert not list((root / "backups").glob("pre-import-*"))
    assert file_sha256(target_path) == before

    independent = service.import_preview(archive, mode="independent_copy", target_display_name="Separate history")
    assert independent["can_import"] is True
    receipt = service.import_confirm(
        archive, command_id="separate", mode="independent_copy", target_display_name="Separate history",
        expected_preview_fingerprint=independent["preview_fingerprint"], explicit_confirmation=True,
    )
    assert receipt["run_id"] not in {source.run_id, target.run_id}
    assert receipt["sporting_run_id"] == source.run_id
    assert file_sha256(target_path) == before
