"""Independent profiling of the production snapshot path inside a canonical writer."""
import cProfile
import hashlib
import json
import os
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import pstats
import resource
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch


def log(label, *values):
    print(label, json.dumps(values, ensure_ascii=True), flush=True)


def record_counts(stack, events, trail):
    from beta_engine.core import DeterministicRng

    branch = DeterministicRng.branch

    def trace(self, scope, *parts):
        child = branch(self, scope, *parts)
        label = str(parts[0]) if parts else "-"
        parent = getattr(self, "trace_label", "(root)")
        child.trace_label = label
        events["branch", parent, label] += 1
        trail.update(json.dumps([self.seed.value, scope.value, [str(p) for p in parts],
                                 child.seed.value], separators=(",", ":")).encode())
        return child

    def traced_draw(name, original):
        def draw(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            self.trace_used = getattr(self, "trace_used", 0) + 1
            label = getattr(self, "trace_label", "(root)")
            events[name, label, self.trace_used] += 1
            trail.update(json.dumps([name, self.seed.value, result], default=str,
                                    separators=(",", ":")).encode())
            return result
        return draw

    stack.enter_context(patch.object(DeterministicRng, "branch", trace))
    for name in ("uniform", "random", "choice", "randint", "shuffle"):
        stack.enter_context(patch.object(DeterministicRng, name, traced_draw(name, getattr(DeterministicRng, name))))


def trace_segment(stack, trail):
    from beta_engine.experiment_gen2 import native_sampling as native
    current = {}
    original = native.SegmentSampler.__call__
    branch = native._Segment.branch

    def begin(self, source, ids):
        group = original(self, source, ids)
        current["group"], current["source"] = group, source
        return group

    def consume(self, scope, *parts):
        assert current["group"] is self
        parent = current["source"]
        seed = parent.derive(scope, *parts)
        child = branch(self, scope, *parts)
        trail.update(json.dumps([parent.seed.value, scope.value, [str(p) for p in parts],
                                 seed.value], separators=(",", ":")).encode())

        class Traced:
            def random(self):
                result = child.random()
                trail.update(json.dumps(["random", seed.value, result], separators=(",", ":")).encode())
                return result

            def uniform(self, a, b):
                result = child.uniform(a, b)
                trail.update(json.dumps(["uniform", seed.value, result], separators=(",", ":")).encode())
                return result

        return Traced()

    stack.enter_context(patch.object(native.SegmentSampler, "__call__", begin))
    stack.enter_context(patch.object(native._Segment, "branch", consume))


def workload():
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine
    from scripts import benchmark_match_engine as bench

    prepared = []
    for match_id, a, b, best_of, seed in bench.match_set():
        snap = bench._snapshot(bench.context_for(match_id, a, b, best_of), seed, None)
        prepared.append((snap, bench._effective(snap)))
    cases = []
    for snap, params in prepared:
        cases.append((MatchEngine(rng=DeterministicRng(snap.simulation_seed)), snap.context, params))
    return cases


def run(mode, arm):
    sys.path[:0] = [str(Path.cwd() / "src"), str(Path.cwd())]
    from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
    from scripts import benchmark_match_engine as bench

    stats, events, trail = {}, Counter(), hashlib.sha256()
    store = SimpleNamespace(serial_encoding_stats=stats)
    os.environ["G2_CPP_CANONICAL"] = "on"
    writer = configured_writer(store)
    assert writer is not None
    prepared = workload()
    with ExitStack() as stack:
        stack.enter_context(active_writer(writer))
        if mode == "trace":
            record_counts(stack, events, trail)
        if arm != "D":
            from beta_engine.experiment_gen2.native_sampling import active_sampler, configured_sampler
            os.environ["G2_CPP_SEGMENT_DRAWS"] = "on" if arm == "E" else "off"
            sampler = configured_sampler(store)
            assert bool(sampler) == (arm == "E")
            stack.enter_context(active_sampler(sampler))
            if mode == "trace":
                trace_segment(stack, trail)
        wall, cpu = time.perf_counter(), time.process_time()
        out = [engine.simulate(context, **params) for engine, context, params in prepared]
        cpu, wall = time.process_time() - cpu, time.perf_counter() - wall
    assert stats["calls"] > 0
    assert stats.get("segment_draws", 0) == (43141 if arm == "E" else 0)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    dumps = [value.model_dump(mode="json") for value in out]
    counts = [len(obj["rally_log"]["events"]) for obj in dumps]
    assert len(counts) == 24 and sum(counts) == 1343
    log("SAMPLE", mode, arm, wall, cpu, peak, stats, bench.digest(dumps), trail.hexdigest())


def driver():
    samples = []
    order = "DESEDESED"
    for mode, arms in (("normal", order), ("trace", "DE")):
        for arm in arms:
            tree = "control" if arm == "D" else "candidate"
            result = subprocess.run([sys.executable, "-s", str(Path(__file__).resolve()), mode, arm],
                                    check=True, stdout=subprocess.PIPE, text=True, cwd=tree)
            line, = [line for line in result.stdout.splitlines() if line.startswith("SAMPLE ")]
            print(line, flush=True)
            data = json.loads(line.split(" ", 1)[1])
            assert data[-2] == "2cad1b21a6f57587f2517756bf784f7caf653df237d63b605fce3ee3486bedf4"
            if mode == "trace":
                assert data[-1] == "15ce3c49bdbfc1a0c336bdaf11000b8c03fa2e9859cfcab23857b6043279301b"
            else:
                samples.append(data)
    for arm in "DSE":
        trials = [values for values in samples if values[1] == arm]
        log("MEAN", arm, len(trials), *[sum(row[j] for row in trials) / len(trials) for j in (2, 3, 4)])
    print("VERIFIED", order, "and two full seed/draw traces")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        driver()
    else:
        run(sys.argv[1], sys.argv[2])
