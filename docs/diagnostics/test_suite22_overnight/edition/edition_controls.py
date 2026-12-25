"""Inject faults into in-memory copies of completed client records only."""

import argparse
import gzip
import json
from pathlib import Path

from edition_checks import digest, equal, receipts


def exercise(work, label):
    path = work / f"play-{label}.json.gz"
    with gzip.open(path, "rt") as stream:
        rows = json.load(stream)
    initial = receipts("play", rows)["decoded_sha256"]
    rejected = []
    faults = [
        ("source_head", [1, 3, "expected_saved_head"], "stale"),
        ("preview_digest", [2, 3, "expected_preview_fingerprint"], "0" * 64),
        ("confirmation_integer", [2, 3, "explicit_confirmation"], 1),
        ("save_version_boolean", [4, 3, "expected_draft_version"], False),
        ("save_parent", [4, 4, "saved_revision", "parent_revision_id"], "foreign"),
        ("same_count_route", [5, 1], "/save"),
        ("readback_sporting", [5, 4, "sporting_saved"], 1),
        ("readback_revision", [5, 4, "saved_head_revision_id"], "wrong"),
        ("ranking", [-1, 4, "state", "rankings", -1, "rows", 0, "points"], 0),
        ("checkpoint", [-1, 4, "checkpoint_fingerprint"], "0" * 64),
    ]
    for name, route, damage in faults:
        container = rows
        for key in route[:-1]:
            container = container[key]
        leaf = route[-1]
        original = container[leaf]
        assert digest(original) != digest(damage)
        try:
            container[leaf] = damage
            receipts("play", rows)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError("Altered record was accepted: " + name)
        finally:
            container[leaf] = original
    equal(receipts("play", rows)["decoded_sha256"], initial)
    return {"decoded_sha256": initial, "rejected": rejected}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    data = json.loads((args.capture / "capture.json").read_bytes())
    print(
        json.dumps(
            {arm: exercise(args.capture, arm) for arm in data["databases"]}, indent=2
        )
    )
