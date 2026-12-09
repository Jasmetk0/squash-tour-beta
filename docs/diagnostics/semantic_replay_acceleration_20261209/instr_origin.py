import sys, runpy, collections, time, json, traceback
sys.path[:0] = ['src', '.', 'tests/api']
from beta_engine.infrastructure.db import calendar_tour as ct, calendar_global_slot_origins as go
stats = collections.Counter(); times = collections.Counter()
orig = ct._origin_inputs
def wrapped(row, cache, *, with_health=False, _decode_tour=True):
    caller = sys._getframe(1); site = f"{caller.f_code.co_name}:{caller.f_lineno}"
    key = (row.run_id, row.branch_id, row.revision_id, ct.row_text_sha256(row, 'payload_json'), with_health)
    hit = cache is not None and key in cache
    other = cache is not None and key[:4] + (not with_health,) in cache
    t = time.perf_counter(); r = orig(row, cache, with_health=with_health, _decode_tour=_decode_tour)
    d = time.perf_counter() - t
    k = (site, 'hit' if hit else ('miss-other-health-cached' if other else 'miss'), with_health, _decode_tour, cache is None)
    stats[k] += 1; times[k] += d
    return r
ct._origin_inputs = wrapped; go._origin_inputs = wrapped
import atexit
@atexit.register
def report():
    for k, v in sorted(stats.items(), key=lambda x: -times[x[0]]):
        print(f"ORIGIN {k} n={v} t={times[k]:.2f}", flush=True)
# The wrapped harness is fixed; the remaining arguments are passed to it.
HARNESS = 'scripts/profile_cold_lineage_phases.py'
sys.argv = [HARNESS] + sys.argv[1:]
runpy.run_path(HARNESS, run_name='__main__')
