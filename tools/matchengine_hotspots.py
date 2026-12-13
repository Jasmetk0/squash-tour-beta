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


def profile_rows(profiler):
    def pretty(key):
        path, line, name = key
        return f"{Path(path).name}:{line}:{name}"

    totals, edges = [], []
    for key, (_, calls, own, cumulative, sources) in pstats.Stats(profiler).stats.items():
        totals.append([pretty(key), calls, round(own, 6), round(cumulative, 6)])
        if any(s in key[0] for s in ("rng.py", "random.py", "match_engine.py", "main.py",
                                     "rallies.py", "content_hash.py", "stamina.py")):
            for parent, (_, hits, self_time, inclusive) in sources.items():
                edges.append([pretty(parent), pretty(key), hits, round(self_time, 6), round(inclusive, 6)])
    log("CPU_SELF", sorted(totals, key=lambda x: -x[-2])[:60])
    log("CPU_TREE", sorted(totals, key=lambda x: -x[-1])[:80])
    log("CPU_CALLS", sorted(edges, key=lambda x: -x[-1])[:100])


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


def run(run_type, native):
    sys.path[:0] = [str(Path.cwd() / "src"), str(Path.cwd())]
    from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
    from scripts import benchmark_match_engine as bench
    stats = {}
    os.environ["G2_CPP_CANONICAL"] = "on" if native else "off"
    writer = configured_writer(SimpleNamespace(serial_encoding_stats=stats))
    if native != (writer is not None):
        raise AssertionError("Unexpected writer")
    events, trail = Counter(), hashlib.sha256()
    cases = workload()
    with ExitStack() as stack:
        stack.enter_context(active_writer(writer))
        if run_type == "trace":
            record_counts(stack, events, trail)
        profiler = cProfile.Profile()
        out = []
        wall, cpu = time.perf_counter(), time.process_time()
        if run_type == "profile":
            profiler.enable()
        for engine, context, params in cases:
            out.append(engine.simulate(context, **params))
        if run_type == "profile":
            profiler.disable()
        cpu, wall = time.process_time() - cpu, time.perf_counter() - wall
    if native and not stats.get("calls"):
        raise AssertionError("Missing compiled implementation")
    if run_type == "profile":
        profile_rows(profiler)
    if run_type == "trace":
        log("DRAW_EVENTS", events.most_common(100))
    dumps = [value.model_dump(mode="json") for value in out]
    counts = Counter()
    for data in dumps:
        for name in ("rally_log", "stamina_log", "timeline_log"):
            obj = data.get(name) or {}
            counts[name] += len(obj.get("events", obj.get("transitions", [])))
    log("SAMPLE", run_type, native, wall, cpu, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        stats, counts, bench.digest(dumps), trail.hexdigest())


def driver():
    refs = set()
    for mode, native in (("normal", "python"), ("normal", "cpp"), ("profile", "cpp"), ("trace", "cpp")):
        result = subprocess.run([sys.executable, "-s", __file__, mode, native], check=True,
                                stdout=subprocess.PIPE, text=True)
        for line in result.stdout.splitlines():
            if line.startswith("SAMPLE "):
                refs.add(json.loads(line.split(" ", 1)[1])[-2])
            print(line, flush=True)
    if len(refs) != 1:
        raise AssertionError("Different simulation fingerprints")
    print("VERIFIED", next(iter(refs)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        driver()
    else:
        run(sys.argv[1], sys.argv[2] == "cpp")
