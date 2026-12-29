"""Do two careers contain the same sport? Compare every played match and every published ranking.

    python -m tools.gen2_phase2.w52_compare CAREER_JSON_A DB_A CAREER_JSON_B DB_B

Careers created from different package versions have different owners' roots and
fingerprints by design. So this reports, field by field, what differs in the
matches, and compares the sport itself: players, winner, score, every rally,
the timeline, the stamina steps, and the ranked rows with points. A field of the
second list differs even after every fingerprint and owner's ID was blanked.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import hashlib
from itertools import chain
import json
from pathlib import Path
import re
import sys

DIGEST = re.compile(rb"[0-9a-f]{64}")


def read(meta, db):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.canonical_records import canonical_bytes
    from beta_engine.experiment_gen2 import history_lookup
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, _event_model

    opening = json.loads(Path(meta).read_text())
    run, branch = opening["run_id"], opening["branch_id"]

    def digests(value):
        raw = canonical_bytes(value)
        sport = DIGEST.sub(b"", raw.replace(run.encode(), b"").replace(branch.encode(), b""))
        return hashlib.sha256(raw).hexdigest(), hashlib.sha256(sport).hexdigest()

    with closing(L5Store(db, run_id=run)) as store, closing(L5Runtime.open(store, run, branch, pointer=branch)) as rt:
        closed = (history_lookup.decode_event(history_lookup.read(rt.sink, digest), _event_model)
                  for digest in rt.closed["cp.events"].element_digests(rt.sink))
        matches = {}
        for event in chain(closed, rt.cp.events):
            for match in getattr(event, "accepted", ()):
                assert match.match_id not in matches
                matches[match.match_id] = {k: digests(v) for k, v in _flat(match.model_dump(mode="json"))}
        rankings = {}
        for ordinal in range(rt.state.week.ordinal + 1):
            found = rt.ranking_at(ordinal)
            if found is not None:
                rankings[ordinal] = [(r.player_id, r.points, len(r.counted_results)) for r in found.rows]
        players = [p.model_dump(mode="json") for p in rt.lifecycle[max(rt.lifecycle)].players]
        return {"week": rt.state.week.ordinal + 1, "window": {k: len(w.objs) for k, w in rt.windows.items()},
                "matches": matches, "rankings": rankings, "players": players}


def _flat(row, prefix=""):
    for key, value in row.items():
        if isinstance(value, dict) and len(prefix.split(".")) < 3:
            yield from _flat(value, f"{prefix}{key}.")
        else:
            yield prefix + key, value


def main(meta_a, db_a, meta_b, db_b):
    with ProcessPoolExecutor(2) as pool:
        a, b = pool.map(read, (meta_a, meta_b), (db_a, db_b))
    differs, sport, fields = Counter(), Counter(), set()
    for mid in a["matches"].keys() & b["matches"].keys():
        x, y = a["matches"][mid], b["matches"][mid]
        fields |= x.keys() | y.keys()
        differs.update(k for k in x.keys() | y.keys() if x.get(k) != y.get(k))
        sport.update(k for k in x.keys() | y.keys() if x.get(k, "  ")[1] != y.get(k, "  ")[1])
    print(json.dumps({
        "weeks": [a["week"], b["week"]], "windows": [a["window"], b["window"]],
        "matches": [len(a["matches"]), len(b["matches"])], "same_match_ids": a["matches"].keys() == b["matches"].keys(),
        "fields_always_equal": sorted(fields - differs.keys()), "fields_that_differ": dict(differs),
        "differ_beyond_identities": dict(sport),
        "rankings": [len(a["rankings"]), len(b["rankings"])], "rankings_equal": a["rankings"] == b["rankings"],
        "players_equal": a["players"] == b["players"],
    }, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
