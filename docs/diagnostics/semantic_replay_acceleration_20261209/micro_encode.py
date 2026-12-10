"""Micro: original vs composed canonical encoding of the real W16 checkpoint (cold and warm)."""
import argparse, gc, json, pathlib, sqlite3, sys, time, resource
_ap = argparse.ArgumentParser(description=__doc__)
_ap.add_argument('sqlite', type=pathlib.Path, help='W16 fixture SQLite file (opened read-only)')
_db = _ap.parse_args().sqlite.resolve(strict=True)
sys.path[:0] = ['src', '.']
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
from beta_engine.domain.tournaments import calendar_global_slots as slots
c = sqlite3.connect(_db.as_uri() + '?mode=ro', uri=True)
raw = c.execute('select payload_json from calendar_player_sporting_checkpoints').fetchone()[0]
t = time.perf_counter(); cp = parse_checkpoint_json(raw); print('parse', round(time.perf_counter() - t, 2), flush=True)
del raw
def canon(v): return json.dumps(v, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
def timed(label, f, n=1):
    gc.collect(); best = None
    for _ in range(n):
        t = time.perf_counter(); r = f(); d = time.perf_counter() - t
        best = d if best is None else min(best, d)
    print(f'{label:45s} {best:8.2f}s', flush=True); return r
have = hasattr(slots, 'model_bytes')
orig = timed('original whole', lambda: canon(cp.model_dump(mode='json')))
timed('original per event', lambda: [canon(e.model_dump(mode='json')) for e in cp.events])
if have:
    from beta_engine.domain import canonical_records as rec
    with slots.global_replay_projection_scope():
        r = timed('composed whole (cold memo)', lambda: rec.model_bytes(cp)); assert r == orig
        timed('composed whole (warm, identity)', lambda: rec.model_bytes(cp))
        t = time.perf_counter(); gc.collect(); print('gc.collect with memo', round(time.perf_counter() - t, 2))
    with slots.global_replay_projection_scope():
        timed('composed per event (cold memo)', lambda: [rec.model_bytes(e) for e in cp.events])
        timed('composed per event+core (warm)', lambda: [rec.model_bytes_and_core(e) for e in cp.events])
t = time.perf_counter(); gc.collect(); print('gc.collect no memo', round(time.perf_counter() - t, 2))
print('events', len(cp.events), 'rss MiB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)
