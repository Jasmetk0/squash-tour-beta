#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: evicted match texts and historical match-detail rehydration.

Usage: experiment_gen2_detail_check.py STORE.l2 [--matches N]

Operates on STORE in place; pass a disposable copy. Steps:

1. Open with G2_EVICT=1 + G2_EVICT_TEXT=1: historical match logs AND their
   authenticated ledger texts leave RAM. Record the original production Saved
   content hash (resolved by re-reading and re-authenticating each evicted
   text) and rehydrate N evicted matches through ``match_detail``.
2. Re-open the same store with NO eviction (complete detail decoded from the
   ledger) and require the identical content hash and byte-identical
   ``MatchEngine`` dumps of the same matches.
3. Tamper: while a runtime is open, alter ONE stored ledger body of an evicted
   event underneath it and require ``match_detail`` to fail closed with
   ``G2IntegrityError`` (then restore the body and rehydrate again).

Exit 0 only if every check holds.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]


def main():
    store_path = sys.argv[1]
    limit = int(sys.argv[sys.argv.index("--matches") + 1]) if "--matches" in sys.argv else 12
    os.environ["G2_EVICT"] = "1"
    os.environ["G2_EVICT_TEXT"] = "1"
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l2 import EVICT_FIELDS, _Evicted, _TextRef
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()

    runtime_l2.EVICT_TEXT = True
    report = {"checks": []}

    def check(name, ok, **extra):
        report["checks"].append({"name": name, "ok": bool(ok), **extra})

    store = L2Store(store_path)
    t = time.perf_counter()
    rt = Runtime.open(store, "run", "branch", semantic=True)
    report["open_evicted_s"] = round(time.perf_counter() - t, 3)
    texts = rt.comp[runtime_l2.CP_KEY]["seqs"][0].texts
    refs = sum(type(x) is _TextRef for x in texts)
    check("texts_evicted", refs > 0, evicted_texts=refs, of=len(texts))
    head_texts = rt.head_comp[runtime_l2.CP_KEY]["seqs"][0].texts
    check("head_snapshot_texts_evicted", sum(type(x) is _TextRef for x in head_texts) == refs)
    t = time.perf_counter()
    hash_evicted = rt.compat_content_hash()
    report["compat_hash_evicted_s"] = round(time.perf_counter() - t, 3)
    chosen = []
    for event in rt.cp.events:
        for match in getattr(event, "accepted", ()) or ():
            if any(type(getattr(match.result, f)) is _Evicted for f in EVICT_FIELDS):
                chosen.append(match.match_id)
    step = max(1, len(chosen) // limit)
    chosen = chosen[::step][:limit]
    t = time.perf_counter()
    rehydrated = {mid: rt.match_detail(mid).model_dump_json() for mid in chosen}
    report["rehydrate_s_per_match"] = round((time.perf_counter() - t) / max(1, len(chosen)), 4)
    check("rehydrated_have_logs", all(
        all(json.loads(v)["result"].get(f) is not None for f in EVICT_FIELDS) for v in rehydrated.values()),
        matches=len(chosen))
    tamper_index = next(i for i, x in enumerate(texts) if type(x) is _TextRef)
    tamper_link = rt.comp[runtime_l2.CP_KEY]["seqs"][0].links[tamper_index]
    tamper_match = next(m.match_id for m in rt.cp.events[tamper_index].accepted)
    rt.close()
    store.close()

    os.environ["G2_EVICT"] = "0"
    runtime_l2.EVICT_TEXT = False
    store = L2Store(store_path)
    # The reference is always the complete, non-evicting Gen II-L2 decode (L4 only opens evicted).
    full = runtime_l2.L2Runtime.open(store, "run", "branch", semantic=True)
    check("content_hash_equal", full.compat_content_hash() == hash_evicted, hash=hash_evicted)
    found = {}
    for event in full.cp.events:
        for match in getattr(event, "accepted", ()) or ():
            if match.match_id in rehydrated:
                found[match.match_id] = match.model_dump_json()
    check("rehydrated_equal_full", found == rehydrated, compared=len(found))
    full.close()
    store.close()

    # Tamper: a runtime is open with evicted texts; ONE stored body of an evicted
    # event is changed underneath it (separate connection), then rehydrated.
    import sqlite3

    os.environ["G2_EVICT"] = "1"
    runtime_l2.EVICT_TEXT = True
    store = L2Store(store_path)
    rt = Runtime.open(store, "run", "branch", semantic=True)
    other = sqlite3.connect(store_path)
    body = other.execute("SELECT body FROM g2_entries WHERE run_id='run' AND link=?", (tamper_link,)).fetchone()[0]
    raw = body if isinstance(body, bytes) else body.encode()
    changed = raw.replace(b'"winner_player_id":"', b'"winner_player_id":"X', 1)
    if raw[:1] != b"{" or changed == raw:
        check("tampered_detail_refused", None, skipped="body not plain JSON with a winner")
    else:
        other.execute("UPDATE g2_entries SET body=? WHERE run_id='run' AND link=?",
                      (changed if isinstance(body, bytes) else changed.decode(), tamper_link))
        other.commit()
        try:
            rt.match_detail(tamper_match)
            check("tampered_detail_refused", False)
        except G2IntegrityError as exc:
            check("tampered_detail_refused", True, error=str(exc)[:80])
        other.execute("UPDATE g2_entries SET body=? WHERE run_id='run' AND link=?", (body, tamper_link))
        other.commit()
        check("restored_body_rehydrates", rt.match_detail(tamper_match).match_id == tamper_match)
    other.close()
    rt.close()
    store.close()
    report["ok"] = all(c["ok"] for c in report["checks"] if c["ok"] is not None)
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
