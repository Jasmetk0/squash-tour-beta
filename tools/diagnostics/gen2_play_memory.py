"""Diagnostic: play a copy of a FAX career to a given week and list what fills the memory.

    PYTHONPATH=src:. python tools/diagnostics/gen2_play_memory.py CAREER.sqlite WEEK_ORDINAL

The benchmark metadata (CAREER.sqlite.meta.json) must lie next to the copy.
"""
import sys,os,json,time,gc,collections
from contextlib import closing
from pathlib import Path
db,target=Path(sys.argv[1]),int(sys.argv[2])
def rss(n="VmRSS"):
    return int(next(l for l in open("/proc/self/status") if l.startswith(n)).split()[1])//1024
def main():
    from tools import bench_fax_v03_full_season as bench, measure_gen2_integration as integration
    bench.configure_benchmark_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.experiment_gen2 import native_entry_portfolio
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    store,run_id,branch_id=integration._open(db,False)
    rt=L5Runtime.open(store,run_id,branch_id); print("open",rss(),rss("VmHWM"),flush=True)
    commands,timers=0,{}
    week=None
    while rt.cp.week.ordinal<target:
        commands+=1
        due,slot=native_entry_portfolio.pending(rt),slot_inspection(rt.state,rt.cp)
        done=[r for r in rt.state.editions if r.draw is not None and r.edition.week==rt.state.week and not r.result_confirmed]
        if due: call=("resolve-live-entry",due["command_id"],{"data":due["data"]})
        elif slot and slot.get("remaining"): call=("next-slot",f"m-slot-{commands}",{})
        elif done: call=("confirm-result",f"m-confirm-{commands}",{"edition_id":done[0].edition.edition_id})
        else: call=("season-transition" if rt.state.week.week==rt.clock.weeks_per_year else "transition",f"m-tr-{commands}",{})
        bench._exec_and_save(rt,call[0],call[1],save_id=f"rev-m-{commands}",timers=timers,**call[2])
        if rt.cp.week.ordinal!=week:
            week=rt.cp.week.ordinal; print("WEEK",week,"rss",rss(),"events",len(rt.events) if hasattr(rt,"events") else "?",flush=True)
    import ctypes
    print("before",rss(),flush=True); gc.unfreeze(); gc.collect(); print("collected",rss(),flush=True)
    ctypes.CDLL(None).malloc_trim(0); print("trimmed",rss(),flush=True)
    sys._debugmallocstats()
    exec(Path(__file__).with_name("gen2_model_census.py").read_text(),{"rt":rt,"store":store,"rss":rss})
if __name__=="__main__": main()
