"""Reproduce the Round 7 component comparison with full repository DTOs."""
import argparse,hashlib,json,platform,resource,time,gc,weakref
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.players.calendar_initial_health import CalendarInitialHealthState
from beta_engine.domain.players.calendar_health import CalendarHealthProfile,CalendarHealthRecord,CalendarHealthOrigin
from beta_engine.domain.players.calendar_native_health_transition import CalendarNativeHealthTransitionState
from beta_engine.domain.run_packages import canonical_hash
from experiment_03_health_history_hash import streaming,prefix,_KEY
from beta_engine.domain.replay_scope import replay_value_scope,active_memo

def baseline(history):
    return canonical_hash([h.model_dump(mode='json') for h in history])

def fixture(n,weeks):
    clock=RunCalendar(61,37,2030,20)
    def at(i):return RunWeekPosition(calendar=clock,season_index=i//61,week=i%61+1)
    ids=[f'p{i:05d}' for i in range(n)]
    initial=CalendarInitialHealthState(run_id='r',branch_id='b',week=at(0),players=tuple(PlayerHealthProfile(player_id=p) for p in ids),source_initial_world_fingerprint='a'*64,command_id='init',request_fingerprint='b'*64,audit_label='počátek',audit_reason='test')
    origin=CalendarHealthOrigin.from_baseline(initial)
    history=[initial]
    players=tuple(CalendarHealthProfile(player_id=p) for p in ids)
    # Synthetic sparse illness record changes, shared immutable unchanged profiles.
    # This is not a natural-carry proof and is not saved or published.
    for w in range(1,weeks):
        p=w%n
        old=players[p]
        record=CalendarHealthRecord(record_id=f'ill-{w:05d}',kind='Illness',condition_key='test',lifecycle='Active',severity=w%100+1,affected_domains=('stamina',),onset_week=at(w),provenance='příčina \\u 🧪')
        new=old.model_copy(update={'records':old.records+(record,)})
        players=players[:p]+(new,)+players[p+1:]
        history.append(CalendarNativeHealthTransitionState(run_id='r',branch_id='b',week=at(w),players=players,source_initial_world_fingerprint='a'*64,predecessor_fingerprint=history[-1].fingerprint,source_lifecycle_fingerprint=f'{w:064x}',origin=origin))
    return tuple(history)

def verify():
    h=fixture(20,12)
    cases=[(),h[:1],h[:4],h[:8],h,h,h[:7],h[::-1],h]
    changed=h[3].model_copy(update={'source_lifecycle_fingerprint':'c'*64})
    cases += [h[:3]+(changed,)+h[4:],h,tuple(x.model_copy(update={'branch_id':'fork'}) for x in h),h]
    rebuilt=tuple(type(x).model_validate_json(x.model_dump_json()) for x in h)
    cases += [rebuilt,h, list(h),h]
    with replay_value_scope():
        for case in cases:
            expected=baseline(case)
            assert streaming(case)==prefix(case)==expected
        assert _KEY in active_memo()
        large=h*43 # 516 records: bound fallback
        assert prefix(large)==baseline(large) and _KEY not in active_memo()
        transient=h[-1].model_copy(update={'branch_id':'temp'})
        r=weakref.ref(transient)
        assert prefix((transient,))==baseline((transient,))
        del transient;gc.collect()
        assert r() is None
        assert prefix(h)==baseline(h)
    assert active_memo() is None
    with replay_value_scope():
        assert _KEY not in active_memo()
        assert prefix(h)==baseline(h)
    assert prefix(h)==baseline(h)
    print(json.dumps({'sequence_cases':len(cases),'extra_checks':['bound','weakref_release','scope_reset','outside_scope'],'digest':baseline(h)}))

def main():
    p=argparse.ArgumentParser();p.add_argument('--variant',choices=['base','stream','prefix'],default='base');p.add_argument('--weeks',type=int,default=52);p.add_argument('--players',type=int,default=1040);p.add_argument('--mode',choices=['shared','fresh'],default='shared');p.add_argument('--verify',action='store_true');a=p.parse_args()
    if a.verify:return verify()
    h=fixture(a.players,a.weeks)
    seq=[h[:k] for k in range(len(h)-4,len(h)+1)]
    fn={'base':baseline,'stream':streaming,'prefix':prefix}[a.variant]
    out=[]
    # Linux VmHWM describes the current address space, unlike getrusage
    # ru_maxrss, which can retain the fork parent's pre-exec peak.
    # Reset only the high-water mark immediately before this component.
    from pathlib import Path
    def rss_status():
        fields = {}
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                key, value = line.split(":", 1)
                fields[key] = int(value.split()[0])
        return fields
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    mem_before = rss_status()
    Path("/proc/self/clear_refs").write_text("5\n")
    reset = rss_status()
    t,c=time.perf_counter(),time.process_time()
    if a.mode=='shared':
        with replay_value_scope():
            for s in seq:out.append(fn(s))
    else:
        for s in seq:
            with replay_value_scope():out.append(fn(s))
    wall,cpu=time.perf_counter()-t,time.process_time()-c
    memory_after = rss_status()
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(dict(variant=a.variant,weeks=a.weeks,players=a.players,mode=a.mode,wall=wall,cpu=cpu,rss=peak,rss_before=before,vmrss_before_kib=mem_before['VmRSS'],vmhwm_before_reset_kib=mem_before['VmHWM'],vmrss_at_reset_kib=reset['VmRSS'],vmhwm_at_reset_kib=reset['VmHWM'],vmhwm_after_kib=memory_after['VmHWM'],vmrss_after_kib=memory_after['VmRSS'],digest=hashlib.sha256(''.join(out).encode()).hexdigest(),python=platform.python_version())))
if __name__=='__main__':main()
