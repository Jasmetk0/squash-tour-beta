import json
import pathlib
import statistics
import sys

root = pathlib.Path(sys.argv[1])
labels = ("a1", "b1", "b2", "a2")
rows = {label: json.loads((root / (label + ".json")).read_text()) for label in labels}
a = rows["a1"]
for label, row in rows.items():
    for key in ("saved_state_digest", "sporting_counts", "finals_reservations"):
        assert row[key] == a[key], (label, key)
    for key in ("final_head_id", "final_head_root", "final_ranking_fingerprint", "final_week"):
        assert row["integrity"][key] == a["integrity"][key], (label, key)
    assert row["config"]["target_ordinal"] == 78
    assert row["config"]["players"] == 1040
    assert row["config"]["planned_seasons"] == 2
    assert row["config"]["slot_workers_requested"] == "1"
    assert row["weeks"] and len(row["weeks"]) == 10
    print("LEG", label, json.dumps({"totals": row["totals"], "sqlite": row["sqlite"],
         "phase_timers": row["phase_timers"], "counts": row["sporting_counts"],
         "serialization": row["serialization"], "weeks": row["weeks"]}, sort_keys=True))
print("IDENTICAL: four overlap legs, complete Saved root/digest/ranking and match counts",
      a["integrity"]["final_head_root"], flush=True)
for key in ("total_wall_s", "total_cpu_s", "peak_rss_mb"):
    av = statistics.mean(rows[k]["totals"][key] for k in ("a1", "a2"))
    bv = statistics.mean(rows[k]["totals"][key] for k in ("b1", "b2"))
    print("OVERLAP_ABBA", key, av, bv, (bv / av - 1) * 100, flush=True)
for key in ("wall_s", "slot_s", "entry_s", "draw_s", "confirm_s", "transition_s"):
    av = statistics.mean(sum(w[key] for w in rows[k]["weeks"]) for k in ("a1", "a2"))
    bv = statistics.mean(sum(w[key] for w in rows[k]["weeks"]) for k in ("b1", "b2"))
    print("WEEK_PHASE_ABBA", key, av, bv, (bv / av - 1) * 100 if av else None, flush=True)
opens = {label: json.loads((root / ("open-" + label + ".json")).read_text()) for label in labels}
for label, o in opens.items():
    for key in ("head_id", "head_root", "checkpoint_fingerprint", "tour_fingerprint", "ordinal"):
        assert o[key] == opens["a1"][key], (label, key)
    assert o["head_root"] == a["integrity"]["final_head_root"]
for key in ("wall_s", "cpu_s", "peak_rss_kb"):
    av = statistics.mean(opens[k][key] for k in ("a1", "a2"))
    bv = statistics.mean(opens[k][key] for k in ("b1", "b2"))
    print("COLD_OPEN_ABBA", key, av, bv, (bv / av - 1) * 100, flush=True)
