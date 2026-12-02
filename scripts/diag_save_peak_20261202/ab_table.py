"""A/B table of probed Saves (diagnostic only). Usage: ab_table.py OUT LABEL..."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from phase_timeline import load, timeline  # noqa: E402

TARGET = ("vto.receipts_done", "origins.verify_tour_origins")


def row(out, label):
    out = Path(out)
    summary, phases = timeline(out / f"{label}.log", out / f"{label}-samples.jsonl")
    marks = load(out / f"{label}.log")
    report = json.loads((out / f"{label}-result.json").read_text())
    save = [r for r in report["requests"] if r["kind"] == "POST save"][-1]
    # Target phase: from the last staged vto.receipts_done to the end of verify_tour_origins.
    idx = max(i for i, m in enumerate(marks) if m["label"] == TARGET[0])
    end = next(i for i in range(idx, len(marks)) if marks[i]["label"] == TARGET[1])
    window = phases[idx:end]
    target_peak = max(p["peak_mib"] for p in window)
    target_added = (marks[end]["status"]["VmRSS"] - marks[idx]["status"]["VmRSS"]) / 1024
    return {
        "label": label,
        "start": summary["save_start_rss_mib"],
        "peak": summary["save_peak_rss_mib"],
        "increment": summary["save_peak_increment_mib"],
        "peak_phase": summary["peak_phase"],
        "sampled_peak": summary.get("external_sampled_peak_mib"),
        "target_peak": target_peak,
        "target_retained": target_added,
        "after_return": save["rss_mib_after"],
        "router_return_rss": summary["save_end_rss_mib"],
        "wall": save["wall"],
        "cpu": save["process_cpu"],
        "probe_ms": summary["probe_total_ms"],
    }


def main(out, labels):
    rows = [row(out, label) for label in labels]
    keys = ["start", "peak", "increment", "sampled_peak", "target_peak", "target_retained",
            "after_return", "wall", "cpu", "probe_ms"]
    print("| metric | " + " | ".join(r["label"] for r in rows) + " |")
    print("|---|" + "---:|" * len(rows))
    for key in keys:
        print(f"| {key} | " + " | ".join(f"{r[key]:.1f}" if isinstance(r[key], float) else str(r[key]) for r in rows) + " |")
    print("| peak_phase | " + " | ".join(r["peak_phase"] for r in rows) + " |")
    print(json.dumps(rows))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
