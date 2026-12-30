"""Diagnostic decomposition, separate from acceptance timings. All costs in ns."""
from __future__ import annotations

import argparse
import cProfile
import gc
import json
import tracemalloc
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns as now, process_time_ns

from . import batch, native
from .bench import load_case, stats
from .inputs import pack, stock, synthetic, unpack
from .reference import canonical, compare
from .safety import guard
from .variants import resolve


def graph(fn, kw):
    profile = cProfile.Profile()
    profile.runcall(fn, **kw)
    entries = profile.getstats()

    def label(code):
        if isinstance(code, str):
            return code.replace("built-in method ", "")
        return f"{Path(code.co_filename).name}:{code.co_firstlineno}:{code.co_name}"

    def significant(entry):
        return not isinstance(entry.code, str) or "method" in entry.code

    top = sorted(filter(significant, entries), key=lambda e: -e.totaltime)[:12]
    return [[label(e.code), e.callcount, round(e.inlinetime * 1e9), round(e.totaltime * 1e9),
             [label(c.code) for c in sorted(e.calls or [], key=lambda c: -c.totaltime)[:3]]]
            for e in top]


def allocation(fn, kw):
    gc.collect()
    tracemalloc.start()
    try:
        result = fn(**kw)
        live, peak = tracemalloc.get_traced_memory()
        sites = tracemalloc.take_snapshot().statistics("lineno")[:4]
        return dict(live=live, peak=peak, rows=len(result.rows),
                    sites=[[Path(s.traceback[0].filename).name, s.traceback[0].lineno, s.size] for s in sites])
    finally:
        tracemalloc.stop()


def stages(kw, expected):
    from beta_engine.domain.players.calendar_native_ranking_bridge import result_source_fingerprints

    times = {}

    def timed(label, call, *args, **kwargs):
        start = now()
        value = call(*args, **kwargs)
        times[label] = now() - start
        return value

    raw = timed("wire_dump", pack, kw)
    timed("wire_load", unpack, raw)
    p = timed("prepare", batch.prepare, **kw)
    timed("previous_validate", batch.validate_previous, kw["previous"], p.run_calendar,
          p.target, p.run_id, p.branch_id)
    if p.previous:
        timed("previous_hash", lambda: p.previous.fingerprint)
    index, _ = timed("roster", batch.roster, p.players, p.run_calendar, p.target)
    timed("zeros", batch.penalties, p.disciplinary_zeros, index, p.run_id, p.branch_id,
          p.run_calendar, p.target)
    timed("dedup", lambda: len({(r.edition_id, r.player_id) for r in p.results}))
    timed("ownership", lambda: all(r.player_id in index for r in p.results))
    pairs = timed("ordinals", lambda: [
        (batch._ordinal(p.run_calendar, r.completed_week),
         batch._ordinal(p.run_calendar, r.first_publication_week)) for r in p.results])
    active = timed("eligibility", lambda: [
        j for j, (end, public) in enumerate(pairs)
        if end < public <= p.target and p.results[j].ranked
        and p.target - public < (p.results[j].validity_weeks or p.run_calendar.weeks_per_year)])

    def group():
        groups = [[] for _ in p.players]
        for j in active:
            groups[index[p.results[j].player_id]].append(j)
        return groups

    if timed("group", group) != p.groups:
        raise AssertionError("decomposition diverged")
    selected = timed("best_n", lambda: [
        (i, batch.top_k(p, p.groups[i], p.policy.best_n - len(p.zeros[i]), "sort")) for i in p.eligible])
    ordered = timed("profiles_and_global_sort", batch.rank_selected, p, selected)
    timed("compute", batch.select, p)
    rows = timed("rows", batch.rows, p, ordered)
    timed("snapshot_validation", batch.Snapshot, run_id=p.run_id, branch_id=p.branch_id,
          run_calendar=p.run_calendar.to_metadata(), week=p.week, policy=p.policy,
          previous_fingerprint=expected.previous_fingerprint,
          input_fingerprint=expected.input_fingerprint, rows=rows)
    timed("snapshot_output", canonical, expected)
    timed("bridge_source_receipts", result_source_fingerprints, p.results)
    ordered_results = timed("input_sort", sorted, p.results, key=lambda r: (r.edition_id, r.player_id))

    def dump():
        data = {"results": [r.model_dump(mode="json") for r in ordered_results],
                "players": [r.model_dump(mode="json") for r in sorted(p.players, key=lambda x: x.player_id)],
                "run_calendar": p.run_calendar.to_metadata()}
        if p.disciplinary_zeros:
            data["disciplinary_zeros"] = [z.model_dump(mode="json") for z in
                                          sorted(p.disciplinary_zeros, key=lambda x: x.zero_id)]
        return data

    payload = timed("dump_models", dump)
    proof = timed("ascii_encoding", lambda: json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    digest = timed("sha256", lambda: sha256(proof).hexdigest())
    if digest != expected.input_fingerprint or proof != native.proof_bytes(p):
        raise AssertionError("historical bytes")
    timed("batch_full_proof", batch.fingerprint, p)
    metrics = native.probe(p)
    return dict(times, **{"cpp_" + k: v for k, v in metrics.items() if k.endswith("_ns")}), len(proof), len(active)


def profile(case, repeats):
    before, kw = load_case(case)
    expected = stock(**kw)
    stages(kw, expected)  # import and warm-up
    data = {}
    for arm in ("stock", "batch", "ledger", "native"):
        def ready():
            f = resolve(arm)
            if arm == "ledger" and before is not None:
                f(**before)
            return f
        compare(expected, ready()(**kw))
        data[arm] = dict(heap=allocation(ready(), kw), calls=graph(ready(), kw))
    samples = [stages(kw, expected) for _ in range(repeats)]
    costs = {k: median(s[0][k] for s in samples) for k in samples[0][0]}
    return dict(dimensions=stats(kw, expected), active=samples[0][2], proof_bytes=samples[0][1],
                median_ns=costs, profiles=data)


def crossover():
    result = []
    for k in (1, 15, 50):
        for size in (8, 32, 128, 512, 2048):
            p = batch.prepare(**synthetic(n=8, per_season=size * 8, best=k))
            trials = {}
            reference = batch.select(p, "sort")
            calls = max(1, 3000 // size)
            for strategy in ("sort", "heap"):
                costs = []
                for _ in range(5):
                    a = now()
                    for _ in range(calls):
                        out = batch.select(p, strategy)
                    costs.append((now() - a) / calls)
                    if out != reference:
                        raise AssertionError("heap differs")
                trials[strategy] = round(median(costs))
            result.append(dict(k=k, max_group=max(map(len, p.groups)), calls=calls, **trials))
    return result


def cpu_probe():
    """Amortize Windows CPU tick granularity over many direct native calls."""
    p = batch.prepare(**synthetic(n=1000, per_season=10240))
    records = tuple(sorted(p.results, key=lambda r: (r.edition_id, r.player_id))[:512])
    args = records, True, batch.Result, batch.Week
    fn = native._backend.encode
    expected = fn(*args)
    if not expected:
        raise AssertionError("declined")
    calls = 500
    cpu, wall = process_time_ns(), now()
    for _ in range(calls):
        raw = fn(*args)
    elapsed, used = now() - wall, process_time_ns() - cpu
    if raw != expected:
        raise AssertionError("nondeterministic")
    return dict(calls=calls, chunk=512, bytes_per_call=len(raw), cpu_ns=used, wall_ns=elapsed)


if __name__ == "__main__":
    from .__main__ import check_engine
    check_engine()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    if args.out.exists() or not native.available():
        raise ValueError("use a new path and build the native backend")
    evidence = dict(schema="z.profile.v1", repeats=3, cases={})
    for i, spec in enumerate([*args.paths, dict(n=1000, seasons=10, per_season=1024)]):
        guard(180)
        evidence["cases"][str(i)] = profile(spec, 3)
        print(i, "done", flush=True)
    evidence.update(crossover=crossover(), cpu=cpu_probe())
    args.out.write_text(json.dumps(evidence, separators=(",", ":")) + "\n")
