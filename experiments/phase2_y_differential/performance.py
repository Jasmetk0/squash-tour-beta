"""Descriptive paired diagnostics, never an acceptance threshold."""

import math
from statistics import median


def distribution(values):
    ordered = sorted(values)
    return dict(
        n=len(values),
        p50=median(values),
        p95=ordered[math.ceil(0.95 * len(values)) - 1],
        minimum=ordered[0],
        maximum=ordered[-1],
    )


def paired(a, b):
    ratios = [right / left for left, right in zip(a, b, strict=True) if left]
    return dict(
        A=distribution(a),
        B=distribution(b),
        ratio=distribution(ratios) if ratios else None,
    )


def summarize(pairs):
    """Call only for complete matching pairs with equal ordered inputs."""
    rows = {side: [p["runs"][side] for p in pairs] for side in "AB"}
    report = dict(
        operations=[],
        first_slow=None,
        order="".join(p["order"] for p in pairs),
        diff_s=distribution([p["diff_s"] for p in pairs]),
        warning="Descriptive only. Small n. p95 is nearest rank. Range is not a confidence interval.",
        cold="fresh interpreter and SQLite per leg, OS caches uncontrolled",
    )
    for field in (
        "wall_s",
        "tree_cpu_s",
        "tree_peak_rss_bytes",
        "tree_peak_commit_bytes",
        "read_bytes",
        "write_bytes",
        "sample_wall_s",
        "processes_total",
    ):
        columns = [[run["metrics"][field] for run in rows[side]] for side in "AB"]
        if all(None not in col for col in columns):
            report[field] = paired(*columns)
    for field in ("wall_s", "capture_s"):
        report["operations_" + field] = paired(
            *[
                [sum(s[field] for s in run["samples"]) for run in rows[side]]
                for side in "AB"
            ]
        )
    for i, sample in enumerate(rows["A"][0]["samples"]):
        detail = dict(index=i, operation=sample["operation"])
        for field in ("wall_s", "cpu_s", "capture_s", "db_bytes", "observation_bytes"):
            detail[field] = paired(
                *[[run["samples"][i][field] for run in rows[side]] for side in "AB"]
            )
        # Require a consistent effect in both orders. Exploratory label only.
        wall = detail["wall_s"]
        if (
            report["first_slow"] is None
            and {"AB", "BA"} <= {p["order"] for p in pairs}
            and wall["B"]["minimum"] > wall["A"]["maximum"] * 1.25 + 0.005
        ):
            report["first_slow"] = dict(
                index=i, operation=sample["operation"], wall_s=wall
            )
        report["operations"].append(detail)
    return report
