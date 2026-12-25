"""End-to-end multi-season, multi-branch acceptance for Gen II Portable Careers (Full, Custom & Compact).

Exercises the full 8-step acceptance lifecycle on a real Gen II career with played
rally-by-rally matches, ranking publications, closed season archives, multiple
branches, nested forks, and a restore checkpoint:
1. Simulate across multiple seasons and explicitly Save.
2. Export Full Archive, Custom Archive, and Compact Snapshot.
3. Close original process and destroy the entire source installation directory.
4. Import into separate empty installations.
5. Cold reopen in fresh OS subprocesses.
6. Run independent anchor-free replay_audit, full L5 storage health, and audit_checkpoint.
7. Continue simulation (including Season Transition) and Save in a fresh OS subprocess.
8. Verify exact sporting parity against an uninterrupted reference career.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE, L5Store
from beta_engine.experiment_gen2.portable_archive import (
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
from tools.bench_gen2_portable_archive import build_benchmark_career

pytestmark = pytest.mark.pr_critical


def _cold_reopen_inspect_and_continue(
    db_path: Path,
    run_id: str,
    branch_id: str,
    *,
    continue_rev_id: str,
    expect_compact: bool = False,
) -> dict[str, Any]:
    """Run cold reopen, independent audit, continuation + Save inside a fresh OS subprocess."""
    script = (
        "import json\n"
        "from contextlib import closing\n"
        "from pathlib import Path\n"
        "from beta_engine.application.calendar_tour_service import CalendarTourCommand\n"
        "from beta_engine.experiment_gen2.internal import configure_internal_runtime\n"
        "configure_internal_runtime()\n"
        "from beta_engine.experiment_gen2.l5store import L5Store\n"
        "from beta_engine.experiment_gen2.runtime_l5 import L5Runtime\n"
        "from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit\n"
        f"db = Path({str(db_path)!r})\n"
        f"run_id, branch_id = {run_id!r}, {branch_id!r}\n"
        "with closing(L5Store(db, run_id=run_id)) as store:\n"
        "    head = store.branch_head(run_id, branch_id)\n"
        "    hdr = store.read_header(run_id, *head)\n"
        "    sporting = hdr.get('sporting_branch_id', hdr['branch_id'])\n"
        "    pre_audit = replay_audit(store, run_id, branch_id, from_anchor=False)\n"
        "    cp_audit = audit_checkpoint(store, run_id, *head)\n"
        "    with closing(L5Runtime.open(store, run_id, sporting, pointer=branch_id, semantic=True)) as rt:\n"
        "        before_week = rt.state.week.model_dump(mode='json')\n"
        "        before_season_index = rt.state.week.season_index\n"
        "        before_sealed_transitions = rt.windows['tour.transitions'].base\n"
        "        before_sealed_rankings = rt.windows['tour.rankings'].base\n"
        "        before_hot_rollovers = sorted({t.completed_week.season_index for t in rt.state.transitions if t.target_week.season_index > t.completed_week.season_index})\n"
        "        before_tour_fp = rt.tour_fingerprint\n"
        "        before_cp_fp = rt.cp_fp\n"
        "        before_ranking_rows = [r.model_dump(mode='json') for r in rt.state.rankings[-1].rows]\n"
        "        cmd = CalendarTourCommand(\n"
        "            action='transition', command_id='e2e-cont-next-week', edition_id=None,\n"
        "            expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,\n"
        "            expected_tour_fingerprint=rt.tour_fingerprint, seed=777,\n"
        "            operator_label='E2E', audit_reason='Post-import E2E continuation', data={},\n"
        "        )\n"
        "        prev = rt.preview_payload(cmd)\n"
        "        rt.execute({'command': cmd.model_dump(mode='json'), 'expected_preview_fingerprint': prev['preview_fingerprint'], 'explicit_confirmation': True})\n"
        f"        saved = rt.save({continue_rev_id!r})\n"
        "        after_week = rt.state.week.model_dump(mode='json')\n"
        "        after_tour_fp = rt.tour_fingerprint\n"
        "        after_cp_fp = rt.cp_fp\n"
        "        after_ranking_rows = [r.model_dump(mode='json') for r in rt.state.rankings[-1].rows]\n"
        "        latest_life = rt.lifecycle[max(rt.lifecycle)]\n"
        "        after_players = [p.model_dump(mode='json') for p in latest_life.players]\n"
        "    post_audit = replay_audit(store, run_id, branch_id, from_anchor=False)\n"
        "print(json.dumps({\n"
        "    'root_kind': hdr['kind'],\n"
        "    'pre_audit': pre_audit,\n"
        "    'cp_audit_events': cp_audit['events'],\n"
        "    'before_week': before_week,\n"
        "    'before_season_index': before_season_index,\n"
        "    'before_sealed_transitions': before_sealed_transitions,\n"
        "    'before_sealed_rankings': before_sealed_rankings,\n"
        "    'before_hot_rollovers': before_hot_rollovers,\n"
        "    'before_tour_fp': before_tour_fp,\n"
        "    'before_cp_fp': before_cp_fp,\n"
        "    'before_ranking_rows': before_ranking_rows,\n"
        "    'saved_head': saved['revision_id'],\n"
        "    'saved_root': saved['root'],\n"
        "    'after_week': after_week,\n"
        "    'after_tour_fp': after_tour_fp,\n"
        "    'after_cp_fp': after_cp_fp,\n"
        "    'after_ranking_rows': after_ranking_rows,\n"
        "    'after_players': after_players,\n"
        "    'post_audit': post_audit,\n"
        "}))\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], check=False, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise AssertionError(
            f"Cold reopen subprocess failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    data = json.loads(proc.stdout.strip())
    if expect_compact:
        assert data["root_kind"] == COMPACT_SNAPSHOT_BASE
    assert data["pre_audit"]["anchor"] == "not-used"
    assert data["post_audit"]["anchor"] == "not-used"
    assert data["post_audit"]["head"] == continue_rev_id
    return data


def test_multi_season_multi_branch_8_step_e2e_acceptance_for_all_three_scopes(tmp_path):
    """Real multi-season, multi-branch 8-step E2E acceptance across Full, Custom & Compact archives."""
    # Step 1: Simulate a real multi-season (2 completed closed seasons -> Season 3), 4-branch Gen II career
    # with an 8-player played ranked cup (7 rally-by-rally matches), rankings, nested forks & Restore checkpoint!
    src_dir = tmp_path / "original-install"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=2, weeks_per_season=4, population=16)
    src_db: Path = meta["db_path"]
    run_id: str = meta["run_id"]
    primary: str = meta["primary_branch_id"]
    assert meta["source_branches"] == 4
    assert meta["source_revisions"] >= 20

    # Keep TWO independent uninterrupted reference copies (one for primary parity, one for fork-alt-a2 parity).
    ref_primary_db = tmp_path / "reference-primary.sqlite"
    ref_fork_db = tmp_path / "reference-fork.sqlite"
    for dst in (ref_primary_db, ref_fork_db):
        with closing(sqlite3.connect(src_db.as_uri() + "?mode=ro", uri=True)) as src_c, closing(
            sqlite3.connect(dst)
        ) as dst_c:
            src_c.backup(dst_c)

    # Step 2: Export Full Archive, Custom Archive (nested fork-alt-a2), and Compact Snapshot (primary @ Season 3).
    archives_dir = tmp_path / "archives"
    archives_dir.mkdir()

    full_prev = preview_full_export(src_db)
    assert full_prev["format"] == FULL_ARCHIVE_FORMAT
    assert len(full_prev["branches"]) == 4
    full_path = archives_dir / "career-full.sqg2"
    export_full_archive(
        src_db,
        full_path,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )

    custom_prev = preview_custom_export(src_db, selected_branch_ids=["fork-alt-a2"])
    assert custom_prev["format"] == CUSTOM_ARCHIVE_FORMAT
    assert custom_prev["omitted_branch_ids"] == ["fork-alt-b"]
    custom_path = archives_dir / "career-custom.sqg2"
    export_custom_archive(
        src_db,
        custom_path,
        selected_branch_ids=["fork-alt-a2"],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )

    compact_prev = preview_compact_snapshot(src_db, branch_id=primary)
    assert compact_prev["format"] == COMPACT_SNAPSHOT_FORMAT
    assert compact_prev["revision_count"] == 1
    assert compact_prev["compact_source"]["dropped_revision_count"] >= 10
    assert compact_prev["archive_size_bytes"] < full_prev["archive_size_bytes"]
    compact_path = archives_dir / "career-compact.sqg2"
    export_compact_snapshot(
        src_db,
        compact_path,
        branch_id=primary,
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )

    # Step 3: Destroy original source installation completely to prove 100% independence!
    shutil.rmtree(src_dir)
    assert not src_db.exists()

    # Step 4: Validate & import each archive into its own separate empty installation directory.
    full_db = tmp_path / "target-full" / "imported.sqlite"
    custom_db = tmp_path / "target-custom" / "imported.sqlite"
    compact_db = tmp_path / "target-compact" / "imported.sqlite"

    assert validate_archive_file(full_path) == full_prev
    assert validate_archive_file(custom_path) == custom_prev
    assert validate_archive_file(compact_path) == compact_prev

    import_standalone_archive(full_path, full_db, expected_archive_digest=full_prev["archive_digest"])
    import_standalone_archive(custom_path, custom_db, expected_archive_digest=custom_prev["archive_digest"])
    import_standalone_archive(compact_path, compact_db, expected_archive_digest=compact_prev["archive_digest"])

    # Step 6 (part A): Independent full L5 storage health on all three imported targets (0 corrupt, 0 missing, 0 orphans).
    for target_db in (full_db, custom_db, compact_db):
        health = inspect_l5_storage(target_db, integrity="full", verify_blobs=True, run_id=run_id)
        assert health["integrity"]["ok"] is True
        assert health["blobs"]["corrupt_count"] == 0
        assert health["blobs"]["missing_ref_count"] == 0
        assert health["blobs"]["unreferenced_blobs"] == 0

    # Steps 5, 6 (part B), 7 & 8: Cold reopen in fresh OS subprocesses, anchor-free replay_audit,
    # continue simulation & Save, and verify parity against uninterrupted reference!
    ref_primary_out = _cold_reopen_inspect_and_continue(ref_primary_db, run_id, primary, continue_rev_id="e2e-cont-p1")
    full_primary_out = _cold_reopen_inspect_and_continue(full_db, run_id, primary, continue_rev_id="e2e-cont-p1")
    compact_primary_out = _cold_reopen_inspect_and_continue(
        compact_db, run_id, primary, continue_rev_id="e2e-cont-p1", expect_compact=True
    )

    # Full Archive vs uninterrupted Reference: 100% BIT-FOR-BIT cryptographic parity (including head_root & fingerprints)!
    assert full_primary_out["before_season_index"] == 2
    assert full_primary_out["before_sealed_transitions"] > 0
    assert full_primary_out["before_sealed_rankings"] > 0
    assert full_primary_out["before_sealed_transitions"] == ref_primary_out["before_sealed_transitions"]
    assert full_primary_out["before_sealed_rankings"] == ref_primary_out["before_sealed_rankings"]
    assert full_primary_out["before_hot_rollovers"] == ref_primary_out["before_hot_rollovers"]
    assert full_primary_out["before_tour_fp"] == ref_primary_out["before_tour_fp"]
    assert full_primary_out["before_cp_fp"] == ref_primary_out["before_cp_fp"]
    assert full_primary_out["saved_root"] == ref_primary_out["saved_root"]
    assert full_primary_out["after_tour_fp"] == ref_primary_out["after_tour_fp"]
    assert full_primary_out["after_cp_fp"] == ref_primary_out["after_cp_fp"]
    assert full_primary_out["after_ranking_rows"] == ref_primary_out["after_ranking_rows"]
    assert full_primary_out["after_players"] == ref_primary_out["after_players"]
    assert full_primary_out["cp_audit_events"] == ref_primary_out["cp_audit_events"]

    # Also verify all remaining branches in Full Archive pass anchor-free replay_audit!
    with closing(L5Store(full_db, run_id=run_id)) as store:
        for bid in ("fork-alt-a", "fork-alt-a2", "fork-alt-b"):
            rep = replay_audit(store, run_id, bid, from_anchor=False)
            assert rep["anchor"] == "not-used"
            head = store.branch_head(run_id, bid)
            assert rep["head"] == head[0]
            audit_checkpoint(store, run_id, *head)

    # Compact Snapshot vs uninterrupted Reference: exact pre-continuation fingerprints, sealed closed-season pages,
    # complete checkpoint event count, AND exact post-continuation sporting state (week, rankings, players)!
    assert compact_primary_out["before_season_index"] == 2
    assert compact_primary_out["before_sealed_transitions"] == ref_primary_out["before_sealed_transitions"]
    assert compact_primary_out["before_sealed_rankings"] == ref_primary_out["before_sealed_rankings"]
    assert compact_primary_out["before_hot_rollovers"] == ref_primary_out["before_hot_rollovers"]
    assert compact_primary_out["before_tour_fp"] == ref_primary_out["before_tour_fp"]
    assert compact_primary_out["before_cp_fp"] == ref_primary_out["before_cp_fp"]
    assert compact_primary_out["cp_audit_events"] == ref_primary_out["cp_audit_events"]
    assert compact_primary_out["after_week"] == ref_primary_out["after_week"]
    assert compact_primary_out["after_ranking_rows"] == ref_primary_out["after_ranking_rows"]
    assert compact_primary_out["after_players"] == ref_primary_out["after_players"]

    # Custom Archive (nested fork-alt-a2) vs uninterrupted Reference: 100% BIT-FOR-BIT parity!
    ref_fork_out = _cold_reopen_inspect_and_continue(ref_fork_db, run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    custom_fork_out = _cold_reopen_inspect_and_continue(custom_db, run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    assert custom_fork_out["before_season_index"] == 1
    assert custom_fork_out["before_sealed_transitions"] == ref_fork_out["before_sealed_transitions"]
    assert custom_fork_out["before_sealed_rankings"] == ref_fork_out["before_sealed_rankings"]
    assert custom_fork_out["before_tour_fp"] == ref_fork_out["before_tour_fp"]
    assert custom_fork_out["before_cp_fp"] == ref_fork_out["before_cp_fp"]
    assert custom_fork_out["saved_root"] == ref_fork_out["saved_root"]
    assert custom_fork_out["after_tour_fp"] == ref_fork_out["after_tour_fp"]
    assert custom_fork_out["after_cp_fp"] == ref_fork_out["after_cp_fp"]
    assert custom_fork_out["after_ranking_rows"] == ref_fork_out["after_ranking_rows"]
    assert custom_fork_out["after_players"] == ref_fork_out["after_players"]
