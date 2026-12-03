"""Experiment #1981, hypothesis C: authenticated cold index warmup replay.

Uses real saved data, read-only SQLite, original materializer and original
index from pinned source. Only KnownValueIndex.add differs in candidate.
No application Save, snapshot cache or database writes. Timing and cProfile
are separate processes.
"""
import argparse
import ast
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import resource
import sqlite3
import subprocess
import sys
import time

from inspect_saved_v2_index_collisions import parse
from replay_saved_v2_index_experiment import BASE, SOURCE, load_source

CHUNK_CANDIDATE = "d3ba7258782267ab677ce2466a7a172f1c2348f0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("variant", choices=("base", "chunked"))
    parser.add_argument("--seq", type=int, default=95)
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    module = load_source("base", None)
    if args.variant == "chunked":
        candidate = subprocess.check_output(
            ["git", "show", f"{CHUNK_CANDIDATE}:{SOURCE}"], text=True
        )
        cls = next(node for node in ast.parse(candidate).body
                   if isinstance(node, ast.ClassDef) and node.name == "KnownValueIndex")
        # Replace just add; keep baseline match and all other functions.
        method = next(node for node in cls.body
                      if isinstance(node, ast.FunctionDef) and node.name == "add")
        exec(compile(ast.Module(body=[method], type_ignores=[]), SOURCE, "exec"), module.__dict__)
        module.KnownValueIndex.add = module.add
    base = subprocess.check_output(["git", "show", f"{BASE}:{SOURCE}"], text=True)
    materialize = next(node for node in ast.parse(base).body
                       if isinstance(node, ast.FunctionDef) and node.name == "_materialize_nodes")
    module.MAX_DEPTH, module.MAX_CHARS, module.MAX_FLAT_PIECES = 256, (1 << 31) - 1, 1 << 24
    exec(compile(ast.Module(body=[materialize], type_ignores=[]), SOURCE, "exec"), module.__dict__)

    wall, cpu = time.perf_counter(), time.process_time()
    db = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        assert db.execute("SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'").fetchall() == [("saved_v2.rope.1",)]
        stored = db.execute(
            "SELECT payload_json FROM branch_saved_revisions "
            "WHERE run_id='run' AND branch_id='branch' AND sequence=?", (args.seq,)
        ).fetchone()[0]
        envelope = json.loads(stored)["saved_v2"]
        assert envelope["run_id"] == "run" and envelope["format"] == "saved_v2.rope.1"
        nodes, pending = {}, [envelope["root"]]
        while pending:
            digests = list(dict.fromkeys(d for d in pending if d not in nodes))
            pending = []
            for start in range(0, len(digests), 500):
                batch = digests[start:start+500]
                found = dict(db.execute(
                    "SELECT digest,body FROM saved_revision_nodes WHERE run_id=? "
                    "AND digest IN (SELECT value FROM json_each(?))",
                    ("run", json.dumps(batch)),
                ))
                for d in batch:
                    node = parse(found[d], d)
                    nodes[d] = node
                    pending.extend(node[1])
    finally:
        db.close()
    setup_wall, setup_cpu = time.perf_counter() - wall, time.process_time() - cpu
    index = module.KnownValueIndex()

    def warm():
        return module._materialize_nodes(
            nodes, root=envelope["root"], expected_chars=envelope["chars"], derived=None,
            on_value_node=lambda d, t, s, e: index.add("run", d, t, s, e),
        )

    wall, cpu = time.perf_counter(), time.process_time()
    if args.profile:
        profile = cProfile.Profile()
        out = profile.runcall(warm)
    else:
        out = warm()
    elapsed, elapsed_cpu = time.perf_counter() - wall, time.process_time() - cpu
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if args.profile:
        pstats.Stats(profile, stream=sys.stderr).sort_stats("tottime").print_stats(20)
    # Exact entries, including order and SHA, and text; verification excluded
    # from the measured peak/time because it hashes the entire output again.
    print(json.dumps(dict(
        variant=args.variant, seq=args.seq, profile=args.profile, chars=len(out),
        nodes=len(nodes), entries=len(index._entries), wall=elapsed, cpu=elapsed_cpu,
        setup_wall=setup_wall, setup_cpu=setup_cpu, peak_rss_kib=peak,
        index_sha256=hashlib.sha256(repr(list(index._entries.items())).encode()).hexdigest(),
        text_sha256=hashlib.sha256(out.encode()).hexdigest(),
    ), sort_keys=True))


if __name__ == "__main__":
    main()
