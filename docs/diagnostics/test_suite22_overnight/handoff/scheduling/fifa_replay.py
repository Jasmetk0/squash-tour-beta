"""Replay the nine schedules from the retained seven-module experiment."""

import json
from pathlib import Path
from tools import critical_costs as c
from tools.run_pr_critical_shard import read_weights, assign_modules

root = Path(__file__).resolve().parent
study = c.read_json(root / "study.json")
report = c.read_json(root / "archive.json")
groups = {k: set(v) for k, v in study["consumers"].items()}
runs = c.replay_samples(root, study)
hints = read_weights(Path("tools/fast_ci_observed_module_seconds.json"))
# Object IDs were checked at capture time. No private PR checkout is required here.
baseline = c.read_json(root / "fifa-cross-check.json")["blobs"]
modules = sorted(path for path in baseline if path != "tests/support/fifa_reports.py")
relevant = sorted([n for n in runs if report[str(n)]["pr"] == 2219])
assert len(modules) == 7 and len(relevant) == 3 and len(baseline) == 8


def updated(train):
    candidate = c.calibrate(runs[train[0]], [runs[i] for i in train], groups)
    return {k: candidate[k] for k in modules}


def schedule(n, model):
    r = runs[n]
    sizes = r.case_counts()
    measured = c.matching_hints(r.modules, model)
    return assign_modules(sizes, 13, measured=measured, consumers=groups)


def model(n, weights):
    result = c.replay(runs[n], 13, weights, groups)
    assignment = schedule(n, weights)
    result["assigned"] = {
        i: sorted(paths & set(modules))
        for i, paths in enumerate(assignment)
        if paths & set(modules)
    }
    peak = result["loads_s"].index(result["maximum_s"])
    result["most_expensive"] = sorted(
        (
            (mod, round(runs[n].modules[mod].phase_seconds, 3))
            for mod in assignment[peak]
        ),
        key=lambda x: -x[1],
    )[:4]
    return result


results = []
for test in relevant:
    trains = [[t for t in relevant if t != test], *[[t] for t in relevant if t != test]]
    for train in trains:
        change = updated(train)
        assert all(change[p][0::2] == hints[p][0::2] for p in modules)
        current = model(test, hints)
        extra = model(test, hints | change)
        actual = c.observed_load(runs[test])
        results.append(
            dict(
                train=train,
                holdout=test,
                forward_only=max(train) < test,
                measured=actual,
                prior=current,
                seven_updated=extra,
                delta_vs_prior_s=round(extra["maximum_s"] - current["maximum_s"], 3),
                delta_vs_actual_s=round(extra["maximum_s"] - actual["maximum_s"], 3),
            )
        )
data = dict(
    provenance="Each training subset and its held-out run share all seven test Git blobs and the report fixture blob. Every other weight stays fixed at the two-run #2216 calibration. All comparisons use complete target phase times and a 13-way scenario, never a CI credit. A forward_only row strictly uses earlier run IDs.",
    trained=study["training"],
    activated=False,
    runs=relevant,
    blobs=baseline,
    prior={k: hints[k] for k in modules},
    median_all_seven=updated(relevant),
    all_proposals=results,
)
print(json.dumps(data, indent=2))
