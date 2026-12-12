"""EXPERIMENT — DO NOT MERGE. Verify combined behavior in a temporary checkout."""

import gc
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_pair(a, b):
    if a["decoded"] or not b["decoded"]:
        raise ValueError("Did not exercise two distinct opening paths")
    if a["evidence"] != b["evidence"]:
        raise ValueError("Different sporting or Saved evidence after the two opens")


@pytest.mark.pr_critical
def test_equality_alone_is_insufficient_without_the_optimized_path():
    a = {"decoded": 0, "evidence": {"publication": "p"}}
    b = {**a, "decoded": 1}
    verify_pair(a, b)
    for left, right in ((a, a), (b, b), (b, a)):
        with pytest.raises(ValueError, match="distinct"):
            verify_pair(left, right)
    with pytest.raises(ValueError, match="Different sporting"):
        verify_pair(a, {**b, "evidence": {"publication": "other"}})


def prepublication(driver):
    from experiment_gen2_fax_overlap import block, plans
    from experiment_gen2_fax_saved import inspect_results, step

    rt = driver.rt
    assert rt.cp.week.week == 19 and rt.fax.overlap
    block(driver, 20, {})
    impact = step(driver, plans(rt))
    assert len(impact["operations"]) == 3
    driver.play_slots(rt.cp.week.model_dump(mode="json"))
    driver.confirm_results()
    played = inspect_results(rt)
    assert sum(row["matches"] for row in played.values()) == 86
    return {"root": rt.head_root, "cp": rt.cp_fp, "w20": impact["operations"]}


def publish(driver):
    from experiment_gen2_fax_overlap import decision, plans
    from experiment_gen2_fax_saved import inspect_results, published_results, step

    from beta_engine.domain.run_packages import canonical_hash

    rt = driver.rt
    assert rt.fax.overlap and rt.cp.week.week == 20
    before = rt.head_root
    played = inspect_results(rt)
    assert driver.transition(rt.cp.week.model_dump(mode="json"))
    ranking, proof, results, control = published_results(rt, 21)
    assert len(results) == 88
    step(driver, plans(rt))
    window = decision(rt, 21)
    assert len(window["operations"]) == 2 and not rt.pending
    return {
        "start": before, "root": rt.head_root, "head": rt.head_id, "tour": rt.tour_fingerprint,
        "checkpoint": rt.cp_fp, "players": canonical_hash([p.model_dump(mode="json") for p in rt.cp.players]),
        "played": {eid: e["records"] for eid, e in played.items()},
        "rallies": sum(e["rallies"] for e in played.values()),
        "awarded": sum(r.points for r in results), "publication": ranking.fingerprint,
        "proof": proof.fingerprint, "control": control.fingerprint, "w21": window,
    }


def audit(driver):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit

    rt = driver.rt
    assert rt.cp.week.week == 21 and not rt.pending
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {"replay": replay, "root": rt.head_root, "sqlite": "ok"}


def child(phase, db):
    from experiment_gen2_season import _Driver

    from beta_engine.experiment_gen2 import fax_open

    # Count actual decoder calls only during opening. Keep schema validation intact.
    original = fax_open.read_event
    calls = 0

    def counted(text):
        nonlocal calls
        calls += 1
        return original(text)

    initial_gc = gc.isenabled()
    fax_open.read_event = counted
    start = time.perf_counter()
    try:
        driver = _Driver(SimpleNamespace(store=db), io.StringIO())
    finally:
        fax_open.read_event = original
    elapsed = time.perf_counter() - start
    try:
        result = {"prepare": prepublication, "publish": publish, "audit": audit}[phase](driver)
    finally:
        driver.rt.close()
        driver.store.close()
    assert initial_gc == gc.isenabled()
    print(json.dumps({"decoded": calls, "evidence": result, "open": elapsed}, sort_keys=True))


def invoke(phase, db, fast):
    env = {**os.environ, "G2_FAX_OPEN": "1" if fast else "0"}
    output = subprocess.run([sys.executable, __file__, phase, str(db)], env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert output.returncode == 0, output.stdout[-4000:]
    line = output.stdout.strip().splitlines()[-1]
    print(line, flush=True)
    return json.loads(line)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_INTEGRATED") != "1",
                    reason="Only in the three pinned FAX checkouts")
def test_combined_open_after_atomic_recovery(tmp_path):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
    from beta_engine.experiment_gen2.season_projection import read_published_results
    from tests.experiment_gen2.test_g2_fax_chain import initial
    from tests.experiment_gen2.test_g2_fax_saved import run

    db, root, _ = initial(tmp_path, overlap=True)
    reports = []
    for phase in ("window", "recover"):
        record = json.loads(run(tmp_path, "joint-" + phase, "fax_overlap", phase, db, overlap=True)[-1])
        assert record["start"] == root
        root = record["end"]
        reports.append(record)
    assert reports[0]["window"] == reports[1]["window"]
    assert reports[0]["preview"] == reports[1]["preview"]
    assert reports[1]["window"]["submissions"] == 98
    source = invoke("prepare", db, False)["evidence"]
    start = sha(db)
    left, right = tmp_path / "left.sqlite", tmp_path / "right.sqlite"
    for dest in (left, right):
        shutil.copyfile(db, dest)
        assert sha(dest) == start
    a, b = invoke("publish", left, False), invoke("publish", right, True)
    verify_pair(a, b)
    evidence = b["evidence"]
    assert source["root"] == evidence["start"] and sha(db) == start
    assert sha(left) == sha(right)
    saved = sha(right)
    print(json.dumps({"w20": start, "w21": saved, "matched": True}), flush=True)
    replay = invoke("audit", right, True)["evidence"]
    assert replay["root"] == evidence["root"] and sha(right) == saved
    store = L5Store(right, read_only=True)
    try:
        pin = SavedRankingSource("run", "branch", "branch", evidence["head"], evidence["root"])
        report = read_published_results(store, pin, 0, 21)
        assert report["reconstruction"]["next_official"] == evidence["publication"]
        assert report["matches"] == 310 and len(report["tournaments"]) == 26
        events = [t for t in report["tournaments"] if t["week"] == 20]
        assert {t["edition_id"] for t in events} == set(evidence["played"])
        assert sum(m["rallies"] for t in events for m in t["matches"]) == evidence["rallies"]
        print(json.dumps({"report": report["fingerprint"], "matches": report["matches"],
                          "rallies": report["rallies"], "events": len(report["tournaments"])}), flush=True)
    finally:
        store.close()
    assert sha(right) == saved


if __name__ == "__main__":
    child(sys.argv[1], Path(sys.argv[2]))
