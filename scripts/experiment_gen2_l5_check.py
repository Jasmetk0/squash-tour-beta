#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L5 integrity and resilience matrix.

Every case works on a disposable copy of BASE (an L5 store) and reports what
each verification level did with it:

* ``open``     cold open of HEAD: physical (blob re-hash, header root, segment
               keys/Bloom pages) + strict decode + K-23 window validation +
               K-24 fingerprint of the window against the stored state;
* ``audit``    ``audit_checkpoint`` of HEAD: every closed event re-hashed into
               the production checkpoint fingerprint (bounded memory);
* ``replay``   ``replay_audit``: every step re-executed from the migration base,
               each revision rebuilt byte-exactly (K-20 for L5).

Forgeries are RE-SIGNED: new blobs, new summary, new header root and a moved
branch pointer, so only a re-derivation can reject them. Byte damage is not
re-signed. Operational cases (concurrent writer, crashes inside Save, command
replay, a full disk, an address-space limit) run the real runtime.

Run WITHOUT G2_* flags in the environment; child processes get their own.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
ENV = {"G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1", "PYTHONPATH": str(ROOT / "src")}
os.environ.update({k: v for k, v in ENV.items() if k != "PYTHONPATH"})

from beta_engine.experiment_gen2.l2 import CP_KEY  # noqa: E402
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit  # noqa: E402
from beta_engine.experiment_gen2.l5store import L5Store, digest_text  # noqa: E402
from beta_engine.experiment_gen2.ledger import u_text  # noqa: E402
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime  # noqa: E402

RUN, BRANCH = "run", "branch"


def copy_store(base, path):
    for suffix in ("", "-wal", "-shm"):
        target = Path(str(path) + suffix)
        target.unlink(missing_ok=True)
        if Path(str(base) + suffix).exists():
            shutil.copy(str(base) + suffix, target)


def outcome(fn):
    try:
        fn()
        return "ok"
    except BaseException as exc:  # noqa: BLE001 - the matrix records every refusal
        return f"REJECT {type(exc).__name__}: {str(exc)[:90]}"


def levels(path, wanted=("open", "audit", "replay")):
    out = {}
    if "open" in wanted:
        out["open"] = outcome(lambda: L5Runtime.open(L5Store(path), RUN, BRANCH).close())
    if "audit" in wanted:
        def audit():
            store = L5Store(path)
            audit_checkpoint(store, RUN, *store.branch_head(RUN, BRANCH))
        out["audit"] = outcome(audit)
    if "replay" in wanted:
        out["replay"] = outcome(lambda: replay_audit(L5Store(path), RUN, BRANCH))
    return out


# ------------------------------------------------------------------ helpers
def _head(store):
    rid, root = store.branch_head(RUN, BRANCH)
    return rid, root, store.read_header(RUN, rid, root)


def _flip_blob(path, digest):
    db = sqlite3.connect(path)
    body = bytearray(zlib.decompress(db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]))
    body[len(body) // 2] ^= 0x01
    db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(bytes(body)), digest))
    db.commit()
    db.close()


def _resign(path, mutate_summary=None, mutate_header=None):
    """Replace HEAD by a forged revision whose every hash is recomputed."""
    store = L5Store(path)
    rid, root, header = _head(store)
    summary = store.get_json(header["summary"])
    if mutate_summary:
        mutate_summary(store, summary)
    forged = dict(header, summary=store.put_blob(u_text(summary)))
    if mutate_header:
        mutate_header(store, forged)
    # Full write access: the original HEAD row is replaced (same id and sequence).
    store.db.execute("BEGIN IMMEDIATE")
    store.db.execute("DELETE FROM l5_revisions WHERE revision_id=?", (rid,))
    new_root = store.put_revision(forged)
    store.move_branch(RUN, BRANCH, rid, new_root, expected=(rid, root))
    store.db.execute("COMMIT")


# ------------------------------------------------------------------ byte damage
def window_blob(path):
    store = L5Store(path)
    header = _head(store)[2]
    manifest = store.get_json(header["components"][CP_KEY])
    _flip_blob(path, manifest["seqs"]["cp.events"]["window"][-1])


def closed_event_blob(path):
    store = L5Store(path)
    summary = store.get_json(_head(store)[2]["summary"])
    seq = summary["closed"]["cp.events"]
    first_segment = store.get_json((store.get_json(seq["pages"][0])["segments"] if seq["pages"] else seq["tail"])[0])
    _flip_blob(path, first_segment["elements"][0])


def header_bytes(path):
    db = sqlite3.connect(path)
    rid = db.execute("SELECT head_revision_id FROM l5_branches WHERE branch_id=?", (BRANCH,)).fetchone()[0]
    raw = db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (rid,)).fetchone()[0]
    db.execute("UPDATE l5_revisions SET header=? WHERE revision_id=?", (raw.replace(b'"sequence":', b'"sequence": '), rid))
    db.commit()


# ------------------------------------------------------------------ re-signed forgeries
def forged_played_count(path):
    """A trusted summary fact (closed continuation count, K-25) changed and re-signed."""
    _resign(path, lambda store, summary: summary.__setitem__("closed_played", summary.get("closed_played", 0) + 1))


def forged_ranking_fact(path):
    """Closed, still-counting ranking points of one player changed and re-signed."""
    def mutate(store, summary):
        entry = summary["ranking_results"][-1]
        entry["results"][0]["main_points"] += 500
    _resign(path, mutate)


def forged_cp_state(path):
    """The K-24 checkpoint hash state replaced by the state of other bytes, re-signed."""
    from beta_engine.experiment_gen2.l5hash import CheckpointHash, Sha256State

    def mutate(store, summary):
        state = CheckpointHash.from_json(summary["cp_hash"], None)
        state.base = Sha256State(state.base.raw()).update(b" ")
        summary["cp_hash"] = state.to_json()
    _resign(path, mutate)


def dropped_segment(path):
    """A closed receipt segment removed from the summary (base unchanged), re-signed."""
    def mutate(store, summary):
        seq = summary["closed"]["tour.receipts"]
        if len(seq["tail"]) > 1:
            seq["tail"] = seq["tail"][1:]
        else:
            page = store.get_json(seq["pages"][0])
            page["segments"] = page["segments"][1:]
            seq["pages"][0] = store.put_blob(u_text(page))
    _resign(path, mutate)


# ------------------------------------------------------------------ operational
def _drive(path, extra_env, weeks=1):
    env = {**os.environ, **ENV, **extra_env}
    log = str(path) + ".jsonl"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/experiment_gen2_season.py"), "l2-drive", str(path),
                           "--log", log, "--weeks", str(weeks)], env=env, capture_output=True, text=True)
    return proc.returncode


def crash(point):
    def damage(path):
        rc = _drive(path, {"G2_CRASH": point, "G2_CRASH_SKIP": "2"})
        if rc != 91:
            raise RuntimeError(f"crash injection did not fire (rc={rc})")
    return damage


def concurrent_writer(path):
    a = L5Runtime.open(L5Store(path), RUN, BRANCH)
    b = L5Runtime.open(L5Store(path), RUN, BRANCH)
    import experiment_gen2_season as season

    args = argparse.Namespace(store=path, log=str(path) + ".a.jsonl", weeks=1, editions=2, reopen_every=0,
                              trim=False, size=4)
    driver = season._Driver.__new__(season._Driver)
    driver.args, driver.out, driver.rt, driver.store = args, open(args.log, "a"), a, a.store
    driver.runtime, driver.l5, driver.pool, driver.sport = L5Runtime, True, None, False
    driver.counter = a.store.revision_numbering()
    driver.play_week()
    # b still holds the old HEAD; its Save must be refused, never overwrite a's work.
    b.pending = [({"probe": 1}, None)]
    result = outcome(lambda: b.save("concurrent-b"))
    if not result.startswith("REJECT G2ConflictError"):
        raise RuntimeError(f"stale writer was not refused: {result}")


def command_replay(path):
    rt = L5Runtime.open(L5Store(path), RUN, BRANCH)
    store = rt.store
    chain_first = None
    rid, root, header = _head(store)
    while header.get("kind") != "g2_l5_migration":
        if header["steps"]:
            chain_first = header["steps"][0]
        rid, root = header["parent_revision_id"], header["parent_root"]
        header = store.read_header(RUN, rid, root)
    request = store.get_json(chain_first)
    command_id = request["command"]["command_id"]
    if not rt.closed_has("cmd:" + command_id) and rt.receipt_ids.get(command_id) is None:
        raise RuntimeError("probe command is neither closed nor in the window")
    same = outcome(lambda: rt.execute(request, journal=False))
    if same != "ok" or rt.pending:
        raise RuntimeError(f"identical replay of a closed command was not idempotent: {same}")
    changed = json.loads(json.dumps(request))
    changed["command"]["seed"] = changed["command"].get("seed", 0) + 1
    refused = outcome(lambda: rt.execute(changed, journal=False))
    if not refused.startswith("REJECT"):
        raise RuntimeError("a closed command id with another payload was accepted")


def disk_full(path):
    db = sqlite3.connect(path)
    pages = db.execute("PRAGMA page_count").fetchone()[0]
    db.close()
    rc = _drive(path, {"G2_L5_MAX_PAGES": str(pages + 2)})
    if rc == 0:
        raise RuntimeError("a full disk did not stop the drive")


CASES = {
    # name: (damage, expected per level)
    "clean": (None, {"open": "ok", "audit": "ok", "replay": "ok"}),
    "byte-window-blob": (window_blob, {"open": "REJECT"}),
    "byte-closed-event-blob": (closed_event_blob, {"open": "ok", "audit": "REJECT"}),
    "byte-header": (header_bytes, {"open": "REJECT"}),
    "forged-closed-played": (forged_played_count, {"open": "ok", "audit": "ok", "replay": "REJECT"}),
    "forged-ranking-fact": (forged_ranking_fact, {"open": "ok", "audit": "ok", "replay": "REJECT"}),
    "forged-cp-hash-state": (forged_cp_state, {"open": "REJECT"}),
    "forged-dropped-segment": (dropped_segment, {"replay": "REJECT"}),
    "crash-save-after-entries": (crash("save_after_entries"), {"open": "ok", "audit": "ok", "replay": "ok"}),
    "crash-save-after-revision": (crash("save_after_revision"), {"open": "ok", "audit": "ok", "replay": "ok"}),
    "crash-save-before-commit": (crash("save_before_commit"), {"open": "ok", "audit": "ok", "replay": "ok"}),
    "concurrent-writer": (concurrent_writer, {"open": "ok", "audit": "ok", "replay": "ok"}),
    "command-replay": (command_replay, {"open": "ok"}),
    "disk-full": (disk_full, {"open": "ok", "audit": "ok", "replay": "ok"}),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--work", required=True)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    Path(args.work).mkdir(parents=True, exist_ok=True)
    results, failures = {}, 0
    for name, (damage, expected) in CASES.items():
        if args.only and name not in args.only:
            continue
        path = str(Path(args.work) / f"{name}.l5")
        copy_store(args.base, path)
        setup = outcome(lambda: damage(path)) if damage else "ok"
        got = levels(path, tuple(expected)) if setup == "ok" else {}
        passed = setup == "ok" and all(got[k].startswith(v) for k, v in expected.items())
        failures += not passed
        results[name] = {"setup": setup, **got, "expected": expected, "pass": passed}
        print(json.dumps({"case": name, **results[name]}), flush=True)
    print(json.dumps({"cases": len(results), "failures": failures}))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
