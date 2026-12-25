"""Do hundreds of Saved revisions slow down one Save, the lineage check or reopening?

    ledger_growth.py [players] [seconds]      default 200 players, 40 seconds of weeks
"""

import sys
import tempfile
import time

from common import new_career, opened, week_request


def main():
    players = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 40
    with tempfile.TemporaryDirectory() as folder:
        database = new_career(folder, population=players, seasons=8)
        steps, sizes, started = [], [database.stat().st_size], time.perf_counter()
        with opened(database) as (store, runtime):
            while time.perf_counter() - started < budget and runtime.state.week.ordinal < 8 * 52 - 1:
                begin = time.perf_counter()
                runtime.execute(week_request(runtime, f"week-{len(steps)}"))
                runtime.save(f"save-{len(steps)}")
                steps.append(time.perf_counter() - begin)
            begin = time.perf_counter()
            revisions = len(store.authenticated_lineage(runtime.run_id, runtime.pointer_id))
            lineage = time.perf_counter() - begin
            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            sizes.append(database.stat().st_size)
        begin = time.perf_counter()
        with opened(database):
            reopen = time.perf_counter() - begin
    fifth = max(1, len(steps) // 5)
    print(f"{players} players, {len(steps)} Saves, {(sizes[1] - sizes[0]) / len(steps) / players:.0f} B per player and week")
    print(f"step: first fifth {sum(steps[:fifth]) / fifth:.3f} s, last fifth {sum(steps[-fifth:]) / fifth:.3f} s")
    print(f"lineage check {1000 * lineage / revisions:.3f} ms per revision, reopening {reopen:.2f} s")


if __name__ == "__main__":
    main()
