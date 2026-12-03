"""Experiment H2b: one exact native context call-site change, runtime only."""
from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path
import sqlite3
import statistics
import sys
from contextlib import closing

import engine_speed_07_step_attribution as base

OLD = 'blockers = service._transition_blockers(state, ctx, session, season=state.week.week == clock.weeks_per_year)'
NEW = 'blockers = service._transition_blockers(state, ctx, session, _checkpoint_fingerprint=cp_fingerprint, season=state.week.week == clock.weeks_per_year)'


def candidate(source):
    if source.count(OLD) != 1 or NEW in source:
        raise RuntimeError("pinned call site changed")
    return source.replace(OLD, NEW, 1)


def install(native):
    source = inspect.getsource(native._native_context)
    compiled = compile(candidate(source), inspect.getsourcefile(native._native_context), "exec")
    exec(compiled, native.__dict__)


def audit(tour):
    original = tour._transition_blockers
    counts = {"supplied": 0, "drift_negative": 0}

    def checked(state, ctx, session=None, *, _checkpoint_fingerprint=None, season=False):
        result = original(state, ctx, session, _checkpoint_fingerprint=_checkpoint_fingerprint, season=season)
        if _checkpoint_fingerprint is not None:
            assert _checkpoint_fingerprint == ctx[4].fingerprint
            assert result == original(state, ctx, session, season=season)
            counts["supplied"] += 1
            if counts["drift_negative"] == 0:
                wrong = "0"*64 if _checkpoint_fingerprint != "0"*64 else "1"*64
                corrupted = state.model_copy(update={"checkpoint_fingerprint": wrong})
                assert "sporting_owner_drift" in original(corrupted, ctx, session, _checkpoint_fingerprint=_checkpoint_fingerprint, season=season)
                assert "sporting_owner_drift" in original(corrupted, ctx, session, season=season)
                counts["drift_negative"] += 1
        return result

    tour._transition_blockers = staticmethod(checked)
    return counts


def reopen(root):
    # A separate interpreter, after the timed scenario and explicit Save.
    from tests.api.test_calendar_global_slots import inspect as inspect_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    path = root / "slot-worker.db"
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        view = inspect_tour(server)
        assert view["state"]["week"]["week"] == 5
    (root / "cold-inspection.json").write_text(json.dumps(view, sort_keys=True))
    print("COLD_INSPECTION", hashlib.sha256((root / "cold-inspection.json").read_bytes()).hexdigest())


def compare(root):
    cases = ("A1", "B1", "B2", "A2")
    records = {case: json.loads((root / case / "report.json").read_text()) for case in cases}
    attrs = {case: json.loads((root / case / "receipt-attribution.json").read_text()) for case in cases}
    cold = {case: hashlib.sha256((root / case / "cold-inspection.json").read_bytes()).hexdigest() for case in cases}
    before = records["A1"]
    mismatches = {}
    for case in cases:
        row = records[case]
        assert row["passed"] and not row["uncommitted_source_changes"]
        assert row["production_source_tree"] == before["production_source_tree"]
        assert attrs[case]["input_sha256"] == attrs["A1"]["input_sha256"]
        if row["history"] != before["history"]:
            tables = set(row["history"]["tables"]) | set(before["history"]["tables"])
            mismatches[case] = [t for t in sorted(tables) if row["history"]["tables"].get(t) != before["history"]["tables"].get(t)]
    metrics = {}
    for case, row in records.items():
        metrics[case] = {k: row[k] for k in ("scenario_wall_seconds", "scenario_process_cpu_seconds", "worker_wall_seconds", "worker_thread_cpu_seconds", "process_maxrss_kib", "worker_writer_lock_seconds")}
        metrics[case]["native_context_s"] = row["worker_seconds"].get("native_context")
        metrics[case]["transition_blockers_s"] = row["worker_seconds"].get("_transition_blockers")
    ratios = {}
    for key in metrics["A1"]:
        a = statistics.median([metrics[x][key] for x in ("A1", "A2")])
        b = statistics.median([metrics[x][key] for x in ("B1", "B2")])
        ratios[key] = {"A": a, "B": b, "change_pct": (b/a-1)*100 if a else None}
    result = {"source_tree": before["production_source_tree"], "input_sha256": attrs["A1"]["input_sha256"], "order": cases,
              "history_equal": not mismatches, "history_mismatches": mismatches,
              "cold_inspection_equal": len(set(cold.values())) == 1, "cold_hashes": cold,
              "metrics": metrics, "medians": ratios}
    (root / "h2b-comparison.json").write_text(json.dumps(result, indent=2))
    print("H2B_COMPARISON", json.dumps(result, sort_keys=True))
    assert result["history_equal"] and result["cold_inspection_equal"], "A/B evidence differs"


def main():
    if len(sys.argv) < 2:
        raise SystemExit("use A, B, audit, reopen or compare")
    mode = sys.argv.pop(1)
    repo = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(repo / "src"), str(repo)]
    if mode == "compare":
        compare(Path(sys.argv[1]))
        return
    if mode == "reopen":
        reopen(Path(sys.argv[1]))
        return
    if mode not in {"A", "B", "audit"}:
        raise SystemExit("invalid mode")
    from beta_engine.application import native_full_simulation as native
    from beta_engine.application.calendar_tour_service import CalendarTourService
    if mode != "A":
        install(native)
    counts = audit(CalendarTourService) if mode == "audit" else None
    base.main()
    if counts is not None:
        assert counts["supplied"] > 0 and counts["drift_negative"] == 1
        print("H2B_AUDIT", json.dumps(counts))


if __name__ == "__main__":
    main()
