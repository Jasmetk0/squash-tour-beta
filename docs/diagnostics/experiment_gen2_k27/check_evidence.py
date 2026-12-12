"""EXPERIMENT — DO NOT MERGE. Cross-check the published K-27 logs, without SQLite or simulator dependencies.

Run with plain Python 3.11+ in the draft checkout. This verifies consistency
of the observations. It cannot prove a new simulation or replace K-20.
"""
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import fmean

from report import LOGICAL, read

DATA = Path(__file__).resolve().parent
A = "02d8173b95afd7415e0ea51ad31add79e69d1a00"
B = "751d6b126106bd23803a3c84d018922ee24b538e"
C = "7df9b3e8a14a587eac36126d11161f1fecb26ab6"


def records(name):
    path = DATA / name
    with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as stream:
        return [json.loads(line) for line in stream]


def matched_growth(setup, log):
    """Post-hoc check for a change in RSS caused by the age of a restarted Python process."""
    first, last = (12, 38) if setup["population"] == 256 else (12, 44)
    result = []
    for trial in ("1A", "2B", "3B", "4A"):
        weeks = {r["start"][1]: r for r in log if r["trial"] == trial
                 and r["op"] == "week" and r["start"][0] == 0}
        pairs = [(weeks[first + i], weeks[last + i]) for i in range(setup["block"] - 1)]
        for position, pair in enumerate(pairs, 2):
            assert all(r["n"] - r["offset"] == position and r["action"] == "transition" for r in pair)
        assert len({(r["matches"], r["commands"], r["saves"]) for pair in pairs for r in pair}) == 1
        result.append([fmean(b[k] - a[k] for a, b in pairs) / (1024 if k == "VmRSS" else 1)
                       for k in ("VmRSS", "wall", "transition", "life_history")])
    print("  Matched growth, RSS MiB / week s / transition s / history s (ABBA)")
    for trial, row in zip(("1A", "2B", "3B", "4A"), result, strict=True):
        print(f"  {trial}", *(round(y, 4) for y in row))


def benchmark(population):
    name = f"bench{population}.jsonl.gz"
    setup, *log = records(name)
    driver = DATA.parents[2] / "scripts" / "experiment_gen2_k27_bench.py"
    assert setup["pins"] == {"A": A, "B": B} and setup["population"] == population
    assert setup["driver_sha256"] == hashlib.sha256(driver.read_bytes()).hexdigest()
    assert setup["order"] == "ABBA" and setup["sha256"] in (DATA / "prepare.log").read_text()
    stats = {row["trial"]: row for row in read(DATA / name)}
    assert list(stats) == [row["trial"] for row in log if row["op"] == "complete"] == ["1A", "2B", "3B", "4A"]
    a, b = records(f"review-{population}.jsonl")
    assert a["logical_headers"] == b["logical_headers"] and a["history"] == b["history"]
    assert a["window"] == b["stored"]["weeks"] and b["window"] == 1
    for review in (a, b):
        trial = review["trial"]
        last = next(r for r in reversed(log) if r["op"] == "week" and r["trial"] == trial)
        assert review["head_root"] == last["root"] and review["history"]["pairs"] == last["pairs"]
        assert review["history"]["checkpoint"] == {
            "events": last["events"], "fingerprint": last["cp"], "revision_id": last["head"],
        }
        assert review["steps"] == stats[trial]["total_commands"]
        assert review["revisions"] == stats[trial]["total_saves"] + 1
        assert len(review["queries"]) == 2 and all(q["equal"] for qs in review["queries"] for q in qs.values())
    print(f"{population} ABBA, {b['revisions']} headers each, checkpoint {last['cp']}")
    matched_growth(setup, log)
    return last, stats["2B"], setup


def replay(last, stats):
    start, *_, end = records("audit-1040-2B.jsonl")
    assert start["head"] == [last["head"], last["root"]] and end["op"] == "replayed"
    proof = end["result"]
    assert proof["anchor"] == "not-used" and proof["head"] == last["head"]
    assert proof["steps"] == stats["total_commands"] and proof["revisions"] == stats["total_saves"]
    assert end["pool"]["matches"] == stats["total_matches"]
    assert end["pool"]["restarts"] == end["pool"]["parent_fallback"] == 0
    print(f"K-20 from migration, {proof['steps']} steps, {proof['revisions']} revisions")


def short_checks():
    fingerprints = {name: sha for sha, name in
                    (line.split() for line in (DATA / "optin.sha256").read_text().splitlines())}
    raw = gzip.decompress((DATA / "trace-short.jsonl.gz").read_bytes())
    assert all(fingerprints[name + ".jsonl"] == hashlib.sha256(raw).hexdigest() for name in ("A", "B", "C", "off"))
    assert fingerprints["A.l5"] == fingerprints["off.l5"] != fingerprints["B.l5"] == fingerprints["C.l5"]
    for trace in ("short", "long"):
        rows = records(f"trace-{trace}.jsonl.gz")
        counts = Counter(row["op"] for row in rows)
        assert counts["open"] == (2 if trace == "short" else 3) and counts["isolation"] == int(trace == "short")
        assert counts["replay"] == 1 + counts["isolation"]
        assert sum(r.get("action") == "season-transition" for r in rows) == 1
        assert all(r["audit"]["anchor"] == "not-used" for r in rows if r["op"] == "replay")
        print(f"{trace} trace, {counts['step']} commands, {counts['save']} saves, {counts['history']} history checks")
    history = [r for r in rows if r["op"] == "history"]
    assert [r["pairs"] for r in history] == [*range(4, 65), *range(64, 70), *range(69, 74)]
    for n, page in zip((60, 65, 69), records("pages.jsonl"), strict=True):
        assert page["lifecycle.states"] == page["health.states"] == {
            "base": n + 3, "pages": [64] * (n // 64), "tail": n % 64, "segments": n,
        }
        end = next(r for r in history if r["head"] == page["head"])
        assert end["checkpoint"]["fingerprint"] == page["checkpoint"]
    cases = records("matrix.jsonl")
    assert cases[-1] == {"cases": 22, "failures": 0} and len({r["case"] for r in cases[:-1]}) == 22
    for row in cases[:-1]:
        assert row["pass"] and row["setup"] == "ok"
        assert all(row[name].startswith(expected) for name, expected in row["expected"].items())
    saved = {(r["arm"], r["run"]): r for r in records("rollback.jsonl")}
    for arm in ("A", "B"):
        clean = saved[arm, "none"]
        for test in ("save_after_entries", "save_after_entries-reopen"):
            row = saved[arm, test]
            assert row["root"] == clean["root"]
            if test.endswith("-reopen"):
                assert row["rows"] == clean["rows"] and row["error"] is None
            else:
                assert "is missing" in row["error"] and row["rows"]["l5_blobs"] < clean["rows"]["l5_blobs"]
    fixed = saved["C", "save_after_entries"]
    assert fixed["sha"] == C and fixed["error"] is None
    assert all(fixed[key] == saved["B", "none"][key] for key in ("root", "rows"))
    print("L5 matrix 22/22, both failed retries reproduced, opt-in retry recovered")


def followup(runs):
    path, = DATA.glob("after-*.jsonl")
    info, *log = records(path.name)
    prior, stats, setup = runs[info["population"]]
    assert info["pins"] == {"B": B, "C": C} and info["driver_sha256"] == setup["driver_sha256"]
    assert info["settings"] == {**setup["settings"], "G2_K27": "1"}
    assert [r["trial"] for r in log if r["op"] == "complete"] == ["1B", "2C", "3C", "4B"]
    reference = None
    for trial in ("1B", "2C", "3C", "4B"):
        copy, initial, week, closed, restart, final, done = [r for r in log if r["trial"] == trial]
        assert copy["sha256"] == done["sha256"] == info["sha256"] and initial["root"] == prior["root"]
        assert week["start"] == prior["end"] and week["action"] == "transition"
        assert all(r["root"] == week["root"] for r in (closed, restart, final, done))
        assert all(week[k] == restart[k] for k in ("head", "cp", "tour", "window"))
        current = [week[k] for k in (*LOGICAL["week"], "root")] + [final["store_bytes"]]
        if reference is None:
            reference = current
        assert reference == current
    hashes = path.with_suffix(".sha256").read_text().splitlines()
    assert [line.split()[1] for line in hashes] == ["1B.sqlite", "2C.sqlite", "3C.sqlite", "4B.sqlite"]
    assert len({line.split()[0] for line in hashes}) == 1
    review, = records("review-" + path.name)
    assert review["trial"] == "2C" and review["head_root"] == week["root"]
    assert review["steps"] == stats["total_commands"] + week["commands"]
    assert review["revisions"] == stats["total_saves"] + week["saves"] + 1
    assert review["stored"]["weeks"] == week["pairs"] and review["window"] == 1
    assert review["history"]["checkpoint"]["fingerprint"] == week["cp"]
    print(f"BCCB from 2B, common root {week['root']}, file SHA-256 {hashes[0].split()[0]}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Checks require assertions. Run without -O.")
    results = {n: benchmark(n) for n in (256, 1040)}
    replay(*results[1040][:2])
    short_checks()
    followup(results)
