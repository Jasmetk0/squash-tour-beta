"""Phase 7 diagnostic. Aggregate only; never print request contents or store DB artifacts."""
from collections import defaultdict
from contextlib import contextmanager
import cProfile
import json
import os
from pathlib import Path
import pstats
import resource
import sys
import tempfile
import time
from urllib import request
from urllib.parse import urlsplit
from unittest.mock import patch

from tests.api import test_saved_v2_long_seasons as case
from tests.api.test_saved_revision_history_api import ApiServer
import uvicorn


def usage():
    fields = dict(line.split(': ') for line in Path('/proc/self/io').read_text().splitlines())
    return [time.monotonic(), time.process_time(), *[int(fields[k]) for k in ('read_bytes', 'write_bytes', 'rchar', 'wchar')]]


def diff(start):
    return [round(x-y, 5) for x,y in zip(usage(), start)]


def emit(kind, obj):
    print("P7", kind, json.dumps(obj, separators=(',',':')), flush=True)


def route(req):
    if not isinstance(req, request.Request):
        return "comparison" if "/seasons" in str(req) else "other"
    path = urlsplit(req.full_url).path
    name = path.split('/')[-1]
    if name == 'calendar-tour':
        return 'inspect'
    if name in ('execute','preview','save','restore','extend','history'):
        return name
    return "other"


@contextmanager
def observe(root, phase):
    old = request.urlopen
    thread_run = uvicorn.Server.run
    profiles = []
    calls = defaultdict(list)
    peaks = defaultdict(int)
    start = usage()

    def run(*a, **kw):
        prof = cProfile.Profile()
        profiles.append(prof)
        return prof.runcall(thread_run, *a, **kw)

    def opened(req, *args, **kwargs):
        tag = route(req)
        initial = usage()
        try:
            return old(req, *args, **kwargs)
        finally:
            calls[tag].append(diff(initial))
            for path in root.glob('*.sqlite*'):
                try:
                    peaks[path.suffix] = max(peaks[path.suffix], path.stat().st_size)
                except FileNotFoundError:
                    pass

    with patch.object(request, 'urlopen', opened), patch.object(uvicorn.Server, 'run', run if os.getenv("P7_CPU") else thread_run):
        yield
    end = diff(start)
    totals = {k:[len(v), *[round(sum(a), 4) for a in zip(*v)]] for k,v in calls.items()}
    emit(phase, dict(rows=totals, usage=end, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     peak_sampled=peaks, profile=bool(profiles)))
    if profiles:
        stats = pstats.Stats(*profiles)
        items = [[Path(k[0]).name+':'+str(k[1])+':'+k[2], v[1], round(v[2],4), round(v[3],4)]
                 for k,v in stats.stats.items() if 'beta_engine' in k[0]]
        for field in (2,3):
            emit(phase+'_profile'+str(field), sorted(items, key=lambda x:x[field], reverse=True)[:22])


def scenario(directory, width):
    with observe(Path(directory), "scenario"):
        case.wide.test_two_closed_seasons_archive_compare_extend_and_restart(Path(directory),width)


original_restore = case._restore_and_save
original_restart = case._restarted_inspection


def restored(path, target):
    with observe(Path(path).parent, "restore"):
        return original_restore(path,target)


def restarted(path):
    with observe(Path(path).parent, "restart"):
        return original_restart(path)


if __name__ == "__main__":
    assert __debug__
    with tempfile.TemporaryDirectory() as root:
        case._scenario = scenario
        case._restore_and_save = restored
        case._restarted_inspection = restarted
        start = time.monotonic()
        case.test_saved_v2_two_closed_seasons_save_restart_restore(Path(root), int(sys.argv[1]))
        emit('total', dict(wall=time.monotonic()-start, width=int(sys.argv[1])))
