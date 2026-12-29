"""Compare eight fresh-process runs in AB BA BA AB order.

The caller supplies the order and pins the same machine and flags. Compare
only like-for-like unprofiled audits, Admin opens, or bit-identical FAX
windows. For different SQLite layouts use tools.compare_gen2_saved separately.
"""

import argparse
import json
import math
import statistics
from pathlib import Path

ORDER = "ABBABAAB"


def _fields(row, names):
    return {key: row[key] for key in names.split()}


def _window(report):
    if "profile" in report or "commands" not in report:
        raise ValueError("Expected unprofiled FAX commands")
    bench = report["benchmark"]
    identity = _fields(
        report, "schema source_sha256 hash_seed command_digest output_sha256"
    )
    identity.update(
        _fields(
            bench, "config combined_digest integrity saved_state_digest sporting_counts"
        )
    )
    commands = report["commands"]
    revisions = [(entry["revision"], entry["action"]) for entry in commands]
    if not commands or revisions[-1][0] != identity["integrity"]["final_head_id"]:
        raise ValueError("Saved commands do not reach the final head")
    identity["commands"] = revisions
    identity["sqlite_bytes"] = bench["sqlite"]["db_bytes_after_checkpoint"]
    slots = [cmd for cmd in commands if cmd["action"] == "next-slot"]
    if len(slots) != bench["phase_timers"].get("action:next-slot_n", 0):
        raise ValueError("Slot count differs from the runner")
    values = {"peak_kib": report["peak_rss_kib"]}
    for metric in ("wall", "cpu"):
        key = metric + "_ns"
        values[metric + "_s"] = bench["totals"]["total_" + metric + "_s"]
        values["save_" + key] = sum(cmd["save"][key] for cmd in commands)
        if slots:
            values["slot_" + key] = sum(cmd[key] for cmd in slots)
    return identity, values


def _sample(report):
    if report.get("schema") == "gen2.lab.fax_window.v1":
        return _window(report)
    if (
        report.get("schema") == "gen2.lab.checkpoint.v1"
        and report.get("operation") == "audit"
    ):
        identity = _fields(
            report,
            "schema source_sha256 operation cpus python sqlite zlib db_bytes head result counters",
        )
        return identity, dict(
            _fields(report["duration"], "wall_ns cpu_ns"),
            peak_kib=report["peak_rss_kib"],
        )
    if report.get("mode") != "time" or set(report["samples"]) != {"fresh", "inspect"}:
        raise ValueError(
            "Expected a time-only Admin open, checkpoint audit or FAX window"
        )
    identity = _fields(report, "identity writer_context")
    values = {}
    for name in ("fresh", "inspect"):
        phase = report["samples"][name]
        identity[name] = phase["counters"]
        for field in ("wall", "cpu"):
            values[f"{name}_{field}_s"] = phase[field]
    values["peak_kib"] = report["samples"]["inspect"]["peak_kib"]
    return identity, values


def _compare(samples):
    if any(
        type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in samples
    ):
        raise ValueError("Expected positive finite measurements")
    a, b = (
        [x for x, leg in zip(samples, ORDER, strict=True) if leg == arm] for arm in "AB"
    )
    left, right = statistics.median(a), statistics.median(b)
    return {
        "raw": samples,
        "median_a": left,
        "median_b": right,
        "change_pct": round(100 * (right / left - 1), 4),
        "paired_pct": [round(100 * (y / x - 1), 4) for x, y in zip(a, b, strict=True)],
    }


def summarize(reports):
    """Negative change means lower time or memory. Preserve all observations."""
    if len(reports) != len(ORDER):
        raise ValueError("Expected eight runs")
    identity, first = _sample(reports[0])
    samples = [first]
    for index, report in enumerate(reports[1:], 2):
        actual, row = _sample(report)
        if actual != identity or row.keys() != first.keys():
            raise ValueError(f"Different input, operation or output in run {index}")
        samples.append(row)
    return {
        "schema": "gen2.lab.pairs.v1",
        "order": ORDER,
        "common": identity,
        "metrics": {key: _compare([row[key] for row in samples]) for key in first},
    }


def main(paths):
    stats = [path.stat() for path in paths]
    if len({(s.st_dev, s.st_ino) for s in stats}) != len(stats):
        raise ValueError("Each observation requires a separate file")
    return summarize([json.loads(path.read_text(encoding="utf-8")) for path in paths])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs=8, metavar="ABBA-BAAB")
    print(json.dumps(main(parser.parse_args().reports), sort_keys=True, indent=2))
