"""Hypothesis E: block-hash exact match candidates with B/C held constant.

Read-only component replay, not HTTP Save. Select exact source from pinned
commits. Reuse the authenticated parent value marks from the parallel budget
fixture reader (with its optional all-marks mode).
"""
import argparse
import ast
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import textwrap
import time

from process_measurement import peak_rss_kib
from replay_saved_v2_index_experiment import SOURCE, load_source
from profile_saved_v2_index_warmup_experiment import CHUNK_CANDIDATE
from profile_saved_v2_parallel_budget import fixture


def chunk_hash(text, start, end):
    block = 1024 * 1024
    if end - start <= block or not (0 <= start <= end <= len(text)):
        return hashlib.sha256(text[start:end].encode("utf-8")).digest()
    h = hashlib.sha256()
    for pos in range(start, end, block):
        h.update(text[pos:min(pos + block, end)].encode("utf-8"))
    return h.digest()


def run(database, seq, mode):
    m = load_source("base", None)
    m._decoder = json.JSONDecoder(object_hook=lambda _: None)
    candidate = subprocess.check_output(
        ["git", "show", f"{CHUNK_CANDIDATE}:{SOURCE}"], text=True
    )
    cls = next(n for n in ast.parse(candidate).body
               if isinstance(n, ast.ClassDef) and n.name == "KnownValueIndex")
    add = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "add")
    exec(compile(ast.Module(body=[add], type_ignores=[]), SOURCE, "exec"), m.__dict__)
    m.KnownValueIndex.add = m.add

    w = time.perf_counter()
    parent, marks, _, _ = fixture(database, seq-1, all_marks=True)
    index = m.KnownValueIndex()
    for d, s, e in marks:
        index.add("run", d, parent, s, e)
    del parent, marks
    text, marks, expected, _ = fixture(database, seq, all_marks=True)
    del marks
    setup = time.perf_counter()-w
    stats, lengths = collections.Counter(), []
    if mode != "base":
        import replay_saved_v2_index_experiment as replay
        source = subprocess.check_output(["git","show",f"{replay.BASE}:{SOURCE}"],text=True)
        klass = next(n for n in ast.parse(source).body
                     if isinstance(n, ast.ClassDef) and n.name == "KnownValueIndex")
        match = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == "match")
        needle = 'hashlib.sha256(text[start:end].encode("utf-8")).digest()'
        lines = ast.get_source_segment(source, match).splitlines()
        method = lines[0] + "\n" + textwrap.indent(textwrap.dedent("\n".join(lines[1:])), "    ")
        assert method.count(needle) == 1

        def counted(t, s, e):
            w = time.perf_counter()
            out = hashlib.sha256(t[s:e].encode("utf-8")).digest()
            stats["sha_wall"] += time.perf_counter() - w
            lengths.append(e-s)
            return out

        m.chunk_hash, m.counted = chunk_hash, counted
        replacement = "chunk_hash(text,start,end)" if mode == "candidate" else "counted(text,start,end)"
        exec(method.replace(needle, replacement), m.__dict__)
        m.KnownValueIndex.match = m.match
    encoder = m.Encoder("run", index=index)
    before = peak_rss_kib()
    w, c = time.perf_counter(), time.process_time()
    root = encoder.encode(text)
    wall, cpu = time.perf_counter()-w, time.process_time()-c
    peak = peak_rss_kib()
    assert root == expected
    return dict(mode=mode, seq=seq, wall=wall, cpu=cpu, setup=setup, before=before, peak=peak,
                chars=len(text), root=root, emitted=len(encoder.nodes), reused=encoder.reused,
                index_entries=len(index._entries),
                emitted_sha=hashlib.sha256(m.canonical(encoder.nodes).encode()).hexdigest(),
                value_sha=hashlib.sha256(m.canonical(encoder.value_nodes).encode()).hexdigest(),
                sha_calls=len(lengths), sha_chars=sum(lengths), sha_max=max(lengths, default=0),
                sha_large=sum(n>1024*1024 for n in lengths), sha_wall=stats["sha_wall"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("db",type=Path)
    p.add_argument("mode",choices=("base","candidate","profile"))
    p.add_argument("--seq",type=int,default=95)
    a=p.parse_args()
    print(json.dumps(run(a.db,a.seq,a.mode),sort_keys=True))
