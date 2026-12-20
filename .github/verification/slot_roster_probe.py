from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace
import hashlib
import json
import sys

from beta_engine.domain.players.calendar_native_competition import terminal_players
from tests.domain.test_calendar_native_competition import fixture
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import (
    synthetic_document, two_finals_document,
)
from tools import bench_fax_v03_full_season as bench

output = Path(sys.argv[1])
cp, _ = fixture()
players = tuple(cp.players[i % len(cp.players)].model_copy(
    update={"player_id": f"perf-{i:04d}"}) for i in range(1040))
matches = tuple(SimpleNamespace(effects=tuple(
    SimpleNamespace(player_id=players[(i * 3 + j) % len(players)].player_id,
                    form_after=players[(i * 3 + j) % len(players)].current_form,
                    sharpness_after=players[(i * 3 + j) % len(players)].match_sharpness,
                    fatigue_after=players[(i * 3 + j) % len(players)].long_term_fatigue)
    for j in (0, 1))) for i in range(64))
# Alternate repeated measurements and check absolute after-state. Synthetic effect
# volume is deliberately fixed; this is not a full-slot performance estimate.
samples = []
for _ in range(5):
    start = perf_counter()
    for _ in range(60):
        folded = terminal_players(players, matches)
    samples.append((perf_counter() - start) / 60)
digest = hashlib.sha256("\n".join(p.model_dump_json() for p in folded).encode()).hexdigest()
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
report = {"fold_median_seconds": median(samples), "fold_samples": samples,
          "fold_digest": digest, "career_seconds": perf_counter() - start,
          "saved_state_digest": result["saved_state_digest"],
          "final_head_id": result["integrity"]["final_head_id"],
          "final_head_root": result["integrity"]["final_head_root"],
          "sporting_counts": result["sporting_counts"],
          "finals_reservations": result["finals_reservations"]}
output.write_text(json.dumps(report, sort_keys=True))
print("RESULT", json.dumps({k:v for k,v in report.items() if k != "finals_reservations"}, sort_keys=True), flush=True)
