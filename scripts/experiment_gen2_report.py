#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Summarize Gen II-L benchmark directories (+ optional chart).

  experiment_gen2_report.py OUT_JSON DIR [DIR...] [--chart PNG]

Each DIR is one fixture's output of experiment_gen2_bench.sh / the slice script.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path


def _op(timings, prefix):
    return [t for t in timings if t["op"].startswith(prefix)]


def summarize(d: Path):
    ref = json.loads((d / "reference.json").read_text())
    a = json.loads((d / "phase-A.json").read_text())
    b = json.loads((d / "phase-B.json").read_text())
    c = json.loads((d / "phase-C.json").read_text())
    imp = json.loads((d / "import.json").read_text().strip().splitlines()[-1])
    opens = [json.loads(line) for line in (d / "bench-open.jsonl").read_text().splitlines() if line.strip()]
    rt = ref["timings"]

    def ref_s(label):
        return next(t["wall_seconds"] for t in rt if t["op"] == label)

    def proto_s(report, label):
        return next(t["wall_seconds"] for t in report["timings"] if t["op"] == label)

    first = next(o["name"] for o in ref["ops"] if o["op"] == "step")
    integ = [o for o in opens if not o["semantic"]]
    fold = [o for o in opens if o["semantic"]]
    checks = [ch for r in (a, b, c) for ch in r["checks"]]
    return {
        "fixture": d.name,
        "revisions": imp["revisions"],
        "head_payload_chars": imp["head_chars"]["branch"],
        "logical_chars_all_revisions": imp["logical_chars"],
        "events": integ[0]["events"] if integ else None,
        "reference": {
            "cold_inspect_s": ref_s("inspect:cold"),
            "execute_s": ref_s(f"execute:{first}"),
            "draft_inspect_s": ref_s(f"inspect:draft:{first}"),
            "save_s": ref_s(f"save:{first}"),
            "inspect_after_save_s": ref_s(f"inspect:saved:{first}"),
            "restore_s": ref_s("restore"),
            "peak_rss_mib": round(ref["VmHWM_kib"] / 1024),
        },
        "prototype": {
            "import_s": imp["seconds"],
            "cold_open_integrity_s": statistics.median(o["open_seconds"] for o in integ),
            "cold_open_fold_s": statistics.median(o["open_seconds"] for o in fold),
            "inspect_s": statistics.median(o["inspect_seconds"] for o in opens),
            "save_projection_fingerprint_s": statistics.median(o["save_projection_seconds"] for o in opens),
            "execute_s": proto_s(a, f"execute:{first}"),
            "save_s": proto_s(a, f"save:{first}"),
            "audit_compat_hash_s": proto_s(a, f"audit-compat:{first}"),
            "restore_s": proto_s(b, "restore"),
            "peak_rss_mib_phase_a": round(a["VmHWM_kib"] / 1024),
            "held_rss_mib_after_open": round(statistics.median(o["VmRSS_kib"] for o in integ) / 1024),
            "peak_rss_mib_open_fold": round(statistics.median(o["VmHWM_kib"] for o in fold) / 1024),
            "open_bytes_hashed": integ[0]["counters"]["bytes_hashed"],
            "open_entries_verified": integ[0]["counters"]["entries_verified"],
            "open_blobs_verified": integ[0]["counters"]["blobs_verified"],
            "open_headers_verified": integ[0]["counters"]["headers_verified"],
            "step_io": next(t.get("io", {}) for t in a["timings"] if t["op"] == f"execute:{first}"),
            "save_io": next(t.get("io", {}) for t in a["timings"] if t["op"] == f"save:{first}"),
            "store_bytes": imp["store_bytes"],
        },
        "production_db_bytes": None,
        "equivalence_checks": {"total": len(checks), "passed": sum(ch["ok"] for ch in checks)},
    }


def chart(rows, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ref_c, proto_c, aux_c = "#257de0", "#f47230", "#00b894"  # categorical slots 1-3 (validated)
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    rows = sorted(rows, key=lambda r: r["logical_chars_all_revisions"])
    labels = [f"{r['fixture']}\nN={r['revisions']}, HEAD {r['head_payload_chars'] / 1e6:.0f} M" for r in rows]
    x = list(range(len(rows)))
    panels = [
        ("One step: next-slot execute + explicit Save (s)", [
            ("Reference engine", ref_c, [r["reference"]["execute_s"] + r["reference"]["save_s"] for r in rows]),
            ("Gen II-L prototype", proto_c, [r["prototype"]["execute_s"] + r["prototype"]["save_s"] for r in rows]),
        ]),
        ("Cold start to first Inspect (s)", [
            ("Reference cold Inspect", ref_c, [r["reference"]["cold_inspect_s"] for r in rows]),
            ("Prototype open + sporting fold + Inspect", proto_c,
             [r["prototype"]["cold_open_fold_s"] + r["prototype"]["inspect_s"] for r in rows]),
            ("Prototype open, integrity only", aux_c, [r["prototype"]["cold_open_integrity_s"] for r in rows]),
        ]),
        ("Peak RSS of the process (MiB)", [
            ("Reference engine", ref_c, [r["reference"]["peak_rss_mib"] for r in rows]),
            ("Gen II-L prototype", proto_c, [r["prototype"]["peak_rss_mib_phase_a"] for r in rows]),
        ]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), dpi=150)
    for ax, (title, series) in zip(axes, panels):
        for name, color, ys in series:
            ax.plot(x, ys, color=color, linewidth=2, marker="o", markersize=7,
                    markeredgecolor="white", markeredgewidth=2, label=name, zorder=3)
            ax.annotate(f"{ys[-1]:.3g}", (x[-1], ys[-1]), xytext=(8, 0), textcoords="offset points",
                        va="center", fontsize=8, color=ink)
        ax.set_yscale("log")
        ax.set_title(title, fontsize=10, color=ink, loc="left")
        ax.set_xticks(x, labels, fontsize=7, color=ink2)
        ax.tick_params(axis="y", labelsize=8, colors=ink2)
        ax.grid(axis="y", color=grid, linewidth=0.8, zorder=0)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(grid)
        ax.legend(fontsize=7, frameon=False, loc="upper left")
        ax.set_xlim(-0.3, len(rows) - 0.4)
    fig.suptitle("EXPERIMENT — DO NOT MERGE · Gen II-L vs reference engine, by history size (log scale)",
                 fontsize=11, color=ink, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, facecolor="white")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("dirs", nargs="+")
    parser.add_argument("--chart")
    args = parser.parse_args()
    rows = [summarize(Path(d)) for d in args.dirs]
    Path(args.out).write_text(json.dumps(rows, indent=1))
    print(json.dumps(rows, indent=1))
    if args.chart:
        chart(rows, args.chart)


if __name__ == "__main__":
    main()
