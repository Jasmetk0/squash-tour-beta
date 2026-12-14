"""Record driver counters without modifying the workload or the tested runtime."""
import json
from contextlib import closing
from pathlib import Path
import sys
from time import perf_counter, process_time
import segment

def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path("/proc/self/io").read_text().splitlines())}

def restore(path,target):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
    with closing(L5Store(path)) as store:
        with closing(L5Runtime.open(store,"run","branch",semantic=True)) as rt:
            from beta_engine.experiment_gen2.runtime_l5 import CP_KEY
            import hashlib
            def size(digest):
                return store.db.execute("SELECT length(body) FROM l5_blobs WHERE digest=?",(digest,)).fetchone()[0]
            digests=[*rt.closed["cp.events"].element_digests(store),*rt.windows["cp.events"].digests]
            assert len(digests)==rt.events_total()
            manifest=rt.header["components"][CP_KEY]
            checkpoint={"manifest_stored":size(manifest),"manifest_raw":len(store.get_blob(manifest).encode()),
                        "event_count":len(digests),"unique_events_stored":sum(size(d) for d in set(digests)),
                        "ordered_event_digest":hashlib.sha256("".join(digests).encode()).hexdigest()}
            start,cpu=perf_counter(),process_time()
            action=rt.restore(target,"phase8-restore")
            wall,used=perf_counter()-start,process_time()-cpu
            state=segment.state(rt)
    with closing(L5Store(path)) as store:
        with closing(L5Runtime.open(store,"run","branch",semantic=True)) as rt:
            assert state==segment.state(rt) and rt.head_root==action["root"]
            print("RESTORED",json.dumps(dict(wall=wall,cpu=used,logical=state,root=rt.head_root,checkpoint=checkpoint)))

if __name__ == "__main__":
    if sys.argv[1]=="restore":
        restore(*sys.argv[2:])
    elif sys.argv[1]=="prepare":
        segment.main()
    else:
        import resource
        stats = []
        slot_costs = []
        step = segment.Driver.step
        def observed(self, action, *args, **kwargs):
            receipt=step(self,action,*args,**kwargs)
            if action=="next-slot":
                slot_costs.append(dict(matches=len(self.rt.cp.events[-1].accepted),wall=receipt["execute"],
                                       cumulative_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            return receipt
        segment.Driver.step=observed
        close = segment.Driver.close
        def finish(self):
            stats.append({"db":self.store.counters.as_dict(),"enc":dict(self.store.serial_encoding_stats)})
            close(self)
        segment.Driver.close = finish
        before=io()
        segment.main()
        delta={k:v-before[k] for k,v in io().items()}
        assert len(stats)==1
        if sys.argv[-1]=="0":
            assert stats[0]["enc"]["calls"] and stats[0]["enc"]["reused_results"]
        print("METRICS",json.dumps(dict(io=delta,slots=slot_costs,**stats[0])))
