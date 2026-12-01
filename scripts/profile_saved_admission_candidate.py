"""Read-only instrumentation for warm real HTTP states; engine sources unchanged.

Load the verified #1959 evidence harness (already patched only for evidence),
then instrument each request independently. Cold GET is setup, recorded but not
deeply instrumented. GC callbacks are observation only. No cache/timeout changes.
"""
from __future__ import annotations

import collections
import functools
import gc
import json
import os
import time
from pathlib import Path
import profile_native_tour_inspection as harness
import diagnose_cold_tour_inspect as observer

MODE = os.environ.get("WARM_INSPECT_MODE", "timing")
assert MODE in ("timing","phases")

if MODE == "phases":
    from tests.api.test_saved_revision_history_api import ApiServer
    from beta_engine.infrastructure.db import native_fork_source_projection as projection
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as cp
    from beta_engine.application import calendar_native_tour_context as ctx
    from beta_engine.infrastructure.db import calendar_native_competition as competition

    observer.install_observers()
    for owner,name,label in [
        (projection,"_checked_checkpoint","projection.checked_checkpoint"),
        (projection,"_decoded_global_source","projection.decoded_global_source"),
        (projection,"_decoded_value","projection.decoded_value"),
        (cp,"decoded_checkpoint_body","checkpoint.decoded_body_guard"),
        (cp,"verify_checkpoint","checkpoint.verify"),
        (ctx,"native_working_context","tour.native_working_context"),
        (competition,"replayed_global_checkpoint_value","checkpoint.replayed_value"),
        (competition,"replayed_global_tour_value","tour.replayed_value"),
    ]:
        observer.wrap(owner,name,label)

    # Observe exact real cache-admission work without extra encoding.
    # B has the production bound; A does not. No forced bypass on either arm.
    admission_stats = collections.Counter()
    admission_original = projection.decoded_global_checkpoint_component
    canonical_original = projection.canonical_json
    bound_original = getattr(projection, "_decoded_checkpoint_exceeds_budget", None)

    @functools.wraps(canonical_original)
    def canonical_observed(payload):
        selected = observer.active and type(payload) is dict and tuple(payload) == ("calendar_player_sporting_checkpoint",)
        start = time.thread_time_ns() if selected else 0
        result = canonical_original(payload)
        if selected:
            admission_stats.update(encoded_envelopes=1, encoded_chars=len(result),
                                   encode_cpu_ns=time.thread_time_ns()-start)
        return result

    @functools.wraps(admission_original)
    def admission_observed(repository, component, **kwargs):
        if observer.active:
            text = kwargs.get("_component_text")
            admission_stats.update(admission_calls=1, known_span_calls=int(type(text) is str),
                known_span_chars=len(text) if type(text) is str else 0)
        return admission_original(repository, component, **kwargs)

    projection.canonical_json = canonical_observed
    projection.decoded_global_checkpoint_component = admission_observed
    import sys
    for module_name, module in list(sys.modules.items()):
        if module is not None and module_name.startswith("beta_engine."):
            for name, value in list(vars(module).items()):
                if value is admission_original:
                    setattr(module, name, admission_observed)
    if bound_original is not None:
        @functools.wraps(bound_original)
        def bound_observed(component, limit):
            start = time.thread_time_ns()
            result = bound_original(component, limit)
            if observer.active:
                admission_stats.update(bound_calls=1, bound_successes=int(result),
                                       bound_cpu_ns=time.thread_time_ns()-start)
            return result
        projection._decoded_checkpoint_exceeds_budget = bound_observed

    original = harness.Client.call
    gc_stats=collections.Counter()
    gc_starts={}

    def gc_event(phase,info):
        if not observer.active:
            return
        key=(__import__("threading").get_ident(),info["generation"])
        if phase=="start":
            gc_starts[key]=time.perf_counter_ns()
        else:
            start=gc_starts.pop(key,None)
            if start is not None:
                generation=info["generation"]
                gc_stats.update({f"gen{generation}_calls":1,
                                 f"gen{generation}_wall_ns":time.perf_counter_ns()-start,
                                 f"gen{generation}_collected":info["collected"]})
    gc.callbacks.append(gc_event)

    @functools.wraps(original)
    def call(self,method,path,payload=None,*,kind,label):
        observer.stats.clear()
        observer.checkpoint_inputs.clear()
        observer.checkpoint_sizes.clear()
        observer.sql.clear()
        admission_stats.clear()
        gc_stats.clear()
        gc_starts.clear()
        observer.active=label not in ("first-after-restart","inspect:after-restart")
        try:
            return original(self,method,path,payload,kind=kind,label=label)
        finally:
            observer.active=False
            if self.log and self.log[-1]["label"]==label:
                record=self.log[-1]
                record["detailed_phases"]={k:dict(v) for k,v in observer.stats.items()}
                record["checkpoint_inputs"]=[{"sha256":k,"calls":n,"chars":observer.checkpoint_sizes[k]} for k,n in observer.checkpoint_inputs.items()]
                record["gc_stats"]=dict(gc_stats)
                record["admission_stats"]=dict(admission_stats)
                record["unobserved_targets"]=list(observer.missing)
                print("WARM_PHASES",json.dumps({"label":label,"kind":kind,
                      "phases":record["detailed_phases"],"gc":record["gc_stats"],"admission":record["admission_stats"]}),flush=True)
    harness.Client.call=call

if __name__=="__main__":
    # Use the timing harness mode in both cases; observer supplies detailed
    # warm phase measurements only. Avoid duplicate wrapper instrumentation.
    raise SystemExit(harness.main())
