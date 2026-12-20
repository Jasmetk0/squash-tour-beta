from pathlib import Path
import json
import sys
import time
import resource
from contextlib import closing

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, two_finals_document
from tools import bench_fax_v03_full_season as bench

from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

counts = {"individual_calls": 0, "individual_seconds": 0.0, "batch_calls": 0,
          "closed_batch_calls": 0, "batch_rows": 0, "batch_seconds": 0.0}
former = L5Runtime.history_receipt
def counted(self, command_id):
    started = time.perf_counter()
    counts["individual_calls"] += 1
    try:
        return former(self, command_id)
    finally:
        counts["individual_seconds"] += time.perf_counter() - started
L5Runtime.history_receipt = counted
batch = getattr(L5Runtime, "iter_history_receipts", None)
if batch is not None:
    def counted_batch(self, command_ids):
        ids = tuple(command_ids)
        counts["batch_calls"] += 1
        if self.closed["tour.receipts"].base and set(ids) - {r.command_id for r in self.signed.receipts}:
            counts["closed_batch_calls"] += 1
        started = time.perf_counter()
        try:
            for receipt in batch(self, ids):
                counts["batch_rows"] += 1
                yield receipt
        finally:
            counts["batch_seconds"] += time.perf_counter() - started
    L5Runtime.iter_history_receipts = counted_batch

output = Path(sys.argv[1])
clock = RunCalendar(52, 1, 2030, 2)
document = two_finals_document(clock)
bench.RunCalendar.fax_default = lambda **kw: clock
bench.load_fax_v03_design = lambda: {}
bench.build_fax_v03_multi_season_portfolio_document = lambda *a, **kw: document
bench.build_fax_v03_portfolio_document = lambda *a, **kw: synthetic_document(clock)
result = bench.run_benchmark(players=72, seed=802, db_path=output.with_suffix(".sqlite"),
    verbose=False, planned_seasons=2, target_ordinal=67, verify_reopen_restore=True)
assert result["sporting_counts"]["persisted_matches_played"] == 48
assert result["sporting_counts"]["finals_matches_played"] == 30
restore = result["integrity"]["restore_check"]
assert restore["scope"] == "isolated_sqlite_backup"
if batch is not None:
    assert counts["closed_batch_calls"] > 0 and counts["batch_rows"] > 0, counts
print("RECEIPT OBSERVATIONS", json.dumps(counts, sort_keys=True), flush=True)
report = {"saved_state_digest": result["saved_state_digest"],
          "final_head_id": result["integrity"]["final_head_id"],
          "final_head_root": result["integrity"]["final_head_root"],
          "ranking": result["integrity"]["final_ranking_fingerprint"],
          "sporting_counts": result["sporting_counts"],
          "restore_identity": {k:v for k,v in restore.items() if not k.endswith("_s")},
          "finals_reservations": result["finals_reservations"],
          "totals": result["totals"], "sqlite": result["sqlite"]}
output.write_text(json.dumps(report, sort_keys=True))
print("RESULT", json.dumps({k:v for k,v in report.items() if k != "finals_reservations"}, sort_keys=True), flush=True)
