"""Read-only replay of the compact Earth study in a trusted checkout.

The Git commit is the trust anchor. SHA-256 cross-checks detect inconsistencies
within that evidence. Original private databases and complete hosted artifacts
are outside the bundle. Run with -B, PYTHONPATH=src:. and both Git objects.
"""

from __future__ import annotations

import json
from datetime import datetime
from math import prod
from pathlib import Path
from statistics import median

import branch_draws
import closure_compare
import closure_variance
import compare
import explain_saves
import history_clocks
import source_checks
import summarize

from scripts.profile_native_week_ab import digest, file_sha, require

HERE = Path(__file__).resolve().parent
BASE = "642e209574408af660c8c44713e6e6133812aad9"
CANDIDATE = "673ee8a950fe8da3b01de5cf6e1dff606ac16293"


def artifacts(directory):
    entries = {}
    for path in directory.iterdir():
        require(not path.is_symlink(), f"Unexpected link {path.name}")
        if path.name == "__pycache__" and path.is_dir():
            continue
        require(path.is_file(), f"Unexpected directory {path.name}")
        if path.name != "verification.json":
            entries[path.name] = file_sha(path)
    return entries


def evidence(name):
    return closure_compare.load(HERE / name)


def records(name):
    return list(map(json.loads, (HERE / name).read_text(encoding="utf-8").splitlines()))


def slot_inputs(runs):
    singles = []
    smaller = {}
    for run in runs:
        times = run["fixture_setup_partition_seconds"]
        fixtures = {key.split("::")[-1]: rows for key, rows in times.items()}
        require(len(fixtures) == len(times), "Ambiguous fixture")
        outer, inner = fixtures["prepared_slots"], fixtures["prepared_slots_w52"]
        require(len(inner) in (1, 2), "Unexpected W52 setup count")
        require(len(dict(inner)) == len(inner), "Duplicate session")
        for (i, enclosing), (j, nested) in zip(outer, inner, strict=True):
            require(i == j and enclosing >= nested > 0, "Different fixture owner")
        if len(inner) == 1:
            singles.append(run["run_id"])
        else:
            smaller[str(run["run_id"])] = min(dict(inner).values())
    return {
        "one_setup": singles,
        "smaller_of_two_setup_durations_s": smaller,
        "sum_s": round(sum(smaller.values()), 4),
        "median_s": round(median(smaller.values()), 4),
    }


def closures(expected):
    runs = records("closure-runs.jsonl")
    require(len(runs) == 6, "Expected six independent processes")
    layouts = tuple(closure_compare.TARGETS)
    audit = closure_variance.audit(
        dict(zip(layouts, runs[:3], strict=True)),
        dict(zip(layouts, runs[3:], strict=True)),
        BASE,
    )
    require(audit == evidence("closure-variance.json"), "Closure report changed")
    require(digest(audit) == expected, "Wrong result digest")
    require(not audit["accepted_performance_saving"], "Unsupported cost claim")


def request_groups(groups, runs):
    indices = sorted(i for group in groups for i in group["zero_based_requests"])
    require(indices == list(range(57)), "Lost or duplicated HTTP observations")
    for group in groups:
        for arm, run in runs.items():
            bodies = run["responses_in_order"]
            size = sum(bodies[i]["bytes"] for i in group["zero_based_requests"])
            require(size == group["body_bytes"], "Different response sizes")
            for field in ("wall_s", "cpu_s"):
                rows = run["requests_in_order"]
                total = sum(rows[i][field] for i in group["zero_based_requests"])
                require(round(total, 6) == group[arm][field], f"Wrong {field} in {arm}")


def aligned(expected):
    report = evidence("aligned-rejection.json")
    runs = report["runs"]
    request_groups(report.pop("http_groups"), runs)
    require(digest(report) == expected, "Wrong ABBA comparison")
    require(tuple(runs) == compare.ARMS, "Unexpected arm order")
    require(report["accepted_for_paired_comparison"] is False, "Unexpected approval")
    require(report["strict_rejection"] == explain_saves.REJECTED, "Missing rejection")
    require(
        explain_saves.compare_bodies(runs) == report["raw_body_mismatch_indices"],
        "Different mismatches",
    )
    proofs = report["immutable_save_replays"]
    for owner in ("a2", "b2"):
        explain_saves.validate_owner(proofs[owner], owner, runs[owner])
    explain_saves.cross_check(proofs["b2"], proofs["a2"])
    compare.validate_source(report["environment"], BASE)
    for arm, run in runs.items():
        require(run["sha"] == (BASE if arm[0] == "a" else CANDIDATE), "Wrong SHA")
        requests = explain_saves.signatures(report["requests"], proofs["a2"], arm)
        require(digest(requests) == run["exchange_sha256"], "Wrong reproduced bytes")
        for key, digest_name in (
            ("tables", "tables"),
            ("calendar_input", "calendar_input"),
        ):
            require(
                digest(report[key]) == run[f"{digest_name}_sha256"], f"Changed {key}"
            )
        timed = dict(run, node_seconds={compare.FIFA: sum(run["phases"].values())})
        closure_compare.verify_events(timed, [compare.FIFA])
    return report


def cold(pair, expected):
    matched = evidence("cold.json")
    continuation_attempts(matched)
    independent = evidence("independent-cold.json")
    timeout = evidence("cold-timeout.json")
    failed = timeout["report"]
    require(
        not failed["passed"] and failed["seed_unchanged"], "Lost failed cold attempt"
    )
    require(
        failed["seed_sha256"] == matched["runs"]["b2"]["seed_sha256"],
        "Different retry input",
    )
    require(
        timeout["http"]["asgi_header_s"] > timeout["http"]["timeout_s"] == 120,
        "Changed timeout",
    )
    require(
        timeout["status"] == "failed" and not timeout["accepted_for_paired_comparison"],
        "Misused timeout",
    )
    require(not independent["accepted_for_paired_comparison"], "Unmatched inputs")
    pilots = evidence("rejected.json")["completed_independent_observations"]
    for name, doc, origins in (
        ("cold.json", matched, pair["runs"]),
        ("independent-cold.json", independent, pilots),
    ):
        for arm in ("a2", "b2"):
            run = doc["runs"][arm]
            require(digest(run) == expected[f"{name}/{arm}"], "Changed cold evidence")
            require(run["seed_sha256"] == origins[arm]["seed_sha256"], "Wrong seed")
            require(run["passed"] and run["seed_unchanged"], "Failed control")
    for run in matched["runs"].values():
        require(
            digest(summarize.outcomes(run)) == matched["outcomes_sha256"],
            "Cold mismatch",
        )
    owners = evidence("branch-draws.json")
    require(
        owners["a2"]["projections"] == owners["b2"]["projections"], "Owner mismatch"
    )
    for arm in branch_draws.ARMS:
        proof, observed = owners[arm], matched["runs"][arm]
        require(
            proof["driver_sha256"] == file_sha(HERE / "branch_draws.py"),
            "Wrong observer",
        )
        branch_draws.verify(proof, observed)
        require(
            branch_draws.negative_controls(proof, observed) == proof["rejected"],
            "Wrong owner controls",
        )


def check_continuation_attempt(attempt, matched, index, final):
    require(attempt["attempt"] == index and attempt["passed"] is final, "Lost attempt")
    actual = matched if final else attempt["failed_report"]
    require(actual["seed_unchanged"] and actual["passed"] == final, "Incorrect outcome")
    require(actual["seed_sha256"] == matched["seed_sha256"], "Other retry input")
    require(actual["driver_sha256"] == file_sha(HERE / "cold.py"), "Wrong driver")
    for key in ("seed_sha256", "driver_sha256", "wall_s", "cpu_s", "VmHWM", "io"):
        require(attempt[key] == actual[key], f"Changed attempt {key}")
    require(
        attempt["source_revision_sha"] == matched["commit"] == actual["commit"],
        "Wrong commit",
    )
    require(attempt["timeout_s"] == 120, "Changed timeout")
    require(actual["stages"]["stale_revision"]["status"] == 409, "Lost stale rejection")
    if not final:
        require(attempt["complete_asgi_header_s"] > 120, "Different failure")
        require(attempt["error"] == "TimeoutError: timed out", "Wrong error")


def continuation_attempts(matched):
    record = evidence("cold-process-attempts.json")
    require(not record["accepted_for_paired_comparison"], "Unexpected acceptance")
    attempts = record["attempts"]
    require(all(r["arm"] in {"a2", "b2"} for r in attempts), "Unknown seed")
    for arm in ("a2", "b2"):
        series = [r for r in attempts if r["arm"] == arm]
        require(len(series) >= 2, "Lost failed invocation")
        for i, row in enumerate(series, 1):
            check_continuation_attempt(row, matched["runs"][arm], i, i == len(series))
    require(
        attempts[0]["failed_report"] == evidence("cold-timeout.json")["report"],
        "Missing B2 attempt",
    )


def profile(name, run, rows, pair):
    node, fixed, sampled = summarize.CASES[name]
    require(
        run["node"] == node and run["passed"] and run["pytest_exit"] == 0,
        "Missing test",
    )
    require((run["fixed_ids"], run["sampling"]) == (fixed, sampled), "Wrong mode")
    require(
        run["metadata"] == dict(pair["environment"], commit=BASE),
        "Different environment",
    )
    timed = dict(run, node_seconds={node: sum(run["phases"].values())})
    closure_compare.verify_events(timed, [node])
    computed = summarize.aggregate(rows)
    require(computed == {key: run[key] for key in computed}, "Changed HTTP aggregation")
    if name == "fifa-sample":
        require(
            compare.signatures({"requests": rows}) == pair["requests"],
            "Different sample",
        )
        require(run["tables"] == pair["tables"], "Sample history changed")


def profiles(pair, expected):
    document = evidence("profiles.json")
    reports = document["reports"]
    pair = explain_saves.sample_reference(pair, document["sample_save_replay"])
    require(list(reports) == list(summarize.CASES), "Lost a sampled case")
    rows = records("requests.jsonl")
    require(len(rows) == expected["rows"], "Changed HTTP count")
    indexed = iter(rows)
    for name, run in reports.items():
        require(digest(run) == expected["reports"][name], f"Changed {name}")
        group = []
        for index in range(sum(run["http_outcomes"].values())):
            event = next(indexed)
            require(
                event.pop("case") == name and event.pop("index") == index, "Wrong order"
            )
            group.append(event)
        profile(name, run, group, pair)
    require(next(indexed, None) is None, "Unexpected request")


def check_history_clocks(label, row, evidence, proofs):
    times = row["created_at"]
    intervals = row["utc_bounds"]
    require(len(times) == len(intervals) == 12, "Incomplete clock observation")
    ranges = []
    for value, (first, last) in zip(times, intervals, strict=True):
        low, at, high = map(datetime.fromisoformat, (first, value, last))
        require(low <= at <= high, "Clock outside measured interval")
        ranges.append(int((high - low).total_seconds()) + 1)
    for save in evidence["saves"]:
        index = [i for i, _ in history_clocks.ORDERED].index(save["index"])
        seen = save["observations"][label]["unique_match"]["/saved_revision/created_at"]
        require(times[index] == seen, "History timestamp differs from Save")
    if label in proofs:
        require(row["source"] == "direct_sql", "Missing SQL provenance")
        captured = proofs[label]["history_clocks"]
        require(times == [item["created_at"] for item in captured], "SQL times differ")
        expected = 0
    else:
        require(row["source"] == "inferred", "Wrong inference provenance")
        expected = prod(ranges[i] for i in history_clocks.MISSING)
    require(
        row["inferred_four_clock_combinations_examined"] == expected,
        "Wrong clock count",
    )


def history(pair):
    report = evidence("history-clocks.json")
    require(
        report["driver_sha256"] == file_sha(HERE / "history_clocks.py"),
        "Wrong history driver",
    )
    require(not report["accepted_for_paired_comparison"], "Unexpected acceptance")
    require(report["owner"] == "a2" and report["response_index"] == 55, "Wrong owner")
    require(
        report["seed_sha256"] == pair["runs"]["a2"]["seed_sha256"], "Wrong history seed"
    )
    require(
        report["source_request_indices"] == [i for i, _ in history_clocks.ORDERED],
        "Changed clock sources",
    )
    require(
        report["additional_indices"] == list(history_clocks.ADDITIONAL),
        "Changed inferred indices",
    )
    require(
        set(report["rejected"]) == {"timestamp", "page", "head", "summary"},
        "Missing history control",
    )
    require(
        tuple(report["runs"]) == (*compare.ARMS, "sample"), "Lost clock observation"
    )
    sample = evidence("profiles.json")["sample_save_replay"]
    captures = {
        name: row["responses_in_order"][55] for name, row in pair["runs"].items()
    }
    rows = [r for r in records("requests.jsonl") if r["case"] == "fifa-sample"]
    captures["sample"] = compare.calls({"requests": rows})[55]
    for arm, row in report["runs"].items():
        for key in ("bytes", "wire_sha256", "saved_rows_sha256"):
            require(row[key] == captures[arm][key], f"{arm}: history {key} changed")
        require(
            row["stable_history_sha256"] == pair["requests"][55]["response_sha256"],
            "History fields differ",
        )
        check_history_clocks(arm, row, sample, pair["immutable_save_replays"])


def check():
    index = evidence("verification.json")
    require(artifacts(HERE) == index["files_sha256"], "File set or checksum differs")
    require(
        slot_inputs(evidence("actions.json")) == index["w52_setup"], "W52 setup changed"
    )
    require(compare.module_audit(BASE, CANDIDATE) == index["module"], "Module changed")
    source_checks.review(HERE)
    closures(index["closure_layouts"])
    pair = aligned(index["aligned_diagnostics"])
    cold(pair, index["cold"])
    profiles(pair, index["profile_evidence"])
    history(pair)
    print(
        "Verified files, source, both layouts, rejected trial observations, cold controls and HTTP summaries"
    )


if __name__ == "__main__":
    check()
