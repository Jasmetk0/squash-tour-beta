"""Compare eight fresh-process runs in AB BA BA AB order.

The caller supplies the order and pins the same machine and flags. Compare
only like-for-like unprofiled audits, Admin opens, or bit-identical FAX
windows. For different SQLite layouts use tools.compare_gen2_saved separately.
FAX runs that record runtime evidence must agree within each arm and use
the same host settings. Historical series without that evidence still work.
"""

import argparse
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

ORDER = "ABBABAAB"
WINDOW = "gen2.lab.fax_window.v1"
VERSIONS = ("python", "sqlite", "zlib")


def _fields(row, names):
    return {key: row[key] for key in names.split()}


def _check_commands(commands, timers):
    counts = {
        f"action:{name}_n": n
        for name, n in Counter(c["action"] for c in commands).items()
    }
    recorded = {
        k: n for k, n in timers.items() if k.startswith("action:") and k.endswith("_n")
    }
    if counts != recorded or any(type(n) is not int for n in recorded.values()):
        raise ValueError("Command counts differ from the runner")
    if len({c["revision"] for c in commands}) != len(commands):
        raise ValueError("Repeated Saved revision")
    for cmd in commands:
        save = cmd.get("save")
        for key in ("wall_ns", "cpu_ns"):
            total = cmd.get(key)
            part = save.get(key) if isinstance(save, dict) else None
            if (
                type(total) is not int
                or type(part) is not int
                or not 0 <= part <= total
            ):
                raise ValueError("Expected nested command and Save intervals")


def _check_runtime(info):
    observed = {
        "affinity",
        "native_binary_sha256",
        "sport_math_available",
        "sport_math_calls",
    }
    if not isinstance(info, dict) or not observed.issubset(info):
        raise ValueError("Incomplete FAX runtime evidence")
    if any(not isinstance(info.get(k), str) or not info[k] for k in VERSIONS):
        raise ValueError("Incomplete FAX runtime evidence")
    cpus = info["affinity"]
    if cpus is not None and (
        not isinstance(cpus, list)
        or not cpus
        or any(type(cpu) is not int or cpu < 0 for cpu in cpus)
        or cpus != sorted(set(cpus))
    ):
        raise ValueError("Invalid FAX CPU affinity")
    binary = info["native_binary_sha256"]
    if binary is not None and (
        not isinstance(binary, str) or not re.fullmatch("[0-9a-f]{64}", binary)
    ):
        raise ValueError("Invalid native binary digest")
    calls = info["sport_math_calls"]
    if (
        not isinstance(calls, dict)
        or calls.keys() != {"native", "fallback", "replay"}
        or any(type(n) is not int or n < 0 for n in calls.values())
        or info["sport_math_available"] is not bool(calls["native"])
        or (calls["native"] and binary is None)
    ):
        raise ValueError("Inconsistent FAX arithmetic evidence")


def _window_runtime(reports):
    if reports[0].get("schema") != WINDOW or not any("runtime" in r for r in reports):
        return {}
    arms = {}
    for arm, report in zip(ORDER, reports, strict=True):
        info = report.get("runtime")
        _check_runtime(info)
        if arms.setdefault(arm, info) != info:
            raise ValueError(f"Different FAX runtime in arm {arm}")
    if any(arms["A"][k] != arms["B"][k] for k in ("affinity", *VERSIONS)):
        raise ValueError("Different FAX environments across arms")
    return {"runtime": arms}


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
    _check_commands(commands, bench["phase_timers"])
    if "witnesses" in report:
        from tools.bench_fax_v03_full_season import canonical_hash

        rows = report["witnesses"]
        if (
            not isinstance(rows, list)
            or len(rows) != len(revisions)
            or any(
                not isinstance(row, list)
                or len(row) != 4
                or tuple(row[:2]) != revision
                or any(not isinstance(s, str) or not re.fullmatch("[0-9a-f]{64}", s) for s in row[2:])
                for row, revision in zip(rows, revisions, strict=True)
            )
            or rows[-1][2] != identity["integrity"].get("final_head_root")
            or canonical_hash(rows) != identity["command_digest"]
        ):
            raise ValueError("Invalid live command witnesses")
        identity["witnesses"] = rows
    identity["commands"] = revisions
    identity["sqlite_bytes"] = bench["sqlite"]["db_bytes_after_checkpoint"]
    slots = [cmd for cmd in commands if cmd["action"] == "next-slot"]
    values = {"peak_kib": report["peak_rss_kib"]}
    for metric in ("wall", "cpu"):
        key = metric + "_ns"
        values[metric + "_s"] = bench["totals"]["total_" + metric + "_s"]
        values["save_" + key] = sum(cmd["save"][key] for cmd in commands)
        if slots:
            values["slot_" + key] = sum(cmd[key] for cmd in slots)
    return identity, values


def _sample(report):
    if report.get("schema") == WINDOW:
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
    if "file_cache" in report:
        cache = report["file_cache"]
        if cache["mode"] != "linux-mincore" or cache["resident_after"] != 0:
            raise ValueError("Unconfirmed page-cache eviction")
        identity["file_cache"] = _fields(cache, "mode page_bytes pages resident_after")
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
        **_window_runtime(reports),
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
