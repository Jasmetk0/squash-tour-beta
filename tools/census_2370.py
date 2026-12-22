"""Count actual live FAX slots, keep the first dense pre-command backup private."""
import json
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench


def census(folder):
    folder.mkdir()
    bench.configure_benchmark_runtime()
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    sizes = []
    current = None
    original = bench._exec_and_save
    accept = slots.accept_slot
    simulate = slots._simulate_slot_match
    elapsed = 0.0
    calls = 0

    def counted(*args, **kwargs):
        nonlocal elapsed, calls
        start = time.perf_counter()
        result = simulate(*args, **kwargs)
        elapsed += time.perf_counter() - start
        calls += 1
        return result

    def measured(rt, action, command_id, **kwargs):
        nonlocal current
        current = (rt, command_id, kwargs["save_id"]) if action == "next-slot" else None
        try:
            return original(rt, action, command_id, **kwargs)
        finally:
            current = None

    def record(cp, slot, **kwargs):
        if current:
            rt, command_id, save_id = current
            n = len(slot.remaining)
            if n >= 32 and not (folder / "dense.sqlite").exists():
                with closing(sqlite3.connect(folder / "dense.sqlite")) as db:
                    rt.store.db.backup(db)
                (folder / "command.json").write_text(json.dumps([command_id, save_id]))
                # Bind the disposable SQLite backup to its actual native owner.
                (folder / "probe.meta.json").write_text(json.dumps({
                    "run_id": rt.run_id, "branch_id": rt.branch_id,
                }), encoding="utf-8")
            before = calls
        result = accept(cp, slot, **kwargs)
        if current:
            assert calls - before == n and kwargs.get("_observe_match") and slots._replay_projections.get() is not None
            sizes.append(n)
            print(len(sizes), n, calls, round(elapsed, 2), flush=True)
        return result

    with patch.object(bench, "_exec_and_save", measured), patch.object(slots, "accept_slot", record), \
         patch.object(slots, "_simulate_slot_match", counted):
        report = bench.run_benchmark(players=1040, seed=2030001, planned_seasons=2,
                                     target_ordinal=66, db_path=folder / "probe.sqlite", verbose=False)
    assert sum(sizes) == report["sporting_counts"]["total_matches_played"] == 458
    print(sizes, calls, elapsed, report["totals"], report["serialization"], flush=True)


if __name__ == "__main__":
    census(Path(sys.argv[1]))
