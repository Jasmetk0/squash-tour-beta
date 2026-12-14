"""Phase 7 diagnostic. Aggregate only; never print request contents or store DB artifacts."""
from collections import defaultdict
from contextlib import contextmanager
import cProfile
import functools
import hashlib
import sqlite3
from uuid import NAMESPACE_URL, uuid5
from collections import Counter
import anyio.to_thread
from beta_engine.api import deps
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
    issued = Counter()
    posts = hashlib.sha256()
    def identity(kind):
        issued[kind]+=1
        return kind+'-'+uuid5(NAMESPACE_URL,f'phase7-technical/{phase}/{kind}/{issued[kind]}').hex
    target = {}
    threads = anyio.to_thread.run_sync
    measured = defaultdict(list)

    async def profiled(fn, *args, **kwargs):
        tag = target.get("tag")
        if tag not in ("inspect", "execute", "preview", "save", "restore"):
            return await threads(fn,*args,**kwargs)
        index = len(calls[tag])
        if phase=='scenario' and index not in {'inspect':(76,), 'execute':(39,40), 'save':(28,), 'preview':(38,)}[tag]:
            return await threads(fn,*args,**kwargs)
        def work(*a):
            p=cProfile.Profile()
            try:
                return p.runcall(fn,*a)
            finally:
                measured[(tag,index)].append(p)
        return await threads(work,*args,**kwargs)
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
        target["tag"]=tag
        if isinstance(req,request.Request) and req.data:
            posts.update(hashlib.sha256(req.data).digest())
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

    with patch.object(request, 'urlopen', opened), patch.object(deps,'_new_product_entity_id',identity), patch.object(anyio.to_thread,'run_sync',profiled if os.getenv("P7_CPU") else threads):
        yield
    end = diff(start)
    totals = {k:[len(v), *[round(sum(a), 4) for a in zip(*v)]] for k,v in calls.items()}
    emit(phase, dict(rows=totals, usage=end, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     peak_sampled=peaks, profile=bool(measured), technical_ids=sum(issued.values()), submitted=posts.hexdigest()))
    for (tag,idx),traces in measured.items():
        stats = pstats.Stats(*traces)
        items = [[Path(k[0]).name+':'+str(k[1])+':'+k[2], v[1], round(v[2],4), round(v[3],4)]
                 for k,v in stats.stats.items() if 'beta_engine' in k[0]]
        for field in (2,3):
            emit(phase+'_profile_'+tag+str(idx)+'_'+str(field), sorted(items, key=lambda x:x[field], reverse=True)[:16])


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
        os.environ['SAVED_V2_RESTORE_FIXTURE_DIR']=str(Path(root)/'private')
        start = time.monotonic()
        case.test_saved_v2_two_closed_seasons_save_restart_restore(Path(root), int(sys.argv[1]))
        elapsed=time.monotonic()-start
        db = Path(root)/'wide-archive.sqlite'
        lineage=case._lineage(db)
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True) as conn:
            assert conn.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
            nodes=conn.execute("SELECT digest FROM saved_revision_nodes ORDER BY digest").fetchall()
        def digest(lst):
            return hashlib.sha256(json.dumps(lst).encode()).hexdigest()
        emit('total',dict(wall=elapsed,width=int(sys.argv[1]),revisions=len(lineage),lineage=digest(lineage),nodes=digest(nodes),ids=digest([r[:3] for r in lineage]),db_size=db.stat().st_size))
