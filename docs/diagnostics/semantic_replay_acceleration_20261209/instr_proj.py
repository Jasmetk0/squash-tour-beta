import sys, runpy, time, json
sys.path[:0] = ['src', '.', 'tests/api']
from beta_engine.infrastructure.db import calendar_tour as ct
texts = {}
orig = ct._retain_origin_projection
def retain(cache, key, projection):
    orig(cache, key, projection)
    if key in cache: texts[key] = cache[key][1]
ct._retain_origin_projection = retain
import atexit
@atexit.register
def bench():
    sizes = [len(t) for t in texts.values()]
    print('PROJ n', len(texts), 'total MB', sum(sizes) / 1e6, 'max MB', max(sizes) / 1e6, flush=True)
    # The binary-serializer comparison quoted in the report was run with the
    # version of this file in commit 6b5f813; it is left out of the kept copy
    # because SonarCloud rates any binary deserializer as a security issue.
    data = list(texts.values())
    t = time.perf_counter()
    for _ in range(3):
        out = [json.loads(d) for d in data]
    print('PROJ json', round((time.perf_counter() - t) / 3, 3), 's per pass', 'MB', round(sum(len(d) for d in data) / 1e6, 1), 'decoded', len(out), flush=True)
# The wrapped harness is fixed; the remaining arguments are passed to it.
HARNESS = 'scripts/profile_cold_lineage_phases.py'
sys.argv = [HARNESS] + sys.argv[1:]
runpy.run_path(HARNESS, run_name='__main__')
