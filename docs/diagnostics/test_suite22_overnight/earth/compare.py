"""Audit the fixed-input FIFA pair and keep stage timings, including individual calls."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path
from statistics import mean

from closure_compare import verify_events
from measure import FIFA

from scripts.profile_native_week_ab import (
    digest,
    exact_commit,
    file_sha,
    git,
    require,
    write,
)

ARMS = ("a1", "b1", "b2", "a2")
IDENTITY = (
    "method",
    "path",
    "status",
    "request_sha256",
    "identity_sha256",
    "response_sha256",
    "bytes",
)


def original_assertions(sha):
    path = FIFA.split("::")[0]
    module = ast.parse(git("show", f"{sha}:{path}"))
    return {
        fn.name: [ast.dump(x) for x in ast.walk(fn) if isinstance(x, ast.Assert)]
        for fn in module.body
        if isinstance(fn, ast.FunctionDef)
    }


def final_reads(function):
    reads, releases = {}, {}
    for node in ast.walk(function):
        if not isinstance(node, ast.Name):
            continue
        if isinstance(node.ctx, ast.Load):
            reads[node.id] = max(reads.get(node.id, 0), node.lineno)
        elif isinstance(node.ctx, ast.Del):
            releases[node.id] = node.lineno
    for name, line in releases.items():
        require(reads.get(name, 0) < line, f"{name}: still in use at release")


def restore_package(helper):
    final_reads(helper)
    require(ast.unparse(helper.returns) == "str", "Changed helper signature")
    helper.returns = ast.parse("tuple[dict, str]", mode="eval").body
    expected = ast.parse(
        "draft_version = applied['draft_version']\n"
        "del applied, preview\n"
        "return _save_package_draft(server, run_id, branch_id, draft_version)"
    )
    require(
        list(map(ast.dump, helper.body[-3:])) == list(map(ast.dump, expected.body)),
        "Unexpected package Save",
    )
    helper.body[-3:] = ast.parse(
        "revision = _save_package_draft(server, run_id, branch_id, applied['draft_version'])\n"
        "return applied, revision"
    ).body


def restore_world_identity(first):
    moved = ast.parse("source_world_fingerprint = countries['fingerprint']").body[0]
    observed = [n for n in first.body if ast.dump(n) == ast.dump(moved)]
    require(len(observed) == 1, "Missing world identity")
    first.body.remove(observed[0])
    first.body.append(moved)


def restore_binding(statement):
    if not isinstance(statement, ast.Assign):
        return
    if not isinstance(statement.value, ast.Call):
        return
    if ast.unparse(statement.value.func) == "_apply_source_package":
        require(
            ast.unparse(statement) == "revision = " + ast.unparse(statement.value),
            "Unexpected revision binding",
        )
        statement.targets = ast.parse("_, revision = package").body[0].targets


def restore_test(test):
    final_reads(test)
    first, reopened = [n for n in test.body if isinstance(n, ast.With)]
    restore_world_identity(first)
    released = []
    for block in (first, reopened):
        for statement in block.body[:]:
            if isinstance(statement, ast.Delete):
                released.append(ast.unparse(statement))
                block.body.remove(statement)
            else:
                restore_binding(statement)
    require(
        released
        == [
            "del countries",
            "del replay_pool, pool_preview",
            "del world_preview",
            "del reopened_countries",
        ],
        "Unexpected release",
    )


def restored_module_sha(before, after):
    """Undo only the proposed lifetime changes and require the complete original AST."""
    original, trial = ast.parse(before), ast.parse(after)
    functions = {f.name: f for f in trial.body if isinstance(f, ast.FunctionDef)}
    restore_package(functions["_apply_source_package"])
    restore_test(functions["_verify_earth_post_transition_fork"])
    require(ast.dump(original) == ast.dump(trial), "Unexpected change to test module")
    return digest(ast.dump(original))


def calls(run):
    result = []
    for req in run["requests"]:
        if req["status"] is None:
            require(req["path"] == "/health", "No response outside startup")
            continue
        require(
            req["status"] in (200, 201)
            and all(req.get(k) for k in ("method", "path", "request_sha256")),
            "Missing or unsuccessful HTTP exchange",
        )
        result.append(req)
    require(
        sum(req["path"] == "/health" for req in result) == 2,
        "Expected two server startups",
    )
    require(len(result) == 57, "Unexpected number of HTTP responses")
    return result


def signatures(run):
    return [{k: r[k] for k in IDENTITY if k in r} for r in calls(run)]


def metrics(row):
    return {k: row[k] for k in ("wall_s", "cpu_s", "VmRSS", "VmHWM", "io")}


def stage_sequence(run):
    return [(x["name"], x.get("week")) for x in run["stages"]]


def load_reports(directory):
    results = {}
    for arm in ARMS:
        path = directory / f"fifa-{arm}" / "report.json"
        require(not path.is_symlink() and path.is_file(), f"{arm}: missing report")
        results[arm] = json.loads(path.read_text(encoding="utf-8"))
    return results


def module_audit(baseline, candidate):
    path = FIFA.split("::")[0]
    require(
        git("diff", "--name-only", baseline, candidate) == path,
        "Unexpected files changed",
    )
    module_sha = restored_module_sha(
        git("show", f"{baseline}:{path}"), git("show", f"{candidate}:{path}")
    )
    asserts = original_assertions(baseline)
    require(asserts == original_assertions(candidate), "Assertion changed")
    return {
        "unchanged_asserts_by_function": {k: len(v) for k, v in asserts.items()},
        "assert_ast_sha256": digest(asserts),
        "restored_module_ast_sha256": module_sha,
    }


def validate_source(metadata, pin):
    for folder in ("src", "config"):
        key = "source_tree" if folder == "src" else "config_tree"
        require(
            metadata[key] == git("rev-parse", f"{pin}:{folder}"), f"Changed {folder}"
        )
    lock = subprocess.check_output(
        ["git", "show", f"{pin}:.github/requirements/fast-ci-linux.lock.txt"]
    )
    require(metadata["lock_sha256"] == hashlib.sha256(lock).hexdigest(), "Changed lock")
    for key, name in (
        ("driver", "measure.py"),
        ("observer", "observe.py"),
        ("workspace_driver", "aligned.py"),
        ("response_driver", "response_bodies.py"),
        ("process_clock", "process_window.py"),
    ):
        require(
            metadata[f"{key}_sha256"] == file_sha(Path(__file__).with_name(name)),
            f"Changed {name}",
        )
    require(metadata["new_run_storage"] == "v1", "Wrong persistence mode")
    require(metadata["pythonhashseed"] == "0", "Wrong hash seed")


def reference(ref, baseline, candidate):
    validate_source(ref["metadata"], baseline)
    weeks = [w for _, w in stage_sequence(ref) if w is not None]
    require(weeks == [1, 2], "Missing independent continuation")
    require(ref["sqlite"]["revisions"] == 12, "Expected 12 revisions")
    return {
        "baseline": baseline,
        "candidate": candidate,
        "node": FIFA,
        "environment": {k: v for k, v in ref["metadata"].items() if k != "commit"},
        **module_audit(baseline, candidate),
        "calendar_input": ref["calendar_input"],
        "requests": signatures(ref),
        "tables": ref["tables"],
        "saved_kinds": ref["saved_kinds"],
        "runs": {},
    }


def check_bodies(run):
    results = []
    for row in calls(run):
        require(row["bytes"] > 0 and len(row["response_sha256"]) == 64, "Missing body")
        if row["path"].endswith("/saved-revisions"):
            require(row["saved_count"] == 12, "History count mismatch")
            require(len(row["saved_rows_sha256"]) == 64, "Missing history proof")
        else:
            require(row["wire_sha256"] == row["response_sha256"], "Changed raw body")
        results.append(
            {
                k: row[k]
                for k in (
                    "wire_sha256",
                    "bytes",
                    "hash_cpu_ns",
                    "saved_rows_sha256",
                    "saved_count",
                )
                if k in row
            }
        )
    require(sum("saved_count" in r for r in results) == 1, "Missing target history")
    return results


def verify_process(run, arm, pin, report):
    require(run["passed"] and run["pytest_exit"] == 0, f"{arm}: failed test")
    require(run["node"] == FIFA, f"{arm}: unexpected test")
    require(run["fixed_ids"] and not run["sampling"], f"{arm}: wrong mode")
    require(
        run["test_blob"] == git("rev-parse", f"{pin}:{FIFA.split('::')[0]}"),
        "Wrong module",
    )
    require(
        bool(run.get("seed_sha256")) == arm.endswith("2"),
        "Missing or unexpected backup",
    )
    require(
        run["metadata"] == dict(report["environment"], commit=pin),
        f"{arm}: different environment",
    )
    require(
        run["process_through_pytest"]["wall_s"] >= run["wall_s"],
        "Invalid process clock",
    )
    telemetry = run["telemetry"]
    verify_events(dict(run, node_seconds={FIFA: sum(run["phases"].values())}), [FIFA])
    require(
        telemetry["pytest"] == run["metadata"]["dependencies"]["pytest"],
        "Wrong pytest version",
    )
    require(telemetry["nodes"] == [FIFA], f"{arm}: wrong telemetry owner")
    require(telemetry["phase_seconds"] == run["phases"], "Different pytest timers")
    require(
        telemetry["selected_cases"] == telemetry["torn_down_cases"] == 1, "Missing case"
    )
    require(
        telemetry["phase_outcomes"]
        == {"setup:passed": 1, "call:passed": 1, "teardown:passed": 1},
        f"{arm}: incomplete pytest phases",
    )


def verify_facts(run, arm, ref, report):
    require(
        run["calendar_input"] == report["calendar_input"],
        f"{arm}: changed calendar input",
    )
    require(
        stage_sequence(run) == stage_sequence(ref), f"{arm}: changed helper sequence"
    )
    require(signatures(run) == report["requests"], f"{arm}: changed HTTP exchange")
    require(
        run["tables"] == report["tables"]
        and run["saved_kinds"] == report["saved_kinds"],
        f"{arm}: changed SQLite evidence",
    )
    require(run["sqlite"]["revisions"] == 12, f"{arm}: changed Saved count")
    require(
        run["sqlite"]["stored_payload_column_bytes"]
        == ref["sqlite"]["stored_payload_column_bytes"],
        f"{arm}: changed Saved history size",
    )


def repeated_reads(run):
    rows = calls(run)
    # The last two pairs are additional diagnostics. Preserve both real
    # Position reads even if they return identical bytes in this series.
    pairs = {
        "generation_replay": (10, 11),
        "source_transition_replay": (29, 30),
        "fork_transition_replay": (49, 50),
        "source_after_target": (38, 56),
        "source_before_restart": (34, 38),
        "target_before_advance": (40, 41),
    }
    results = {}
    for label, (i, j) in pairs.items():
        a, b = rows[i], rows[j]
        require(
            a["request_sha256"] == b["request_sha256"], f"{label}: different request"
        )
        results[label] = {
            "response_indices": [i, j],
            "matching_response_bytes": a["wire_sha256"] == b["wire_sha256"],
        }
    return results


def run_summary(run):
    return {
        "sha": run["metadata"]["commit"],
        "test_blob": run["test_blob"],
        "report_sha256": digest(run),
        "exchange_sha256": digest(signatures(run)),
        "tables_sha256": digest(run["tables"]),
        "calendar_input_sha256": digest(run["calendar_input"]),
        "seed_sha256": run.get("seed_sha256"),
        **metrics(run),
        "pytest_passed": 1,
        "phases": run["phases"],
        "process_through_pytest": run["process_through_pytest"],
        "telemetry": run["telemetry"],
        "sqlite": run["sqlite"],
        "startup_retries": sum(r["status"] is None for r in run["requests"]),
        "startup_retry_indexes": [
            i for i, req in enumerate(run["requests"]) if req["status"] is None
        ],
        "stages": run["stages"],
        "requests_in_order": [metrics(x) for x in calls(run)],
        "responses_in_order": check_bodies(run),
        "repeated_reads": repeated_reads(run),
    }


def mean_effect(results, metric):
    left, right = (mean(results[f"{side}{i}"][metric] for i in [1, 2]) for side in "ab")
    return {
        "before": left,
        "after": right,
        "saved": left - right,
        "percent_saved": (left - right) * 100 / left,
    }


def compare(directory, baseline, candidate):
    results = load_reports(directory)
    ref = results["a1"]
    report = reference(ref, baseline, candidate)
    for arm, run in results.items():
        pin = baseline if arm.startswith("a") else candidate
        verify_process(run, arm, pin, report)
        verify_facts(run, arm, ref, report)
        report["runs"][arm] = run_summary(run)
    report["means"] = {m: mean_effect(results, m) for m in ("wall_s", "cpu_s", "VmHWM")}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=exact_commit)
    parser.add_argument("candidate", type=exact_commit)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, compare(args.directory, args.baseline, args.candidate))
