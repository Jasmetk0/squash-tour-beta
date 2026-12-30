"""Make a compact, path-free manifest of named, local Y experiments."""

import json
import re
import sys
from statistics import median

from ..build import WORK
from ..compare import digest
from ..runner import MODULE, file_digest, load


def select(data, fields):
    return {field: data[field] for field in fields.split()}


def artifact(path):
    return dict(bytes=path.stat().st_size, sha256=file_digest(path))


def compact(report):
    item = load(report)
    case = item["case"]
    if digest(case) != item["case_sha256"]:
        raise ValueError("case fingerprint mismatch")
    command = item["command"]
    if command[:4] != ["python", "-B", "-m", MODULE] or any(
        not re.fullmatch(r"[a-zA-Z0-9._/-]+", s) or s.startswith("/") or ".." in s
        for s in command[4:]
    ):
        raise ValueError("publish only repository-relative corpus commands")
    result = select(item, "status experiment case_sha256 elapsed_s")
    result["argv"] = command[4:]
    result["operations"] = len(case["operations"])
    result["report"] = artifact(report)
    if "shrink" in item:
        shrink = item["shrink"]
        result["search"] = select(
            shrink,
            "status complete stop_reason attempts cache_hits invalid_skips rejected elapsed_s signature scope_sha256",
        )
        result["attempts_log"] = artifact(report.with_name("attempts.jsonl"))
        result["witness_sha256"] = digest(shrink["scenario"])
    else:
        pairs = item["pairs"]
        result["reused"] = item["reused"]
        result["order"] = "".join(p["order"] for p in pairs)
        result["diff_s"] = [p["diff_s"] for p in pairs]
        if pairs[-1].get("first"):
            first = pairs[-1]["first"]
            result["first"] = {
                k: first[k]
                for k in ("index", "operation", "path", "location")
                if k in first
            }
        if "decode_benchmark_s" in pairs[0]:
            result["decode_p50_s"] = {
                key: median(s for p in pairs for s in p["decode_benchmark_s"][key])
                for key in ("one", "two")
            }
        traces = {}
        for pair in pairs:
            for leg in pair["runs"].values():
                if leg.get("trace_sha256"):
                    traces[leg["trace_sha256"]] = leg["trace_bytes"]
        result["trace_sizes"] = traces
        result["exit_codes"] = [
            [pair["runs"][s].get("exit_code") for s in pair["order"]] for pair in pairs
        ]
        result["leg_outcomes"] = [
            [pair["runs"][s].get("reason") for s in pair["order"]] for pair in pairs
        ]
        if item["status"] == "PASS":
            if len(pairs) != item["expected_pairs"] or len(traces) != 1:
                raise ValueError("inconsistent completed series")
            for p in pairs:
                if p["status"] != "PASS" or p["compared"] != len(case["operations"]):
                    raise ValueError("incomplete pair")
            result["last"] = select(
                pairs[-1]["runs"]["A"]["samples"][-1],
                "head db_bytes slots matches rallies",
            )
            perf = item["performance"]
            result["first_slow"] = (
                perf["first_slow"]["operation"] if perf["first_slow"] else None
            )
            result["wall_p95_AB"] = [perf["wall_s"][s]["p95"] for s in "AB"]
            result["wall_ratio"] = perf["wall_s"]["ratio"]
            result["week2"] = next(
                (
                    row["wall_s"]
                    for row in perf["operations"]
                    if row["operation"] == "week2"
                ),
                None,
            )
            result["slot_wall_s"] = [
                select(row, "index operation wall_s")
                for row in perf["operations"]
                if row["operation"] in ("semis", "final")
            ]
            result["p50_AB"] = {
                name: [perf[name][side]["p50"] for side in "AB"]
                for name in (
                    "wall_s",
                    "operations_wall_s",
                    "operations_capture_s",
                    "sample_wall_s",
                    "processes_total",
                    "tree_cpu_s",
                    "tree_peak_rss_bytes",
                    "tree_peak_commit_bytes",
                    "read_bytes",
                    "write_bytes",
                )
                if name in perf
            }
    return result, item["context"]


def collect(names):
    manifest = dict(schema="Y.evidence.v1", builds={}, cases={})
    for name in names:
        if not re.fullmatch("[a-zA-Z0-9_-]+", name):
            raise ValueError("use a local run label")
        (report,) = (WORK / name).glob("*/report.json")
        entry, context = compact(report)
        key = digest(context["environment"])
        manifest["builds"][key] = context["environment"]
        entry.update(
            environment=key,
            refs=[context[side]["sha"] for side in "AB"],
            profiles=[context[side]["profile"] for side in "AB"],
            fault=context["fault"],
            trees=[context[side]["tree"] for side in "AB"],
        )
        manifest["cases"][name] = entry
    return manifest


if __name__ == "__main__":
    print(json.dumps(collect(sys.argv[1:]), sort_keys=True, indent=2))
