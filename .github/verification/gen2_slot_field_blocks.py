"""Isolated generated native-writer acceptance; never reads a private career."""
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from statistics import median
from unittest.mock import patch

mode = sys.argv[1]
if mode == "summary":
    root = Path(sys.argv[2])
    reports = [json.loads((root / (leg + ".json")).read_text()) for leg in ("a1", "b1", "b2", "a2")]
    for r in reports[1:]:
        for key in ("saved_state_digest", "sporting_counts", "finals_reservations"):
            assert r[key] == reports[0][key], key
        for key in ("final_head_id", "final_head_root", "final_ranking_fingerprint", "final_week"):
            assert r["integrity"][key] == reports[0]["integrity"][key], key
    rows = []
    for r in reports:
        rows.append(dict(wall=r["totals"]["total_wall_s"], cpu=r["totals"]["total_cpu_s"],
                         rss=r["totals"]["peak_rss_kb"], slots=r["next_slot"], native=r["serialization"]))
    print("Exact four-leg state parity:", reports[0]["saved_state_digest"])
    print("Generated sporting counts:", json.dumps(reports[0]["sporting_counts"], sort_keys=True))
    for label, row in zip(("A1", "B1", "B2", "A2"), rows):
        print(label, json.dumps(row, sort_keys=True))
    assert all(r["native"]["composed_slots"] == rows[0]["native"]["composed_slots"] for r in rows)
    assert all(r["native"]["reused_results"] == rows[0]["native"]["reused_results"] for r in rows)
    assert max(rows[i]["native"]["calls"] for i in (1, 2)) < min(rows[i]["native"]["calls"] for i in (0, 3))
    for name in ("wall", "cpu", "rss", "preview_s", "execute_s", "save_s"):
        values = [r[name] if name in r else r["slots"][name] for r in rows]
        a, b = median([values[0], values[3]]), median(values[1:3])
        print(f"{name}: A={a:.4f} B={b:.4f} delta={(b/a-1)*100:.2f}%" if a else f"{name}: zero baseline")
    sys.exit(0)

from tools import bench_fax_v03_full_season as bench
from beta_engine.experiment_gen2.native_encoding import _load
assert _load()(True) == b'true'
db, out = map(Path, sys.argv[2:4])
if mode == "small":
    from tests.experiment_gen2.test_native_finals_reservation import two_finals_document
    clock = bench.RunCalendar(52, 1, 2030, 2)
    doc = two_finals_document(clock)
    with (
        patch.object(bench.RunCalendar, "fax_default", return_value=clock),
        patch.object(bench, "load_fax_v03_design", return_value={}),
        patch.object(bench, "build_fax_v03_multi_season_portfolio_document", return_value=doc),
    ):
        result = bench.run_benchmark(players=72, seed=802, db_path=db, verbose=False,
                                     planned_seasons=2, target_ordinal=67)
    assert result["serialization"]["calls"] > 0
    assert result["serialization"]["verified"] > 0
    restore = result["integrity"]["restore_check"]
    assert restore and result["sporting_counts"]["persisted_matches_played"] == 48
    for key in ("restore_s", "copy_s"):
        restore.pop(key)
    # Both trees descend from #2336; keep the restored root in the exact witness.
    assert len(restore["restored_head_root"]) == 64
    with closing(sqlite3.connect(db)) as conn:
        rev = conn.execute("SELECT revision_id, root FROM l5_revisions ORDER BY branch_id, sequence").fetchall()
        blobs = conn.execute("SELECT digest FROM l5_blobs ORDER BY digest").fetchall()
    witness = dict(integrity=result["integrity"], revisions=len(rev), blobs=len(blobs),
                   lineage_digest=bench.canonical_hash(rev), blob_digest=bench.canonical_hash(blobs),
                   sporting_counts=result["sporting_counts"], saved_state_digest=result["saved_state_digest"],
                   reservations_digest=bench.canonical_hash(result["finals_reservations"]))
    assert result["serialization"]["composed_slots"] > 0
    print("Small compiled verified serialization", result["serialization"], flush=True)
    out.write_text(json.dumps(witness,sort_keys=True))
elif mode in ("generate", "play"):
    slot = dict(preview_s=0.0, execute_s=0.0, save_s=0.0, commands=0)
    original = bench._exec_and_save
    def track(rt, action, command_id, **kwargs):
        timers = kwargs["timers"]
        keys = ("preview_s", "execute_s", "save_s")
        before = {k: timers.get(k, 0.0) for k in keys}
        value = original(rt, action, command_id, **kwargs)
        if action == "next-slot":
            for k in keys:
                slot[k] += timers.get(k, 0.0) - before[k]
            slot["commands"] += 1
        return value
    bench._exec_and_save = track
    result = bench.run_benchmark(players=1040, seed=2030001, planned_seasons=2,
                                 target_ordinal=68 if mode == "generate" else 71,
                                 db_path=db, verify_reopen_restore=False)
    assert result["serialization"]["calls"] > 0, "native writer did not execute"
    assert result["serialization"]["bytes"] > 0
    assert result["serialization"]["composed_slots"] > 0
    assert result["serialization"]["reused_results"] > 0
    assert slot["commands"] > 0
    result["next_slot"] = slot
    out.write_text(json.dumps(result,sort_keys=True))
    print("native serialization", result["serialization"], "next-slot phases", slot, flush=True)
else:
    raise ValueError(mode)
