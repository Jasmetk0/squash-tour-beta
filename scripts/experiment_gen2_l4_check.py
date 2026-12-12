#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L4 integrity matrix on disposable copies.

Every case copies BASE, damages or forges the copy, and opens it in a FRESH
process per verification level:

* ``l4-none``    G2_L4=1, physical + decode only (no sporting re-derivation)
* ``l4-stream``  G2_L4=1, bounded sporting fold (K-18)
* ``l4-full``    G2_L4=1, production sporting fold of the complete history
* ``l4-defer``   G2_L4=1, bounded fold in a separate process; the check then
                 waits for it as every write would (``await_audit``)
* ``l3-full``    Gen II-L3 open with the production fold (baseline)

Forgeries are fully RE-SIGNED (every ledger hash, link, root and declared
fingerprint is recomputed): only a sporting re-derivation can reject them.
Byte damage is NOT re-signed: the physical level must reject it.

Run this script WITHOUT G2_* flags; it sets them for each child process.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
L3_ENV = {"G2_EVICT": "1", "G2_SHARE": "1", "G2_INCR": "1", "G2_EVICT_TEXT": "1"}
LEVELS = {
    "l4-none": {**L3_ENV, "G2_L4": "1", "G2_L4_AUDIT": "none"},
    "l4-stream": {**L3_ENV, "G2_L4": "1", "G2_L4_AUDIT": "stream"},
    "l4-full": {**L3_ENV, "G2_L4": "1", "G2_L4_AUDIT": "full"},
    "l4-defer": {**L3_ENV, "G2_L4": "1", "G2_L4_AUDIT": "defer"},
    "l3-full": {**L3_ENV},
}
CP_KEY = "calendar_player_sporting_checkpoint"

OPEN = """
import json, sys
sys.path.insert(0, %r)
from beta_engine.experiment_gen2.l2 import L2Store
from beta_engine.experiment_gen2.runtime_l4 import runtime_class
try:
    rt = runtime_class().open(L2Store(sys.argv[1]), "run", "branch", semantic=True, recover=False)
    if hasattr(rt, "await_audit"):
        rt.await_audit()  # what every write does first
    print(json.dumps({"ok": True, "head": rt.head_id, "verified": rt._verified,
                      "levels": getattr(rt, "levels", None)}))
except BaseException as exc:
    print(json.dumps({"ok": False, "error": type(exc).__name__, "message": str(exc)[:160]}))
""" % str(ROOT / "src")


def open_level(path, level):
    env = {k: v for k, v in os.environ.items() if not k.startswith("G2_")}
    env.update(LEVELS[level])
    out = subprocess.run([sys.executable, "-c", OPEN, str(path)], env=env, capture_output=True, text=True,
                         timeout=3600)
    lines = [line for line in out.stdout.splitlines() if line.startswith("{")]
    return json.loads(lines[-1]) if lines else {"ok": False, "error": "crash", "message": out.stderr[-300:]}


def _plain_runtime(path):
    """A Gen II-L2 runtime with complete objects (the forger's tool)."""
    sys.path.insert(0, str(ROOT / "src"))
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime

    if any(os.environ.get(k) for k in ("G2_EVICT", "G2_EVICT_TEXT", "G2_L4")):
        raise SystemExit("run the L4 check without G2_* flags")
    return L2Runtime.open(L2Store(path), "run", "branch", semantic=False, recover=False)


def _forgeries(text, markers):
    """Texts with one numeric value bumped, at every occurrence of each marker."""
    for marker in markers:
        start = 0
        while (found := text.find(marker, start)) >= 0:
            at = end = found + len(marker)
            start = at
            while text[end] not in ",}]":
                end += 1
            value = text[at:end]
            try:
                bumped = repr(float(value) + 0.001) if "." in value else str(int(value) + 1)
            except ValueError:
                continue
            yield marker, text[:at] + bumped + text[end:]


def _resign(rt, index, markers, tag):
    """Replace checkpoint event ``index`` by the first forgery its strict model accepts; re-sign all."""
    from pydantic import ValidationError

    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    model = type(rt.cp.events[index])
    for marker, forged_text in _forgeries(rt.comp[CP_KEY]["seqs"][0].texts[index], markers):
        try:
            event = model.model_validate_json(forged_text)
        except ValidationError:
            continue
        break
    else:
        raise RuntimeError("No forgery passes the strict event model")
    events = rt.cp.events[:index] + (event,) + rt.cp.events[index + 1:]
    forged_cp = parse_checkpoint_json(rt.cp.model_copy(update={"events": events}).model_dump_json())
    tour = rt.state.model_copy(update={"checkpoint_fingerprint": forged_cp.fingerprint})
    with rt._step_scope():
        change = {CP_KEY: rt._checkpoint_value(forged_cp), "calendar_tour_authority": rt._tour_value(tour)}
    rt._accept(tour, {}, change)
    rt.pending.append(({"forged": tag}, change))
    rt.save(f"sec-{tag}")
    return {"forged_index": index, "events": len(events), "field": marker}


FORGE_MARKERS = ('"match_sharpness":', '"current_form":', '"upset_variance":', '"potential_ovr":', '"seed":')


def forge_last(path):
    rt = _plain_runtime(path)
    index = len(rt.cp.events) - 1
    return _resign(rt, index, FORGE_MARKERS, "forged-last")


def forge_closed_week(path):
    """A historical (closed-week) slot: L4 holds it without detail and without text."""
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    rt = _plain_runtime(path)
    week = rt.cp.week.ordinal
    index = next(i for i, e in enumerate(rt.cp.events) if type(e) is GlobalSlot and e.week.ordinal < week)
    return _resign(rt, index, FORGE_MARKERS, "forged-closed-week")


def _head_cp_links(path):
    sys.path.insert(0, str(ROOT / "src"))
    from beta_engine.experiment_gen2.l2 import L2Store

    store = L2Store(path)
    rid, root = store.branch_head("run", "branch")
    part = store.read_header("run", rid, root)["components"]["content"][CP_KEY]["parts"][0]
    links, _ = store.walk_links("run", part["link"], part["length"], {})
    store.db.close()
    return links


def corrupt_closed_entry(path):
    """Raw byte change of HEAD's first checkpoint entry (not re-signed)."""
    link = _head_cp_links(path)[0]
    db = sqlite3.connect(path)
    body = db.execute("SELECT body FROM g2_entries WHERE link=?", (link,)).fetchone()[0]
    body = bytes(body)
    db.execute("UPDATE g2_entries SET body=? WHERE link=?", (body[:-2] + b" }" if body.endswith(b"}}") else body + b" ",
                                                             link))
    db.commit()
    db.close()
    return {"link": link[:12]}


def corrupt_historic_blob(path):
    """Raw byte change of a blob referenced ONLY by an ancestor revision."""
    sys.path.insert(0, str(ROOT / "src"))
    from beta_engine.experiment_gen2.l2 import L2Store, ref_digests

    store = L2Store(path)
    headers = store.walk_headers("run", "branch")
    head = {d for ref in list(headers[0][2]["components"]["content"].values())
            + [d for d in headers[0][2]["components"]["top"].values() if d] for d in ref_digests(ref)}
    old = [d for _, _, h in headers[1:] for ref in list(h["components"]["content"].values())
           + [d for d in h["components"]["top"].values() if d] for d in ref_digests(ref) if d not in head]
    store.db.close()
    if not old:
        return {"skipped": "no ancestor-only blob"}
    db = sqlite3.connect(path)
    db.execute("UPDATE g2_blobs SET body=body || ' ' WHERE digest=?", (old[0],))
    db.commit()
    db.close()
    return {"digest": old[0][:12]}


def truncate_chain_row(path):
    """Delete HEAD's middle checkpoint entry row (chain structure broken)."""
    links = _head_cp_links(path)
    db = sqlite3.connect(path)
    db.execute("DELETE FROM g2_entries WHERE link=?", (links[len(links) // 2],))
    db.commit()
    db.close()
    return {"deleted_position": len(links) // 2 + 1}


CASES = {
    "clean": (None, {"l4-none": True, "l4-stream": True, "l4-full": True, "l4-defer": True, "l3-full": True}),
    "forged_last_event_resigned": (forge_last, {"l4-none": True, "l4-stream": False, "l4-full": False,
                                                "l4-defer": False, "l3-full": False}),
    "forged_closed_week_resigned": (forge_closed_week, {"l4-none": True, "l4-stream": False, "l4-full": False,
                                                        "l4-defer": False, "l3-full": False}),
    "corrupt_closed_entry_bytes": (corrupt_closed_entry, {"l4-none": False, "l4-stream": False, "l4-full": False,
                                                          "l4-defer": False, "l3-full": False}),
    "corrupt_ancestor_only_blob": (corrupt_historic_blob, {"l4-none": False, "l4-stream": False, "l4-full": False,
                                                           "l4-defer": False, "l3-full": False}),
    "deleted_chain_row": (truncate_chain_row, {"l4-none": False, "l4-stream": False, "l4-full": False,
                                               "l4-defer": False, "l3-full": False}),
}


def run_case(name, damage, expected, args):
    """Damage a fresh copy, open it at every level and compare with the expectation."""
    path = Path(args.work) / f"{name}.l2"
    shutil.copyfile(args.base, path)
    info = damage(str(path)) if damage else {}
    row, failures = {"damage": info, "levels": {}}, 0
    for level in args.levels:
        got = open_level(path, level)
        want = expected[level]
        got["pass"] = None if info.get("skipped") else got["ok"] == want
        failures += got["pass"] is False
        got["expected_ok"] = want
        row["levels"][level] = got
        print(name, level, {True: "PASS", False: "FAIL", None: "SKIP"}[got["pass"]], got.get("error", ""), flush=True)
    path.unlink()
    return row, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("out")
    parser.add_argument("--work", required=True)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--levels", nargs="*", default=list(LEVELS))
    args = parser.parse_args()
    results, failures = {}, 0
    Path(args.work).mkdir(parents=True, exist_ok=True)
    for name, (damage, expected) in CASES.items():
        if not args.only or name in args.only:
            results[name], failed = run_case(name, damage, expected, args)
            failures += failed
    results["_summary"] = {"failures": failures}
    Path(args.out).write_text(json.dumps(results, indent=2, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
