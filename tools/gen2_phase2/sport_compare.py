"""Compare what was played in two careers of the same seed, ignoring only fingerprints.

    python -m tools.gen2_phase2.sport_compare A.sqlite B.sqlite REVISION

Two careers stored under different closing rules differ in fingerprints: each
Draw records the content root of the revision it was drawn from. Everything
else must be equal: every rally, clock, stamina transition, score, award,
ranking, receipt and player state. Exits with 1 on any other difference.
"""
import argparse
from collections import Counter
from contextlib import closing
import json
import re
import sqlite3
import sys

SEQUENCES = (
    ("calendar_player_sporting_checkpoint", "cp.events"),
    *(("calendar_tour_authority", f"tour.{name}") for name in ("editions", "rankings", "transitions", "receipts")),
    ("player_lifecycle", "lifecycle.states"), ("player_health_state", "health.states"),
)
# A fingerprint, or the random name of a Saved revision.
_DIGEST = re.compile(r"(?:[a-z-]+:)?[0-9a-f]{64}|gen2-saved-[0-9a-f]{32}")


def _head(path, revision):
    from beta_engine.experiment_gen2.l5store import L5Store

    with closing(sqlite3.connect(path)) as db:
        header = json.loads(db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (revision,)).fetchone()[0])
    return header, L5Store(path, run_id=header["run_id"])


def _elements(header, store, component, name):
    from beta_engine.experiment_gen2.runtime_l5 import ClosedSeq

    part = store.get_json(header["components"][component])["seqs"][name]
    data = store.get_json(header["summary"])["closed"][name]
    closed = ClosedSeq(name, data["base"], data["pages"], data["tail"])
    closed.load(store)
    return [*closed.element_digests(store), *part["window"]]


def _differences(a, b, path, digests, others):
    if type(a) is not type(b):
        others[path] += 1
    elif isinstance(a, dict):
        if a.keys() != b.keys():
            others[path + " (members)"] += 1
        for key in a.keys() & b.keys():
            _differences(a[key], b[key], f"{path}.{key}", digests, others)
    elif isinstance(a, list):
        if len(a) != len(b):
            others[path + " (length)"] += 1
        for left, right in zip(a, b):
            _differences(left, right, path, digests, others)
    elif a != b:
        both = isinstance(a, str) and _DIGEST.fullmatch(a) and _DIGEST.fullmatch(b)
        (digests if both else others)[path] += 1


def compare(first, second, revision, second_revision=None):
    """One row for each sequence. ``other_differences`` must stay empty."""
    (left, a), (right, b) = _head(first, revision), _head(second, second_revision or revision)
    with closing(a), closing(b):
        for component, name in SEQUENCES:
            x, y = _elements(left, a, component, name), _elements(right, b, component, name)
            digests, others = Counter(), Counter()
            if len(x) != len(y):
                others["number of elements"] += 1
            matches = 0
            for i, j in zip(x, y):
                if i != j:
                    one, two = a.get_json(i), b.get_json(j)
                    matches += len(one.get("accepted", ()))
                    _differences(one, two, name, digests, others)
            yield {"sequence": name, "elements": len(x), "equal_bytes": sum(i == j for i, j in zip(x, y)),
                   "compared_matches": matches, "different_fingerprints": sum(digests.values()),
                   "other_differences": dict(others)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first")
    parser.add_argument("second")
    parser.add_argument("revision")
    args = parser.parse_args()
    wrong = 0
    for row in compare(args.first, args.second, args.revision):
        wrong += bool(row["other_differences"])
        print(json.dumps(row), flush=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
