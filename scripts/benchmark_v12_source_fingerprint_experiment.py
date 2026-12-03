"""Round 12 synthetic checkpoint/round hash kernel; not tournament simulation."""
import argparse,hashlib,json,random,time,resource,cProfile
from pydantic import BaseModel,ConfigDict

# Exact canonical_hash expression from baseline run_packages.py.
def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',', ':'),ensure_ascii=False).encode()).hexdigest()
class FrozenInput(BaseModel):
    model_config=ConfigDict(frozen=True,extra='forbid',strict=True)
class Row(FrozenInput):
    player_id:str
    attributes:tuple[tuple[str,int],...]
    current_form:int=100
    match_sharpness:int=100
    long_term_fatigue:int=0
class Stage(FrozenInput):
    completed_players:tuple[Row,...]
    developed_players:tuple[Row,...]
    recovered_players:tuple[Row,...]
    target_players:tuple[Row,...]
class Checkpoint(FrozenInput):
    schema_version:str='calendar_sporting_checkpoint.v12'
    run_id:str='r'
    branch_id:str='b'
    competition_root:tuple[Row,...]
    events:tuple[Stage,...]
    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode='json'))

def fixture(n,weeks,seed):
    rng=random.Random(seed)
    rows=tuple(Row(player_id=f'p{i:05}č',attributes=tuple((f'a{j}',rng.randrange(201)) for j in range(57))) for i in range(n))
    root=rows;events=[]
    for i in range(weeks):
        dev=tuple(p.model_copy(update={'attributes':p.attributes[:1]+((p.attributes[1][0],rng.randrange(201)),)+p.attributes[2:]}) for p in rows)
        rec=tuple(p.model_copy(update={'match_sharpness':max(0,p.match_sharpness-1)}) for p in dev)
        events.append(Stage(completed_players=rows,developed_players=dev,recovered_players=rec,target_players=rec));rows=rec
    return Checkpoint(competition_root=root,events=tuple(events)),rows

def run(cp,rows,rounds,variant):
    # Model only repeated source fingerprint accesses and pre-round hashes.
    first=cp.fingerprint
    out=[first]
    for i in range(rounds):
        source=first if variant=='B' else cp.fingerprint
        out.append(canonical_hash({'checkpoint':source,'round':i,'slot':i+3,'edition_authority_fingerprint':'e'*64,'players':[p.model_dump(mode='json') for p in rows]}))
    out.append(first if variant=='B' else cp.fingerprint)
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('variant',choices=['A','B']);p.add_argument('--n',type=int,default=128);p.add_argument('--weeks',type=int,default=12);p.add_argument('--rounds',type=int,default=3);p.add_argument('--profile',action='store_true');p.add_argument('--verify',action='store_true');a=p.parse_args()
    if a.verify:
        count=0
        for n in (1,17,64):
            for w in (0,1,4,12):
                for seed in (1986,1987,1988):
                    cp,rows=fixture(n,w,seed)
                    before=cp.model_dump_json()
                    for rounds in (2,3):
                        assert run(cp,rows,rounds,'A')==run(cp,rows,rounds,'B');count+=1
                    assert cp.model_dump_json()==before
        print('parity',count);return
    st,c=time.perf_counter(),time.process_time();cp,rows=fixture(a.n,a.weeks,1986);prep=time.perf_counter()-st;pcpu=time.process_time()-c
    st,c=time.perf_counter(),time.process_time()
    if a.profile:
        pr=cProfile.Profile();out=pr.runcall(run,cp,rows,a.rounds,a.variant);pr.print_stats(sort='cumulative')
    else:out=run(cp,rows,a.rounds,a.variant)
    wall,cpu=time.perf_counter()-st,time.process_time()-c
    print(json.dumps(dict(v=a.variant,n=a.n,w=a.weeks,rounds=a.rounds,wall=wall,cpu=cpu,prep=prep,pcpu=pcpu,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,digest=canonical_hash(out))))
if __name__=='__main__':main()
