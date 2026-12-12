"""An explicit choice between two reviewed provisional Main applications."""

import json
import os
import sys
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.fax_provisional import active_applications, main_review
from tests.experiment_gen2.test_g2_fax_chain import initial
from tests.experiment_gen2.test_g2_fax_saved import run, sha


def case():
    calendar = SimpleNamespace(overlap=True, operations=lambda w: {"fax-close-main": w + 6},
                               ids=lambda target: ("034", "035") if target == 26 else ())
    row = SimpleNamespace(application_id="034:p", event_id="034", player_id="p", entry_window="main",
                          submission_week=SimpleNamespace(week=19, season_index=0),
                          validation_authority_id="fax-w19", fingerprint="a" * 64)
    cmd = SimpleNamespace(action="fax-window", data={
        "fax-close-main": {"retract_main": {row.application_id: row.fingerprint}}
    })
    return calendar, row, cmd


@pytest.mark.pr_critical
def test_only_the_requested_provisional_entry_leaves_the_cut():
    calendar, row, cmd = case()
    other = SimpleNamespace(application_id="035:p", event_id="035", player_id="p")
    original = (row, other)
    assert active_applications(calendar, {}, original) == (original, {})
    active, removed = active_applications(calendar, {20: cmd}, original)
    assert active == (other,) and original == (row, other)
    assert removed == {"034": [{"event_id": "034", "player_id": "p",
                                "application_id": row.application_id, "fingerprint": row.fingerprint}]}
    events = {"034": {"direct": ["p", "q"]}, "035": {"direct": ["p", "r"]}}
    assert main_review(events, ("035", "034")) == {"multiple_direct": {"p": ["034", "035"]}}
    events["034"] = {"direct": ["q", "s"], "retracted_main": removed["034"]}
    assert main_review(events, ("034", "035")) == {"retracted_main": removed["034"]}
    assert main_review(events, ("035",)) == {}


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", ["late", "season", "other", "stage", "receipt", "digest", "disabled", "empty"])
def test_invalid_retraction_leaves_original_evidence(change):
    calendar, row, cmd = case()
    if change == "late":
        row.submission_week.week = 20
    if change == "season":
        row.submission_week.season_index = 1
    if change == "other":
        row.event_id = "033"
    if change == "stage":
        row.entry_window = "qualification"
    if change == "receipt":
        row.validation_authority_id = "other"
    if change == "digest":
        row.fingerprint = "b" * 64
    if change == "disabled":
        calendar.overlap = False
    if change == "empty":
        cmd.data["fax-close-main"]["retract_main"] = {}
    before = repr(row)
    with pytest.raises(ValueError):
        active_applications(calendar, {20: cmd}, (row,))
    assert before == repr(row)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_PROVISIONAL") != "1", reason="Opt-in long FAX")
def test_provisional(tmp_path):
    db, root, played = initial(tmp_path, overlap=True)
    reports = {}
    print(json.dumps({"w13": {k: [r["matches"], r["rallies"], r["points"]] for k, r in played.items()}}),
          flush=True)
    for phase in ("propose", "close", "recover", "through_draw", "finish", "audit"):
        before = sha(db)
        lines = run(tmp_path, f"choice-{phase}", "fax_provisional", phase, db,
                    workers=phase in {"recover", "through_draw", "finish"}, overlap=True)
        row = reports[phase] = json.loads(lines[-1])
        print(json.dumps(row, sort_keys=True), flush=True)
        assert row["phase"] == phase and row["start"] == root
        if phase == "audit":
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    close, recover, audit = (reports[p] for p in ("close", "recover", "audit"))
    assert close["preview"] == recover["preview"] and len(close["denied"]) == 9
    assert "after-close" in recover["denied"]
    assert {v["player"] for v in reports.values()} == {close["player"]}
    for key in ("promoted", "ranking"):
        assert {v[key] for p, v in reports.items() if p != "propose"} == {close[key]}
    assert audit["fingerprint"] == reports["propose"]["fingerprint"] == recover["fingerprint"]
    assert reports["finish"]["cp"] == audit["cp"]
    assert audit["applications"] == 580 and sum(audit["matches"].values()) == 395
    assert audit["week"] == 28 and audit["sqlite"] == "ok" and audit["replay"]["anchor"] == "not-used"
    print(json.dumps({"bytes": db.stat().st_size, "sha": sha(db),
                      "negative": 30 + sum(len(item["denied"]) for item in reports.values())}), flush=True)
