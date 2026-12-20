from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter
import hashlib
import json
import sys
import tracemalloc

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document, two_finals_document
from tools import bench_fax_v03_full_season as bench

output = Path(sys.argv[1])
# Real compressed SQLite blobs, synthetic 32 MiB logical read. No private career.
with closing(L5Store(output.with_suffix(".blobs.sqlite"), create=True)) as store:
    ids = tuple(store.put_blob(json.dumps({"row": i, "text": "x" * (256 * 1024)}))
                for i in range(128))
    def read_digest():
        h = hashlib.sha256()
        if hasattr(store, "iter_blobs"):
            for digest, text in store.iter_blobs(ids):
                h.update(text.encode())
        else:
            blobs = store.get_blobs(ids)
            for digest in ids:
                h.update(blobs[digest].encode())
        return h.hexdigest()
    samples = []
    for _ in range(3):
        start = perf_counter()
        blob_digest = read_digest()
        samples.append(perf_counter() - start)
    tracemalloc.start()
    assert read_digest() == blob_digest
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

clock = RunCalendar(52, 1, 2030, 2)
document = two_finals_document(clock)
bench.RunCalendar.fax_default = lambda **kw: clock
bench.load_fax_v03_design = lambda: {}
bench.build_fax_v03_multi_season_portfolio_document = lambda *a, **kw: document
bench.build_fax_v03_portfolio_document = lambda *a, **kw: synthetic_document(clock)
start = perf_counter()
result = bench.run_benchmark(players=72, seed=802, db_path=output.with_suffix(".sqlite"),
    verbose=False, planned_seasons=2, target_ordinal=67, verify_reopen_restore=True)
assert result["sporting_counts"]["finals_matches_played"] == 30
restore = result["integrity"]["restore_check"]
assert restore["scope"] == "isolated_sqlite_backup"
report = {"blob_median_seconds": median(samples), "blob_samples": samples,
          "blob_peak_bytes": peak, "blob_digest": blob_digest,
          "career_seconds": perf_counter() - start,
          "reopen_seconds": result["totals"]["cold_reopen_s"],
          "saved_state_digest": result["saved_state_digest"],
          "final_head_id": result["integrity"]["final_head_id"],
          "final_head_root": result["integrity"]["final_head_root"],
          "sporting_counts": result["sporting_counts"],
          "restore_identity": {k:v for k,v in restore.items() if not k.endswith("_s")},
          "finals_reservations": result["finals_reservations"]}
output.write_text(json.dumps(report, sort_keys=True))
print("RESULT", json.dumps({k:v for k,v in report.items() if k != "finals_reservations"}, sort_keys=True), flush=True)
