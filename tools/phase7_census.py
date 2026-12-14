"""Sample only the shapes of already copied private DTOs after a genuine opening."""
import collections
import tempfile
from pathlib import Path
import cProfile
import pstats
from unittest.mock import patch
import time,os,json,resource
from pydantic import BaseModel
from beta_engine.infrastructure.db import native_fork_source_projection as copy_source
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_native_season_archive_wide import ready,play_season_editions,inspect,ApiServer


def census(value):
    stack=[value]
    types=collections.Counter()
    seen=set()
    keysets=collections.Counter()
    while stack:
        item=stack.pop()
        if type(item) in (str,int,float,bool,bytes,type(None)):
            types[type(item).__name__]+=1
            continue
        if id(item) in seen: continue
        seen.add(id(item))
        types[type(item).__name__]+=1
        if isinstance(item,BaseModel):
            stack.append(vars(item))
        elif isinstance(item,dict):
            stack.extend(item.values())
            keys=tuple(sorted(k for k in item if type(k)==str and k.isidentifier()))
            if len(keys) and len(keys)<30:
                keysets[keys]+=1
        elif isinstance(item,(tuple,list,set)):
            stack.extend(item)
    return types.most_common(24),[(v,len(k)) for k,v in keysets.most_common(10)]


def collect(server):
    captured=[]
    old=copy_source._copy_decoded_value
    def track(value,*a,**kw):
        start=time.perf_counter()
        data=old(value,*a,**kw)
        captured.append((time.perf_counter()-start,value,a,kw))
        return data
    with patch.object(copy_source, "_copy_decoded_value", track):
        saved=inspect(server)
        assert saved["saved"]
    for sec,value,a,kw in captured:
        print("P7_ROOT",round(sec,5),type(value).__name__,json.dumps(census(value)))
        if sec<.01:continue
        if type(value)==tuple:
            for x in value:
                print("P7_FIELD",type(x).__name__,json.dumps(census(x)[0][:15]))
        profile=cProfile.Profile()
        copied=profile.runcall(old,value,*a,**kw)
        rows=[[Path(f[0]).name+':'+str(f[1])+':'+f[2],v[1],round(v[2],5),round(v[3],5)] for f,v in pstats.Stats(profile).stats.items()]
        print("P7_COPY",json.dumps(sorted(rows,key=lambda a:a[2],reverse=True)[:12]))
        del copied


def main():
    os.environ[ENVIRONMENT_VARIABLE]="saved_v2"
    with tempfile.TemporaryDirectory() as root:
        path=Path(root)/"opening.db"
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            ready(server,6,seasons=3)
            play_season_editions(server,("parallel-a","parallel-b"))
            inspect(server)
            collect(server)
        print("P7_USAGE",path.stat().st_size,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
if __name__=="__main__":main()
