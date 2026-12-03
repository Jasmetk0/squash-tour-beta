"""Experiment #1981: combined B+C replay on actual parent/child Saved v2 history.

Only boundary decoder and index add change. No HTTP, transaction writes or
application replay. Uses pinned source definitions and read-only node fetching.
"""
import argparse
import ast
import concurrent.futures
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import time

from inspect_saved_v2_index_collisions import parse
from profile_saved_v2_index_warmup_experiment import CHUNK_CANDIDATE
from replay_saved_v2_index_experiment import BASE, SOURCE, load_source
from process_measurement import peak_rss_kib


def run(database, mode, seq, hash_workers=None):
    if hash_workers is not None and mode != "BC":
        raise ValueError("Parallel probe compares only BC with BC plus independent hashing")
    m = load_source("base", None)
    if mode in ("B", "BC"):
        m._decoder = json.JSONDecoder(object_hook=lambda _object: None)
    if mode in ("C", "BC"):
        candidate = subprocess.check_output(
            ["git", "show", f"{CHUNK_CANDIDATE}:{SOURCE}"], text=True
        )
        cls = next(n for n in ast.parse(candidate).body
                   if isinstance(n, ast.ClassDef) and n.name == "KnownValueIndex")
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "add")
        if hash_workers is not None:
            # Experiment-only precomputation, on a private single-writer index.
            # Do not expose this as a production cache API: simultaneous writes,
            # evictions and failure atomicity need independent validation.
            import textwrap
            code = textwrap.dedent(ast.get_source_segment(candidate, method))
            # ast.get_source_segment starts at 'def', not its class indentation.
            lines = code.splitlines()
            code = lines[0] + "\n" + textwrap.indent(textwrap.dedent("\n".join(lines[1:])), "    ")
            start = code.index("    block = 1024 * 1024")
            end = code.index("    with self._lock:", start)
            original = code[start:end]
            assert "sha = hasher.digest()" in original
            code = code[:start] + "    sha = _precomputed.get((run_id, digest, start, end))\n    if sha is None:\n" + textwrap.indent(original, "    ") + code[end:]
            m._precomputed = {}
            exec(code, m.__dict__)
        else:
            exec(compile(ast.Module(body=[method], type_ignores=[]), SOURCE, "exec"), m.__dict__)
        m.KnownValueIndex.add = m.add
    base = subprocess.check_output(["git", "show", f"{BASE}:{SOURCE}"], text=True)
    materialize = next(n for n in ast.parse(base).body
                       if isinstance(n, ast.FunctionDef) and n.name == "_materialize_nodes")
    m.MAX_DEPTH, m.MAX_CHARS, m.MAX_FLAT_PIECES = 256, (1 << 31) - 1, 1 << 24
    exec(compile(ast.Module(body=[materialize], type_ignores=[]), SOURCE, "exec"), m.__dict__)

    phases = {}

    def timed(label, call):
        w, c = time.perf_counter(), time.process_time()
        result = call()
        phases[label] = dict(wall=time.perf_counter()-w, cpu=time.process_time()-c,
                             hwm=peak_rss_kib())
        return result

    def get_input():
        db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            assert db.execute("SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'").fetchall() == [("saved_v2.rope.1",)]
            rows = db.execute(
                "SELECT sequence,revision_id,parent_revision_id,payload_json FROM branch_saved_revisions "
                "WHERE run_id='run' AND branch_id='branch' AND sequence IN (?,?) ORDER BY sequence",
                (seq-1, seq),
            ).fetchall()
            assert len(rows) == 2 and rows[0][1] == rows[1][2]
            envs = [json.loads(row[3])["saved_v2"] for row in rows]
            assert all(e["run_id"] == "run" and e["format"] == "saved_v2.rope.1" for e in envs)
            nodes, pending = {}, [e["root"] for e in envs]
            while pending:
                digests = list(dict.fromkeys(d for d in pending if d not in nodes))
                pending = []
                for start in range(0, len(digests), 500):
                    batch = digests[start:start+500]
                    found = dict(db.execute(
                        "SELECT digest,body FROM saved_revision_nodes WHERE run_id=? "
                        "AND digest IN (SELECT value FROM json_each(?))", ("run", json.dumps(batch))
                    ))
                    for d in batch:
                        nodes[d] = parse(found[d], d)
                        pending.extend(nodes[d][1])
            return envs, nodes
        finally:
            db.close()

    envs, nodes = timed("setup", get_input)
    parent, target = envs
    index = m.KnownValueIndex()

    def read(envelope, callback=None, data=None):
        return m._materialize_nodes(nodes if data is None else data,
            root=envelope["root"], expected_chars=envelope["chars"], on_value_node=callback, derived=None)

    def index_sha():
        return hashlib.sha256(repr(list(index._entries.items())).encode()).hexdigest()

    def reachable(root, data):
        todo, seen = [root], set()
        while todo:
            d = todo.pop()
            if d not in seen:
                seen.add(d)
                todo.extend(data[d][1])
        return seen

    task_stats = {}

    def add_many(label, text, marks):
        if not hash_workers:
            for d, s, e in marks:
                index.add("run", d, text, s, e)
            task_stats[label] = {"large_tasks": 0, "large_chars": 0}
            return
        candidates = {}
        for d, s, e in marks:
            if e-s > 1024*1024 and ("run", d) not in index._entries:
                candidates.setdefault(d, (d, s, e))

        def one(mark):
            d, s, e = mark
            assert 0 <= s <= e <= len(text)
            hasher = hashlib.sha256()
            for position in range(s, e, 1024*1024):
                hasher.update(text[position:min(position+1024*1024, e)].encode("utf-8"))
            return ("run", d, s, e), hasher.digest()

        assert not m._precomputed
        with concurrent.futures.ThreadPoolExecutor(max_workers=hash_workers) as pool:
            m._precomputed = dict(pool.map(one, candidates.values()))
        try:
            # The original serial LRU publication order is retained. The
            # memo is keyed to the exact span and this one immutable text.
            for d, s, e in marks:
                index.add("run", d, text, s, e)
        finally:
            m._precomputed = {}
        task_stats[label] = {"large_tasks": len(candidates),
                             "large_chars": sum(e-s for _, s, e in candidates.values())}

    # Target text remains live while warming its parent, approximating the
    # actual before-insert lifetime. Do not retain parent text after warmup.
    text = timed("target_read", lambda: read(target))
    if hash_workers is None:
        parent_text = timed("warm_parent", lambda: read(
            parent, lambda d,t,s,e: index.add("run", d,t,s,e)))
        del parent_text
    else:
        marks = []
        parent_text = timed("materialize_parent", lambda: read(
            parent, lambda d,t,s,e: marks.append((d,s,e))))
        timed("warm_hash", lambda: add_many("warm", parent_text, marks))
        del parent_text, marks
    warm_sha, warm_count = index_sha(), len(index._entries)
    encoder = m.Encoder("run", index=index)
    root = timed("encode", lambda: encoder.encode(text))
    assert root == target["root"]

    def verify():
        # No future stored nodes may satisfy reconstruction.
        reconstructed = {d:nodes[d] for d in reachable(parent["root"], nodes)}
        reconstructed.update({d:parse(body,d) for d,body in encoder.nodes.items()})
        assert read(target, data=reconstructed) == text
        return len(reconstructed)

    verified_nodes = timed("reconstruct_verify", verify)

    def publish():
        for d,s,e in encoder.value_nodes:
            index.add("run", d,text,s,e)
        index.remember_root("run", root)

    if hash_workers is None:
        timed("index_new", publish)
    else:
        timed("new_hash", lambda: add_many("new", text, encoder.value_nodes))
        index.remember_root("run", root)
    peak = peak_rss_kib()
    return dict(mode=mode, seq=seq, hash_workers=hash_workers, task_stats=task_stats, phases=phases,
        total_wall=sum(p["wall"] for p in phases.values()),
        total_cpu=sum(p["cpu"] for p in phases.values()), peak=peak,
        warm_index_sha=warm_sha, warm_entries=warm_count,
        final_index_sha=index_sha(), final_entries=len(index._entries),
        root=root, reused=encoder.reused, emitted=len(encoder.nodes), verified_nodes=verified_nodes,
        emitted_sha=hashlib.sha256(json.dumps(encoder.nodes,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        text_sha=hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database", type=Path)
    p.add_argument("mode", choices=("A","B","C","BC"))
    p.add_argument("--seq", type=int, default=95)
    p.add_argument("--hash-workers", type=int, choices=(0, 2, 4),
                   help="Experimental D: compare serial 0 against 2/4 workers on private BC index")
    args = p.parse_args()
    print(json.dumps(run(args.database,args.mode,args.seq,args.hash_workers),sort_keys=True))
