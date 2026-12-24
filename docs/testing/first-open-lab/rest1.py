"""rest1.py db revision_offset_weeks [prof] : first open, Restore of a revision N weeks back, open after it"""
import sys,time,json,shutil,tempfile,resource,hashlib
from contextlib import closing
from pathlib import Path
from tools import bench_fax_v03_full_season as bench
bench.configure_benchmark_runtime()
from tools.gen2_benchmark_memory import peak_rss_kib
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
def main():
    src=Path(sys.argv[1]); back=int(sys.argv[2]); meta=json.loads(src.with_suffix(".meta.json").read_text()); run,br=meta["run_id"],meta["branch_id"]
    out={}
    def step(n,f):
        t=time.perf_counter(); c=time.process_time(); r=f(); out[n]=round(time.perf_counter()-t,1); out[n+"_cpu"]=round(time.process_time()-c,1); out[n+"_peak"]=peak_rss_kib()//1024; print(n,out[n],out[n+"_cpu"],out[n+"_peak"],flush=True); return r
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        db=Path(d)/"c.sqlite"; shutil.copyfile(src,db)
        with closing(L5Store(db,run_id=run)) as s:
            rt=step("open",lambda:L5Runtime.open(s,run,br)); want=rt.state.week.ordinal-back; target=None
            for rid,root in rt.ancestors():
                m=s.get_json(s.read_header(run,rid,root)["components"]["calendar_tour_authority"])
                if m["seqs"]["tour.transitions"]["count"]==want: target=rid; break
            print("target",target,"of",rt.head_id)
            step("restore",lambda:rt.restore(target,"rev-restore-x",previous_viewer_branch_id=br,restored_viewer_branch_id=br))
            ids=[rt.head_root,rt.cp_fp,rt.tour_fingerprint]
            rt.close(); rt=step("reopen",lambda:L5Runtime.open(s,run,br)); ids+=[rt.head_root,rt.cp_fp,rt.tour_fingerprint]
            print("identity",hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16])
if __name__=="__main__": main()
