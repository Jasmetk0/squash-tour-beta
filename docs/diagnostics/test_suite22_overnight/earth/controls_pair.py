"""Reject inconsistent measurements using disposable copies of the four FIFA reports."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from compare import ARMS, calls, compare

from scripts.profile_native_week_ab import digest, exact_commit, require, write


def change_identity(run):
    matched = next(row for row in calls(run) if "identity_sha256" in row)
    matched["identity_sha256"] = "0" * 64


def reorder(run):
    original = calls(run)
    a, b = run["requests"].index(original[1]), run["requests"].index(original[2])
    run["requests"][a], run["requests"][b] = run["requests"][b], run["requests"][a]


def week(run):
    advance = next(x for x in run["stages"] if x.get("week") == 2)
    advance["week"] = 1


def rejections(path, baseline, candidate, comparator=compare):
    target = path / "fifa-b1/report.json"
    real = target.read_text(encoding="utf-8")
    rejected = {}
    for fault, edit in (
        ("different_body", lambda r: calls(r)[1].update(wire_sha256="a" * 64)),
        ("different_history", lambda r: calls(r)[-2].update(response_sha256="a" * 64)),
        ("missing_teardown_event", lambda r: r["telemetry"]["events"].pop()),
        (
            "forged_call_timing",
            lambda r: r["telemetry"]["events"][-2].update(seconds=0.01),
        ),
        ("earlier_commit", lambda r: r["metadata"].update(commit=baseline)),
        ("wrong_module", lambda r: r.update(test_blob="0" * 40)),
        ("unexpected_backup", lambda r: r.update(seed_sha256="b" * 64)),
        (
            "changed_pytest_duration",
            lambda r: r["telemetry"]["phase_seconds"].update(call=-1),
        ),
        ("different_lock", lambda r: r["metadata"].update(lock_sha256="0" * 64)),
        ("wrong_configuration", lambda r: r["metadata"].update(config_tree="0" * 40)),
        ("unsuccessful_exit", lambda r: r.update(pytest_exit=1)),
        ("lost_response", lambda r: r["requests"].pop()),
        ("reordered_responses", reorder),
        ("wrong_identity", change_identity),
        ("wrong_http_status", lambda r: calls(r)[-1].update(status=409)),
        (
            "different_save_request",
            lambda r: next(x for x in calls(r) if x["path"].endswith("/save")).update(
                request_sha256="0" * 64
            ),
        ),
        ("repeated_first_week", week),
        (
            "different_calendar_path",
            lambda r: r["calendar_input"].update(path_sha256="a" * 64),
        ),
        (
            "different_calendar_bytes",
            lambda r: r["calendar_input"].update(source_file_sha256="f" * 64),
        ),
        (
            "missing_pytest_phase",
            lambda r: r["telemetry"]["phase_outcomes"].pop("setup:passed"),
        ),
        ("wrong_teardown_count", lambda r: r["telemetry"].update(torn_down_cases=0)),
        (
            "changed_saved_history",
            lambda r: r["tables"]["branch_saved_revisions"].update(sha256="0" * 64),
        ),
        (
            "changed_transition_receipts",
            lambda r: r["tables"]["authoritative_week_transition_receipts"].update(
                sha256="0" * 64
            ),
        ),
    ):
        changed = json.loads(real)
        edit(changed)
        target.write_text(json.dumps(changed, allow_nan=False), encoding="utf-8")
        try:
            comparator(path, baseline, candidate)
        except ValueError as exc:
            rejected[fault] = str(exc)
        else:
            raise ValueError(f"{fault} incorrectly accepted")
    target.write_text(real, encoding="utf-8")
    return rejected


def audit(directory, baseline, candidate, output):
    expected = compare(directory, baseline, candidate)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp).resolve()
        for arm in ARMS:
            relative = Path(f"fifa-{arm}") / "report.json"
            (path / relative).parent.mkdir()
            (path / relative).write_bytes((directory / relative).read_bytes())
        rejected = rejections(path, baseline, candidate)
        require(compare(path, baseline, candidate) == expected, "Retry differs")
    require(
        compare(directory, baseline, candidate) == expected, "Source report changed"
    )
    write(
        output,
        {
            "baseline": baseline,
            "candidate": candidate,
            "pair_before_http_grouping_sha256": digest(expected),
            "rejected_report_changes": rejected,
            "positive_retry": True,
            "unchanged_sources": True,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=exact_commit)
    parser.add_argument("candidate", type=exact_commit)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.directory, args.baseline, args.candidate, args.output)
