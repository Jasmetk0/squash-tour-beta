#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: Restore to historical boundaries, then continue simulating.

    experiment_gen2_restore_continue.py BASE.l2 WORKDIR [--targets 3] [--weeks 1] [--task fs-a]

For several ancestor revisions of the Branch HEAD (oldest supported, middle,
previous), on disposable copies of BASE:

1. Restore the target (production Run/Branch rewrite rules) and require the
   restored HEAD's sporting checkpoint and Tour fingerprints to equal the
   target's own (decoded independently at that revision).
2. A Full Simulation task recorded on the later history (``--task``) is
   refused exactly when the Restore removed one of its children's receipts.
3. Continue with a NEW Full Simulation task for ``--weeks`` weeks, twice, on
   two independent copies; both must end identical (fingerprints, HEAD,
   ledger root and original production Saved content hash).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
KEYS = ("checkpoint_fingerprint", "tour_fingerprint", "head", "head_root", "content_hash")


def continue_run(store, log, weeks):
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/experiment_gen2_fullsim.py"), "run", str(store),
                           "--log", str(log), "--task", "fs-after-restore", "--weeks", str(weeks), "--content-hash"],
                          env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit(proc.stderr[-3000:])
    final = [json.loads(x) for x in Path(log).read_text().splitlines() if '"final"' in x][-1]
    return {k: final[k] for k in KEYS}


def main():
    base, work = sys.argv[1], Path(sys.argv[2])
    arg = lambda name, default: type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default  # noqa: E731
    count, weeks, old_task = arg("--targets", 3), arg("--weeks", 1), arg("--task", "fs-a")
    work.mkdir(parents=True, exist_ok=True)
    from beta_engine.experiment_gen2.fullsim import G2FullSimulation
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()

    s = L2Store(base)
    rt = Runtime.open(s, "run", "branch", semantic=False)
    candidates, unsupported = [], []
    for rid, root, h in rt.lineage.headers[1:]:
        if h["branch_id"] != "branch" or "season_closure" in h["components"]["content"]:
            continue
        probe = Runtime(s, "run", "branch")
        try:
            probe._load_head(semantic=False, head=(rid, root))
            candidates.append((rid, root))
        except G2Unsupported:
            unsupported.append((rid, root))
        finally:
            probe.close()
    rt.close()
    s.close()
    picks = sorted({0, len(candidates) // 2, len(candidates) - 1})[:count]
    targets = [candidates[i] for i in picks]  # newest first in lineage order
    report = {"checks": [], "targets": []}

    def check(name, ok, **extra):
        report["checks"].append({"name": name, "ok": bool(ok), **extra})

    for index, (target, root) in enumerate(targets):
        expected = Runtime(L2Store(base), "run", "branch")
        expected._load_head(semantic=False, head=(target, root))
        want = (expected.cp_fp, expected.tour_fingerprint, expected.cp.week.model_dump(mode="json"))
        expected.close()
        finals = []
        for copy in ("x", "y"):
            path = work / f"t{index}{copy}.l2"
            shutil.copyfile(base, path)
            st = L2Store(str(path))
            rt = Runtime.open(st, "run", "branch", semantic=True)
            rt.restore(target, f"restore-{index}", previous_viewer_branch_id="branch",
                       restored_viewer_branch_id="branch")
            got = (rt.cp_fp, rt.tour_fingerprint, rt.cp.week.model_dump(mode="json"))
            if copy == "x":
                check(f"restored_state_equals_target:{index}", got == want, target=target, week=want[2]["week"])
                try:
                    task = G2FullSimulation.load(rt, old_task)
                except KeyError:
                    task = None
                    check(f"task_bound_to_actual_receipts:{index}", None, skipped="no such task in BASE")
                if task is not None:
                    present = {r.command_id for r in rt.state.receipts}
                    lost = [c["request"]["command"]["command_id"] for c in task.payload["children"]
                            if c["request"]["command"]["command_id"] not in present]
                    try:
                        task.step()
                        refused = False
                    except ValueError as exc:
                        refused = "receipts" in str(exc)
                    # Refused exactly when Restore removed a child's sporting receipt.
                    check(f"task_bound_to_actual_receipts:{index}", refused == bool(lost),
                          lost_children=len(lost), refused=refused)
            rt.close()
            st.close()
            log = work / f"t{index}{copy}.jsonl"
            log.unlink(missing_ok=True)
            finals.append(continue_run(path, log, weeks))
        check(f"continuation_deterministic:{index}", finals[0] == finals[1],
              checkpoint=finals[0]["checkpoint_fingerprint"])
        report["targets"].append({"target": target, "final": finals[0]})
    if unsupported:
        # An unsupported boundary (e.g. a pre-v13 checkpoint) is refused before any write.
        path = work / "unsupported.l2"
        shutil.copyfile(base, path)
        st = L2Store(str(path))
        rt = Runtime.open(st, "run", "branch", semantic=False)
        before = tuple(st.branch_head("run", "branch"))
        try:
            rt.restore(unsupported[0][0], "restore-unsupported", previous_viewer_branch_id="branch",
                       restored_viewer_branch_id="branch")
            check("unsupported_boundary_refused", False)
        except G2Unsupported as exc:
            check("unsupported_boundary_refused", tuple(st.branch_head("run", "branch")) == before,
                  target=unsupported[0][0], error=str(exc)[:80])
        rt.close()
        st.close()
    report["supported_boundaries"], report["unsupported_boundaries"] = len(candidates), len(unsupported)
    report["ok"] = all(c["ok"] for c in report["checks"] if c["ok"] is not None)
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
