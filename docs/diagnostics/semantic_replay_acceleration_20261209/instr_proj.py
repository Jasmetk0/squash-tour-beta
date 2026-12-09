import sys, runpy, time, json, pickle, marshal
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
    vals = [json.loads(t) for t in texts.values()]
    pk = [pickle.dumps(v, protocol=5) for v in vals]; ms = [marshal.dumps(v) for v in vals]
    for name, f, data in (('json', json.loads, list(texts.values())), ('pickle', pickle.loads, pk), ('marshal', marshal.loads, ms)):
        t = time.perf_counter()
        for _ in range(3):
            out = [f(d) for d in data]
        print('PROJ', name, round((time.perf_counter() - t) / 3, 3), 's per pass', 'MB', round(sum(len(d) for d in data) / 1e6, 1), 'equal', out == vals, flush=True)
sys.argv = [sys.argv[1]] + sys.argv[2:]
runpy.run_path(sys.argv[0], run_name='__main__')
