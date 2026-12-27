"""Cold read of the Portable benchmark's disposable import, in a fresh interpreter.

The historical cold_open_ms includes configuration through checkpoint audit.
It excludes process launch, loading this module, shutdown and report serialization.
Each phase records wall time and process CPU time independently.
"""
import json
import sys
import time
from contextlib import closing
from pathlib import Path

from tools.gen2_benchmark_memory import peak_rss_kib


def sample() -> tuple[int, int]:
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start: tuple[int, int], end: tuple[int, int]) -> dict[str, int]:
    return {"wall_ns": end[0] - start[0], "cpu_ns": end[1] - start[1]}


def _breakdown(start, configured, located, opened, audited):
    return {
        "configure_and_import": elapsed(start, configured),
        "store_and_header": elapsed(configured, located),
        "semantic_open": elapsed(located, opened),
        "checkpoint_audit": elapsed(opened, audited),
    }


def require_clean_checkpoint(rt, branch: str, head, checkpoint) -> None:
    """A fork pointer can legitimately differ from the sporting branch ID."""
    if rt.pointer_id != branch or tuple(head) != (rt.head_id, rt.head_root):
        raise RuntimeError("Cold read and audit did not use the same branch HEAD")
    # Rejection leaves the Saved state intact and can leave pending empty.
    # Neither a recovered nor a rejected journal belongs to a fresh import.
    if rt.recovery is not None or rt.pending:
        raise RuntimeError("Cold read found a Working Draft journal")
    if (checkpoint["revision_id"], checkpoint["fingerprint"]) != (rt.head_id, rt.cp_fp):
        raise RuntimeError("Cold read differs from the audited checkpoint")


def _probe(database: Path, run_id: str, branch: str) -> dict:
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    if not database.is_file() or database.is_symlink():
        raise ValueError("Expected the benchmark's imported database")
    start = sample()
    configure_internal_runtime()
    # Do not import the runtime before the process has selected its L5 profile.
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    configured = sample()
    with closing(L5Store(database, run_id=run_id)) as store:
        head = store.branch_head(run_id, branch)
        header = store.read_header(run_id, *head)
        sporting = header.get("sporting_branch_id", header["branch_id"])
        located = sample()
        with closing(L5Runtime.open(store, run_id, sporting, pointer=branch, semantic=True)) as rt:
            opened = sample()
            checkpoint = audit_checkpoint(store, run_id, *head)
            audited = sample()
            require_clean_checkpoint(rt, branch, head, checkpoint)
            total = elapsed(start, audited)
            return {
                "cold_open_ms": round(total["wall_ns"] / 1_000_000, 2),
                "cold_open_cpu_ms": round(total["cpu_ns"] / 1_000_000, 2),
                "cold_open_phases": _breakdown(start, configured, located, opened, audited),
                "child_peak_rss_kib": peak_rss_kib(),
                "head": rt.head_id,
                "head_root": rt.head_root,
            }


if __name__ == "__main__":
    path, run, pointer = sys.argv[1:]
    print(json.dumps(_probe(Path(path), run, pointer)))
