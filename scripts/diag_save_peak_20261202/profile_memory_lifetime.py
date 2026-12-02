"""Read-only observation of real HTTP memory lifetime on the combined tree.

No production changes. Normal runs use OS counters only; attribution run traces
only one warm GET and Save, not cold lineage. No forced GC, malloc trim, extra
SQLite connections or retention of observed application objects.
"""
from __future__ import annotations
import collections
import functools
import gc
import json
import os
from pathlib import Path
import sys
import time
import tracemalloc
import profile_native_tour_inspection as harness
from process_measurement import memory_kib

MODE=os.environ.get("MEMORY_PROFILE_MODE","lifetime")
assert MODE in ("lifetime","attribution")
def memory():
    out=memory_kib()
    path=Path("/proc/self/smaps_rollup")
    if path.exists():
        for line in path.read_text().splitlines():
            key,sep,rest=line.partition(":")
            if sep and key in ("Rss","Pss","Pss_Anon","Pss_File","Private_Clean","Private_Dirty","Anonymous","Swap"):
                out[key]=int(rest.split()[0])
    out["gc_count"]=gc.get_count()
    out["gc_stats"]=gc.get_stats()
    return out

def cache_summary(repo):
    # Shallow container census only. No recursive size claims; serialized
    # budget metrics are reported separately from actual retained heap.
    out={}
    with repo._revision_validation_lock:
        for name,value in vars(repo).items():
            if type(value) is not dict or not any(k in name for k in ("cache","proof","projection","fingerprint","hint","reference")):
                continue
            row={"entries":len(value),"shallow_bytes":sys.getsizeof(value)}
            if name in ("_global_tour_projection_cache","_live_calendar_value_cache","_origin_projection_values","_native_source_projection_cache"):
                row["declared_budget_bytes"]=sum(v[0] for v in value.values() if type(v) is tuple and v and type(v[0]) is int)
            out[name]=row
    from beta_engine.infrastructure.db import canonical_text
    proof=canonical_text.PROOFS
    out["canonical_proofs_containers"]={k:{"entries":len(v),"shallow_bytes":sys.getsizeof(v)}
        for k,v in vars(proof).items() if type(v) in (dict,list,tuple)}
    return out

phase_stats=collections.defaultdict(collections.Counter)
phase_on=False
def wrap(owner,name,label):
    desc=vars(owner).get(name)
    if not hasattr(owner,name):
        return False
    static=isinstance(desc,staticmethod)
    cls=isinstance(desc,classmethod)
    original=desc.__func__ if static or cls else getattr(owner,name)
    @functools.wraps(original)
    def measured(*args,**kwargs):
        if not phase_on:
            return original(*args,**kwargs)
        before=memory_kib().get("VmRSS",0)
        traced_before=tracemalloc.get_traced_memory()[0] if tracemalloc.is_tracing() else 0
        start=time.perf_counter_ns()
        try:
            return original(*args,**kwargs)
        finally:
            after=memory_kib()
            now,peak=tracemalloc.get_traced_memory() if tracemalloc.is_tracing() else (0,0)
            x=phase_stats[label]
            x["calls"]+=1
            x["inclusive_wall_ns"]+=time.perf_counter_ns()-start
            x["max_entry_rss_kib"]=max(x["max_entry_rss_kib"],before)
            x["max_exit_rss_kib"]=max(x["max_exit_rss_kib"],after.get("VmRSS",0))
            x["max_positive_boundary_delta_kib"]=max(x["max_positive_boundary_delta_kib"],after.get("VmRSS",0)-before)
            x["max_trace_entry_bytes"]=max(x["max_trace_entry_bytes"],traced_before)
            x["max_trace_exit_bytes"]=max(x["max_trace_exit_bytes"],now)
            x["max_trace_exit_delta_bytes"]=max(x["max_trace_exit_delta_bytes"],now-traced_before)
            # Peak is cumulative across traced request, not attributable to a phase.
            x["max_request_trace_peak_seen_bytes"]=max(x["max_request_trace_peak_seen_bytes"],peak)
    setattr(owner,name,staticmethod(measured) if static else classmethod(measured) if cls else measured)
    if not isinstance(owner,type):
        for modname,mod in list(sys.modules.items()):
            if mod is not None and modname.startswith("beta_engine."):
                for key,val in list(vars(mod).items()):
                    if val is original:
                        setattr(mod,key,measured)
    return True

missing=[]
if MODE=="attribution":
    from beta_engine.application import calendar_tour_service as tour
    from beta_engine.application.calendar_standalone_match_service import CalendarStandaloneMatchService
    from beta_engine.infrastructure.db import repositories, calendar_sporting_checkpoint as cp, native_fork_source_projection as projection, canonical_text, saved_v2_store, calendar_standalone_match_state as matches
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain import run_packages
    repo=repositories.SimulationPersistenceRepository
    for owner,name,label in [
        (tour.CalendarTourService,"inspect","service.inspect"),
        (tour.CalendarTourService,"execute","service.execute"),
        (tour.CalendarTourService,"_context","service.context"),
        (tour.CalendarTourService,"_context_from_saved","service.context_from_saved"),
        (CalendarStandaloneMatchService,"_context","saved.lineage_world"),
        (repo,"_validated_branch_revision_state_in_session","saved.revision_state"),
        (repo,"_validated_saved_revision_core_in_session","saved.validate_revision"),
        (repo,"_to_branch_saved_revision","saved.to_revision"),
        (saved_v2_store,"read_payload","physical.read_payload"),
        (saved_v2_store,"materialize","physical.materialize"),
        (canonical_text.CanonicalTextProofs,"prove","canonical.prove"),
        (canonical_text,"decode_sharing","canonical.decode_sharing"),
        (matches,"decode_prevalidated_calendar_sources","component.decode_prevalidated"),
        (cp,"parse_checkpoint_json","checkpoint.strict_parse"),
        (cp,"_parsed_global_part","checkpoint.strict_part"),
        (cp,"load_checkpoint","checkpoint.live"),
        (cp,"_decode_checkpoint_row","checkpoint.decode_live"),
        (cp,"capture_checkpoint","checkpoint.capture"),
        (projection,"decoded_global_checkpoint_component","projection.saved_checkpoint"),
        (projection,"_checked_checkpoint","checkpoint.checked"),
        (projection,"_copy_decoded_value","projection.copy_value"),
        (projection,"remember_committed_global_sources","save.remember_committed"),
        (slots,"_incremental_checkpoint_fingerprint","replay.fingerprint"),
        (run_packages,"canonical_hash","hash.canonical"),
        (tour.CalendarTourService,"_project_inspection","http.project"),
    ]:
        if not wrap(owner,name,label):missing.append(label)

original_call=harness.Client.call
@functools.wraps(original_call)
def call(self,method,path,payload=None,*,kind,label):
    global phase_on
    before=memory()
    repo=self._diagnostic_server.app.state.runtime.repository
    phase_stats.clear()
    # Trace only one warm GET and Save in a separate process, never mix timings.
    traced=MODE=="attribution" and (label=="repeat-unchanged-1" or kind=="POST save")
    phase_on=MODE=="attribution"
    print("MEMORY_BEGIN",json.dumps({"pid":os.getpid(),"label":label,"kind":kind,"stage":self.stage,
               "monotonic_ns":time.monotonic_ns(),"memory":before,"traced":traced}),flush=True)
    if traced:tracemalloc.start(1)
    try:
        result=original_call(self,method,path,payload,kind=kind,label=label)
        if kind=="POST save":
            __import__("save_phase_probe").end("tour-save")
        after=memory()
        report={"label":label,"kind":kind,"stage":self.stage,"before":before,"after_return":after,
                "cache":cache_summary(repo),"trace":None,"phases":{k:dict(v) for k,v in phase_stats.items()},
                "missing_targets":missing}
        if traced:
            current,peak=tracemalloc.get_traced_memory()
            report["trace"]={"incremental_current_bytes":current,"incremental_peak_bytes":peak,
                            "tracer_overhead_bytes":tracemalloc.get_tracemalloc_memory(),
                            "note":"allocations since request start; not total Python heap; includes harness response parsing"}
            # Top live traced allocations after return only. Snapshot/statistics
            # overhead is not part of the measured HTTP request or peak above.
            if current < 1024**3:
                snap=tracemalloc.take_snapshot()
                report["trace"]["top_live_lines"]=[{"file":str(x.traceback[0].filename),
                    "line":x.traceback[0].lineno,"bytes":x.size,"count":x.count}
                    for x in snap.statistics("lineno")[:20]]
                del snap
        self.log[-1]["memory_lifetime"]=report
        print("MEMORY_END",json.dumps({"pid":os.getpid(),"monotonic_ns":time.monotonic_ns(),**report}),flush=True)
        return result
    finally:
        phase_on=False
        if traced and tracemalloc.is_tracing():tracemalloc.stop()
harness.Client.call=call
if __name__=="__main__":
    print("MEMORY_PROCESS",json.dumps({"pid":os.getpid(),"monotonic_ns":time.monotonic_ns(),
                                      "mode":MODE,"memory":memory()}),flush=True)
    raise SystemExit(harness.main())
