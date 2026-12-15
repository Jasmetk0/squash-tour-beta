"""Summarize clean measured A/F/F/A checkouts. Print one JSON report after all checks."""
import json
import re
import sys
from pathlib import Path
from statistics import mean


def read(path):
    return json.loads(path.read_text())


CONTRACTS = read(Path(__file__).with_name("contracts.json"))
NODES = [
    f"{case['module']}::{case['function']}[{width}]"
    for case in CONTRACTS["scenarios"] for width in case["widths"]
]
METRICS = (
    "wall_s", "local_process_wall_min", "user_s", "sys_s", "cpu_s", "maxrss_kib",
    "inblock", "oublock", "pytest_s", "collection_s", "phase_total_s",
)


def collect(directory, arm, solo=False):
    machine = read(directory / "machine.json")
    assert machine["commit"] == CONTRACTS["pins"][arm]
    metrics = read(directory / "metrics.json")
    summary = read(directory / "summary.json")
    assert metrics["clean_checkout"] and metrics["exit_code"] == summary["exit_code"] == 0
    events = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
    names, = [e["node_ids"] for e in events if e["kind"] == "selection"]
    if solo:
        assert len(names) == 1 and names[0] in NODES
    else:
        assert names == NODES
    phases = [e for e in events if e["kind"] == "phase"]
    assert len(phases) == len(names) * 3
    assert not any(e["kind"] in {"collection_failure", "subtest"} for e in events)
    assert all(e["outcome"] == "passed" and not e["xfail"] for e in phases)
    for name in names:
        assert [e["phase"] for e in phases if e["node_id"] == name] == ["setup", "call", "teardown"]
    log = (directory / "pytest.log").read_text()
    seeds = re.findall(r"FOLLOWUP_SEED (52|80) ([0-9.]+)", log)
    widths = {name.split("[")[-1].rstrip("]") for name in names} if arm == "final" else set()
    assert len(seeds) == len(widths) and set(dict(seeds)) == widths
    report = {
        "label": directory.name, "commit": machine["commit"], "tree": machine["tree"],
        "started_at": summary["started_at"], "exit": metrics["exit_code"],
        "outcomes": summary["phase_outcomes"],
        "phase_s_in_node_order": [
            [round(e["seconds"], 6) for e in phases if e["node_id"] == n] for n in names
        ],
        "seed_preparation_s": {k: round(float(v), 6) for k, v in seeds},
        **{k: round(metrics[k], 6) for k in ("wall_s", "user_s", "sys_s", "maxrss_kib", "inblock", "oublock")},
        "cpu_s": round(metrics["user_s"] + metrics["sys_s"], 6),
        "local_process_wall_min": round(metrics["wall_s"] / 60, 6),
        "pytest_s": round(summary["test_process_wall_seconds"], 6),
        "collection_s": round(summary["collection_seconds"], 6),
        "phase_total_s": round(sum(e["seconds"] for e in phases), 6),
    }
    if solo:
        report["node"] = names[0]
    environment = {k: v for k, v in machine.items() if k not in ("targets", "commit", "tree")}
    return report, environment


def summarize(directories):
    assert len(directories) in (4, 8)
    assert len({p.resolve(strict=True) for p in directories}) == len(directories)
    assert len({p.name for p in directories}) == len(directories)
    runs, solos = [], []
    env = None
    for i, folder in enumerate(directories):
        row, actual = collect(folder, "control" if i in (0, 3) else "final", solo=i >= 4)
        assert env is None or env == actual
        env = actual
        (solos if i >= 4 else runs).append(row)
    if solos:
        assert sorted(row["node"] for row in solos) == sorted(NODES)
    means = {}
    for metric in METRICS:
        a = mean(runs[i][metric] for i in (0, 3))
        b = mean(runs[i][metric] for i in (1, 2))
        means[metric] = {
            "control_mean": round(a, 6), "guarded_mean": round(b, 6),
            "control_minus_guarded": round(a - b, 6),
            "control_minus_guarded_pct": round(100 * (a - b) / a, 4) if a else None,
        }
    pairs = [
        {"control": a["label"], "guarded": b["label"],
         "control_minus_guarded": {k: round(a[k] - b[k], 6) for k in METRICS}}
        for a, b in ((runs[0], runs[1]), (runs[3], runs[2]))
    ]
    return {
        "scope": "Four real W52/W80 scenario IDs in each main run, one fresh process per run. "
                 "Setup, call, teardown in node order. Seed times are part of call times. "
                 "The ordinary UUID stream affects development inputs. These are descriptive differences.",
        "environment": env, "nodes": NODES, "main_runs": runs, "arithmetic_means": means, "pairs": pairs,
        "other_validation": solos, "hosted_candidate": None, "billed_minutes": None,
    }


def representatives(directories):
    """Verify the two individual module representatives as a separate exercise."""
    assert len(directories) == 2
    assert len({path.resolve(strict=True) for path in directories}) == 2
    baseline = read(Path(__file__).with_name("benchmark.json"))
    assert baseline["nodes"] == NODES
    rows = []
    for folder, node in zip(directories, (NODES[0], NODES[3]), strict=True):
        row, environment = collect(folder, "final", solo=True)
        assert row["node"] == node and environment == baseline["environment"]
        rows.append(row)
    return {
        "scope": "One standalone case per module, W52 unscored and W80 scored. "
                 "Each uses a fresh pytest process. No paired timing claim.",
        "standalone": rows,
        "not_run_standalone": NODES[1:3],
    }


if __name__ == "__main__":
    if sys.argv[1:2] == ["--representatives"]:
        report = representatives(list(map(Path, sys.argv[2:])))
    else:
        report = summarize(list(map(Path, sys.argv[1:])))
    print(json.dumps(report, indent=2))
