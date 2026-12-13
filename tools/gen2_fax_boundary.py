"""Audit one clean boundary and continue from a byte-verified, separately opened copy."""

from contextlib import closing
import json
from pathlib import Path
import shutil
import sys
import time
from threading import Timer

from tools.gen2_fax_regular import (
    REPORT, ROOT, SOURCE, STORE, L5Runtime, L5Store, canonical_hash, fixed_ids, log, sha,
    source_identity, state_hashes,
)
from tools.gen2_fax_w2 import request, serve
from tools.gen2_fax_fixed_trial import fixed_opening
from beta_engine.experiment_gen2.l5audit import lineage


def saved_inputs(store, run, branch, report, opening):
    chain = lineage(store, run, branch)
    before = opening["migration"]
    assert chain[0] == (before["revision_id"], before["root"])
    expected = fixed_opening()
    for row in report["weeks"]:
        expected.extend(row["revision_ids"])
        assert row["revision_ids"] == list(fixed_ids(row["week"]))[:len(row["revision_ids"])]
    assert len(set(expected)) == len(expected) and [rid for rid, _ in chain[1:]] == expected
    return [{"revision": rid, "root": root, "commands": store.read_header(run, rid, root)["steps"]}
            for rid, root in chain]


def validate_sport(rt, through, report):
    weeks = report["weeks"]
    assert [row["week"] for row in weeks] == list(range(3, through + 1))
    assert rt.cp.week.week == through + 1 and not rt.pending
    assert state_hashes(rt) == weeks[-1]["new_state"]
    # Independent fixed-input trial 49176427473, verified by Python and replay.
    assert weeks[2]["new_state"]["root"] == "1461bab8d1d139861d91a821568a97138ff9c67aa363f3ce0bdedca1a681224a"
    if through >= 13:
        assert weeks[10]["new_state"]["root"] == "a8ec370bf591e1ee54545f501a27bafdfca303f6aa74e9c6485f57ea66efc9fe"
    planned = [f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 80) if (n - 1) * 61 // 80 < through]
    results = [(eid, digest) for row in weeks for eid, digest in row["results"].items()]
    assert [eid for eid, _ in results] == planned[3:]
    for eid in planned:
        record = rt.history_edition(eid)
        assert record and record.result_confirmed and record.tournament_fingerprint
        if eid in dict(results):
            assert record.tournament_fingerprint == dict(results)[eid]
    assert rt.history_edition("FAX-ACCEPT-WT-080") is None
    return planned


def measured_get(url, through, label):
    """Keep the original 120 s deadline observable even if the request eventually succeeds."""
    alarm = Timer(120, log, args=("ADMIN_OVER_120", [through, label]))
    started = time.perf_counter()
    alarm.start()
    try:
        # Only the private diagnostic client waits beyond the original deadline.
        # The independent workflow gate still fails any GET above that deadline.
        return request(url + "/calendar-tour", 200, timeout=1800)
    finally:
        alarm.cancel()
        elapsed = time.perf_counter() - started
        log("ADMIN_GET", [through, label, elapsed])
        (ROOT / f"admin-get-{through:02}-{label}.json").write_text(json.dumps({
            "through": through, "request": label, "seconds": elapsed, "over_120": elapsed > 120,
        }))


def admin_check(run, branch, final, planned, through):
    started = time.perf_counter()
    with serve(STORE, run, branch) as url:
        ready = time.perf_counter()
        first = measured_get(url, through, "cold")
        after = time.perf_counter()
        second = measured_get(url, through, "warm")
        end = time.perf_counter()
        assert first == second and first["saved"]
        assert first["saved_head_revision_id"] == final["head"]
        assert first["checkpoint_fingerprint"] == final["checkpoint"]
        assert first["tour_fingerprint"] == final["tour"]
        assert first["state"]["week"]["week"] == through + 1
        assert set(planned) <= set(first["edition_evidence"])
        assert first["pending_opening_entry"]["supported"] == (through < 60)
        return {"startup": ready - started, "first_get": after - ready, "second_get": end - after,
                "players": len(first["players"]), "view": canonical_hash(first)}


def checkpoint(through):
    run, branch, _, _ = source_identity(SOURCE, "v5")
    report = json.loads(REPORT.read_text())
    opening = json.loads((ROOT / "verified.json").read_text())
    assert opening["input"] == sha(SOURCE) and opening["independent_trial"]
    if through == 5:
        # Probe the first restart. Its W3 control is consumed at W13.
        assert "paired_through" not in report
        assert sha(ROOT / "control.db") == report["input_w3"]
    else:
        assert report["paired_through"] == 13
    with closing(L5Store(STORE, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            planned = validate_sport(rt, through, report)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        history = saved_inputs(store, run, branch, report, opening)
    previous = sorted(ROOT.glob("boundary-*.json"))
    if previous:
        older = json.loads(previous[-1].read_text())
        assert older["completed"] < through and older["history"] == history[:len(older["history"])]
    snapshot = ROOT / f"boundary-{through:02}.db"
    wal = Path(str(STORE) + "-wal")
    assert not wal.exists() or wal.stat().st_size == 0
    assert not snapshot.exists()
    digest = sha(STORE)
    STORE.rename(snapshot)
    shutil.copyfile(snapshot, STORE)
    assert sha(STORE) == digest
    inputs = {
        "completed": through, "open": through + 1, "original": opening["input"],
        "ids": sha(Path("tools/gen2_fax_reviewed_ids.json")), "report": sha(REPORT),
        "database": digest, "history": history, "paired_through": report.get("paired_through"),
    }
    manifest = ROOT / f"restart-inputs-{through:02}.json"
    manifest.write_text(json.dumps(inputs, indent=2))
    log("RESTART_INPUTS", [through, sha(manifest)])
    admin = admin_check(run, branch, report["weeks"][-1]["new_state"], planned, through)
    assert sha(snapshot) == digest
    evidence = {
        "completed": through, "open": through + 1, "confirmed": len(planned), "admin": admin,
        "database": digest, "bytes": snapshot.stat().st_size, "report": sha(REPORT),
        "previous": sha(previous[-1]) if previous else None, "original": opening["input"],
        "ids": sha(Path("tools/gen2_fax_reviewed_ids.json")),
    }
    log("BOUNDARY", evidence)
    output = snapshot.with_suffix(".json")
    output.write_text(json.dumps({**evidence, "history": history}, indent=2))
    log("SEALED", [through, sha(output)])
    if previous:
        archive = previous[-1].with_suffix(".db")
        assert sha(archive) == older["database"]
        archive.unlink()


if __name__ == "__main__":
    checkpoint(int(sys.argv[1]))
