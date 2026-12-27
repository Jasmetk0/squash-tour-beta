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
        import_standalone_archive(arch_path, dst, expected_archive_digest=prev["archive_digest"])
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
