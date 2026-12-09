#!/usr/bin/env python3
"""EXPERIMENT Gen II-L3: keyed HEAD attestation (K-17, unapproved) — when the fold may be skipped.

    experiment_gen2_attest_check.py BASE.l2 WORKDIR [--weeks 1]

Every check works on a fresh copy of BASE. ``fold`` counts calls of the
production semantic fold (``verify_competition_payload``) during one open.
Required: the fold is skipped ONLY for a HEAD whose re-hashed root carries a
MAC under the configured key; the skipped and the folded open decode the same
state; a byte change is still refused although an attestation exists.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]


def open_once(store, key, manifest=None):
    """(fold calls, decoded fingerprints) for one cold open, or the refusal.

    A "fold" is the production fold or, under Gen II-L4, its bounded copy
    (K-18). ``manifest`` simulates another validator code version (K-17 v2).
    """
    from beta_engine.experiment_gen2 import attest, audit_l4
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4
    from beta_engine.infrastructure.db import calendar_native_competition as cnc

    env = {"G2_ATTEST_KEY": str(key)} if key else {}
    real, real_stream = cnc.verify_competition_payload, audit_l4.stream_fold
    calls = []

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)

    def counted_stream(*a, **k):
        calls.append(1)
        return real_stream(*a, **k)

    other_code = mock.patch.object(attest, "validator_manifest", lambda: manifest) if manifest else mock.patch.dict({})
    with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(cnc, "verify_competition_payload", counted), \
            mock.patch.object(audit_l4, "stream_fold", counted_stream), other_code:
        if not key:
            os.environ.pop("G2_ATTEST_KEY", None)
        s = L2Store(str(store))
        try:
            rt = Runtime.open(s, "run", "branch", semantic=True)
        except Exception as exc:  # noqa: BLE001 - reported
            s.close()
            return {"fold": len(calls), "refused": f"{type(exc).__name__}: {exc}"[:200]}
        out = {"fold": len(calls), "attested": rt.attested, "head": rt.head_id, "root": rt.head_root,
               "cp": rt.cp_fp, "tour": rt.tour_fingerprint}
        rt.close()
        s.close()
    return out


def main():
    base, work = sys.argv[1], Path(sys.argv[2])
    weeks = int(sys.argv[sys.argv.index("--weeks") + 1]) if "--weeks" in sys.argv else 1
    work.mkdir(parents=True, exist_ok=True)
    key, other = work / "key.bin", work / "other.bin"
    key.write_bytes(os.urandom(32))
    other.write_bytes(os.urandom(32))
    report = {"checks": []}

    def check(name, ok, **extra):
        report["checks"].append({"name": name, "ok": bool(ok), **extra})

    def copy(name):
        path = work / f"{name}.l2"
        shutil.copyfile(base, path)
        return path

    a = copy("a")
    plain = open_once(a, None)
    check("no_key_always_folds", plain["fold"] == 1 and not plain["attested"])
    first = open_once(a, key)
    check("first_keyed_open_folds_then_attests", first["fold"] == 1 and first["attested"])
    second = open_once(a, key)
    state = lambda r: {k: r[k] for k in ("head", "root", "cp", "tour")}  # noqa: E731
    check("attested_open_skips_fold_same_state", second["fold"] == 0 and state(second) == state(plain),
          fold=second["fold"])
    check("other_key_folds", open_once(a, other)["fold"] == 1)

    db = sqlite3.connect(a)
    db.execute("UPDATE g2_attest2 SET mac=substr(mac,2)||substr(mac,1,1)")
    db.commit()
    db.close()
    check("tampered_mac_folds", open_once(a, key)["fold"] == 1)

    # K-17 v2: an attestation made by other validator code (rules, engine,
    # validators, dependency versions) is not used; the open folds again.
    v = copy("v")
    open_once(v, key)
    check("same_code_attestation_skips_fold", open_once(v, key)["fold"] == 0)
    check("other_validator_code_folds", open_once(v, key, manifest="0" * 64)["fold"] == 1)

    b = copy("b")
    open_once(b, key)
    db = sqlite3.connect(b)
    db.execute("UPDATE g2_attest2 SET root=?", ("0" * 64,))
    db.commit()
    db.close()
    check("attestation_for_other_root_folds", open_once(b, key)["fold"] == 1)

    # A new HEAD written by someone without the key: same content, new revision.
    c = copy("c")
    open_once(c, key)
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    s = L2Store(str(c))
    rt = Runtime.open(s, "run", "branch", semantic=False)
    header = {**rt.header, "revision_id": "forged", "sequence": rt.header["sequence"] + 1,
              "parent_revision_id": rt.head_id, "parent_root": rt.head_root,
              "change_summary": {"kind": "forged"}}
    s.db.execute("BEGIN IMMEDIATE")
    root = s.put_revision(header)
    s.move_branch("run", "branch", "forged", root, expected=(rt.head_id, rt.head_root))
    s.db.execute("COMMIT")
    rt.close()
    s.close()
    forged = open_once(c, key)
    check("head_written_without_key_folds", forged["fold"] == 1 and forged["head"] == "forged")

    # Byte tamper of an attested HEAD: the re-hash refuses before any attestation is consulted.
    d = copy("d")
    open_once(d, key)
    s = L2Store(str(d))
    rt = Runtime.open(s, "run", "branch", semantic=False)
    digest = rt.header["components"]["top"]["run"]  # a blob the HEAD references
    rt.close()
    s.close()
    db = sqlite3.connect(d)
    body = bytes(db.execute("SELECT body FROM g2_blobs WHERE digest=?", (digest,)).fetchone()[0])
    db.execute("UPDATE g2_blobs SET body=? WHERE digest=?", (body[:-2] + bytes([body[-2] ^ 1]) + body[-1:], digest))
    db.commit()
    db.close()
    tampered = open_once(d, key)
    check("byte_tamper_refused_despite_attestation", "refused" in tampered, refused=tampered.get("refused"))

    # A Save from a verified runtime attests its new HEAD; reopening skips the fold
    # and decodes exactly what a plain (folding) open decodes.
    e = copy("e")
    open_once(e, key)
    log = work / "e.jsonl"
    log.unlink(missing_ok=True)
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/experiment_gen2_fullsim.py"), "run", str(e),
                           "--log", str(log), "--task", "fs-att", "--weeks", str(weeks)],
                          env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "G2_ATTEST_KEY": str(key)},
                          capture_output=True, text=True)
    if proc.returncode:
        raise SystemExit(proc.stderr[-3000:])
    after = open_once(e, key)
    plain_after = open_once(e, None)
    check("saved_head_attested_and_equal_to_folded_open",
          after["fold"] == 0 and after["head"] != first["head"] and state(after) == state(plain_after),
          head=after["head"])

    report["ok"] = all(c["ok"] for c in report["checks"])
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
