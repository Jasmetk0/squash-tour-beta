"""Current MatchEngine callgraph on the existing deterministic diverse BO5 fixture."""
import cProfile
import json
import pstats

from tools.bench_match_engine import build_cases, run_benchmark


def rows(stats, key, *, domain_only=False, limit=30):
    entries = []
    for (filename, line, name), (primitive, calls, own, cumulative, callers) in stats.stats.items():
        path = filename.replace("\\", "/")
        if domain_only and "/beta_engine/" not in path:
            continue
        if "/beta_engine/" in path:
            path = path.split("/beta_engine/")[-1]
        elif "/site-packages/" in path:
            path = path.split("/site-packages/")[-1]
        else:
            path = path.split("/")[-1]
        entries.append(dict(function=f"{path}:{line}:{name}", calls=calls, primitive=primitive,
                            self_s=round(own, 6), inclusive_s=round(cumulative, 6)))
    return sorted(entries, key=lambda x: x[key], reverse=True)[:limit]


cases = build_cases(64)
reference = run_benchmark(cases)
profiler = cProfile.Profile()
measured = profiler.runcall(run_benchmark, cases)
assert reference["sha256"] == measured["sha256"] == "cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9"
stats = pstats.Stats(profiler)
print("MATCH_KERNEL_PROFILE", json.dumps({
    "unprofiled": reference, "profiled": measured,
    "total_calls": stats.total_calls, "total_profile_s": stats.total_tt,
    "top_self": rows(stats, "self_s"),
    "top_domain_self": rows(stats, "self_s", domain_only=True),
    "top_domain_inclusive": rows(stats, "inclusive_s", domain_only=True),
}, sort_keys=True), flush=True)
