#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: ledger fork determinism and Branch isolation (K-13).

    experiment_gen2_fork_check.py BASE.l2 WORKDIR [--weeks 1]

Store A: fork ``fork-1`` and ``fork-2`` from HEAD, then interleave work: the
source plays (task fs-src), fork-2 plays (task fs-x), fork-1 plays (task fs-x).
Store B: only ``fork-1`` is forked and plays task fs-x.
Store C: no fork; the source plays task fs-src.

Requires: fork-1(A) == fork-1(B) and source(A) == source(C) (fingerprints,
HEAD, ledger root, production content hash): nothing done on one pointer
changes another (revision ids, and with them the task's frozen review and
child seeds, are per pointer, so fork-1 and fork-2 legitimately differ); the pre-fork source HEAD stays an authenticated ancestor of every
fork; a forged pointer row and a fork opened under another sporting identity
are refused.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
KEYS = ("checkpoint_fingerprint", "tour_fingerprint", "head", "head_root", "content_hash")


def drive(store, log, task, weeks, pointer=None):
    cmd = [sys.executable, str(ROOT / "scripts/experiment_gen2_fullsim.py"), "run", str(store), "--log", str(log),
           "--task", task, "--weeks", str(weeks), "--content-hash"]
    if pointer:
        cmd += ["--pointer", pointer]
    proc = subprocess.run(cmd, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit(proc.stderr[-3000:])
    final = [json.loads(x) for x in Path(log).read_text().splitlines() if '"final"' in x][-1]
    return {k: final[k] for k in KEYS}


def fork(store, pointers):
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    s = L2Store(str(store))
    rt = Runtime.open(s, "run", "branch", semantic=False)
    head = rt.head_id
    for pointer in pointers:
        rt.fork(pointer, f"{pointer}-root")
    rt.close()
    s.close()
    return head


def main():
    base, work = sys.argv[1], Path(sys.argv[2])
    weeks = int(sys.argv[sys.argv.index("--weeks") + 1]) if "--weeks" in sys.argv else 1
    work.mkdir(parents=True, exist_ok=True)
    stores = {name: work / f"{name}.l2" for name in "ABC"}
    for path in stores.values():
        shutil.copyfile(base, path)
        Path(str(path) + ".jsonl").unlink(missing_ok=True)
    report = {"checks": []}

    def check(name, ok, **extra):
        report["checks"].append({"name": name, "ok": bool(ok), **extra})

    origin = fork(stores["A"], ["fork-1", "fork-2"])
    fork(stores["B"], ["fork-1"])
    log = lambda s, p: Path(f"{stores[s]}.{p}.jsonl")  # noqa: E731
    a_src = drive(stores["A"], log("A", "src"), "fs-src", weeks)
    a_f2 = drive(stores["A"], log("A", "f2"), "fs-x", weeks, "fork-2")
    a_f1 = drive(stores["A"], log("A", "f1"), "fs-x", weeks, "fork-1")
    b_f1 = drive(stores["B"], log("B", "f1"), "fs-x", weeks, "fork-1")
    c_src = drive(stores["C"], log("C", "src"), "fs-src", weeks)
    check("fork_isolated_from_other_pointers", a_f1 == b_f1, fork1=a_f1["checkpoint_fingerprint"])
    check("source_isolated_from_forks", a_src == c_src, source=a_src["checkpoint_fingerprint"])
    check("forks_are_distinct_heads", a_f1["head"] != a_f2["head"] and a_f1["head_root"] != a_f2["head_root"])
    check("fork_diverges_from_source", a_f1["checkpoint_fingerprint"] != a_src["checkpoint_fingerprint"])

    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    s = L2Store(str(stores["A"]))
    for pointer in ("fork-1", "fork-2", None):
        rt = Runtime.open(s, "run", "branch", semantic=True, pointer=pointer)
        ids = [rid for rid, _, _ in rt.lineage.headers]
        check(f"origin_is_ancestor:{pointer or 'branch'}", origin in ids)
        check(f"no_foreign_revisions:{pointer or 'branch'}",
              all(h["branch_id"] in {rt.pointer_id, "branch"} for _, _, h in rt.lineage.headers))
        rt.close()
    head = s.branch_head("run", "branch")
    s.db.execute("INSERT INTO g2_branches VALUES ('run','evil',?,?)", tuple(head))
    s.db.commit()
    try:
        Runtime.open(s, "run", "branch", semantic=False, pointer="evil")
        check("forged_pointer_refused", False)
    except G2IntegrityError as exc:
        check("forged_pointer_refused", True, error=str(exc)[:80])
    s.db.execute("DELETE FROM g2_branches WHERE branch_id='evil'")
    s.db.commit()
    try:
        Runtime.open(s, "run", "other", semantic=False, pointer="fork-1")
        check("foreign_sporting_identity_refused", False)
    except G2IntegrityError as exc:
        check("foreign_sporting_identity_refused", True, error=str(exc)[:80])
    raw = sqlite3.connect(str(stores["A"]))
    hdr = raw.execute("SELECT header FROM g2_revisions WHERE revision_id='fork-2-root'").fetchone()[0]
    text = hdr.decode() if isinstance(hdr, bytes) else hdr
    forged = text.replace('"source_pointer":"branch"', '"source_pointer":"brancH"')
    raw.execute("UPDATE g2_revisions SET header=? WHERE revision_id='fork-2-root'",
                (forged.encode() if isinstance(hdr, bytes) else forged,))
    raw.commit()
    try:
        Runtime.open(s, "run", "branch", semantic=False, pointer="fork-2")
        check("tampered_fork_header_refused", forged == text and None)
    except G2IntegrityError as exc:
        check("tampered_fork_header_refused", forged != text, error=str(exc)[:80])
    raw.close()
    s.close()
    report["results"] = {"A.src": a_src, "A.fork-1": a_f1, "A.fork-2": a_f2, "B.fork-1": b_f1, "C.src": c_src}
    report["ok"] = all(c["ok"] for c in report["checks"])
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
