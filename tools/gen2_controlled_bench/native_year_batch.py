"""Compare individual vs strict batch reads on one generated, audited W52 Saved copy."""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from tools.gen2_controlled_bench.native_scale import ROOT, json_sha, require
from tools.gen2_controlled_bench.native_worker_abba import digest_file
from tools.gen2_controlled_bench.native_year import proc_io, run


def child(path, run_id, branch_id, expected_head, mode, ids):
    if (path.is_symlink() or path.name != "synthetic.sqlite"
            or not path.parent.name.startswith("gen2-native-year-batch-")):
        raise ValueError("Match batch measurement requires its own generated year")
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(path, run_id=run_id)) as store:
        head = store.branch_head(run_id, branch_id)
        header = store.read_header(run_id, *head)
        with closing(L5Runtime.open(store, run_id, header.get("sporting_branch_id", branch_id),
                                    pointer=branch_id)) as rt:
            require(rt.head_id == expected_head and not rt.pending, "Unexpected or dirty Saved head")
            io_before = proc_io("self")
            before = rt.counters.as_dict()
            start, cpu = time.perf_counter(), time.process_time()
            if mode == "single":
                records = tuple(rt.match_detail(mid) for mid in ids)
            elif mode == "batch":
                records = rt.match_details(ids)
            else:
                raise ValueError("Unknown benchmark read mode")
            cpu, wall = time.process_time()-cpu, time.perf_counter()-start
            io_after, after = proc_io("self"), rt.counters.as_dict()
            require([m.match_id for m in records] == list(ids), "Mismatch in match identity or order")
            require(all(m.result.rally_log.events and m.result.timeline_log and m.result.stamina_log for m in records),
                    "A match proof did not have real rally, timeline and stamina data")
            proofs = {m.match_id: {
                "record_hash": hashlib.sha256(m.model_dump_json().encode()).hexdigest(),
                "slot_checkpoint": m.source_checkpoint_fingerprint,
            } for m in records}
            return {"proofs": proofs, "exact_json_sha256": json_sha([m.model_dump(mode="json") for m in records]),
                    "lookup_cpu_s": cpu, "lookup_wall_s": wall,
                    "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    "ledger_counters": {k: after[k]-before[k] for k in before},
                    "process_io_delta": {k: io_after[k]-io_before[k] for k in io_before}}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        _, _, database, run_id, branch, expected_head, mode, *ids = sys.argv
        print(json.dumps(child(Path(database), run_id, branch, expected_head, mode, ids)))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=64)
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__ or not 32 <= args.players <= 1000:
        parser.error("Require Linux /proc, assertions enabled, and 32–1000 generated players")
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    total_started = time.perf_counter()
    trials = []

    def progress(label, **details):
        print(json.dumps({"stage": label, "wall_s": time.perf_counter()-total_started, **details}),
              file=sys.stderr, flush=True)

    def compare(career, head, match_ids, timeout):
        snapshot = digest_file(career.database)
        expected = None
        exact_json = None
        for mode in ("single", "batch", "batch", "single"):
            require(digest_file(career.database) == snapshot, "Measured source bytes changed before a leg")
            started = time.perf_counter()
            reply = subprocess.run([sys.executable, "-m", "tools.gen2_controlled_bench.native_year_batch", "child",
                                    str(career.database), career.run, career.source, head, mode, *match_ids],
                                   cwd=ROOT, capture_output=True, timeout=timeout, text=True, check=True)
            wall = time.perf_counter() - started
            result = json.loads(reply.stdout)
            proofs = result.pop("proofs")
            if expected is None:
                expected = proofs
                exact_json = result["exact_json_sha256"]
            require(expected == proofs and exact_json == result["exact_json_sha256"], "Full match bytes differ")
            require(digest_file(career.database) == snapshot, "A measurement leg changed Saved SQLite bytes")
            trials.append({"mode": mode, "total_fresh_process_wall_s": wall, **result})
            progress("strict_match_parity_leg", mode=mode, **result)
        return expected

    with tempfile.TemporaryDirectory(prefix="gen2-native-year-batch-") as temp:
        report = run(SimpleNamespace(players=args.players, trace=False), Path(temp), progress, prove_matches=compare)
    print(json.dumps({"schema": "gen2.native-match-batch-abba.v1", "source_commit": source_commit,
                      "scenario": report["case"], "audit": report["audit"], "trials": trials}, indent=2))


if __name__ == "__main__":
    main()
