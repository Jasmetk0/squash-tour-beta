"""Cold and repeated real Admin reads over the untouched W7 after full-history replay."""
from collections import Counter
import json
from pathlib import Path
import time

from beta_engine.domain.run_packages import canonical_hash
from tools.gen2_fax_w2 import request, serve
from tools.gen2_fax_w7 import RUN, BRANCH, sha

ROOT = Path("fax-verification")
DATABASE = ROOT / "seed.db"
EXPECTED = [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 9)]


def minus(row, field):
    return canonical_hash({k: v for k, v in row.items() if k != field})


def inspect_evidence(view):
    evidence = view["edition_evidence"]
    counts = {eid: (len(row["matches"]), len(row["results"])) for eid, row in evidence.items()}
    active = [a["edition"]["edition_id"] for a in view["state"]["editions"]]
    print("W7_MATCH_COUNTS", counts, "active", active, flush=True)
    assert sorted(evidence) == EXPECTED
    assert not set(active).intersection(EXPECTED)
    by_week = {}
    seen = set()
    for eid, row in evidence.items():
        events = row["matches"]
        assert events and len(row["results"]) == len(events) + 1
        for match in events:
            key = (eid, match["match_id"])
            assert key not in seen and match["slot"] is not None, key
            assert match["winner_player_id"] in (match["player_a_id"], match["player_b_id"])
            seen.add(key)
            week = (1, 1, 2, 3, 4, 4, 5, 6)[EXPECTED.index(eid)]
            by_week.setdefault(week, set()).add(match["slot"])
    slots = {week: len(values) for week, values in by_week.items()}
    print("W7_SLOTS", slots, flush=True)
    assert sum(counts[e][0] for e in EXPECTED[2:]) == 258
    assert sum(n for week, n in slots.items() if week > 1) == 38
    rows = [r for p, values in view["contributions"].items() for r in values]
    assert all(r["player_id"] == pid for pid, values in view["contributions"].items() for r in values)
    projected = Counter(minus(r, "stage") for ed in evidence.values() for r in ed["results"])
    assert Counter(minus(r, "status") for r in rows) == projected
    return {"matches_by_edition": counts, "slots_per_week": slots,
            "matches": len(seen), "slots": sum(slots.values()),
            "players_with_results": len(view["contributions"]), "results": len(rows),
            "statuses": dict(Counter(r["status"] for r in rows)),
            "evidence_hash": canonical_hash(evidence), "contributions_hash": canonical_hash(view["contributions"])}


def check(report):
    with serve(DATABASE, RUN, BRANCH) as base:
        url = base + "/calendar-tour"
        start = time.monotonic()
        view = request(url, 200)
        cold = time.monotonic() - start
        start = time.monotonic()
        warm = request(url, 200)
        repeated = time.monotonic() - start
        assert warm == view
        assert view["saved"] and view["saved_head_revision_id"] == report["head"]
        assert view["checkpoint_fingerprint"] == report["facts"]["checkpoint"]
        assert view["tour_fingerprint"] == report["facts"]["tour"]
        assert view["transition_blockers"] == report["facts"]["blocked"]
        result = inspect_evidence(view)
        print("W7_COLD_ADMIN", json.dumps(result), "seconds", cold, repeated, flush=True)
        return result, {"cold_seconds": cold, "repeated_seconds": repeated}


def main():
    report = json.loads((ROOT / "verified.json").read_text())
    assert sha(DATABASE) == report["input"]
    first, a = check(report)
    second, b = check(report)
    assert first == second and sha(DATABASE) == report["input"]
    record = {"sqlite_sha256": report["input"], "admin": first, "processes": [a, b]}
    with (ROOT / "closed-admin.json").open("x", encoding="utf-8") as output:
        json.dump(record, output, indent=2)
    print("W7_STACK_VERIFIED", json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
