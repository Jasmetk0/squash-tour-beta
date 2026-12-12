"""EXPERIMENT — DO NOT MERGE. Independent cold check of a completed L5 trajectory.

Use a disposable database after the benchmark. Point PYTHONPATH at one engine
followed by the candidate's scripts. Both processes use the same check code.
"""

import argparse
import contextlib
import hashlib
import io
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_k27_check import audit_pairs, logical_revision
from experiment_gen2_k27_profile import graph_bytes
from experiment_gen2_l5_functions import history_queries
from experiment_gen2_season import _rss

from beta_engine.experiment_gen2.l2 import HEALTH_KEY, LIFECYCLE_KEY
from beta_engine.experiment_gen2.l5audit import lineage
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store


def verify(path, report):
    t0 = time.perf_counter()
    db = L5Store(path)
    rt = L5Runtime.open(db, "run", "branch")
    t1 = time.perf_counter()
    assert not rt.pending and rt.recovery is None
    current = {"trial": path.stem, "open_s": t1 - t0, **_rss(), "window": len(rt._saved_life)}
    current["live_state_bytes"] = graph_bytes(rt._saved_life, rt._saved_health,
                                              rt.payload["content"][LIFECYCLE_KEY]["states"],
                                              rt.payload["content"][HEALTH_KEY]["states"])
    inspect = []
    for _ in range(2):
        query = history_queries(rt)
        assert all(detail["equal"] for detail in query.values())
        inspect.append(query)
    current["queries"] = inspect
    t2 = time.perf_counter()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        audit_pairs(rt)
    proof = json.loads(out.getvalue())
    current["history"] = proof
    if os.environ["G2_K27"] == "1":
        from beta_engine.experiment_gen2.k27 import audit_history

        current["stored"] = audit_history(rt)
    current["history_and_checkpoint_s"] = time.perf_counter() - t2
    t3 = time.perf_counter()
    signed = hashlib.sha256()
    steps = 0
    sequence = lineage(db, "run", "branch")
    with report.open("x") as stream:
        for index, (rid, root) in enumerate(sequence):
            header = db.read_header("run", rid, root)
            if index:
                assert (header["parent_revision_id"], header["parent_root"]) == sequence[index - 1]
            for step in header["steps"]:
                db.get_blob(step)
                steps += 1
            view = SimpleNamespace(run_id="run", head_id=rid, head_root=root, store=db)
            line = u_text([rid, logical_revision(view)]) + "\n"
            signed.update(line.encode())
            stream.write(line)
    assert header["checkpoint_fingerprint"] == rt.cp_fp
    assert db.branch_head("run", "branch") == (rt.head_id, rt.head_root)
    current.update(revisions=len(sequence), steps=steps, logical_headers=signed.hexdigest(),
                   lineage_s=time.perf_counter() - t3, wall_s=time.perf_counter() - t0,
                   review_peak_KiB=_rss()["VmHWM"], head_root=rt.head_root)
    rt.close()
    db.close()
    print(u_text(current), flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("store", type=Path)
    args.add_argument("headers", type=Path)
    spec = args.parse_args()
    verify(spec.store, spec.headers)
