"""Summarize matched local scoped/reference pytest reports without CI attestation."""

import argparse
import json
import math
import re
from pathlib import Path
from statistics import median

_HASH = re.compile(r"[0-9a-f]{64}")
_RUN_ID = re.compile(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}")
_KEYS = ("plan_sha256", "case_sha256", "fixture_sha256", "phase_sha256")
_PHASES = ("setup", "call", "teardown")


def _number(value):
    if type(value) not in (float, int):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def compare(reports):
    arms = {"reference": [], "scoped": []}
    identity = None
    run_ids = set()
    for report in reports:
        if not isinstance(report, dict):
            raise TypeError("Malformed local observation")
        mode = report.get("mode")
        if mode not in ("reference", "scoped") or "partition" not in report or report["partition"] is not None:
            raise ValueError("Expected complete execution arm, not a plan or collection-only partition")
        if type(report.get("schema")) is not int or report["schema"] != 2:
            raise ValueError("Unsupported local report schema; capture a fresh execution pair")
        run_id = report.get("run_id")
        if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
            raise ValueError("Missing or malformed local run identity")
        if run_id in run_ids:
            raise ValueError("Duplicate local run identity; pass each execution only once")
        run_ids.add(run_id)
        hashes = tuple(report.get(key) for key in _KEYS)
        if not all(isinstance(value, str) and _HASH.fullmatch(value) for value in hashes):
            raise ValueError("Missing or malformed report identity")
        selected = report.get("selected")
        phases = report.get("phase_counts")
        if (
            type(selected) is not int or selected < 1
            or not isinstance(phases, dict) or set(phases) != {f"{phase}:passed" for phase in _PHASES}
            or any(type(count) is not int or count != selected for count in phases.values())
        ):
            raise ValueError("Report must contain one passed setup, call and teardown per case")
        this_identity = (*hashes, selected)
        if identity is not None and this_identity != identity:
            raise ValueError("Plan, ordered cases, fixture setup trace or phase outcomes differ")
        identity = this_identity
        elapsed = report.get("pytest_wall_seconds")
        collection = report.get("collection_seconds")
        if not _number(elapsed) or not _number(collection) or not 0 < collection <= elapsed:
            raise ValueError("Malformed pytest timing")
        arms[mode].append((elapsed, collection))
    if not arms["reference"] or len(arms["reference"]) != len(arms["scoped"]):
        raise ValueError("An equal nonzero number of reference and scoped arms is required")
    timing = {
        mode: {
            "arms": len(samples),
            "collection_median_seconds": median(s[1] for s in samples),
            "pytest_wall_median_seconds": median(s[0] for s in samples),
            "post_collection_remainder_median_seconds": median(s[0] - s[1] for s in samples),
        }
        for mode, samples in arms.items()
    }
    return {
        "scope": "local execution comparison, not CI attestation",
        "selected": identity[-1],
        **dict(zip(_KEYS, identity[:-1], strict=True)),
        **timing,
        "observed_wall_ratio": timing["reference"]["pytest_wall_median_seconds"]
        / timing["scoped"]["pytest_wall_median_seconds"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args()
    paths = [path.resolve() for path in args.reports]
    if len(set(paths)) != len(paths):
        parser.error("Pass each independently captured report exactly once")
    try:
        summary = compare(json.loads(path.read_bytes()) for path in paths)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
