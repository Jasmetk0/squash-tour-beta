"""Round 20: source-exact completed tournament projection, fake result builders."""
import sys,json,time,resource,hashlib,random,itertools,ast,subprocess
from types import SimpleNamespace as N
from pathlib import Path
from contextvars import ContextVar

BASE = "be945627247998984b065050d9f473dd9bd172cd"
PATH = "src/beta_engine/domain/tournaments/calendar_global_slots.py"
ROOT = Path(__file__).resolve().parents[1]

class GlobalSlot(N):pass
class Result(N):
    @classmethod
    def model_construct(cls,**kw):
        cls.model_fields=tuple(kw);return cls(**kw)
    def model_copy(self,*,update):return type(self)(**(vars(self)|update))
    @classmethod
    def model_validate(cls,kw):return cls(**kw)
class ForkResult(Result):pass

def load(v):
    scope=ContextVar('scope',default=None)
    g=dict(GlobalSlot=GlobalSlot,_replay_projections=scope,is_canonical_edition=lambda a:a.kind=='canonical',is_group_edition=lambda a:a.kind=='group',completed_canonical_result=lambda a,s,owner=None:None,completed_group_result=lambda a,s,owner=None:None,bracket=lambda a:a.suffixes,CalendarFollowupEightPointPolicy=N,CalendarFollowupPointPolicy=N,ForkGlobalTournamentResult=ForkResult,GlobalTournamentResult=Result,derive_followup_awards=lambda event:tuple(m.match_id for m in event.matches))
    source = (subprocess.check_output(["git", "show", f"{BASE}:{PATH}"], cwd=ROOT).decode()
              if v == "A" else (ROOT / PATH).read_text())
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "completed_tournaments")
    exec(compile(ast.Module(body=[node], type_ignores=[]), v, "exec"), g)
    return g['completed_tournaments'],scope

def fixture(n,seed=1986,mode='full'):
    rng=random.Random(seed); slots=[]
    for i in range(n):
        eid=f'e{i:05}'; suf=tuple(str(j) for j in range(3 if i%2 else 7));a=N(edition=N(edition_id=eid,validity_weeks=61,point_table={'champion':100},simulation_seed=i),kind='group' if mode=='mixed' and i%7==0 else 'canonical' if mode=='mixed' and i%11==0 else 'legacy',suffixes=suf,execution_fingerprint=f'f{i}',draw=N(main=N(slots=tuple(N(player_id=f'p{j}') for j in range(len(suf)+1)))))
        for j,s in enumerate(suf):
            scheduled=(N(edition_id=eid,source_saved_head=f'h{i}-{j}'),)
            if mode=='missing' and i==n-1:scheduled=()
            accepted=(N(match_id=f'{eid}:{s}'),) if mode!='partial' or j<len(suf)-1 else ()
            slots.append(GlobalSlot(authorities=(a,),scheduled=scheduled,accepted=accepted,run_id='r',branch_id='b',source_checkpoint_fingerprint=f'cp{i}-{j}',week=i))
    if mode=='shuffle':rng.shuffle(slots)
    if mode=='mixed':slots.insert(0,N(accepted=()))
    return tuple(slots)

def encode(x):return json.dumps(x,default=vars,sort_keys=True,separators=(',',':'))
def outcome(fn,ev,owner):
    try:return ('ok',encode(fn(ev,owner=owner)))
    except Exception as e:return (type(e).__name__,str(e))
def verify():
    A,sa=load('A');B,sb=load('B');count=0
    for n,seed,mode,owner,memo in itertools.product((0,1,7,32),range(1986,1989),('full','partial','missing','shuffle','mixed'),(None,'fork'),(False,True)):
        e=fixture(n,seed,mode);ta=sa.set({'tournaments':{}} if memo else None);tb=sb.set({'tournaments':{}} if memo else None)
        try:
            for ev in (e,e+(GlobalSlot(authorities=(),scheduled=(),accepted=()),),e):
                assert outcome(A,ev,owner)==outcome(B,ev,owner),(n,mode,owner)
                if memo: assert list(sa.get()['tournaments'])==list(sb.get()['tournaments']) and list(sa.get().get('completed_knockouts',{}))==list(sb.get().get('completed_knockouts',{}))
                count+=1
        finally:sa.reset(ta);sb.reset(tb)
    print('parity',count)

def run(n,reps,v):
    f,scope=load(v);e=fixture(n);scope.set({'tournaments':{}});f(e)
    seq=[e+(GlobalSlot(authorities=(),scheduled=(),accepted=()),) for _ in range(reps)]
    start,cpu=time.perf_counter(),time.process_time()
    for ev in seq:out=f(ev)
    wall,cpu=time.perf_counter()-start,time.process_time()-cpu
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    print(json.dumps(dict(n=n,reps=reps,v=v,wall=wall,cpu=cpu,rss=rss,digest=hashlib.sha256(encode(out).encode()).hexdigest())))
if __name__=='__main__':
    if len(sys.argv)==1:verify()
    else:run(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
