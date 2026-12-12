"""EXPERIMENT — DO NOT MERGE. Seven linked cuts in one disposable FAX calendar."""

import json
import os
import sys

import pytest

from beta_engine.experiment_gen2.fax_windows import (
    CHAIN, EVENT_WEEK, LEGACY, TARGETS, select, target_week, windows,
)
from tests.experiment_gen2.test_g2_fax_saved import ROOT, run, sha


@pytest.mark.pr_critical
def test_decisions_are_derived_from_actual_dates_without_changing_legacy(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from experiment_gen2_fax_seed import document

    old, plan = document(True), document(True, chain=True)
    assert old.provenance["adapter"] == LEGACY and plan.provenance["adapter"] == CHAIN
    assert not select(LEGACY, old.provenance["selected"], enabled=True)
    assert select(CHAIN, plan.provenance["selected"], enabled=True)
    for enabled, ids in ((False, sorted(EVENT_WEEK)), (True, sorted(EVENT_WEEK)[1:]),
                         (True, old.provenance["selected"]), (True, sorted(EVENT_WEEK)[::-1])):
        with pytest.raises(ValueError, match="exact ten"):
            select(CHAIN, ids, enabled=enabled)
    with pytest.raises(ValueError, match="Unexpected"):
        select(LEGACY, sorted(EVENT_WEEK), enabled=True)
    baseline = {e.source_entity_id: e.payload for e in old.entities}
    actual = {}
    for item in plan.entities:
        eid, raw = item.source_entity_id, item.payload
        if eid not in EVENT_WEEK:
            assert raw == baseline[eid]
            continue
        assert not {"draw", "draw_input", "applications", "ranking_snapshot"} & set(raw)
        assert raw["season_week"] == baseline[eid]["season_week"]
        assert raw["event_level_overrides"]["native_announcement_week"]["week"] == raw["season_week"] - 8
        actual[eid] = raw["season_week"]
    assert actual == EVENT_WEEK
    stages = windows(TARGETS)
    assert len(stages) == 28 and stages[21] == "fax-close-main"
    assert stages[26] == "fax-draw" and target_week(stages, 26) == 27
    assert target_week(stages, 48) == 55 and stages[54] == "fax-draw"
    with pytest.raises(ValueError, match="Overlapping"):
        windows((20, 21))
    with pytest.raises(ValueError, match="in-season"):
        windows((61,))
    with pytest.raises(ValueError, match="outside"):
        target_week(stages, 56)


@pytest.mark.pr_critical
def test_rank_operator_is_deterministic_and_exclusive(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from experiment_gen2_fax_chain import allocate

    pool = list(range(128))
    assert allocate(pool, ("A",)) == {"A": pool[:64]}
    assert allocate(pool, ("A", "B")) == {"A": pool[::2], "B": pool[1::2]}
    with pytest.raises(ValueError, match="duplicate"):
        allocate(pool[:-1] + [4], ("A", "B"))
    with pytest.raises(ValueError, match="Incomplete"):
        allocate(pool[:64], ("A", "B"))


def initial(folder, *, overlap=False):
    ref, l2, db = (folder / f"{label}.sqlite" for label in ("seed", "l2", "l5"))
    from beta_engine.experiment_gen2.fax_windows import OVERLAP_WEEKS

    option = "--overlap" if overlap else "--chain"
    flags = {"overlap": True} if overlap else {"chain": True}
    seed = json.loads(run(folder, "seed", "fax_seed", ref, "--population", "1040", "--pair", option)[-1])
    assert seed["selected"] == sorted(OVERLAP_WEEKS if overlap else EVENT_WEEK)
    print(json.dumps({"seed": seed}), flush=True)
    run(folder, "extract", "season", "l2-replay", ref, l2, "--start-seq", "1000",
        "--compress", "--log", folder / "l2.jsonl")
    migration = json.loads(run(folder, "migrate", "season", "l5-migrate", l2, db, **flags)[-1])
    assert migration["revision_id"] == seed["revision"]
    root, reports = migration["root"], {}
    for phase in ("prepare", "draw", "reject", "adopt", "recover", "partial", "play", "publish"):
        reports[phase] = item = json.loads(run(
            folder, phase, "fax_saved", phase, db,
            workers=phase in {"prepare", "draw", "partial", "play"}, **flags,
        )[-1])
        assert item["start"] == root
        root = item["end"]
    assert reports["prepare"]["population"] == 1040
    assert len(reports["reject"]["rejected"]) == 26 and len(reports["draw"]["rejected"]) == 4
    assert reports["adopt"]["pending"] == 2 and reports["play"]["log"] == reports["partial"]["log"]
    assert reports["play"]["played"] == reports["publish"]["played"]
    assert reports["publish"]["week"] == 14
    assert sum(r.get("parallel_checked", 0) for r in reports.values()) == 223
    return db, root, reports["play"]["played"]


def report(week, played, close):
    assert set(played) == {eid for eid, w in EVENT_WEEK.items() if w == week}
    assert close["w"] == week + 1 and close["ranking"] != close["without"]
    assert sum(v["award_rows"] for v in played.values()) == close["counted"]
    assert sum(v["points"] for v in played.values()) == close["points"]
    summary = {e: [p["matches"], p["rallies"], p["points"], p["champion"]] for e, p in played.items()}
    changes = {eid: [len(v["direct"]), v["entered"], v["displaced"]] for eid, v in close["decisions"].items()}
    assert set(changes) == {eid for eid, w in EVENT_WEEK.items() if w == week + 7}
    print(json.dumps({"week": week, "played": summary, "counted": close["counted"],
                      "ranking": close["ranking"], "control": close["without"], "next": changes}), flush=True)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_CHAIN") != "1", reason="Opt-in long FAX")
def test_chain(tmp_path):
    db, root, first = initial(tmp_path)
    denied = 30

    def phase(name, w):
        nonlocal root, denied
        raw = run(tmp_path, f"{name}-{w}", "fax_chain", name, w, db, workers=name == "play", chain=True)
        item = json.loads(raw[-1])
        assert item["start"] == root and item["phase"] == name
        root = item["end"]
        denied += len(item["rejected"])
        return item

    changes, records = {}, {}
    for week in tuple(TARGETS)[1:]:
        draw = phase("draw", week)
        if week == 20:
            report(13, first, draw["initial"])
            changes = draw["initial"]["decisions"]
        adopt = phase("adopt", week)
        assert adopt["draw_save"] == draw["revision"]
        assert adopt["fields"] == draw["fields"] and adopt["draws"] == draw["draws"]
        played = phase("play", week)
        assert played["position"] == [0, week + 1]
        assert set(played["direct"]) == set(changes)
        for eid, row in changes.items():
            assert set(row["direct"]) == set(played["direct"][eid])
            assert set(row["entered"]) <= set(played["direct"][eid])
        report(week, played["played"], played["close"])
        records[str(week)] = played["records"]
        changes = played["close"]["decisions"]

    end = phase("boundary", 61)
    print(json.dumps({"boundary": end}), flush=True)
    assert end["position"] == [1, 1] and end["last"] != end["incoming"]
    before = sha(db)
    audit = phase("audit", 61)
    assert audit["end"] == end["end"] and audit["checkpoint"] == end["checkpoint"]
    assert audit["incoming"] == end["incoming"] and audit["last"] == end["last"]
    assert all(audit["records"][k] == v for k, v in records.items())
    assert sha(db) == before
    print(json.dumps({"audit": audit, "rejected": denied, "bytes": db.stat().st_size, "sha": before}), flush=True)
