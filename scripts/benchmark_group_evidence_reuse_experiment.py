"""Round 18: source-exact control-flow A/B with deliberately fake builder boundaries."""
import ast
import json
import hashlib
import random
import time
import resource
import sys
import itertools
import subprocess
from pathlib import Path
from types import SimpleNamespace as N
from collections import Counter

BASE = "be945627247998984b065050d9f473dd9bd172cd"
PATH = "src/beta_engine/domain/tournaments/calendar_groups.py"
ROOT = Path(__file__).resolve().parents[1]

class Tie(ValueError): pass
class WO(N): pass

def load(name):
    calls=Counter()
    def standings(a, matches, decisions):
        calls['standings']+=1
        if a.tie and not decisions: raise Tie('unresolved')
        if a.fail: raise ValueError('bad result')
        if a.none: return None
        receipts=tuple(matches[m.match_id].result for m in a.draw.schedule.matches)
        wins=Counter(r.winner_player_id for r in receipts)
        order=sorted(a.ids,key=lambda x:(-wins[x],x))
        rows=tuple(N(player_id=pid,position=i+1,walkovers_received=sum(r.result_kind=='walkover' and r.winner_player_id==pid for r in receipts)) for i,pid in enumerate(order))
        return N(source_results=receipts,groups=(N(rows=rows),))
    def bracket(a,s):
        calls['bracket']+=1
        if s is None or a.edition.group_configuration.format_kind=='groups':return None
        return N(matches=(N(match_id='final',participant_sources=tuple('player:'+r.player_id for r in s.groups[0].rows[:2]),round_number=1),),entrant_count=2,round_count=1,terminal_match_id='final')
    def policy(a): return N(played_group_win_points=a.points,fingerprint='p')
    def points(*,policy,played_group_wins,knockout_reached_stage):
        return (N(points_awarded=policy.played_group_win_points*played_group_wins),N(points_awarded=10 if knockout_reached_stage=='champion' else 5 if knockout_reached_stage else 0))
    def resolved(slots):return {m.match_id:m for s in slots for m in s.accepted}
    scope=dict(group_standings=standings,group_bracket=bracket,group_point_policy=policy,hybrid_phase_point_components=points,NativeGroupAward=N,NativeGroupTournamentResult=N,NativeGroupWalkover=WO,group_resolved_matches=resolved,group_decisions=lambda slots,eid:slots[0].decisions,knockout_stages=lambda n:['champion','finalist'],TournamentGroupStandingsUnresolvedTie=Tie)
    source = (subprocess.check_output(["git", "show", f"{BASE}:{PATH}"], cwd=ROOT).decode()
              if name == "base" else (ROOT / PATH).read_text())
    tree = ast.parse(source)
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in ("group_plan", "_group_plan_with_evidence", "completed_group_result")]
    exec(compile(ast.Module(body=nodes, type_ignores=[]),name,'exec'),scope)
    return scope,calls

def fixture(n,kind,mode,seed,points):
    rng=random.Random(seed); ids=tuple(f'p{i:03}' for i in range(n)); scheduled=[]; accepted=[]
    for i,(p,q) in enumerate(itertools.combinations(ids,2)):
        mid=f'm{i:04}'; scheduled.append(N(match_id=mid,match_day_ordinal=i+1,top_player_id=p,bottom_player_id=q,effective_match_format=N(format=N(best_of=5)),edition_id='e',source_saved_head='head'))
        w,l=(p,q) if rng.random()<.5 else (q,p); k='walkover' if mode=='walkover' and i==0 else 'retirement' if i%7==0 else 'played'; cls=WO if k=='walkover' else N
        accepted.append(cls(match_id=mid,result=N(result_kind=k,winner_player_id=w,loser_player_id=l)))
    if kind=='groups_knockout':
        wins=Counter(m.result.winner_player_id for m in accepted); first,second=sorted(ids,key=lambda x:(-wins[x],x))[:2];accepted.append(N(match_id='final',result=N(result_kind='played',winner_player_id=first,loser_player_id=second)))
    if mode=='partial':accepted=accepted[:-2] if kind=='groups_knockout' else accepted[:-1]
    if mode=='partial_knockout' and kind=='groups_knockout':accepted=accepted[:-1]
    a=N(ids=ids,draw=N(schedule=N(matches=tuple(scheduled),match_day_count=len(scheduled)),topology=N(group_slots=tuple(N(player_id=x) for x in ids))),edition=N(edition_id='e',start_slot=1,group_configuration=N(format_kind=kind,knockout_best_of=5),ranked=True,simulation_seed=seed),execution_fingerprint='f',tie=mode in ('tie','resolved_tie'),fail=mode=='invalid',none=mode=='no_standings',points=points)
    if mode=='no_draw':a.draw=None
    return a,(N(accepted=tuple(accepted),scheduled=tuple(scheduled),decisions=('resolved',) if mode=='resolved_tie' else (),run_id='r',branch_id='b',source_checkpoint_fingerprint='c',week=3),)

def outcome(fn,*args,**kw):
    try:return ('ok',json.dumps(fn(*args,**kw),default=lambda x:vars(x),sort_keys=True))
    except Exception as e:return (type(e).__name__,str(e))

def verify():
    a,ac=load('base');b,bc=load('candidate');count=0;statuses=Counter();calls=Counter();plans=0
    for n,kind,mode,seed,points,owner in itertools.product((2,4,8,16),('groups','groups_knockout'),('full','partial','partial_knockout','tie','resolved_tie','invalid','walkover','no_draw','no_standings'),(1986,1987,1988),(0,10),(None,'fork')):
        auth,slots=fixture(n,kind,mode,seed,points);ac.clear();bc.clear()
        x=outcome(a['completed_group_result'],auth,slots,owner=owner);y=outcome(b['completed_group_result'],auth,slots,owner=owner);assert x==y,(n,kind,mode,x,y)
        statuses[x[0] if x[0]!='ok' else 'none' if x[1]=='null' else 'result']+=1
        for k in ('standings','bracket'):calls['A_'+k]+=ac[k];calls['B_'+k]+=bc[k]
        if x[0]=='ok' and x[1]!='null':assert ac['standings']==2 and bc['standings']==1 and ac['bracket']==2 and bc['bracket']==1
        accepted={m.match_id:m for m in slots[0].accepted};assert outcome(a['group_plan'],auth,accepted,slots[0].decisions)==outcome(b['group_plan'],auth,accepted,slots[0].decisions);plans+=1
        count+=1
    print(json.dumps(dict(completed_cases=count,plan_cases=plans,statuses=statuses,calls=calls)))

def run(v,n,reps):
    mod,calls=load(v);a,s=fixture(n,'groups_knockout','full',1986,10);fn=mod['completed_group_result'];st,cpu=time.perf_counter(),time.process_time()
    for _ in range(reps):out=fn(a,s)
    wall,cpu=time.perf_counter()-st,time.process_time()-cpu
    digest=hashlib.sha256(json.dumps(out,default=lambda x:vars(x),sort_keys=True).encode()).hexdigest()
    print(json.dumps(dict(v=v,n=n,reps=reps,wall=wall,cpu=cpu,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,calls=calls,digest=digest)))

if __name__=='__main__':
    if len(sys.argv)==1:verify()
    else:run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
