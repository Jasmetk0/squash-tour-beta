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
    print('P7H',tag,json.dumps(sorted(rows,key=lambda a:a[3],reverse=True)[:45]),flush=True)
    return result



from beta_engine.experiment_gen2.runtime_l5 import _event_model
with open_clean() as rt:
    terms=finals.completions(rt)
    plan=FaxReferenceFinalsPlan.model_validate_json(Path('tests/support/fax_reference_finals_v1.json').read_bytes())
    direct=plan.direct_entry_event_ids
    for eid in direct:
        start=now()
        authority=rt.history_edition(eid)
        timed("edition",start)
        start=now()
        key=authority.canonical_binding.plan(authority.draw).topology.terminal_group_id
        timed("plan",start)
        start=now()
        segment=rt._segment_element("cp.events","match:"+key)
        timed("locate",start,segment["start"],len(segment["elements"]))
        for digest in segment["elements"]:
            start=now()
            raw=rt.sink.get_blob(digest)
            times=[now()[0]]
            data=json.loads(raw)
            times.append(now()[0])
            event=_event_model(data).model_validate_json(raw)
            times.append(now()[0])
            hit=any(m.match_id==key for m in getattr(event,"accepted",()))
            timed("event",start,hit,digest[:8],len(raw),[round(t-start[0],5) for t in times])
            if hit: break
    def verify():
        return tuple(finals.winner(rt,eid,terms[eid]) for eid in direct)
    start=now()
    out=verify()
    timed("both",start,hashlib.sha256(str(out).encode()).hexdigest())
    assert profile("titles",verify)==out
    rt._check_head()
