"""EXPERIMENT — DO NOT MERGE. Verify each new revision across a process boundary."""

import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from tests.experiment_gen2.test_g2_fax_saved import ROOT, run, run_to_w14, sha

PHASES = (
    "guard",
    "w15",
    "qualify",
    "w16",
    "w17",
    "w18",
    "w19",
    "draw",
    "adopt",
    "w20",
    "first",
    *(f"slot-{i}" for i in range(1, 9)),
    "confirm-026",
    "confirm-027",
    "publish",
    "audit",
)


@pytest.mark.pr_critical
def test_w21_is_bounded_and_requires_reviewed_cuts():
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.fax_entry import Calendar, preview_transition

    calendar = Calendar(None, {})
    rt = SimpleNamespace(
        cp=SimpleNamespace(week=SimpleNamespace(week=14)), fax=calendar, pending=[], receipt_ids={}
    )
    with pytest.raises(ValueError, match="scope ends at W14"):
        preview_transition(rt, {}, None)
    calendar.last_week = 21
    for week in (14, 15, 19):
        rt.cp.week.week = week
        with pytest.raises(ValueError, match="Missing reviewed"):
            preview_transition(rt, {}, None)
    rt.cp.week.week = 21
    with pytest.raises(ValueError, match="scope ends at W21"):
        preview_transition(rt, {}, None)


def source_db(tmp_path, reference):
    if path := os.environ.get("FAX_W14_DB"):
        db = Path(path).resolve()
        assert sha(db) == reference["summary"]["sqlite_sha256"]
    else:
        folder = tmp_path / "rebuild"
        run_to_w14(folder, True)
        db = folder / "l5.sqlite"
    wal = db.with_name(db.name + "-wal")
    assert not wal.exists() or not wal.stat().st_size
    return db


def check_scores(folder, reports, reference):
    rows = [json.loads(line) for line in (folder / "matches.jsonl").read_text().splitlines()]
    assert len({m["match_id"] for m in rows}) == len(rows) == 313
    assert next(m for m in rows if m["week"] == 20) == reports["first"]["first"]
    played = {**reference["reports"]["play"]["played"], **reports["publish"]["played"]}
    for eid, item in played.items():
        matches = [m for m in rows if m["edition"] == eid]
        assert len(matches) == item["matches"]
        assert sum(m["rallies"] for m in matches) == item["rallies"]
        assert matches[-1]["winner"] == item["champion"]
    for row in rows:
        assert type(row["seed"]) is int and row["rallies"] > 0
        assert row["a"] != row["b"] and row["winner"] in {row["a"], row["b"]}
        a, b = row["score_ab"]
        assert row["winner"] == (row["a"] if a > b else row["b"])
        assert [a, b] == [sum(x > y for x, y in row["sets_ab"]), sum(y > x for x, y in row["sets_ab"])]


def check_reports(folder, reports, reference):
    source = reference["reports"]["audit"]
    assert reports["w15"]["w14"] == source["effect"]
    assert len({r["fields_hash"] for r in reports.values()}) == 1
    assert reports["qualify"]["publication_w15"] != source["effect"]["published"]
    assert {"expected_checkpoint_fingerprint", "expected_tour_fingerprint", "changed-w14"} <= reports[
        "qualify"
    ]["rejected"].keys()
    assert {"duplicate-main", "wrong-wc", "skip-qualification", "stale-preview"} <= reports["qualify"][
        "rejected"
    ].keys()
    assert {"before-draw", "stale-preview"} <= reports["draw"]["rejected"].keys()
    adopted = reports["adopt"]
    assert {
        "wrong-plan",
        "wrong-ranking",
        "changed-wc",
        "altered-direct",
        "w12-as-w19",
        "partial-save",
        "skip-adoption",
        "stale-preview",
    } <= adopted["rejected"].keys()
    assert adopted["source_revision"] == reports["draw"]["end"]["revision"]
    assert [reports[f"slot-{i}"]["accepted"] for i in range(1, 9)] == [8, 24, 32, 56, 72, 80, 84, 86]
    assert sum(r.get("parallel_checked", 0) for r in reports.values()) == 85
    played = reports["confirm-027"]["played"]
    published, audit = reports["publish"], reports["audit"]
    assert played == published["played"]
    assert published["w20_records"] == audit["w20_records"] == published["start"]["matches"]
    ranking = audit["publication"]
    assert reports["w20"]["ranking"] == ranking["w20"]
    assert published["ranking"] == ranking["w21"] != ranking["without_w20"]
    assert published["awards"] == ranking["awards"]
    for eid, draw in adopted["draws"].items():
        value = reports["qualify"]["fields"][eid]
        assert value["direct"] == source["effect"]["changes"][eid]["accepted"]
        assert set(published["direct_matches"][eid]) == set(value["direct"])
        assert (
            len(value["direct"]),
            len(value["qualification"]),
            len(value["wc"]),
            played[eid]["matches"],
        ) == ((26, 24, 2, 51) if eid.endswith("026") else (18, 16, 2, 35))
        assert draw["inputs"] == reports["draw"]["draw_inputs"][eid]
        assert draw["ranking"] == source["effect"]["published"]
        assert sum(published["awards"][eid].values()) == played[eid]["points"]
    assert audit["sqlite"] == "ok" and audit["checkpoint"]["fingerprint"] == published["end"]["cp"]
    replay = audit["replay"]
    assert replay["started_at"] == reference["fixture"]["migration"]["revision_id"]
    assert replay["head"] == published["end"]["revision"]
    assert replay["revisions"] == source["replay"]["revisions"] + 21
    assert replay["steps"] == source["replay"]["steps"] + 22
    check_scores(folder, reports, reference)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II evidence uses Linux /proc and wait4")
def test_pair_from_binding_w14_to_w21(tmp_path):
    reference = json.loads((ROOT / "docs/diagnostics/experiment_gen2_fax_saved/pair-1040.json").read_text())
    source = source_db(tmp_path, reference)
    folder = Path(os.environ.get("FAX_W21_EVIDENCE", tmp_path / "w21")).resolve()
    folder.mkdir(exist_ok=False)
    db = folder / "l5.sqlite"
    shutil.copyfile(source, db)
    origin = sha(db)
    reports = {}
    previous = None
    for phase in PHASES:
        before = sha(db)
        lines = run(
            folder,
            phase,
            "fax_w21",
            phase,
            db,
            "--steps",
            folder / (phase + ".jsonl"),
            workers=phase.startswith("slot-"),
            w21=phase != "guard",
        )
        row = reports[phase] = json.loads(lines[-1])
        assert row["phase"] == phase and "stale-source" in row["rejected"]
        if previous is not None:
            assert row["start"] == previous
        if phase in ("guard", "audit"):
            assert row["end"] == row["start"] and sha(db) == before
        else:
            assert row["start"]["revision"] != row["end"]["revision"] and sha(db) != before
        previous = row["end"]
    assert sha(source) == origin
    check_reports(folder, reports, reference)
    if os.getenv("G2_FAX_OPEN") == "1":
        recorded = ROOT / "docs/diagnostics/experiment_gen2_fax_w21"
        proof = json.loads((recorded / "reports.json").read_text())
        for phase in PHASES:
            actual, baseline = reports[phase], proof["reports"][phase]
            timing = {"VmHWM", "VmRSS", "blocks", "open", "cpu", "wall", "replay_seconds"}
            assert {k: v for k, v in actual.items() if k not in timing} == {
                k: v for k, v in baseline.items() if k not in timing
            }, phase
        assert (folder / "matches.jsonl").read_bytes() == (recorded / "matches.jsonl").read_bytes()
        assert sha(db) == proof["w21_sqlite_sha256"]
    data = {"w14_sqlite_sha256": origin, "w21_sqlite_sha256": sha(db), "reports": reports}
    (folder / "reports.json").write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
