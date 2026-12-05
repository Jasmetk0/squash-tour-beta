"""[EXPERIMENT · DO NOT MERGE · PR #1991] Markdown tables of every attempt + medians per arm."""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def main(directory):
    rows, groups = [], defaultdict(list)
    for report_path in sorted(Path(directory).glob("*/report.json")):
        report = json.loads(report_path.read_text())
        label = report.get("label") or report_path.parent.name
        kind, depth, _attempt, arm = label.split("-", 3)
        phases = {p["phase"]: p for p in report["phases"]}
        same_input = report["input_sha256_before"] == report["input_sha256_after"]
        if kind == "save":
            identity = report["content_hash"][:12] + "/" + report["head_after_tour_fingerprint"][:12]
        else:
            identity = "/".join(phases[k]["response_sha256"][:8] for k in phases)
        rows.append((label, report["source"]["head"][:10], ",".join(f"{k[22:]}={v}" for k, v in report["flags"].items()) or "-",
                     phases, report.get("process_rss_peak_kib"), same_input, identity, report.get("process_cpu_seconds")))
        groups[(kind, depth, arm)].append(phases)
    print("| attempt | checkout | flags | " + " | ".join(["phase wall s (cpu s)"]) + " | peak RSS MiB | input SHA unchanged | output identity |")
    print("|---|---|---|---|---|---|---|")
    for label, head, flags, phases, rss, same, identity, _cpu in rows:
        text = "; ".join(f"{k}: {p['wall_seconds']:.2f} ({p['process_cpu_seconds']:.2f})" for k, p in phases.items())
        print(f"| {label} | {head} | {flags} | {text} | {rss / 1024:.0f} | {same} | `{identity}` |")
    print()
    print("| kind | depth | arm | n | median wall per phase (s) |")
    print("|---|---|---|---|---|")
    for (kind, depth, arm), items in sorted(groups.items()):
        names = list(items[0])
        medians = {n: statistics.median(i[n]["wall_seconds"] for i in items) for n in names}
        text = "; ".join(f"{n}: {v:.2f}" for n, v in medians.items())
        print(f"| {kind} | {depth} | {arm} | {len(items)} | {text} |")


if __name__ == "__main__":
    main(sys.argv[1])
