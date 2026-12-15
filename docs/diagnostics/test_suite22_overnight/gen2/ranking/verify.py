"""Recount archived checks. This utility grants no test or release credit."""
from __future__ import annotations

import gzip
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEASURED = "0f21148fcaa67be2e121b5e1f47c695d38ed09bb"
EARLIER = "72c4602a4be85dae75602747ee0a2aecc2955d00"


def packed(name):
    return json.loads(gzip.decompress((HERE / name).read_bytes()))


def check_pair(row):
    arm, other = row["ranking_chain"]
    assert arm == other
    assert arm["republished_week6"] == arm["week6"]
    assert len({arm["week5"], arm["week6"], arm["rollover"]}) == 3
    assert row["saved_v2_revisions"] == 22
    assert row["replay"]["revisions"] == 9
    assert row["replay"]["steps"] == 8


def check_run(runs, pin):
    current = runs["measurements"][pin]
    for record in current.values():
        assert record["sha"] == pin
        assert record["returncode"] == 0
    check_pair(current["pair"]["observations"])
    check_pair(current["trace"]["observations"])
    groups = [current[name] for name in ("pair", "directory", "admin")]
    assert runs["summary"][pin] == {
        "wall_s": round(sum(item["wall_s"] for item in groups), 3),
        "cpu_s": round(sum(item["user_s"] + item["sys_s"] for item in groups), 3),
        "peak_kib": max(item["peak_kib"] for item in groups),
    }


def check_cases(cases, documents):
    assert len({(row["source"], row["case"], row.get("role")) for row in cases}) == len(cases)
    assert all(row["source"] in documents for row in cases)
    assert all((row["case"] == "healthy") == (row["extended"] == "accepted") for row in cases)
    assert Counter((row["earlier"], row["extended"]) for row in cases) == {
        ("accepted", "accepted"): 10,
        ("rejected", "rejected"): 13,
        ("accepted", "rejected"): 91,
    }


def check_responses(proof):
    assert proof["earlier"] == EARLIER
    assert Counter(entry["status"] for entry in proof["http"]) == {200: 81, 201: 43, 409: 23}
    documents = {row["name"] for row in proof["manifest"]}
    assert len(documents) == len(proof["manifest"]) == 27
    check_cases(proof["rows"], documents)


def check_paths():
    selection = packed("selection.json.gz")
    paths = selection["patterns"]
    rows = selection["rows"]
    assert len(rows) == len({row["sha"] for row in rows}) == 118
    assert sum(bool(row["baseline_matches"]) for row in rows) == 11
    assert sum(bool(row["paired_matches"]) for row in rows) == 34
    assert all(set(row["baseline_matches"]) <= set(row["paired_matches"]) for row in rows)
    assert set(paths["base"]) <= set(paths["earlier"])
    assert set(paths["current"]) == set(paths["earlier"]) | {"tests/api/gen2_season_ranking.py"}


def check_encodings(probes):
    assert len(probes) == 6
    for probe in probes:
        for name in ("ranking", "sport"):
            raw = json.dumps(probe["value"], ensure_ascii=name == "ranking", sort_keys=True, separators=(",", ":"))
            assert sha256(raw.encode()).hexdigest() == probe[name]


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    runs = json.loads((HERE / "runs.json").read_bytes())
    assert runs["measured"] == MEASURED and runs["earlier"] == EARLIER
    observations = packed("observations.json.gz")
    assert len(observations) == 2 and MEASURED in observations
    for pin, proof in observations.items():
        assert pin == proof["pin"]
        check_run(runs, pin)
        check_responses(proof)
    check_encodings(runs["encoding_probes"])
    check_paths()
    print("Both paired observations and all 118 trigger records reconcile.")


if __name__ == "__main__":
    main()
