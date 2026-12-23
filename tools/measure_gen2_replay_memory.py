"""Full anchor-free Replay of one Gen II career in its own process tree, with a hard memory limit.

    python tools/measure_gen2_replay_memory.py CAREER.sqlite --out replay.jsonl [--limit-mib 8192]

The parent opens nothing. It starts the Replay as a child, samples the resident
memory of the complete tree (itself included) and kills the tree at the limit.
The child calls the ordinary ``l5audit.replay_audit`` on the career, never from
an audit anchor, and writes one aggregate line per verified revision. Work on a
copy of the career: opening one can create SQLite side files. Feature switches
come from the environment and are recorded in the result. Linux only.
"""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]


def _status(pid, field):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(field + ":"):
            return int(line.split()[1])
    return 0


def tree_rss_kib(root):
    """Resident memory of a process and all its descendants, as one sample."""
    children = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                children.setdefault(_status(entry.name, "PPid"), []).append(int(entry.name))
            except (FileNotFoundError, ProcessLookupError):
                continue
    total, waiting = 0, [root]
    while waiting:
        pid = waiting.pop()
        waiting.extend(children.get(pid, ()))
        try:
            total += _status(pid, "VmRSS")
        except (FileNotFoundError, ProcessLookupError):
            continue
    return total


def replay(career, out):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import l5audit
    from beta_engine.experiment_gen2.l5store import L5Store

    with sqlite3.connect(f"file:{career}?mode=ro", uri=True) as conn:
        run_id = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        branches = [row[0] for row in conn.execute("SELECT branch_id FROM l5_branches")]
    if len(branches) != 1:
        raise SystemExit("Expected a career with exactly one Branch")
    started, cpu = time.perf_counter(), time.process_time()
    with out.open("w") as trace:
        def progress(count, revision_id):
            print(json.dumps({
                "revision": count, "wall_s": round(time.perf_counter() - started, 2),
                "cpu_s": round(time.process_time() - cpu, 2),
                "rss_mib": _status("self", "VmRSS") >> 10, "hwm_mib": _status("self", "VmHWM") >> 10,
            }), file=trace, flush=True)

        store = L5Store(career, run_id=run_id)
        try:
            result = l5audit.replay_audit(store, run_id, branches[0], progress=progress)
        finally:
            store.close()
        result.update(
            complete=True, wall_s=round(time.perf_counter() - started, 2),
            cpu_s=round(time.process_time() - cpu, 2), hwm_mib=_status("self", "VmHWM") >> 10,
            flags={k: v for k, v in sorted(os.environ.items()) if k.startswith("SQUASH_GEN2_")},
        )
        print(json.dumps(result), file=trace, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit-mib", type=int, default=8192)
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        return replay(args.career, args.out)
    child = subprocess.Popen(
        [sys.executable, __file__, str(args.career), "--out", str(args.out), "--child"])
    peak = 0
    try:
        while child.poll() is None:
            peak = max(peak, tree_rss_kib(os.getpid()))
            if peak >= args.limit_mib << 10:
                raise SystemExit(f"Replay reached the limit: {peak >> 10} MiB in the process tree")
            time.sleep(0.25)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    if child.returncode:
        raise SystemExit(f"Replay failed with exit code {child.returncode}")
    print(json.dumps({"complete": True, "peak_tree_mib": peak >> 10, "limit_mib": args.limit_mib}))


if __name__ == "__main__":
    main()
