import os, sys, json, sqlite3, shutil, time
from contextlib import closing
from pathlib import Path
out=Path(sys.argv[1]); shutil.rmtree(out,ignore_errors=True)
from tools.make_gen2_recovery_depth import generate
generate(out,last=8)
from tools import bench_fax_v03_full_season as bench
bench.configure_benchmark_runtime()
from beta_engine.experiment_gen2 import runtime_l5, strict_events
from beta_engine.experiment_gen2.l5store import L5Store
p=out/"source.sqlite"
with closing(sqlite3.connect(p)) as db: h=json.loads(db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1").fetchone()[0])
run,br=h["run_id"],h["branch_id"]
res=[]
with closing(L5Store(p,run_id=run)) as st, closing(runtime_l5.L5Runtime.open(st,run,br)) as rt:
    fs=rt._field_sets; print("sets",type(fs).__name__,getattr(getattr(fs,"_share",None),"__name__",None),"replaced",getattr(fs,"replaced",None),"writer",rt._native_writer,"loan",strict_events.events_of(rt) is not None)
    anc=rt.ancestors(); res.append(anc[0])
    rt.fork("sib","fork1"); rt.restore(anc[2][0],"restored"); print("same sets after restore", fs is not None and rt._field_sets is fs)
    res.append((rt.head_id,rt.head_root,rt.cp_fp,rt.tour_fingerprint))
    names={}
    def walk(v):
        from pydantic import BaseModel
        if isinstance(v,BaseModel): names.setdefault(type(v),set()).add(id(v.__pydantic_fields_set__)); [walk(x) for x in v.__dict__.values()]
        elif isinstance(v,(tuple,list)): [walk(x) for x in v]
        elif isinstance(v,dict): [walk(x) for x in v.values()]
    [walk(e) for e in rt.cp.events]; print("sets in window",sum(map(len,names.values())),"classes",len(names))
    for i in range(3):
        from beta_engine.application.calendar_global_slot_service import slot_inspection
        due=bench.native_entry_portfolio.pending(rt)
        if due: bench._exec_and_save(rt,"resolve-live-entry",due["command_id"],data=due["data"],save_id=f"z{i}",timers={})
        else:
            s=slot_inspection(rt.state,rt.cp)
            if not(s and s.get("remaining")): break
            bench._exec_and_save(rt,"next-slot",f"zz{i}",save_id=f"z{i}",timers={})
    res.append((rt.head_id,rt.head_root))
with closing(L5Store(p,run_id=run)) as st, closing(runtime_l5.L5Runtime.open(st,run,br,pointer="sib")) as rt: res.append((rt.head_id,rt.head_root,rt.cp_fp))
print("RESULT",json.dumps(res))
