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
observed = {"grouped_calls": 0, "grouped_matches": 0, "clean_calls": 0}
original = getattr(L5Runtime, "grouped_match_details", None)
if original is not None:
    def counted(self, ids):
        ids = tuple(ids)
        observed["grouped_calls"] += 1
        if not (self.pending or self.sink.pending or self._replay or self.store.db.in_transaction):
            observed["clean_calls"] += 1
        result = original(self, ids)
        observed["grouped_matches"] += len(result)
        return result
    L5Runtime.grouped_match_details = counted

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
if original is not None:
    assert observed["clean_calls"] > 0 and observed["grouped_matches"] > 0, observed
print("GROUPED OBSERVATIONS", json.dumps(observed), flush=True)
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
