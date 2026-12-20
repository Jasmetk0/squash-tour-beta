from pathlib import Path
from types import SimpleNamespace
import gc
import json
import sys
import tracemalloc

from beta_engine.experiment_gen2 import runtime_l5
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, two_finals_document
from tools import bench_fax_v03_full_season as bench

output = Path(sys.argv[1])
# Model a persistent cache receiving 256 distinct one-MiB encoded records
# with the match objects still live, and a private step boundary every eight.
# This measures encoded-buffer retention, not the memory of real match models.
runtime = runtime_l5.L5Runtime.__new__(runtime_l5.L5Runtime)
runtime.state = None
runtime.cp = SimpleNamespace(events=())
runtime.head_id = "head"
runtime._result_fps = {}
memo = {}
runtime._persist = ({"fingerprints": {}, "tournaments": {}, "result_match_json": memo},
                    {"identity": {}})
held = [object() for _ in range(256)]
tracemalloc.start()
for i, item in enumerate(held):
    memo[id(item)] = (item, bytes([i]) * (1024 * 1024))
    if (i + 1) % 8 == 0:
        runtime._prune_scope()
retained = sum(len(encoded) for _, encoded in memo.values())
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
if hasattr(runtime_l5, "MAX_L5_RESULT_MATCH_CACHE_BYTES"):
    assert retained <= runtime_l5.MAX_L5_RESULT_MATCH_CACHE_BYTES
else:
    assert retained == 256 * 1024 * 1024
del runtime, held, memo
gc.collect()

# Deliberately force the candidate to recompute evicted pure encodings during a
# real small career; no default-cap throughput claim is made from this pair.
evictions = [0]
stress_cap = None
if hasattr(runtime_l5, "_trim_result_match_cache"):
    stress_cap = 16 * 1024
    runtime_l5.MAX_L5_RESULT_MATCH_CACHE_BYTES = stress_cap
    original = runtime_l5._trim_result_match_cache
    def counted(cache):
        before = len(cache)
        original(cache)
        evictions[0] += before - len(cache)
    runtime_l5._trim_result_match_cache = counted

clock = RunCalendar(52, 1, 2030, 2)
document = two_finals_document(clock)
bench.RunCalendar.fax_default = lambda **kw: clock
bench.load_fax_v03_design = lambda: {}
bench.build_fax_v03_multi_season_portfolio_document = lambda *a, **kw: document
bench.build_fax_v03_portfolio_document = lambda *a, **kw: synthetic_document(clock)
result = bench.run_benchmark(players=72, seed=802, db_path=output.with_suffix(".sqlite"),
    verbose=False, planned_seasons=2, target_ordinal=67, verify_reopen_restore=False)
assert result["sporting_counts"]["finals_matches_played"] == 30
report = {"retained_encoded_bytes": retained, "retention_peak_bytes": peak,
          "stress_cap_bytes": stress_cap, "forced_evictions": evictions[0],
          "saved_state_digest": result["saved_state_digest"],
          "final_head_id": result["integrity"]["final_head_id"],
          "final_head_root": result["integrity"]["final_head_root"],
          "sporting_counts": result["sporting_counts"],
          "finals_reservations": result["finals_reservations"]}
output.write_text(json.dumps(report, sort_keys=True))
print("RESULT", json.dumps({k:v for k,v in report.items() if k != "finals_reservations"}, sort_keys=True), flush=True)
