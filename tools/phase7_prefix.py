"""Read the actual earliest FAX prefix; synthetic reference data, no exported DB."""
import cProfile
import hashlib
import json
import os
from pathlib import Path
import pstats
import resource
import sys
import time
import zlib

from tools.phase5_fax_chain import open_clean, DB
from tools.phase5_fax_inputs import read
from beta_engine.experiment_gen2 import edition_inspection as history, fax_finals_race as finals
from beta_engine.experiment_gen2.inspection_workers import _workers
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.experiment_gen2.fax_regular_sources import sources


def now():
    stats = dict(x.split(': ') for x in Path('/proc/self/io').read_text().splitlines())
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return [time.monotonic(),time.process_time(),child.ru_utime+child.ru_stime,
            *[int(stats[k]) for k in ('read_bytes','write_bytes','rchar','wchar')]]


def timed(name, start, *extra):
    delta=[round(y-x,5) for x,y in zip(start,now())]
    print('PREFIX',name,json.dumps([delta,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,*extra]),flush=True)


def profile(tag, fn):
    p = cProfile.Profile()
    result=p.runcall(fn)
    rows=[[Path(k[0]).name+':'+str(k[1])+':'+k[2],v[1],round(v[2],5),round(v[3],5)]
          for k,v in pstats.Stats(p).stats.items() if 'beta_engine' in k[0]]
    print('P7H',tag,json.dumps(sorted(rows,key=lambda a:a[3],reverse=True)[:14]),flush=True)
    return result


def inspect_closed(rt):
    editions = history._directory(rt,"tour.editions")
    events = history._directory(rt,"cp.events")
    start = now()
    rows = history._project_tail(rt, editions, events)
    timed("history",start,len(rows),len(events),_workers())
    start = now()
    cached = history.EditionInspection()
    cached._refresh(rt,0)
    timed("second_reader",start)
    start = now()
    cached._refresh(rt,0)
    timed("warm",start)
    assert rows == cached.rows
    os.environ['SQUASH_GEN2_MAX_READERS']='1'
    start=now()
    sequential=history._project_tail(rt,editions,events)
    timed('serial',start)
    assert rows == sequential
    assert profile('scan',lambda: history._project_tail(rt,editions,events)) == rows


def examine(rt):
    start=now()
    terms=finals.completions(rt)
    timed("receipts",start,len(terms))
    start=now()
    pub=rt.ranking_results(rt.state,rt.cp,rt.state.week,rt.clock)
    timed("ranking",start,len(pub))
    start=now()
    packages=sources(rt)[0]
    plan=FaxReferenceFinalsPlan.model_validate_json(Path('tests/support/fax_reference_finals_v1.json').read_bytes())
    calendar=CalendarPackageRunAdapter.project_calendar(packages,package_id=CALENDAR)
    events={e.event_id:e for e in calendar.calendar.events}
    timed("calendar",start)
    def validate():
        indexed={(r.edition_id,r.player_id):r for r in pub}
        assert len(indexed)==len(pub)
        counts=[len(finals.checked_awards(rt,e,t,indexed,plan,events[e])[1]) for e,t in sorted(terms.items())]
        assert not indexed and sum(counts)==len(pub)
        return counts
    start=now()
    counts=validate()
    timed("checked_awards",start,counts)
    start=now()
    assert counts==validate()
    timed("warm_awards",start)
    assert counts==profile('awards',validate)
    start=now()
    for eid in plan.direct_entry_event_ids:
        if eid in terms:
            finals.winner(rt,eid,terms[eid])
    timed("direct_champions",start)
    rt._check_head()


def compressed():
    hashes=set()
    for name in ('W2-open','W5'):
        path=DB.parent/'archive-W2-open'/'career.sqlite' if name=='W2-open' else DB
        start=now()
        size=compressed_size=shared=unique=0
        with path.open('rb') as f:
            while raw:=f.read(262144):
                packed=zlib.compress(raw,level=6)
                assert zlib.decompress(packed)==raw
                code=hashlib.sha256(raw).digest()
                size+=len(raw)
                compressed_size+=len(packed)
                if code in hashes:
                    shared+=len(packed)
                else:
                    unique+=len(packed)
                hashes.add(code)
        timed("zlib-"+name,start,size,compressed_size,shared,unique)


if __name__ == '__main__':
    assert __debug__
    start=now()
    with open_clean() as rt:
        timed('open',start,rt.cp.week.week,len(rt.cp.players),DB.stat().st_size)
        assert rt.cp.week.week==6 and rt.head_id==read("seal")["state"]["head"]
        if sys.argv[1]=='history':
            inspect_closed(rt)
        else:
            examine(rt)
    if sys.argv[1]=='history':
        compressed()
