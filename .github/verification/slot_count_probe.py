from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace
import hashlib
import json
import sys
import tracemalloc

from beta_engine.domain.players import calendar_native_competition as native
from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint, GlobalSlot
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, two_finals_document
from tools import bench_fax_v03_full_season as bench

output = Path(sys.argv[1])
# Projection-only workload: 120 fully accepted 48-match slots, followed by
# a slot scheduling 64 new matches. No fake sporting data enters the real run below.
slots = tuple(GlobalSlot.model_construct(accepted=tuple(object() for _ in range(48)))
              for _ in range(120))
checkpoint = GlobalCompetitionCheckpoint.model_construct(
    competition_root=SimpleNamespace(played_continuations=()), events=slots)
count_fn = getattr(native, "count_played_continuations", None)

def sequences():
    if count_fn is None:
        # Exact pre-change sequence-count expression from _freeze_slot.
        return tuple(len(checkpoint.played_continuations) + i + 1 for i in range(64))
    count = count_fn(checkpoint)
    return tuple(count + i + 1 for i in range(64))

expected = tuple(range(5761, 5825))
assert sequences() == expected
samples = []
for _ in range(5):
    start = perf_counter()
    for _ in range(12):
        actual = sequences()
    samples.append((perf_counter() - start) / 12)
tracemalloc.start()
actual = sequences()
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
sequence_digest = hashlib.sha256(json.dumps(actual).encode()).hexdigest()
clock = RunCalendar(52, 1, 2030, 2)
document = two_finals_document(clock)
bench.RunCalendar.fax_default = lambda **kw: clock
bench.load_fax_v03_design = lambda: {}
bench.build_fax_v03_multi_season_portfolio_document = lambda *a, **kw: document
bench.build_fax_v03_portfolio_document = lambda *a, **kw: synthetic_document(clock)
start = perf_counter()
result = bench.run_benchmark(players=72, seed=802, db_path=output.with_suffix(".sqlite"),
    verbose=False, planned_seasons=2, target_ordinal=67, verify_reopen_restore=False)
assert result["sporting_counts"]["finals_matches_played"] == 30
report = {"sequence_median_seconds": median(samples), "sequence_samples": samples,
          "sequence_peak_bytes": peak, "sequence_digest": sequence_digest,
          "career_seconds": perf_counter() - start,
          "saved_state_digest": result["saved_state_digest"],
          "final_head_id": result["integrity"]["final_head_id"],
          "final_head_root": result["integrity"]["final_head_root"],
          "sporting_counts": result["sporting_counts"],
          "finals_reservations": result["finals_reservations"]}
output.write_text(json.dumps(report, sort_keys=True))
print("RESULT", json.dumps({k:v for k,v in report.items() if k != "finals_reservations"}, sort_keys=True), flush=True)
