"""Small diagnostic, never an input to Fast CI acceptance."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from tools.probe_fast_ci_host import capture, validate
from tools.verify_critical_matrix import action_id, decode_record, valid_sha

# Reviewed Linux/amd64 child manifest of Docker Official python:3.11.18-bookworm.
IMAGE = "docker.io/library/python@sha256:6336fe3c7208be86d29f1fda369fd348790ecf7bdc7359f9b1cdb4eea53052a7"
CASES = (
    "tests/domain/test_match_engine_performance_equivalence.py::"
    "test_real_match_is_byte_identical_to_the_pre_change_engine",
    "tests/api/test_saved_v2_digest_reuse_http.py::"
    "test_save_reuses_v2_digests_and_rejects_a_damaged_historical_node",
)
SCHEMA = "fast-ci-runner-pair-diagnostic.v1"
MODES = ("native", "pinned")


def observed_passes(report):
    """Neither pytest success alone nor selected test count proves both ran."""
    root = ElementTree.parse(report).getroot()
    nodes = []
    for case in root.findall(".//testcase"):
        if any(case.find(tag) is not None for tag in ("error", "failure", "skipped")):
            raise ValueError("A required diagnostic case did not pass")
        filename = case.attrib["classname"].replace(".", "/") + ".py"
        nodes.append(f"{filename}::{case.attrib['name']}")
    if sorted(nodes) != sorted(CASES):
        raise ValueError("Missing, duplicated or unexpected diagnostic case")
    return list(CASES)


def check_record(record):
    expected = {"schema", "diagnostic_only", "run", "attempt", "sample", "mode", "oci_image", "passed", "snapshot"}
    if set(record) != expected or record["schema"] != SCHEMA or record["diagnostic_only"] is not True:
        raise ValueError("Expected bounded runner diagnostic evidence")
    action_id(record["run"])
    action_id(record["attempt"])
    if record["sample"] not in ("a", "b") or record["mode"] not in MODES:
        raise ValueError("Invalid sample or runtime mode")
    pinned = record["mode"] == "pinned"
    if record["oci_image"] != (IMAGE if pinned else None) or record["passed"] != list(CASES):
        raise ValueError("Missing pinned runtime or exact behavior proof")
    validate(record["snapshot"], fixed_runtime=pinned)


def sample(mode, label, expected_checkout):
    if (os.environ["RUNNER_ENVIRONMENT"] != "github-hosted"
            or os.environ["ImageOS"] != "ubuntu26"
            or not valid_sha(expected_checkout)):
        raise ValueError("Outside reviewed hosted probe")
    before = capture()
    validate(before, fixed_runtime=mode == "pinned")
    if before["checkout"] != expected_checkout:
        raise ValueError("Unexpected diagnostic checkout")
    with tempfile.TemporaryDirectory(prefix="fast-ci-runner-pair-") as work:
        report = Path(work) / "cases.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--junitxml", str(report), *CASES],
            check=True,
        )
        passed = observed_passes(report)
    if capture() != before:
        raise ValueError("Diagnostic inventory changed while running tests")
    record = {
        "schema": SCHEMA, "diagnostic_only": True, "run": os.environ["GITHUB_RUN_ID"],
        "attempt": os.environ["GITHUB_RUN_ATTEMPT"], "sample": label, "mode": mode,
        "oci_image": IMAGE if mode == "pinned" else None, "passed": passed, "snapshot": before,
    }
    check_record(record)
    return record


def compare(records, *, run, attempt, checkout, modes):
    """Reported agreement is diagnostic only; there is no success-for-CI flag."""
    action_id(run)
    action_id(attempt)
    if not valid_sha(checkout) or modes not in (("native",), MODES):
        raise ValueError("Invalid expected checkout or modes")
    expected = {(mode, label) for mode in modes for label in ("a", "b")}
    by_sample = {}
    for record in records:
        check_record(record)
        key = (record["mode"], record["sample"])
        if key not in expected or key in by_sample:
            raise ValueError("Duplicate or unexpected diagnostic sample")
        snapshot = record["snapshot"]
        if (record["run"], record["attempt"], snapshot["checkout"]) != (run, attempt, checkout):
            raise ValueError("Stale or wrong-run diagnostic sample")
        by_sample[key] = snapshot
    if by_sample.keys() != expected:
        raise ValueError("Missing diagnostic sample")
    result = {}
    for mode in modes:
        a, b = [by_sample[(mode, key)] for key in ("a", "b")]
        if mode == "pinned" and any(by_sample[("native", key)]["image"] != by_sample[(mode, key)]["image"]
                                    for key in ("a", "b")):
            raise ValueError("Fixed runtime did not compare the same hosted image pair")
        changed = sorted(key for key in a if key != "image" and a[key] != b[key])
        status = ("runtime_drift" if changed else "same_image_only" if a["image"] == b["image"]
                  else "bounded_cross_image_agreement")
        result[mode] = {"status": status, "runtime_differences": changed, "images": [a["image"], b["image"]]}
    return {"diagnostic_only": True, "results": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("image")
    one = commands.add_parser("sample")
    one.add_argument("mode", choices=MODES)
    one.add_argument("sample", choices=("a", "b"))
    one.add_argument("checkout")
    one.add_argument("output", type=Path)
    pair = commands.add_parser("compare")
    pair.add_argument("run")
    pair.add_argument("attempt")
    pair.add_argument("checkout")
    pair.add_argument("reports", type=Path, nargs="+")
    pair.add_argument("--with-pinned", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "image":
            print(IMAGE)
            return 0
        if args.command == "sample":
            record = sample(args.mode, args.sample, args.checkout)
            with args.output.open("x", encoding="utf-8") as file:
                file.write(json.dumps(record, sort_keys=True) + "\n")
            return 0
        result = compare(
            [decode_record(path.read_bytes()) for path in args.reports],
            run=args.run, attempt=args.attempt, checkout=args.checkout,
            modes=MODES if args.with_pinned else ("native",),
        )
        print(json.dumps(result, sort_keys=True))
        statuses = {row["status"] for row in result["results"].values()}
        # An inconclusive/changed pair must not masquerade as positive proof.
        return 0 if statuses == {"bounded_cross_image_agreement"} else 1
    except (OSError, KeyError, TypeError, ValueError, ElementTree.ParseError, subprocess.SubprocessError):
        print('{"diagnostic_only": true, "not_comparable": true}')
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
