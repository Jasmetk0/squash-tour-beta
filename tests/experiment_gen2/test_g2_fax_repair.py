"""Gen II-L5 opt-in exercise of the domain's pre-draw repair before WC allocation."""

import json
import os
import sys
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.fax_repair import check_withdrawals, direct_ids, repair_review
from tests.experiment_gen2.test_g2_fax_saved import run, sha


@pytest.mark.pr_critical
def test_repair_requests_cannot_cross_the_qualification_window():
    groups = {"a": {"a:p": "proof"}}
    check_withdrawals({"withdraw_direct": groups}, ("a", "b"))
    for value in (None, {}, [], {"a": {}}, {"a": []}, {**groups, "x": {"x:p": "proof"}}):
        with pytest.raises(ValueError):
            check_withdrawals({"withdraw_direct": value}, ("a", "b"))
    saved = {"a": {"repair": {"promoted": ["y"]}}, "b": {}, "c": {"repair": {"promoted": ["p"]}}}
    assert repair_review(saved, ("b",)) == {}
    assert repair_review(saved, ("b", "a")) == {"a": saved["a"]["repair"]}


@pytest.mark.pr_critical
def test_repair_preserves_unrelated_entries_and_only_removes_original_direct():
    def row(pid, window="main"):
        return SimpleNamespace(application_id="a:" + pid, fingerprint=pid * 64, player_id=pid, entry_window=window)

    people = [row("p"), row("q"), row("r"), row("s", "qualification")]
    refs = {app.application_id: app.fingerprint for app in people[:2]}
    assert direct_ids(refs, people, ("q", "p")) == ("p", "q")
    for key, proof in (("x:p", "p"*64), ("a:p", "q"*64), ("a:r", "r"*64), ("a:s", "s"*64)):
        with pytest.raises(ValueError, match="exact active"):
            direct_ids({**refs, key: proof}, people, ("p", "q"))
    assert [app.player_id for app in people] == ["p", "q", "r", "s"]


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_REPAIR") != "1", reason="Opt-in long FAX")
def test_actual_pair_withdrawals_and_backfill(tmp_path):
    ref, l2, db = (tmp_path / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    seed = json.loads(run(tmp_path, "seed", "fax_seed", ref, "--population", "1040", "--pair", "--overlap")[-1])
    run(tmp_path, "extract", "season", "l2-replay", ref, l2, "--start-seq", "1000",
        "--compress", "--log", tmp_path / "l2.jsonl")
    migration = json.loads(run(tmp_path, "migrate", "season", "l5-migrate", l2, db, overlap=True)[-1])
    assert migration["revision_id"] == seed["revision"]
    root, reports = migration["root"], {}
    for phase in ("prepare", "close", "draw", "reject", "adopt", "recover", "partial", "play", "publish", "audit"):
        before = sha(db)
        program = "fax_repair" if phase in {"close", "draw", "audit"} else "fax_saved"
        lines = run(tmp_path, phase, program, phase, db,
                    workers=phase in {"prepare", "close", "draw", "partial", "play"}, overlap=True)
        row = reports[phase] = json.loads(lines[-1])
        print(json.dumps(row, sort_keys=True), flush=True)
        assert row["phase"] == phase and row["start"] == root
        if phase == "audit":
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    close, draw, audit = (reports[p] for p in ("close", "draw", "audit"))
    assert reports["prepare"]["population"] == 1040
    assert close["w7"] != close["w8"] and close["preview"] == draw["preview"]
    assert close["repairs"] == draw["repairs"] == audit["repairs"]
    assert sum(len(c["promoted"]) for c in audit["repairs"].values()) == 3
    assert len(close["denied"]) == 9 and len(reports["reject"]["rejected"]) == 26
    assert reports["adopt"]["pending"] == 2 and reports["play"]["log"] == reports["partial"]["log"]
    assert reports["play"]["played"] == reports["publish"]["played"]
    assert sum(t["matches"] for t in reports["play"]["played"].values()) == 86
    assert reports["publish"]["w14"] == audit["w14"] != audit["without"]
    assert reports["publish"]["cp"] == audit["cp"] and audit["scored"] == 88 and audit["sqlite"] == "ok"
    print(json.dumps({"bytes": db.stat().st_size, "sha": sha(db),
                      "negative": len(close["denied"]) + len(reports["reject"]["rejected"]),
                      "checked": sum(v.get("parallel_checked", 0) for v in reports.values())}), flush=True)
