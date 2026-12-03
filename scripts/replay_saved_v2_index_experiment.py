"""Experiment #1981: replay production encoder against an authentic saved payload.

Read-only storage-component benchmark; not the HTTP Save or the original warm
index. Reconstruct the prior parent or five prior revisions in deterministic
first-seen DAG order. Authenticate physical node bodies before using them.
Run separate timing and counter processes. No dependencies beyond stdlib.
"""
import argparse
import ast
import collections
import cProfile
import functools
import hashlib
import json
import pathlib
import pstats
import re
import resource
import sqlite3
import subprocess
import sys
import threading
import time
import types
import zlib
from collections import OrderedDict
from json.decoder import scanstring

from inspect_saved_v2_index_collisions import parse

BASE = "be945627247998984b065050d9f473dd9bd172cd"
CANDIDATE = "ab8d13754ae4d1448568b72f5ab18c590f6c3622"
SOURCE = "src/beta_engine/infrastructure/db/saved_v2_store.py"
NAMES = {
    "THRESHOLD", "MAX_INLINE", "CHUNK_MASK", "MAX_CHUNK", "FANOUT", "GROUP_MASK",
    "INDEX_PREFIX", "INDEX_TAIL", "WRITE_MAX_CHILDREN", "_SCALAR", "_decoder",
    "KNOWN", "SavedV2IntegrityError", "canonical", "sha256_hex", "node_body",
    "KnownValueIndex", "_Bail", "_crc", "Encoder", "_joined",
}


def load_source(variant, path):
    ref = BASE if variant == "base" else CANDIDATE
    source = (pathlib.Path(path).read_text() if path else
              subprocess.check_output(["git", "show", f"{ref}:{SOURCE}"], text=True))
    tree = ast.parse(source)
    chosen = []
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in NAMES:
            chosen.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in NAMES for t in node.targets
        ):
            chosen.append(node)
    module = types.ModuleType("saved_v2_replay")
    module.__dict__.update(hashlib=hashlib, json=json, re=re, zlib=zlib,
                           threading=threading, OrderedDict=OrderedDict, scanstring=scanstring)
    exec(compile(ast.Module(body=chosen, type_ignores=[]), SOURCE, "exec"), module.__dict__)
    return module


def replay(dbpath, variant, policy, source=None, profile=False, seq=95,
           decoder_mode=None, cpu_profile=False):
    module = load_source(variant, source)
    if decoder_mode == "plain":
        module._decoder = json.JSONDecoder()
    elif decoder_mode == "discard-objects":
        module._decoder = json.JSONDecoder(object_hook=lambda _object: None)
    elif decoder_mode == "discard-pairs":
        module._decoder = json.JSONDecoder(object_pairs_hook=lambda _pairs: None)
    start, cpu = time.perf_counter(), time.process_time()
    db = sqlite3.connect(pathlib.Path(dbpath).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        assert db.execute("SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'").fetchall() == [("saved_v2.rope.1",)]
        rows = db.execute(
            "SELECT sequence,payload_json FROM branch_saved_revisions "
            "WHERE run_id='run' AND branch_id='branch' AND sequence<=? ORDER BY sequence", (seq,),
        ).fetchall()
        nodes = {d: parse(b, d) for d, b in db.execute(
            "SELECT digest,body FROM saved_revision_nodes WHERE run_id='run'"
        )}
    finally:
        db.close()
    assert len(rows) >= 2 and rows[-1][0] == seq
    envelopes = [json.loads(r[1])["saved_v2"] for r in rows]

    @functools.lru_cache(None)
    def size(d):
        _, children, pieces = nodes[d]
        return sum(map(len, pieces)) + sum(size(c) for c in children)

    @functools.lru_cache(None)
    def parts(d):
        _, children, pieces = nodes[d]
        out = []
        for i, piece in enumerate(pieces):
            if piece:
                out.append(piece)
            if i < len(children):
                out.extend(parts(children[i]))
        return tuple(out)

    def unique(root, seen):
        work = [root]
        while work:
            d = work.pop()
            if d in seen:
                continue
            seen.add(d)
            yield d
            work.extend(reversed(nodes[d][1]))

    index, seen = module.KnownValueIndex(), set()
    for envelope in (envelopes[-2:-1] if policy == "parent" else envelopes[-6:-1]):
        assert size(envelope["root"]) == envelope["chars"]
        for d in unique(envelope["root"], seen):
            if nodes[d][0] == "v" and size(d) >= module.THRESHOLD:
                value = "".join(parts(d))
                assert len(value) == size(d)
                index.add("run", d, value, 0, len(value))
                del value
    envelope = envelopes[-1]
    text = "".join(parts(envelope["root"]))
    assert len(text) == envelope["chars"]
    setup_wall, setup_cpu = time.perf_counter() - start, time.process_time() - cpu

    counts = collections.Counter()
    original = module.KnownValueIndex.match
    if profile:
        sizes = collections.Counter()

        class Probe:
            def sha256(self, data):
                # Only count calls inside match, not Encoder node emission.
                if active[0]:
                    counts["sha_calls"] += 1
                    counts["sha_bytes"] += len(data)
                    sizes[len(data)] += 1
                return hashlib.sha256(data)

        active = [False]
        module.hashlib = Probe()

        def observed(self, run, value, offset):
            sizes.clear()
            counts["lookups"] += 1
            active[0] = True
            try:
                result = original(self, run, value, offset)
            finally:
                active[0] = False
            counts["repeat_calls"] += sum(sizes.values()) - len(sizes)
            counts["repeat_bytes"] += sum(n * (c - 1) for n, c in sizes.items())
            counts["hit" if result else "changed" if result is False else "no_prefix"] += 1
            return result

        module.KnownValueIndex.match = observed

    decoder_counts = collections.Counter()
    if cpu_profile:
        decoder = module._decoder

        class DecoderProbe:
            def raw_decode(self, value, offset):
                result = decoder.raw_decode(value, offset)
                chars = result[1] - offset
                decoder_counts["calls"] += 1
                decoder_counts["chars"] += chars
                decoder_counts["max_chars"] = max(decoder_counts["max_chars"], chars)
                if chars >= module.THRESHOLD:
                    decoder_counts["large_calls"] += 1
                    decoder_counts["large_chars"] += chars
                return result

        module._decoder = DecoderProbe()
    start, cpu = time.perf_counter(), time.process_time()
    encoder = module.Encoder("run", index=index)
    if cpu_profile:
        profiler = cProfile.Profile()
        root = profiler.runcall(encoder.encode, text)
    else:
        root = encoder.encode(text)
    wall, cpu = time.perf_counter() - start, time.process_time() - cpu
    if cpu_profile:
        pstats.Stats(profiler, stream=sys.stderr).sort_stats("tottime").print_stats(30)
    module.hashlib = hashlib
    module.KnownValueIndex.match = original
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    # Check reachable output nodes against the allowed prior/produced set,
    # not future stored nodes accidentally visible in the fixture.
    for digest, body in encoder.nodes.items():
        nodes[digest] = parse(body, digest)
    assert set(unique(root, set())) <= seen | set(encoder.nodes)
    parts.cache_clear()
    assert "".join(parts(root)) == text
    return dict(
        variant=variant, policy=policy, profile=profile, seq=seq,
        decoder_mode=decoder_mode, cpu_profile=cpu_profile, decoder_counts=dict(decoder_counts),
        setup_wall=setup_wall, setup_cpu=setup_cpu, wall=wall, cpu=cpu,
        peak_rss_kib=peak, index_entries=len(index._entries), reused=encoder.reused,
        emitted=len(encoder.nodes), root=root, original_root=envelope["root"],
        same_original_root=root == envelope["root"],
        emitted_sha=hashlib.sha256(json.dumps(encoder.nodes, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        text_sha=hashlib.sha256(text.encode()).hexdigest(), chars=len(text), counts=dict(counts),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("variant", choices=["base", "candidate"])
    parser.add_argument("policy", choices=["parent", "recent5"])
    parser.add_argument("--source")
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--seq", type=int, default=95)
    parser.add_argument("--decoder", choices=["plain", "discard-objects", "discard-pairs"],
                        help="Override only decoder, leaving the pinned index unchanged")
    parser.add_argument("--cpu-profile", action="store_true")
    args = parser.parse_args()
    if args.profile and args.cpu_profile:
        parser.error("Use separate counter and CPU profile runs")
    print(json.dumps(replay(args.db, args.variant, args.policy, args.source, args.profile,
                            args.seq, args.decoder, args.cpu_profile)))


if __name__ == "__main__":
    main()
