"""Paired cold timings for complete four-mode R5 comparisons only."""

from collections import defaultdict
import json
from pathlib import Path
from statistics import median, variance

from .analysis import summarize
from .prepare import require

MODES = ("serial", "A", "stock", "B")


def block(rows):
    """Reject partial, reordered or mixed runs before computing a contrast."""
    require(len(rows) == 8, "incomplete comparison")
    first = rows[0]
    for index, row in enumerate(rows):
        direction, order = divmod(index, 4)
        mode = MODES[::-1] if direction else MODES
        require(
            row["status"] == "PASS"
            and not row["verify"]
            and not row["profile"]
            and row["case"] == first["case"]
            and row["backend"] == first["backend"]
            and row["seed"] == first["seed"]
            and (row["block"], row["order"], row["mode"])
            == (direction, order, mode[order]),
            "unpaired comparison",
        )
    summarize(rows)
    return {mode: (rows[i], rows[7 - i]) for i, mode in enumerate(MODES)}


def table(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["case"], row["backend"], row["seed"]].append(row)
    require(groups, "empty comparison")
    lines = []
    for (case, backend, seed), members in groups.items():
        modes = block(members)
        lines.extend(
            [
                f"### {case} · {backend} · {seed}",
                "",
                "| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for name, pair in modes.items():
            a, b = [r["metrics"]["wall_ms"] for r in pair]

            def mid(field):
                return median(r[field] for r in pair)

            def job(field):
                return median(r["metrics"][field] for r in pair)

            peaks = " / ".join(
                str(
                    round(
                        max(r["metrics"]["tree_peak_" + kind + "_bytes"] for r in pair)
                        / 2**20
                    )
                )
                for kind in ("ws", "private", "commit")
            )
            outside = median(
                (r["metrics"]["host_busy_ms"] - r["metrics"]["tree_cpu_ms"])
                / r["metrics"]["wall_ms"]
                for r in pair
            )
            spawned = sum(r["spawned"] for r in pair)
            offload = sum(r["accepted"] for r in pair)
            count = sum(r["matches"] for r in pair)
            lines.append(
                f"| {name} | {a:.0f} / {b:.0f} | {(a + b) / 2:.0f} | {variance([a, b]):.0f} | {mid('operation_ms'):.0f} | "
                f"{job('parent_cpu_ms'):.0f} / {job('children_cpu_ms'):.0f} | {peaks} | {spawned} | {offload}/{count} | {mid('scheduler_ms'):.2f} | {outside:.1f} |"
            )
        lines.append("")
    return "\n".join(lines)


def render(folder):
    return "\n".join(
        table([json.loads(line) for line in path.read_text().splitlines()])
        for path in sorted(folder.glob("paired-*.jsonl"))
    )


if __name__ == "__main__":
    print(render(Path(__file__).with_name("evidence")))
