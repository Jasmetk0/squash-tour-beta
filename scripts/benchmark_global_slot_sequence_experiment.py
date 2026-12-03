"""Round 14 standalone modeled slot sequence microbenchmark, not native execution."""
import argparse, hashlib, json, random, resource, time, cProfile
from types import SimpleNamespace
from pydantic import BaseModel, ConfigDict
class FrozenInput(BaseModel):
    model_config=ConfigDict(frozen=True,extra='forbid',strict=True)
class Match(FrozenInput):
    match_id:str
    sequence:int=1
class GlobalSlot:
    def __init__(self, accepted): self.accepted=accepted
class CalendarNativeSportingWeek: pass
class GlobalCompetitionCheckpoint:
    def __init__(self,root,events): self.competition_root=root;self.events=events
    @property
    def played_continuations(self):
        return self.competition_root.played_continuations + tuple(
            m
            for e in self.events
            if not isinstance(e, CalendarNativeSportingWeek)
            for m in (e.accepted if isinstance(e, GlobalSlot) else e.matches)
        )

def baseline(checkpoint, scheduled):
    return tuple(
        s.model_copy(update={"sequence": len(checkpoint.played_continuations) + i + 1})
        for i, s in enumerate(sorted(scheduled, key=lambda s: s.match_id))
    )

def candidate(checkpoint, scheduled):
    if type(checkpoint) is GlobalCompetitionCheckpoint and scheduled:
        previous_count = len(checkpoint.played_continuations)
        return tuple(
            s.model_copy(update={"sequence": previous_count + i + 1})
            for i, s in enumerate(sorted(scheduled, key=lambda s: s.match_id))
        )
    return tuple(
        s.model_copy(update={"sequence": len(checkpoint.played_continuations) + i + 1})
        for i, s in enumerate(sorted(scheduled, key=lambda s: s.match_id))
    )

def fixture(n,k,seed):
    rng=random.Random(seed)
    root=SimpleNamespace(played_continuations=tuple(Match(match_id=f'root{i}') for i in range(7)))
    events=[]
    for i in range(0,n,7):
        matches=tuple(Match(match_id=f'h{j}') for j in range(i,min(i+7,n)))
        events.append(GlobalSlot(matches) if i%2 else SimpleNamespace(matches=matches))
        if i%35==0: events.append(CalendarNativeSportingWeek())
    scheduled=[Match(match_id=f'm{i:05}') for i in range(k)];rng.shuffle(scheduled)
    return GlobalCompetitionCheckpoint(root,tuple(events)),scheduled

def verify():
    count=0
    for n in (0,1,7,100,1000):
        for k in (0,1,2,7,32,128):
            for seed in range(1986,1989):
                cp,scheduled=fixture(n,k,seed)
                original=tuple(scheduled)
                a,b=baseline(cp,scheduled),candidate(cp,scheduled)
                assert a==b and [x.model_dump_json() for x in a]==[x.model_dump_json() for x in b]
                assert tuple(scheduled)==original and [m.sequence for m in b]==list(range(n+8,n+8+k))
                count+=1
    class Variable:
        def __init__(self): self.calls=0
        @property
        def played_continuations(self): self.calls+=1;return tuple(range(self.calls))
    for k in (0,1,7):
        _,s=fixture(0,k,1986);a,b=Variable(),Variable()
        assert baseline(a,s)==candidate(b,s) and a.calls==b.calls==k
        count+=1
    print('parity',count)

def run(n,k,reps,v,profile=False):
    cp,s=fixture(n,k,1986);fn=baseline if v=='A' else candidate
    def loop():
        for _ in range(reps): out=fn(cp,s)
        return out
    t,c=time.perf_counter(),time.process_time()
    if profile:
        p=cProfile.Profile();out=p.runcall(loop);p.print_stats(sort='cumulative')
    else: out=loop()
    wall,cpu=time.perf_counter()-t,time.process_time()-c
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    print(json.dumps(dict(n=n,k=k,reps=reps,v=v,wall=wall,cpu=cpu,rss=rss,digest=hashlib.sha256('\n'.join(x.model_dump_json() for x in out).encode()).hexdigest())))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('v',choices=['A','B']);p.add_argument('--n',type=int,default=3000);p.add_argument('--k',type=int,default=32);p.add_argument('--reps',type=int,default=100);p.add_argument('--verify',action='store_true');p.add_argument('--profile',action='store_true');a=p.parse_args()
    if a.verify:verify()
    else:run(a.n,a.k,a.reps,a.v,a.profile)
