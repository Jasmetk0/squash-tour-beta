#!/usr/bin/env python
"""Where does the L4 cold-open memory go? Sample RSS at phase boundaries + census."""
import collections, gc, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import importlib
importlib.import_module("beta_engine.application.calendar_tour_service")  # resolve forward references
from beta_engine.experiment_gen2 import runtime_l4 as l4
from beta_engine.experiment_gen2.l2 import L2Store

def mem():
    out = {}
    for line in open("/proc/self/status"):
        if line.startswith(("VmRSS", "VmHWM")):
            k, v = line.split(":"); out[k] = int(v.split()[0]) // 1024
    out["blocks_M"] = round(sys.getallocatedblocks() / 1e6, 2)
    return out

marks = []
def mark(name):
    marks.append((name, round(time.perf_counter() - T0, 1), mem()))

R = l4.L4Runtime
orig_decode, orig_settle, orig_sem = R._decode_checkpoint, R._settle, R._semantic_check
settles = [0]
def dec(self):
    mark("before_decode"); r = orig_decode(self); mark("after_stream_decode"); return r
def settle(self, ct):
    settles[0] += 1
    if settles[0] % 20 == 0: mark(f"settle_{settles[0]}")
    return orig_settle(self, ct)
def sem(self, *a, **k):
    mark("before_semantic"); r = orig_sem(self, *a, **k); mark("after_semantic"); return r
R._decode_checkpoint, R._settle, R._semantic_check = dec, settle, sem
import beta_engine.experiment_gen2.intern as intern
orig_share = intern.share_values
def share(roots):
    mark("before_share"); r = orig_share(roots); mark("after_share"); return r
intern.share_values = share
T0 = time.perf_counter()
rt = R.open(L2Store(sys.argv[1]), "run", "branch", semantic=os.environ.get("G2_L4_AUDIT") != "none", recover=False)
mark("opened")
gc.collect(); mark("after_gc")
census = collections.Counter(type(o).__name__ for o in gc.get_objects())
print(json.dumps({"marks": marks, "events": len(rt.cp.events), "receipts": len(rt.state.receipts),
                  "top_types": census.most_common(15), "shared": getattr(rt, "shared_stats", None)}))
