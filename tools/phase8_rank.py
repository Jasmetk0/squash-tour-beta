"""Identify the cost of online ranking vs verifying older closed rows."""
from contextlib import closing
import json
from pathlib import Path
import pstats,cProfile,sys,time
from types import SimpleNamespace
from segment import Driver

args=SimpleNamespace(mode="segment",database=Path(sys.argv[1]),population=256,width=52,editions=8,size=8,weeks=1,offset=4)
driver=Driver(args)
try:
    rt=driver.rt
    def report(name,fn):
        p=cProfile.Profile()
        result=p.runcall(fn)
        rows=[[Path(f).name+":"+str(l)+":"+n,v[1],round(v[2],5),round(v[3],5)] for (f,l,n),v in pstats.Stats(p).stats.items()
              if any(x in (f+" "+n).lower() for x in ("rank","closed","submiss","_official_bytes","calculate_calendar","sort","_edition","_validated","_json","fingerprint"))]
        print("RANK8",name,json.dumps(sorted(rows,key=lambda a:a[-1],reverse=True)[:32]))
        return result

    report("actual",lambda:driver.measure(4))
    meta=rt.clock.to_metadata()
    print("RANK8","cardinality",{k:v.base for k,v in rt.closed.items()})
    rt._closed_results=None
    expected=report("cold",lambda:rt.closed_result_texts(meta))
    assert report("repeat",lambda:rt.closed_result_texts(meta))==expected
    print("RANK8","history",len(expected[0]),sum(len(x[2]) for x in expected[0]))
    assert len(expected[0])>0
finally:
    driver.close()
