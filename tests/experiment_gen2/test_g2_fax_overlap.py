"""One signed batch for four simultaneous actions, including a real draw."""

import json
import os
import sys

import pytest

from beta_engine.experiment_gen2.fax_entry import Calendar
from beta_engine.experiment_gen2.fax_windows import (
    OVERLAP, OVERLAP_WEEKS, checked_parts, concurrent, single_action,
)
from tests.experiment_gen2.test_g2_fax_chain import initial
from tests.experiment_gen2.test_g2_fax_saved import ROOT, run, sha


@pytest.mark.pr_critical
def test_actual_calendar_contains_four_simultaneous_decisions_and_a_notice(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from experiment_gen2_fax_seed import document

    doc = document(True, overlap=True)
    marked = {e.source_entity_id: e.payload for e in doc.entities
              if "native_announcement_week" in e.payload.get("event_level_overrides", {})}
    assert sorted(marked) == doc.provenance["selected"] == sorted(OVERLAP_WEEKS)
    for eid, event in marked.items():
        w = OVERLAP_WEEKS[eid]
        assert event["season_week"] == w == 1 + (int(eid[-3:]) - 1) * 61 // 80
        assert event["event_level_overrides"]["native_announcement_week"]["week"] == w - 8
    schedule = concurrent(OVERLAP)
    assert sum(map(len, schedule.values())) == 24
    assert schedule[19] == {"fax-main": 26, "fax-close-main": 25, "fax-qualification": 24, "fax-draw": 20}
    assert schedule[20] == {"fax-main": 27, "fax-close-main": 26, "fax-qualification": 25}
    assert schedule[21] == {"fax-close-main": 27, "fax-qualification": 26}
    assert concurrent(reversed(OVERLAP)) == schedule
    assert Calendar(None, {}).operations(19) == {"fax-draw": 20}
    assert Calendar(None, {}, chain=True).operations(19) == {"fax-draw": 20}
    with pytest.raises(ValueError, match="only once"):
        concurrent((20, 20))


@pytest.mark.pr_critical
def test_atomic_shape_rejects_split_missing_extra_or_injected_draw():
    due = concurrent(OVERLAP)[19]
    data = {action: {} for action in due}
    assert single_action(due) == "fax-window" and checked_parts(due, "fax-window", data) == data
    for action in due:
        with pytest.raises(ValueError, match="outside"):
            checked_parts(due, action, {})
        with pytest.raises(ValueError, match="include every"):
            checked_parts(due, "fax-window", {k: v for k, v in data.items() if k != action})
    for invalid in ({**data, "other": {}}, {**data, "fax-main": []}, {**data, "fax-draw": {"seed": 1}}):
        with pytest.raises(ValueError):
            checked_parts(due, "fax-window", invalid)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_WINDOWS") != "1", reason="Opt-in long FAX")
def test_simultaneous_windows(tmp_path):
    db, root, played = initial(tmp_path, overlap=True)
    reports = {}
    print(json.dumps({"w13": {k: [r["matches"], r["rallies"], r["points"]] for k, r in played.items()}}),
          flush=True)
    for phase in ("window", "recover", "first", "second", "audit"):
        before = sha(db)
        lines = run(tmp_path, f"overlap-{phase}", "fax_overlap", phase, db,
                    workers=phase in {"first", "second"}, overlap=True)
        row = reports[phase] = json.loads(lines[-1])
        print(json.dumps(row, sort_keys=True), flush=True)
        assert row["phase"] == phase and row["start"] == root
        if phase == "audit":
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    a, b = reports["window"], reports["recover"]
    assert a["week"] == b["week"] == 19 and a["end"] != b["end"]
    assert a["window"] == b["window"] == reports["first"]["weeks"]["19"]["window"]
    assert a["preview"] == b["preview"] and len(a["denied"]) == 8
    assert reports["first"]["weeks"]["19"]["source"] == b["revision"]
    assert reports["first"]["week"] == 24
    assert reports["second"]["week"] == reports["audit"]["week"] == 28
    assert reports["second"]["cp"] == reports["audit"]["cp"]
    assert reports["audit"]["sqlite"] == "ok" and reports["audit"]["replay"]["anchor"] == "not-used"
    print(json.dumps({"bytes": db.stat().st_size, "sha": sha(db),
                      "negative": 30 + sum(len(item["denied"]) for item in reports.values())}), flush=True)
