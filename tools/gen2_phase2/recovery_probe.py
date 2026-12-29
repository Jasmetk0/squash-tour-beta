"""What the automatic archive readers really decided and did in the Recovery check.

    python -m tools.gen2_phase2.recovery_probe CAREER.sqlite --switches=off,load

The unchanged check counts constructed objects. This probe records each decision
with its inputs, whether a child finished valid work, and whether the parent took
over. The first constructor call in every mode is the check's own reader.
"""
import argparse
import json
import multiprocessing
import os
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter
from unittest.mock import patch


def main(source, names, free_mib):
    from beta_engine.experiment_gen2 import inspection_budget as budget
    from beta_engine.experiment_gen2 import load_readers
    from tests.experiment_gen2 import test_recovery_career as check

    real_children, real_started = load_readers._children, load_readers._started
    real_answer, real_stop = load_readers._LoadReaders.answer, load_readers._LoadReaders.stop
    report, reference = {}, None
    if free_mib:  # a controlled answer, the machine itself keeps its memory
        budget._available = lambda: free_mib * 2**20

    for name in names:
        rows, seen = [], Counter()

        def children():
            granted = real_children()
            rows.append({"granted": granted, "cpu": budget._cpu_budget(), "free_mib": budget._available() // 2**20,
                         "held_mib": budget.held_mib(), "others": len(budget.other_helpers()),
                         "alive": len(multiprocessing.active_children())})
            return granted

        def started(rt, editions):
            readers = real_started(rt, editions)
            seen["automatic_attempts"] += 1
            if readers is not None:
                readers.automatic = True
                seen["automatic_pools"] += 1
            return readers

        def answer(self, digest, validate):
            kind = "automatic" if getattr(self, "automatic", False) else "own_check"
            future = self.futures.get(digest)
            result = real_answer(self, digest, validate)
            by_child = future is not None and future.done() and not future.cancelled() and result is not None
            seen[f"{kind}_{'child' if by_child else 'parent'}_answers"] += 1
            return result

        def stop(self):
            pool = self.pool
            processes = tuple((getattr(pool, "_processes", None) or {}).values()) if pool else ()
            real_stop(self)
            seen["left_alive"] += sum(p.is_alive() for p in processes if p._popen is not None)

        results, real_exercise = [], check.exercise

        def exercise(*a, **k):  # its result is known before the check compares the counts
            results.append(real_exercise(*a, **k))
            return results[-1]

        begin = perf_counter()
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(check, "exercise", exercise), patch.object(load_readers, "_children", children), patch.object(load_readers, "_started", started),
              patch.object(load_readers._LoadReaders, "answer", answer),
              patch.object(load_readers._LoadReaders, "stop", stop)):
            try:
                error = check.exercise_switches(source, Path(tmp), [name]) and None
            except AssertionError as failure:
                frame = failure.__traceback__
                while frame.tb_next:
                    frame = frame.tb_next
                error = f"{Path(frame.tb_frame.f_code.co_filename).name}:{frame.tb_lineno}"
        result = results[0] if results else None
        if reference is None:
            reference = result
        report[name] = {
            "seconds": round(perf_counter() - begin, 1), "failed_at": error, "equal_to_first": result == reference,
            **seen, "decisions": len(rows), "granted": dict(Counter(r["granted"] for r in rows)),
            "first_decision": rows[0] if rows else None, "least_free_mib": min((r["free_mib"] for r in rows), default=None),
        }
        print(json.dumps({name: report[name]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--switches", default="off,load")
    parser.add_argument("--free-mib", type=int, help="pretend that this much memory is available")
    args = parser.parse_args()
    print(json.dumps({"free_mib": args.free_mib, "affinity": len(os.sched_getaffinity(0)), "max_readers": os.environ.get("SQUASH_GEN2_MAX_READERS")}))
    main(args.source, args.switches.split(","), args.free_mib)
