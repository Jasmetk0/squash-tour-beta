from contextlib import closing
from pathlib import Path
import json
import resource
import sys
import time
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

configure_internal_runtime()
db, out = map(Path, sys.argv[1:])
owner = json.loads(db.with_suffix(".meta.json").read_text())
t0, c0 = time.perf_counter(), time.process_time()
with (closing(L5Store(db, run_id=owner["run_id"])) as store,
      closing(L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
    result = {"wall_s": time.perf_counter() - t0,
              "cpu_s": time.process_time() - c0,
              "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "head_id": rt.head_id, "head_root": rt.head_root,
              "checkpoint_fingerprint": rt.cp_fp, "tour_fingerprint": rt.tour_fingerprint,
              "ordinal": rt.state.week.ordinal,
              "scope": "fresh_process_single_slot_worker"}
    assert rt.state.week.ordinal == 78
out.write_text(json.dumps(result, sort_keys=True))
print("OPEN_RESULT", json.dumps(result, sort_keys=True), flush=True)
