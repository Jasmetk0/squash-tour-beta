"""Measure original and packed inputs with the same two optional modules enabled."""
import json
from pathlib import Path
import sys
import time
from beta_engine.core import DeterministicRng
from beta_engine.experiment_gen2 import native_encoding as writer, native_sampling as sampling
from scripts import benchmark_match_engine as bench


def run(label):
    cases = bench.match_set()
    stats = {}
    kernel = sampling._load()
    encode = writer._load()
    ordinary = [bench.production_match(*args) for args in cases]
    baseline = bench.digest(ordinary)
    verified = {}
    with writer.active_writer(writer.LocalWriter(encode, True, verified)), \
            sampling.active_sampler(sampling.SegmentSampler(kernel, verified, True)):
        assert bench.digest([bench.production_match(*args) for args in cases[:2]]) == bench.digest(ordinary[:2])
    assert verified["segment_verified"] > 0 and verified["verified"] > 0
    sampler = sampling.SegmentSampler(kernel, stats)
    with writer.active_writer(writer.LocalWriter(encode, False, stats)), sampling.active_sampler(sampler):
        start = time.perf_counter()
        answers = [bench.production_match(*args) for args in cases]
        elapsed = time.perf_counter() - start
    assert bench.digest(answers) == baseline and stats["segment_draws"] > 0
    sources = [DeterministicRng(i) for i in range(20000)]
    micro = sampling.SegmentSampler(kernel, {})
    start = time.perf_counter()
    draws = [micro(s, ("A|Ž", "🥎")).values for s in sources]
    cost = time.perf_counter() - start
    return dict(label=label, matches=elapsed, pack_and_sample=cost,
                contract=[baseline, bench.digest(draws), stats, len(answers)])


record = run(sys.argv[1])
print("SAMPLE", json.dumps(record), flush=True)
Path(sys.argv[2]).write_text(json.dumps(record), encoding="utf-8")
