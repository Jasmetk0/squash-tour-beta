"""Same-process ABBA on an existing reviewed synthetic scheduled feeder fixture."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
from unittest.mock import patch

from tools.gen2_benchmark_runner import safe_probe, assess_runner


def measure(plan, ids, label, repeats=3):
    from beta_engine.domain.tournaments import scheduled_knockout_feeders as feeders

    original = feeders.project_canonical_draw_nodes
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    before = safe_probe()
    wall, cpu = time.perf_counter(), time.process_time()
    digests = []
    with patch.object(feeders, "project_canonical_draw_nodes", counted):
        for _ in range(repeats):
            resolve = plan.match_seed if label == "A" else plan._match_seed_lookup()
            values = [(mid, resolve(mid)) for mid in ids]
            digests.append(hashlib.sha256(json.dumps(values).encode()).hexdigest())
    wall, cpu = time.perf_counter()-wall, time.process_time()-cpu
    if len(set(digests)) != 1:
        raise RuntimeError("Within-leg seed identity differs")
    expected = repeats * (len(ids) if label == "A" else 1)
    if calls != expected:
        raise RuntimeError("Unexpected topology construction count")
    return dict(label=label, wall_s=wall, cpu_s=cpu, topology_builds=calls,
                digest=digests[0], runner_before=before, runner_after=safe_probe())


def main(output):
    from tests.application.test_scheduled_knockout_feeders import plan

    p = plan()
    ids = tuple(node.match_id for node in p.topology.plans)
    if len(ids) != 43:
        raise RuntimeError("Unexpected scheduled benchmark fixture geometry")
    legs = [measure(p, ids, label) for label in "ABBA"]
    if len({r["digest"] for r in legs}) != 1:
        raise RuntimeError("Seed identity differs between arms")
    a,b = ([r for r in legs if r["label"] == label] for label in ("A","B"))
    comparison = {}
    for key in ("wall_s","cpu_s","topology_builds"):
        ma,mb = (statistics.median(r[key] for r in arm) for arm in (a,b))
        comparison[key] = dict(baseline=ma,candidate=mb,change_pct=(mb/ma-1)*100)
    result = dict(status="exact_seed_identity", seed_count=len(ids), order="ABBA",
                  legs=legs, runner_assessment=assess_runner(legs), comparison=comparison,
                  scope="component only; three resolutions of one existing scheduled bracket per arm")
    output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("SCHEDULED_SEED_COMPONENT " + json.dumps(result,sort_keys=True),flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
