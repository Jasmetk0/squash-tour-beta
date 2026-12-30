"""Fresh Python process per leg. Only a ranking call is inside the time interval."""
from __future__ import annotations

import argparse
import gc
import json
import platform
import sys
import time
from hashlib import sha256
from pathlib import Path
from statistics import median

from .safety import child, free, guard, peaks

# AA and both crossover orders, plus one four-way reversal with Python controls.
ORDER = "ss" + "snns" + "nssn" + "sblnnlbs"
ARMS = dict(s="stock", b="batch", l="ledger", n="native")


def load_case(case):
    from .inputs import consecutive, synthetic, unpack
    if isinstance(case, str):
        path = Path(case)
        data = unpack(path.read_bytes())
        prior = None
        # The Cup capture has two identical observations per clock, Preview and Execute.
        if path.stem.startswith("case") and int(path.stem[4:]) >= 2:
            index = int(path.stem[4:]) - 2
            prior = unpack(path.with_name(f"case{index}.json").read_bytes())
        return prior, data
    return consecutive(synthetic(**case))


def stats(kw, result):
    from .inputs import pack
    clock = kw["run_calendar"]
    week = kw["week"]
    t = clock.ordinal(week.season_index, week.week)
    results = kw["results"]
    expired = sum(t - clock.ordinal(r.first_publication_week.season_index,
                                    r.first_publication_week.week) >= (r.validity_weeks or clock.weeks_per_year)
                  for r in results)
    body = pack(kw)
    return dict(players=len(kw["players"]), ranked=len(result.rows),
                best=kw["policy"].best_n, history=len(results), expired=expired,
                counted=sum(len(row.counted_results) for row in result.rows),
                bytes_in=len(body), bytes_out=len(result.model_dump_json().encode()),
                input=sha256(body).hexdigest(), snapshot=result.fingerprint)


def trial(spec):
    from .__main__ import check_engine
    from .inputs import stock
    from .reference import compare
    from .variants import resolve
    check_engine()
    arm = spec["arm"]
    n = spec["calls"]
    previous, kw = load_case(spec["case"])
    calc = resolve(arm)
    prep = {}
    if arm == "native":
        from . import native
        if not native.available():
            raise RuntimeError("native arm requires a working ABI")
        prep.update(load_ns=native.LOAD_NS)

    def prime():
        if arm == "ledger" and previous is not None:
            calc.invalidate()
            calc(**previous)

    prime()
    check = calc(**kw)
    expected = stock(**kw)
    compare(expected, check)
    if arm == "native":
        # Strict path must work for these inputs. Never time a silent fallback as native.
        p = native.batch.prepare(**kw)
        if native.probe(p)["digest"] != expected.input_fingerprint:
            raise AssertionError("proof mismatch")
        del p
    if arm == "ledger":
        prep["reason"] = calc.reason
    del check
    gc.collect()
    wall = cpu = 0
    for _ in range(n):
        prime()
        a, b = time.process_time_ns(), time.perf_counter_ns()
        out = calc(**kw)
        wall += time.perf_counter_ns() - b
        cpu += time.process_time_ns() - a
        # Every operation is checked before invoking the next, including repeats.
        compare(expected, out)
        del out
    return dict(arm=arm, calls=n, wall_ns=wall, cpu_ns=cpu, **peaks(), **prep,
                dimensions=stats(kw, expected))


def scale(spec):
    from .__main__ import check_engine
    from .inputs import stock
    from .reference import compare
    from .variants import resolve
    from . import native
    check_engine()
    if not native.available():
        raise RuntimeError("missing native backend")
    prior, kw = load_case(spec)
    start = time.perf_counter_ns()
    expected = stock(**kw)
    times = dict(stock=time.perf_counter_ns() - start)
    for name in ("batch", "ledger", "native"):
        guard()
        fn = resolve(name)
        if name == "ledger":
            fn(**prior)
        start = time.perf_counter_ns()
        actual = fn(**kw)
        times[name] = time.perf_counter_ns() - start
        compare(expected, actual)
        if name == "ledger" and fn.reason != "advance":
            raise AssertionError(fn.reason)
        del actual
    metrics = native.probe(native.batch.prepare(**kw))
    if metrics["digest"] != expected.input_fingerprint:
        raise AssertionError("strict proof mismatch")
    return dict(dimensions=stats(kw, expected), ns=times, **peaks(), case=spec)


def leg(module, spec, reserve):
    return json.loads(child("bench", [module, json.dumps(spec, separators=(",", ":"))], reserve))


def summarize(rows):
    results = {}
    for arm in sorted({r["arm"] for r in rows}):
        legs = [r for r in rows if r["arm"] == arm]
        wall = [r["wall_ns"] / r["calls"] for r in legs]
        results[arm] = dict(processes=len(wall), wall_p50_ns=median(wall),
                            wall_min_ns=min(wall), wall_max_ns=max(wall),
                            mean_cpu_ns=sum(r["cpu_ns"] for r in legs) / sum(r["calls"] for r in legs))
    return results


def series(case, calls, order, log):
    rows = []
    dimensions = None
    for code in order:
        spec = dict(arm=ARMS[code], case=case, calls=calls)
        result = leg("trial", spec, 220)
        current = result.pop("dimensions")
        if dimensions is None:
            dimensions = current
        elif dimensions != current:
            raise AssertionError("different ranking input/output across arms")
        rows.append(result)
        print(code, round(result["wall_ns"] / calls / 1e6, 3), flush=True)
        log.write_text(json.dumps(dict(schema="z.series.v1", python=platform.python_version(),
                                       plan=order, completed=len(rows), dimensions=dimensions,
                                       raw=rows, summary=summarize(rows)), indent=2) + "\n")
    return summarize(rows)


def matrix(log, volume):
    # A speed claim needs isolated series. These one-shot times are diagnostics only.
    report = dict(schema="z.matrix.v1", per_season=volume, runs=[], stopped=[])
    for depth in (1, 5, 10, 25, 50, 100):
        for size in (1000, 5000, 10000):
            spec = dict(n=size, seasons=depth, per_season=volume)
            reserve = 150 + size // 35 + (volume * depth) // 250
            try:
                entry = leg("scale", spec, reserve)
            except MemoryError:
                report["stopped"].append(dict(case=spec, free_mib=free(), reserve=reserve))
            else:
                report["runs"].append(entry)
            log.write_text(json.dumps(report, indent=2) + "\n")
            print(depth, size, len(report["runs"]), free(), flush=True)


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ("trial", "scale"):
        fn = trial if sys.argv[1] == "trial" else scale
        print(json.dumps(fn(json.loads(sys.argv[2]))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--volume", type=int, default=1024)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--matrix", action="store_true")
    group.add_argument("--input", type=str)
    group.add_argument("--depth", type=int)
    parser.add_argument("--calls", type=int, default=1)
    parser.add_argument("--order", default=ORDER)
    args = parser.parse_args()
    if not 0 < args.volume <= 2048 or not 1 <= args.calls <= 500:
        parser.error("test capacity exceeded")
    if args.out.exists():
        parser.error("use a new output file")
    if args.matrix:
        matrix(args.out, args.volume)
    else:
        if not args.input and not 1 <= args.depth <= 100:
            parser.error("depth must be 1..100")
        case = args.input or dict(n=1000, seasons=args.depth, per_season=args.volume)
        print(series(case, args.calls, args.order, args.out))


if __name__ == "__main__":
    main()
