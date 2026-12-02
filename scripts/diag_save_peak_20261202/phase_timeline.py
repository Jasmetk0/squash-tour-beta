"""Render the Save phase timeline from a trial log (diagnostic only).

For each mark N, the interval is (mark N-1, mark N]. ``peak`` is the kernel
VmHWM read at mark N after a reset at mark N-1: the exact maximum process RSS
inside that interval. External samples (50 ms) of the same PID are aligned by
CLOCK_MONOTONIC for cross-checking.
"""
import json
import sys
from pathlib import Path


def load(log):
    return [json.loads(line[len("SAVE_PHASE "):]) for line in Path(log).read_text().splitlines()
            if line.startswith("SAVE_PHASE ")]


def timeline(log, samples=None):
    rows = load(log)
    begin = rows[0]
    out = []
    for prev, row in zip(rows, rows[1:]):
        st, ps = row["status"], prev["status"]
        out.append({
            "phase": row["label"],
            "wall_s": (row["monotonic_ns"] - prev["monotonic_ns"]) / 1e9,
            "cpu_s": (row["thread_cpu_ns"] - prev["thread_cpu_ns"]) / 1e9,
            "rss_end_mib": st["VmRSS"] / 1024,
            "delta_rss_mib": (st["VmRSS"] - ps["VmRSS"]) / 1024,
            "peak_mib": st["VmHWM"] / 1024,
            "peak_over_start_mib": (st["VmHWM"] - ps["VmRSS"]) / 1024,
            "peak_over_save_start_mib": (st["VmHWM"] - begin["status"]["VmRSS"]) / 1024,
            "anon_end_mib": st["RssAnon"] / 1024,
            "pss_end_mib": row["smaps"]["Pss"] / 1024,
            "probe_ms": row["probe_ns"] / 1e6,
            "malloc_arena_mib": row.get("mallinfo2", {}).get("arena", 0) / 2**20,
            "malloc_mmap_mib": row.get("mallinfo2", {}).get("hblkhd", 0) / 2**20,
            "malloc_used_mib": row.get("mallinfo2", {}).get("uordblks", 0) / 2**20,
            "malloc_free_mib": row.get("mallinfo2", {}).get("fordblks", 0) / 2**20,
            "pymalloc_blocks": row.get("pymalloc_blocks"),
        })
    summary = {
        "save_start_rss_mib": begin["status"]["VmRSS"] / 1024,
        "save_peak_rss_mib": max(r["peak_mib"] for r in out),
        "save_end_rss_mib": rows[-1]["status"]["VmRSS"] / 1024,
        "save_wall_s": (rows[-1]["monotonic_ns"] - begin["monotonic_ns"]) / 1e9,
        "save_thread_cpu_s_router_thread": None,
        "probe_total_ms": sum(r["probe_ns"] for r in rows) / 1e6,
        "peak_phase": max(out, key=lambda r: r["peak_mib"])["phase"],
    }
    summary["save_peak_increment_mib"] = summary["save_peak_rss_mib"] - summary["save_start_rss_mib"]
    if samples:
        pid = str(begin["pid"])
        sampled = []
        for line in Path(samples).read_text().splitlines():
            s = json.loads(line)
            if "processes" in s and pid in s["processes"] and begin["monotonic_ns"] <= s["monotonic_ns"] <= rows[-1]["monotonic_ns"]:
                sampled.append((s["monotonic_ns"], s["processes"][pid]["VmRSS"]))
        if sampled:
            t, v = max(sampled, key=lambda x: x[1])
            phase = next(r["label"] for r in rows if r["monotonic_ns"] >= t)
            summary["external_sample_count"] = len(sampled)
            summary["external_sampled_peak_mib"] = v / 1024
            summary["external_sampled_peak_phase"] = phase
            gaps = [b[0] - a[0] for a, b in zip(sampled, sampled[1:])]
            summary["external_median_interval_ms"] = sorted(gaps)[len(gaps) // 2] / 1e6
            summary["external_max_interval_ms"] = max(gaps) / 1e6
    return summary, out


def main():
    log = sys.argv[1]
    samples = sys.argv[2] if len(sys.argv) > 2 else None
    summary, out = timeline(log, samples)
    detail = any(r["malloc_arena_mib"] for r in out)
    print(json.dumps(summary, indent=1))
    head = f"{'phase':38s} {'wall':>7s} {'cpu':>7s} {'rssEnd':>8s} {'dRSS':>8s} {'peak':>8s} {'pk-strt':>8s} {'anon':>8s} {'pss':>8s}"
    if detail:
        head += f" {'arena':>8s} {'mmap':>7s} {'mUsed':>8s} {'mFree':>8s} {'pyblk':>10s}"
    print(head)
    for r in out:
        line = (f"{r['phase']:38s} {r['wall_s']:7.3f} {r['cpu_s']:7.3f} {r['rss_end_mib']:8.1f} {r['delta_rss_mib']:+8.1f} "
                f"{r['peak_mib']:8.1f} {r['peak_over_start_mib']:+8.1f} {r['anon_end_mib']:8.1f} {r['pss_end_mib']:8.1f}")
        if detail:
            line += (f" {r['malloc_arena_mib']:8.1f} {r['malloc_mmap_mib']:7.1f} {r['malloc_used_mib']:8.1f}"
                     f" {r['malloc_free_mib']:8.1f} {r['pymalloc_blocks']:10d}")
        print(line)


if __name__ == "__main__":
    main()
