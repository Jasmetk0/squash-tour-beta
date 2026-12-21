"""Verify and summarize four independent bench_gen2_admin_projection runs in ABBA order."""

import argparse
import json
import re
from pathlib import Path
from statistics import mean, median

ORDER = ("A1", "B1", "B2", "A2")
TOTALS = {
    "ready": ("open", "first"),
    "with_imports": ("imports", "open", "first"),
    "command": ("preview", "execute", "draft", "save", "saved"),
    "cold_saved": ("restart", "reopened"),
    "recovery": ("review", "restore", "restored"),
}


def distribution(values):
    return [mean(values), median(values), min(values), max(values)]


def _check_responses(leg, responses, phases):
    if set(responses) != phases - {"imports", "open", "restart"}:
        raise ValueError(f"{leg} is missing response evidence")
    created = {"execute", "save", "restore"}
    for phase, row in responses.items():
        expected = 409 if phase == "stale" else 201 if phase in created else 200
        if (
            not isinstance(row, list)
            or len(row) != 4
            or row[0] != expected
            or type(row[1]) is not int
            or row[1] <= 0
            or any(
                not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
                for digest in row[2:]
            )
        ):
            raise ValueError(f"{leg} has invalid HTTP evidence for {phase}")
    if responses.get("first") != responses.get("repeat") or responses.get(
        "restored"
    ) != responses.get("restored_repeat"):
        raise ValueError(f"{leg} has unstable repeated HTTP responses")


def compare(reports):
    """Compare exact responses and state first. Keep profile samples out of latency results."""
    legs = dict(zip(ORDER, reports, strict=True))
    if any("timeout" in leg for leg in legs.values()):
        raise ValueError("Incomplete HTTP measurement")
    reference = legs["A1"]
    phases = set(reference["samples"])
    if reference.get("restore_only", False):
        required = {"imports", "open", "restored_repeat", *TOTALS["recovery"]}
    else:
        required = {"imports", "open", "first", "repeat"}
        if phases != required:
            required.update(("history", "stale", *TOTALS["command"]))
            if phases != required:
                required.update(
                    ("restored_repeat", *TOTALS["cold_saved"], *TOTALS["recovery"])
                )
    if phases != required:
        raise ValueError("Incomplete HTTP sequence")
    for leg, report in legs.items():
        if report["mode"] != "time" or set(report["samples"]) != phases:
            raise ValueError(f"{leg} does not cover the same unprofiled phases")
        if report.get("restore_only", False) != reference.get("restore_only", False):
            raise ValueError(f"{leg} uses a different Restore sequence")
        if report.get("direct_preview", False) != reference.get(
            "direct_preview", False
        ):
            raise ValueError(f"{leg} uses a different command sequence")
        if report["identity"] != reference["identity"]:
            raise ValueError(f"{leg} differs in input, response or Saved identity")
        _check_responses(leg, report["identity"]["responses"], phases)
    groups = {name: (name,) for name in sorted(phases)}
    groups.update({key: value for key, value in TOTALS.items() if set(value) <= phases})

    def times(names, field):
        return {
            arm: distribution(
                [
                    sum(legs[arm + i]["samples"][name][field] for name in names)
                    for i in "12"
                ]
            )
            for arm in "AB"
        }

    bootstrap = {}
    if any("bootstrap_wall" in leg for leg in legs.values()):
        bootstrap = {
            "bootstrap_wall": {key: leg["bootstrap_wall"] for key, leg in legs.items()}
        }
    return {
        **bootstrap,
        "restore_only": reference.get("restore_only", False),
        "direct_preview": reference.get("direct_preview", False),
        "identity": reference["identity"],
        "legs": {
            leg: {
                key: row[key]
                for key in ("samples", "disk_bytes", "children")
                if key in row
            }
            for leg, row in legs.items()
        },
        "seconds_mean_median_min_max": {
            name: {field: times(names, field) for field in ("wall", "cpu")}
            for name, names in groups.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs=4, help="A1 B1 B2 A2")
    args = parser.parse_args()
    print(
        json.dumps(
            compare([json.loads(path.read_bytes()) for path in args.reports]),
            sort_keys=True,
        )
    )
