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
            start,cpu=perf_counter(),process_time()
            action=rt.restore(target,"phase8-restore")
            wall,used=perf_counter()-start,process_time()-cpu
            state=segment.state(rt)
    with closing(L5Store(path)) as store:
        with closing(L5Runtime.open(store,"run","branch",semantic=True)) as rt:
            assert state==segment.state(rt) and rt.head_root==action["root"]
            print("RESTORED",json.dumps(dict(wall=wall,cpu=used,logical=state,root=rt.head_root)))

if __name__ == "__main__":
    if sys.argv[1]=="restore":
        restore(*sys.argv[2:])
    elif sys.argv[1]=="prepare":
        segment.main()
    else:
        stats = []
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
        print("METRICS",json.dumps(dict(io=delta,**stats[0])))
