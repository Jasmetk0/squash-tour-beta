"""Compare last-use release against a matched W09 Save control."""

import argparse
import ast
import json
import os
from pathlib import Path
import sqlite3
import time

ENGINE_HEAD = "e4d0953b59bb2a8d19906e874213ee92049189df"
SNAPSHOT_SHA = "917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977"
LOCALS = (
    "payload", "component", "state", "old_payload", "base_payload",
    "base_content", "previous_checkpoint", "signed_parent_checkpoint",
)
MARKER = "                    # The coupled sporting/Tour sources above have already\n"


def patch(path, variant):
    source = path.read_text(encoding="utf-8")
    functions = [
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef)
        and node.name == "save_viewer_branch_selection_atomically"
    ]
    assert len(functions) == 1 and source.count(MARKER) == 1
    function = functions[0]
    line = source[:source.index(MARKER)].count("\n") + 1
    assert function.lineno < line < function.end_lineno
    assert any(
        "verified_native_save_receipt.payload != payload" in row
        for row in source.splitlines()[line - 30:line]
    )
    remaining = {
        node.id for node in ast.walk(function)
        if isinstance(node, ast.Name) and node.lineno >= line and node.id in LOCALS
    }
    assert not remaining, remaining

    candidate = "                        del " + ", ".join(LOCALS) + "\n"
    probes = (
        "                    if global_append_before is not None:\n"
        "                        from compare_w09_save_lifetime import record_boundary\n"
        '                        record_boundary("before")\n'
        + (candidate if variant == "B" else "")
        + '                        record_boundary("after")\n'
    )
    changed = source.replace(MARKER, probes + MARKER)
    compile(changed, str(path), "exec")
    path.write_text(changed, encoding="utf-8")


def record_boundary(label):
    from process_measurement import memory_kib

    memory = memory_kib()
    for row in Path("/proc/self/smaps_rollup").read_text().splitlines():
        field, _, value = row.partition(":")
        if field in ("Pss", "Anonymous"):
            memory[field] = int(value.split()[0])
    print("SAVE_BOUNDARY " + json.dumps({
        "label": label,
        "pid": os.getpid(),
        "monotonic_ns": time.monotonic_ns(),
        "memory": memory,
    }), flush=True)


def read_events(path, prefix):
    return [
        json.loads(line.removeprefix(prefix))
        for line in path.read_text().splitlines()
        if line.startswith(prefix)
    ]


def inspect_trial(directory, variant):
    from diagnose_tour_inspect_origin_ab import digest

    report = json.loads((directory / f"{variant}-result.json").read_text())
    assert report["repository_head"] == ENGINE_HEAD and report["src_dirty"]
    assert report["scenario"] == "states" and report["mode"] == "timing"
    assert report["snapshot"]["sha256"] == SNAPSHOT_SHA
    assert report["states"]["command"] == "create-edition"
    assert report["restart_view_equal"]
    requests = report["requests"]
    assert len(requests) == 10 and requests[-1]["process"] == "restart-child"
    assert all(200 <= row["status"] < 300 and not row["over_120s"] for row in requests)
    save, = [row for row in requests if row["kind"] == "POST save"]
    receipt = save["save_receipt"]
    for field in ("audit_event", "saved_revision"):
        timestamp = receipt[field].pop("created_at")
        assert isinstance(timestamp, str) and timestamp
    evidence = {key: report[key] for key in ("snapshot", "history", "exact_saved_tables", "final_view_digest", "states")}
    database = Path(os.environ["RUNNER_TEMP"]) / f"w09-save-{variant}" / "run.db"
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        evidence["working_draft"] = digest(db.execute(
            "SELECT draft_id, run_id, branch_id, base_revision_id, status, change_count, "
            "draft_version, draft_schema_version, changes_json "
            "FROM branch_working_drafts ORDER BY draft_id"
        ).fetchall())
        evidence["branch"] = digest(db.execute("SELECT * FROM run_branches ORDER BY branch_id").fetchall())
    evidence["http"] = [
        (row["kind"], row["label"], row["status"],
         digest(receipt) if row is save else row["complete_json_sha256"])
        for row in requests
    ]

    path = directory / f"{variant}.log"
    begin, = [row for row in read_events(path, "MEMORY_BEGIN ") if row["kind"] == "POST save"]
    end, = [row for row in read_events(path, "MEMORY_END ") if row["kind"] == "POST save"]
    before, after = read_events(path, "SAVE_BOUNDARY ")
    assert (before["label"], after["label"]) == ("before", "after")
    assert begin["pid"] == before["pid"] == after["pid"] == end["pid"]
    assert begin["monotonic_ns"] < before["monotonic_ns"] < after["monotonic_ns"] < end["monotonic_ns"]
    samples = [json.loads(row) for row in (directory / f"{variant}-samples.jsonl").read_text().splitlines()]
    assert not any("guard" in row for row in samples)
    pid = str(begin["pid"])
    during = [
        row["processes"][pid] for row in samples
        if begin["monotonic_ns"] <= row["monotonic_ns"] <= end["monotonic_ns"] and pid in row["processes"]
    ]
    assert len(during) > 10
    metrics = {
        "save_wall_s": save["wall"],
        "save_cpu_s": save["process_cpu"],
        "save_sample_count": len(during),
        "save_sampled_peak_rss_kib": max(row["VmRSS"] for row in during),
        "save_sampled_peak_anon_kib": max(row["RssAnon"] for row in during),
        "save_sampled_peak_rss_after_boundary_kib": max(
            row["processes"][pid]["VmRSS"] for row in samples
            if after["monotonic_ns"] <= row["monotonic_ns"] <= end["monotonic_ns"] and pid in row["processes"]
        ),
        "save_request_start": begin["memory"],
        "save_boundary_before": before["memory"],
        "save_boundary_after": after["memory"],
        "save_request_return": end["after_return"],
    }
    return evidence, metrics


def compare(directory):
    control, control_metrics = inspect_trial(directory, "A")
    candidate, candidate_metrics = inspect_trial(directory, "B")
    different = [key for key, value in control.items() if value != candidate[key]]
    assert not different, different
    comparison = {
        "same_http_and_persisted_history": True,
        "requests_per_arm": len(control["http"]),
        "saved_counts": {key: row["count"] for key, row in control["exact_saved_tables"].items()},
        "A": control_metrics,
        "B": candidate_metrics,
    }
    (directory / "comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
    print("W09_SAVE_AB " + json.dumps(comparison), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    patch_command = subcommands.add_parser("patch")
    patch_command.add_argument("path", type=Path)
    patch_command.add_argument("variant", choices=("A", "B"))
    compare_command = subcommands.add_parser("compare")
    compare_command.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "patch":
        patch(args.path, args.variant)
    else:
        compare(args.directory)
