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
        return next((t["wall_seconds"] for t in rt if t["op"] == label), None)

    def proto_s(report, label):
        return next((t["wall_seconds"] for t in report["timings"] if t["op"] == label), None)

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
            "one_process_per_operation": bool(ref.get("isolated_processes")),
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
    """Time and RAM against history length (number of Saved Revisions).

    The restore-loop fixtures share one HEAD size (~8 M chars) and form the
    connected N series. W16 has a ~28x larger HEAD, so it is drawn as separate
    square markers rather than as the next point of the same curve.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    ref_c, proto_c, aux_c = "#257de0", "#f47230", "#00b894"  # categorical slots 1-3 (validated)
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    big = [r for r in rows if r["head_payload_chars"] > 5 * min(q["head_payload_chars"] for q in rows)]
    series_rows = sorted((r for r in rows if r not in big), key=lambda r: r["revisions"])

    def fmt(v):
        return f"{v:,.0f}" if v >= 100 else (f"{v:.1f}" if v >= 10 else f"{v:.2f}")

    panels = [
        ("One step: next-slot execute + explicit Save (s)", [
            ("Reference engine", ref_c, lambda r: r["reference"]["execute_s"] + r["reference"]["save_s"]),
            ("Gen II-L prototype", proto_c, lambda r: r["prototype"]["execute_s"] + r["prototype"]["save_s"]),
        ]),
        ("Cold start to first Inspect (s)", [
            ("Reference cold Inspect", ref_c, lambda r: r["reference"]["cold_inspect_s"]),
            ("Prototype: open + sporting fold + Inspect", proto_c,
             lambda r: r["prototype"]["cold_open_fold_s"] + r["prototype"]["inspect_s"]),
            ("Prototype: open, integrity only", aux_c, lambda r: r["prototype"]["cold_open_integrity_s"]),
        ]),
        ("Peak RSS of the process (MiB)", [
            ("Reference engine", ref_c, lambda r: r["reference"]["peak_rss_mib"]),
            ("Gen II-L prototype", proto_c, lambda r: r["prototype"]["peak_rss_mib_phase_a"]),
        ]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.4), dpi=150)
    xs = [r["revisions"] for r in series_rows]
    for ax, (title, series) in zip(axes, panels):
        for name, color, get in series:
            ys = [get(r) for r in series_rows]
            ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=7,
                    markeredgecolor="white", markeredgewidth=2, label=name, zorder=3)
            ax.annotate(fmt(ys[-1]), (xs[-1], ys[-1]), xytext=(8, 0), textcoords="offset points",
                        va="center", fontsize=8, color=ink)
            for r in big:
                y = get(r)
                ax.plot([r["revisions"]], [y], linestyle="none", marker="s", markersize=8,
                        markerfacecolor="white", markeredgecolor=color, markeredgewidth=2, zorder=4)
                ax.annotate(fmt(y), (r["revisions"], y), xytext=(8, 0), textcoords="offset points",
                            va="center", fontsize=8, color=ink)
        ax.plot([], [], linestyle="none", marker="s", markersize=8, markerfacecolor="white",
                markeredgecolor=ink2, markeredgewidth=2,
                label="W16, N=97 (HEAD ~224 M chars, not on the 8 M curve)" if big else None)
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
        ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
        ax.set_title(title, fontsize=10, color=ink, loc="left")
        ax.set_xlabel("Saved Revisions in the Run (history length)", fontsize=8, color=ink2)
        ax.set_xticks(xs)  # W16 (N=97) is named in the legend; its tick would collide with 100
        ax.tick_params(axis="both", labelsize=8, colors=ink2)
        ax.grid(axis="y", color=grid, linewidth=0.8, zorder=0)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(grid)
        ax.legend(fontsize=7, frameon=False, loc="upper left")
        ax.set_xlim(0, max(xs + [r["revisions"] for r in big]) * 1.18)
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi * 4)  # headroom for the legend
    fig.suptitle("EXPERIMENT — DO NOT MERGE · Gen II-L prototype vs reference engine against history length "
                 "(log scale; circles: restore-loop fixtures, HEAD ~8 M chars)",
                 fontsize=10.5, color=ink, x=0.01, ha="left")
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
