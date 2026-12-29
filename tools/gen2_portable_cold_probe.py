"""Cold read of the Portable benchmark's disposable import, in a fresh interpreter.

The historical cold_open_ms includes configuration through checkpoint audit.
It excludes process launch, loading this module, shutdown and report serialization.
Each phase records wall time and process CPU time independently.
On Linux, report VmHWM since exec alongside the original getrusage metric.
"""
import json
import sys
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from tools.gen2_benchmark_memory import peak_rss_kib


def sample() -> tuple[int, int]:
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start: tuple[int, int], end: tuple[int, int]) -> dict[str, int]:
    return {"wall_ns": end[0] - start[0], "cpu_ns": end[1] - start[1]}


def _linux_exec_peak_kib() -> int | None:
    """A heavy launcher can set a floor on ru_maxrss even after exec."""
    if sys.platform != "linux":
        return None
    try:
        with Path("/proc/self/status").open("rb") as status:
            for line in status:
                if line.startswith(b"VmHWM:"):
                    _, amount, unit = line.split()
                    if unit == b"kB" and amount.isdigit():
                        return int(amount)
    except (OSError, ValueError):
        return None
    return None


@dataclass(frozen=True)
class _ColdReadTimeline:
    start: tuple[int, int]
    configured: tuple[int, int]
    located: tuple[int, int]
    opened: tuple[int, int]
    audited: tuple[int, int]

    def breakdown(self):
        return {
            "configure_and_import": elapsed(self.start, self.configured),
            "store_and_header": elapsed(self.configured, self.located),
            "semantic_open": elapsed(self.located, self.opened),
            "checkpoint_audit": elapsed(self.opened, self.audited),
        }


def require_clean_checkpoint(rt, branch: str, head, checkpoint) -> None:
    """A fork pointer can legitimately differ from the sporting branch ID."""
    if (rt.pointer_id, rt.head_id, rt.head_root) != (branch, *head):
        raise RuntimeError("Cold read and audit did not use the same branch HEAD")
    # Rejection leaves the Saved state intact and can leave pending empty.
    # Neither a recovered nor a rejected journal belongs to a fresh import.
    if rt.recovery is not None or rt.pending:
        raise RuntimeError("Cold read found a Working Draft journal")
    if (checkpoint["revision_id"], checkpoint["fingerprint"]) != (rt.head_id, rt.cp_fp):
        raise RuntimeError("Cold read differs from the audited checkpoint")


def require_current_saved_head(store, run_id: str, pointer: str, head) -> None:
    """Check the final state in one fresh read-only snapshot, outside the timed interval."""
    with closing(store.fresh_reader()) as reader:
        reader.assert_same_file()
        reader.db.execute("BEGIN")
        if tuple(reader.branch_head(run_id, pointer)) != tuple(head):
            raise RuntimeError("Branch HEAD changed during cold verification")
        reader.read_header(run_id, *head)
        # Draft journals belong to local pointers even when two forks share a sporting owner.
        draft = reader.db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (pointer,))
        if draft.fetchone() is not None:
            raise RuntimeError("Cold read found a Working Draft journal")
        reader.assert_same_file()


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
            require_current_saved_head(store, run_id, branch, head)
            total = elapsed(start, audited)
            timeline = _ColdReadTimeline(start=start, configured=configured, located=located, opened=opened, audited=audited)
            return {
                "cold_open_ms": round(total["wall_ns"] / 1_000_000, 2),
                "cold_open_cpu_ms": round(total["cpu_ns"] / 1_000_000, 2),
                "cold_open_phases": timeline.breakdown(),
                "child_peak_rss_kib": peak_rss_kib(),
                "child_vm_hwm_kib": _linux_exec_peak_kib(),
                "head": rt.head_id,
                "head_root": rt.head_root,
            }


if __name__ == "__main__":
    path, run, pointer = sys.argv[1:]
    print(json.dumps(_probe(Path(path), run, pointer)))
