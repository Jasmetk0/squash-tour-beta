"""End-to-end multi-season, multi-branch acceptance for Gen II Portable Careers (Full, Custom & Compact)."""

from __future__ import annotations

import shutil
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import (
    COMPACT_SNAPSHOT_FORMAT,
    CUSTOM_ARCHIVE_FORMAT,
    FULL_ARCHIVE_FORMAT,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)
from tests.support.gen2_portable_support import (
    backup_sqlite,
    cold_reopen_inspect_and_continue,
    run_replay_audit,
)
from tools import bench_gen2_portable_archive as benchmark
from tools.bench_gen2_portable_archive import build_benchmark_career

pytestmark = pytest.mark.pr_critical


def _export_all_three_scopes(src_db: Path, primary: str, out_dir: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    full_prev = preview_full_export(src_db)
    assert full_prev["format"] == FULL_ARCHIVE_FORMAT and len(full_prev["branches"]) == 4
    full_path = out_dir / "career-full.sqg2"
    export_full_archive(
        src_db,
        full_path,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )

    custom_prev = preview_custom_export(src_db, selected_branch_ids=["fork-alt-a2"])
    assert custom_prev["format"] == CUSTOM_ARCHIVE_FORMAT and custom_prev["omitted_branch_ids"] == ["fork-alt-b"]
    custom_path = out_dir / "career-custom.sqg2"
    export_custom_archive(
        src_db,
        custom_path,
        selected_branch_ids=["fork-alt-a2"],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )

    compact_prev = preview_compact_snapshot(src_db, branch_id=primary)
    assert compact_prev["format"] == COMPACT_SNAPSHOT_FORMAT and compact_prev["revision_count"] == 1
    assert compact_prev["compact_source"]["dropped_revision_count"] >= 10
    assert compact_prev["archive_size_bytes"] < full_prev["archive_size_bytes"]
    compact_path = out_dir / "career-compact.sqg2"
    export_compact_snapshot(
        src_db,
        compact_path,
        branch_id=primary,
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )
    return {"full": (full_path, full_prev), "custom": (custom_path, custom_prev), "compact": (compact_path, compact_prev)}


def _assert_clean_storage_health(db_path: Path, run_id: str) -> None:
    health = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=run_id)
    assert health["integrity"]["ok"] is True
    assert health["blobs"]["corrupt_count"] == 0
    assert health["blobs"]["missing_ref_count"] == 0
    assert health["blobs"]["unreferenced_blobs"] == 0


def _assert_bit_for_bit_parity(actual: dict[str, Any], reference: dict[str, Any], *, expected_season: int) -> None:
    assert actual["before_season_index"] == expected_season
    for key in (
        "before_sealed_transitions",
        "before_sealed_rankings",
        "before_tour_fp",
        "before_cp_fp",
        "saved_root",
        "after_tour_fp",
        "after_cp_fp",
        "after_ranking_rows",
        "after_players",
    ):
        assert actual[key] == reference[key]


def test_multi_season_multi_branch_8_step_e2e_acceptance_for_all_three_scopes(tmp_path):
    """Real multi-season, multi-branch 8-step E2E acceptance across Full, Custom & Compact archives."""
    src_dir = tmp_path / "original-install"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=2, weeks_per_season=4, population=16)
    src_db, run_id, primary = meta["db_path"], meta["run_id"], meta["primary_branch_id"]
    assert meta["source_branches"] == 4 and meta["source_revisions"] >= 20
    assert meta["seasons_completed"] == 2

    ref_primary_db = backup_sqlite(src_db, tmp_path / "reference-primary.sqlite")
    ref_fork_db = backup_sqlite(src_db, tmp_path / "reference-fork.sqlite")

    archives_dir = tmp_path / "archives"
    archives_dir.mkdir()
    exported = _export_all_three_scopes(src_db, primary, archives_dir)

    # Destroy source directory to prove 100% independence.
    shutil.rmtree(src_dir)
    assert not src_db.exists()

    targets: dict[str, Path] = {}
    for scope, (arch_path, prev) in exported.items():
        assert validate_archive_file(arch_path) == prev
        dst = tmp_path / f"target-{scope}" / "imported.sqlite"
        receipt = import_standalone_archive(arch_path, dst, expected_archive_digest=prev["archive_digest"])
        target = "fork-alt-a2" if scope == "custom" else primary
        info = dst.stat()
        with closing(L5Store.inspection_reader(str(dst), run_id, (info.st_dev, info.st_ino))) as store:
            revision, root = store.branch_head(run_id, target)
            benchmark._require_restored_scope(prev, receipt, target, {"head": revision, "head_root": root})
        _assert_clean_storage_health(dst, run_id)
        targets[scope] = dst

    ref_prim = cold_reopen_inspect_and_continue(ref_primary_db, run_id, primary, continue_rev_id="e2e-cont-p1")
    full_prim = cold_reopen_inspect_and_continue(targets["full"], run_id, primary, continue_rev_id="e2e-cont-p1")
    compact_prim = cold_reopen_inspect_and_continue(
        targets["compact"], run_id, primary, continue_rev_id="e2e-cont-p1", expect_compact=True
    )

    assert full_prim["before_sealed_transitions"] > 0 and full_prim["before_sealed_rankings"] > 0
    _assert_bit_for_bit_parity(full_prim, ref_prim, expected_season=2)
    assert full_prim["cp_audit_events"] == ref_prim["cp_audit_events"]

    with closing(L5Store(targets["full"], run_id=run_id)) as store:
        for bid in ("fork-alt-a", "fork-alt-a2", "fork-alt-b"):
            rep = run_replay_audit(store, run_id, bid, from_anchor=False)
            head = store.branch_head(run_id, bid)
            assert rep["anchor"] == "not-used" and rep["head"] == head[0]
            audit_checkpoint(store, run_id, *head)

    for key in (
        "before_season_index",
        "before_sealed_transitions",
        "before_sealed_rankings",
        "before_hot_rollovers",
        "before_tour_fp",
        "before_cp_fp",
        "cp_audit_events",
        "after_week",
        "after_ranking_rows",
        "after_players",
    ):
        assert compact_prim[key] == ref_prim[key]

    ref_fork = cold_reopen_inspect_and_continue(ref_fork_db, run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    custom_fork = cold_reopen_inspect_and_continue(targets["custom"], run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    _assert_bit_for_bit_parity(custom_fork, ref_fork, expected_season=1)


@pytest.mark.parametrize("receipt_change, cold_change, reason", [
    ({"run_id": "unrelated"}, {}, "run_id"),
    ({"archive_digest": "b" * 64}, {}, "archive_digest"),
    ({"archive_size_bytes": 4}, {}, "archive_size_bytes"),
    ({"primary_branch_id": "child"}, {}, "primary_branch_id"),
    ({"revision_count": 1}, {}, "revision_count"),
    ({"blob_count": 0}, {}, "blob_count"),
    ({"restored_branch_ids": ["primary", "primary"]}, {}, "branch set"),
    ({}, {"head": "other"}, "branch HEAD"),
    ({}, {"head_root": "b" * 64}, "branch HEAD"),
])
def test_benchmark_rejects_unrelated_import_or_cold_reopen(receipt_change, cold_change, reason):
    common = {
        "run_id": "run", "archive_digest": "a" * 64, "archive_size_bytes": 4096,
        "primary_branch_id": "primary", "revision_count": 3, "blob_count": 5,
    }
    heads = {"primary": ["one", "b" * 64], "child": ["two", "c" * 64]}
    preview = {**common, "expected_branch_heads": heads}
    receipt = {**common, "restored_branch_ids": ["child", "primary"]}
    cold = {"head": "two", "head_root": "c" * 64}
    benchmark._require_restored_scope(preview, receipt, "child", cold)
    with pytest.raises(RuntimeError, match=reason):
        benchmark._require_restored_scope(preview, receipt | receipt_change, "child", cold | cold_change)


def test_benchmark_heap_probe_does_not_consume_a_foreign_trace_or_leak_after_failure(monkeypatch):
    from types import SimpleNamespace

    events = []
    probe = SimpleNamespace(
        is_tracing=lambda: True, start=lambda: events.append("start"), stop=lambda: events.append("stop"),
        get_traced_memory=lambda: (3, 10),
    )
    monkeypatch.setattr(benchmark, "tracemalloc", probe)
    with pytest.raises(RuntimeError, match="exclusive ownership"):
        benchmark._heap_peak(lambda: events.append("unexpected"))

    def unexpected_setup(*args, **kwargs):
        pytest.fail("benchmark started a career before checking external instrumentation")

    monkeypatch.setattr(benchmark, "build_benchmark_career", unexpected_setup)
    with pytest.raises(RuntimeError, match="uninstrumented"):
        benchmark.run_benchmark()
    assert events == []

    def interrupted():
        raise OSError("interrupted import")

    probe.is_tracing = lambda: False
    with pytest.raises(OSError, match="interrupted import"):
        benchmark._heap_peak(interrupted)
    assert events == ["start", "stop"]
    assert benchmark._heap_peak(lambda: events.append("retry")) == 10
    assert events == ["start", "stop", "start", "retry", "stop"]


@pytest.mark.parametrize("seasons, weeks", [(0, 4), (1, 2)])
def test_benchmark_rejects_impossible_workload_before_creation(tmp_path, seasons, weeks):
    with pytest.raises(ValueError, match="Benchmark requires"):
        build_benchmark_career(tmp_path, seasons=seasons, weeks_per_season=weeks)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("failure", ["export", "size", "validation"])
def test_benchmark_stops_before_import_on_inconsistent_export(tmp_path, monkeypatch, failure):
    preview = {"run_id": "run", "archive_size_bytes": 4, "archive_digest": "a" * 64, "blob_count": 1}
    unrelated = dict(preview, blob_count=2)

    def write(path, reviewed):
        path.write_bytes(b"abc" if failure == "size" else b"abcd")
        return (unrelated if failure == "export" else reviewed), None

    def unexpected_import(*args, **kwargs):
        pytest.fail("benchmark imported an unverified archive")

    monkeypatch.setattr(benchmark, "validate_archive_file", lambda path: unrelated)
    monkeypatch.setattr(benchmark, "import_standalone_archive", unexpected_import)
    with pytest.raises(RuntimeError, match="validation differs" if failure == "validation" else "export differs"):
        benchmark._measure_scope(
            tmp_path, {"run_id": "run"}, scope_name="full_run", preview_fn=lambda: preview,
            export_fn=write, target_branch="primary",
        )
