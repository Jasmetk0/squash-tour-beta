"""Gen II-L5 opt-in exercise of the domain's pre-draw repair before WC allocation."""

import json
import os
import shutil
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
    same = sha(db)
    control = scenario(tmp_path / "control", db, same, migration["root"], False)
    alternative = scenario(tmp_path / "dual", db, same, migration["root"], True)
    assert sha(db) == same
    compare(control, alternative)


def scenario(tmp_path, source, same, root, dual):
    tmp_path.mkdir()
    db = tmp_path / "l5.sqlite"
    shutil.copyfile(source, db)
    assert sha(db) == same
    print(json.dumps({"input": same, "dual": dual}), flush=True)
    reports = {}
    for phase in ("dual" if dual else "prepare", "close", "draw", "reject", "adopt", "recover", "partial", "play", "publish", "audit"):
        before = sha(db)
        program = "fax_repair" if phase in {"dual", "close", "draw", "audit"} else "fax_saved"
        lines = run(tmp_path, phase, program, phase, db,
                    workers=phase in {"prepare", "dual", "close", "draw", "partial", "play"}, overlap=True)
        row = reports[phase] = json.loads(lines[-1])
        print(json.dumps(row, sort_keys=True), flush=True)
        assert row["phase"] == phase and row["start"] == root
        if phase == "audit":
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    close, draw, audit = (reports[p] for p in ("close", "draw", "audit"))
    assert reports["dual" if dual else "prepare"]["population"] == 1040
    assert audit["dropped"] == (64 if dual else 0)
    assert close["w7"] != close["w8"] and close["preview"] == draw["preview"]
    assert close["repairs"] == draw["repairs"] == audit["repairs"]
    assert sum(len(c["promoted"]) for c in audit["repairs"].values()) == 3
    assert len(close["denied"]) == (10 if dual else 9) and len(reports["reject"]["rejected"]) == 26
    assert reports["adopt"]["pending"] == 2 and reports["play"]["log"] == reports["partial"]["log"]
    assert reports["play"]["played"] == reports["publish"]["played"]
    assert sum(t["matches"] for t in reports["play"]["played"].values()) == 86
    assert reports["publish"]["w14"] == audit["w14"] != audit["without"]
    assert reports["publish"]["cp"] == audit["cp"] and audit["scored"] == 88 and audit["sqlite"] == "ok"
    print(json.dumps({"bytes": db.stat().st_size, "sha": sha(db),
                      "negative": len(close["denied"]) + len(reports["reject"]["rejected"]),
                      "checked": sum(v.get("parallel_checked", 0) for v in reports.values())}), flush=True)
    return reports, json.loads((tmp_path / "comparison.json").read_text())


def compare(control, alternative):
    left, a = control
    right, b = alternative
    assert left["prepare"]["start"] == right["dual"]["start"]
    assert left["prepare"]["end"] != right["dual"]["end"]
    assert left["audit"]["end"] != right["audit"]["end"]
    assert set(a["sports"]) == set(b["sports"])
    different = {key: sum(a[key][match] != b[key][match] for match in a[key]) for key in ("sports", "anchors")}
    same = {key: left["audit"][key] == right["audit"][key] for key in ("repairs", "draws", "results", "w14")}
    same["ranking_rows"] = a["ranking"] == b["ranking"]
    same["players_before_w13"] = a["stages"]["13"]["target_players"] == b["stages"]["13"]["target_players"]
    l14, r14 = a["stages"]["14"], b["stages"]["14"]
    same["source_checkpoint"] = l14["source_checkpoint_fingerprint"] == r14["source_checkpoint_fingerprint"]
    same["development_inputs"] = {
        key: l14[key] == r14[key]
        for key in ("seed", "policy", "played_counts", "completed_week", "target_week", "source_lifecycle_fingerprint")
    }
    player_changes = {}
    for key in ("completed_players", "developed_players", "recovered_players", "target_players"):
        changed, count, examples = 0, 0, []
        assert len(l14[key]) == len(r14[key]) >= 1040
        for x, y in zip(l14[key], r14[key], strict=True):
            assert x["player_id"] == y["player_id"]
            p, q = dict(x["attributes"]), dict(y["attributes"])
            assert p.keys() == q.keys()
            changed += int(p != q)
            for name in p:
                if p[name] != q[name]:
                    count += 1
                    if len(examples) < 3:
                        examples.append([x["player_id"], name, p[name], q[name]])
        player_changes[key] = {"total": len(l14[key]), "players": changed, "attributes": count,
                               "examples": examples, "identical_full_records": l14[key] == r14[key]}
    print(json.dumps({"different": different, "same": same, "player_changes": player_changes},
                     sort_keys=True), flush=True)
    assert different["sports"] == 0 and same["players_before_w13"]
    assert all(same[k] for k in ("repairs", "draws", "results", "ranking_rows"))
    assert player_changes["completed_players"]["identical_full_records"]
    if same["source_checkpoint"] and all(same["development_inputs"].values()):
        assert player_changes["target_players"]["identical_full_records"]
