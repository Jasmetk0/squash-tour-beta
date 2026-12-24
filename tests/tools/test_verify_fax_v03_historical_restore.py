"""Actual two-Finals career: old and later Saved cutoff Restore isolation."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tools import verify_fax_v03_historical_restore as historical_restore
from tools.verify_fax_v03_historical_restore import verify_historical_finals_restore


@pytest.mark.pr_critical
def test_restore_historical_finals_does_not_expose_future_results(tmp_path):
    # The L5 profile is process-scoped and runtime_l2 reads it on first import.
    # A shared shard can already have initialized an incompatible runtime.
    # Execute every sporting/Restore assertion in one fresh process, with no
    # mutation of the parent pytest process's environment or imported modules.
    result = subprocess.run(
        [sys.executable, "-c", (
            "from pathlib import Path\n"
            "import sys\n"
            "from pytest import MonkeyPatch\n"
            "from tests.tools.test_verify_fax_v03_historical_restore import _run_historical_finals_case\n"
            "with MonkeyPatch.context() as monkeypatch:\n"
            "    _run_historical_finals_case(Path(sys.argv[1]), monkeypatch)\n"
        ), str(tmp_path)],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True, text=True, timeout=300, check=False,
    )
    assert result.returncode == 0, result.stdout + "\n" + result.stderr


def _run_historical_finals_case(tmp_path, monkeypatch):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, two_finals_document

    clock = RunCalendar(52, 1, 2030, 2)
    document = two_finals_document(clock)
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_multi_season_portfolio_document", lambda *a, **kw: document)
    monkeypatch.setattr(bench, "build_fax_v03_portfolio_document", lambda *a, **kw: synthetic_document(clock))
    db = tmp_path / "career.sqlite"
    config = dict(players=72, seed=802, db_path=db, verbose=False, planned_seasons=2,
                  verify_reopen_restore=False)
    first = bench.run_benchmark(**config, target_ordinal=10)
    with pytest.raises(ValueError, match="two confirmed Finals"):
        verify_historical_finals_restore(db)
    result = bench.run_benchmark(**config, target_ordinal=67)
    assert result["sporting_counts"]["finals_matches_played"] == 30
    historical, latest = result["finals_reservations"]
    assert historical == first["finals_reservations"][0]
    baseline = (result["integrity"]["final_head_id"], result["integrity"]["final_head_root"])
    old = verify_historical_finals_restore(db)
    assert old["target_season_index"] == historical["season_index"]
    assert old["target_revision_id"] == historical["source_saved_head"]
    assert old["future_finals_matches_hidden"] == 30
    assert old["earlier_finals_matches_preserved"] == 0
    assert old["cold_reopen_verified"] and old["source_unchanged"]
    later = verify_historical_finals_restore(db, season_index=latest["season_index"])
    assert later["target_revision_id"] == latest["source_saved_head"]
    assert later["future_finals_matches_hidden"] == 15
    assert later["earlier_finals_matches_preserved"] == 15
    assert later["cold_reopen_verified"] and later["source_unchanged"]
    for report in (old, later):
        assert (report["source_head_id"], report["source_head_root"]) == baseline
    owner = json.loads(db.with_suffix(".meta.json").read_text())
    with (closing(bench.L5Store(db, run_id=owner["run_id"])) as store,
          closing(bench.L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
        assert (rt.head_id, rt.head_root) == baseline and not rt.pending
        assert rt.match_detail(historical["played_match_ids"][0]).match_id == historical["played_match_ids"][0]
        assert rt.match_detail(latest["played_match_ids"][0]).match_id == latest["played_match_ids"][0]


def _source_guard_db(tmp_path):
    path = tmp_path / "source-guard.sqlite"
    with closing(sqlite3.connect(path)) as writer:
        writer.executescript("""
            CREATE TABLE l5_branches (
                branch_id TEXT, head_revision_id TEXT, head_root TEXT
            );
            CREATE TABLE l5_revisions (
                branch_id TEXT, revision_id TEXT, root TEXT
            );
            CREATE TABLE marker (value INTEGER);
            INSERT INTO l5_branches VALUES ('branch', 'rev', 'root');
            INSERT INTO l5_revisions VALUES ('branch', 'rev', 'root');
        """)
        writer.commit()
    return path


@pytest.mark.pr_critical
def test_source_version_guard_detects_same_head_write(tmp_path):
    path = _source_guard_db(tmp_path)
    with (closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader,
          closing(sqlite3.connect(path)) as writer):
        reader.execute("PRAGMA query_only=ON")
        expected = historical_restore._source_identity(reader, "branch")
        historical_restore._require_source_unchanged(reader, "branch", expected)

        # A concurrent commit can change the copied database without moving HEAD.
        writer.execute("INSERT INTO marker VALUES (1)")
        writer.commit()
        assert historical_restore._source_head(reader, "branch") == expected[0]
        with pytest.raises(ValueError, match="changed concurrently"):
            historical_restore._require_source_unchanged(reader, "branch", expected)


@pytest.mark.pr_critical
def test_source_identity_rejects_write_between_version_and_head(tmp_path, monkeypatch):
    path = _source_guard_db(tmp_path)
    original_head = historical_restore._source_head
    with (closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader,
          closing(sqlite3.connect(path)) as writer):
        reader.execute("PRAGMA query_only=ON")

        def read_then_concurrent_commit(connection, branch_id):
            head = original_head(connection, branch_id)
            writer.execute("INSERT INTO marker VALUES (2)")
            writer.commit()
            return head

        monkeypatch.setattr(historical_restore, "_source_head", read_then_concurrent_commit)
        with pytest.raises(ValueError, match="changed concurrently"):
            historical_restore._source_identity(reader, "branch")
