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

# One upper-bound feasibility screen, NOT an implementation. The actual
# authenticated checkpoint is still strictly decoded and fingerprint-checked
# by checked(source); no mutable or decoded value is retained or reused here.
# Only this scoped cache call is skipped on B. Every other cache operation
# (including post-commit Save admission) remains original.
SCREEN = os.environ.get("WARM_INSPECT_SCREEN", "")
assert SCREEN in ("", "observe-checkpoint-admission", "bypass-checkpoint-admission")
if SCREEN:
    from beta_engine.infrastructure.db import native_fork_source_projection as _p
    import sys
    original_checkpoint = _p.decoded_global_checkpoint_component
    original_json = _p.canonical_json
    def observe_json(payload):
        text = original_json(payload)
        if type(payload) is dict and tuple(payload) == ("calendar_player_sporting_checkpoint",):
            print("WARM_SCREEN_ADMISSION_TEXT",len(text),text.isascii(),flush=True)
        return text
    _p.canonical_json = observe_json
    original_value = _p._decoded_value
    def observe_value(repository,source,decode,**kwargs):
        payload = source.payload
        raw = kwargs.get("_serialized")
        if type(payload) is dict and tuple(payload) == ("calendar_player_sporting_checkpoint",) and type(raw) is str:
            print("WARM_SCREEN_ADMISSION_TEXT",len(raw),raw.isascii(),flush=True)
        return original_value(repository,source,decode,**kwargs)
    _p._decoded_value = observe_value
    def screen_checkpoint(repository, component, *, run_id, branch_id, decode, _component_text=None):
        # The W15 screen uses actual >64MiB checkpoints; the forced bypass is
        # deliberately NOT a general eligibility policy. All validation remains.
        value = _p._checked_checkpoint(decode(component),component,run_id,branch_id)
        from beta_engine.domain.tournaments.calendar_global_slots import _prime_private_fingerprint
        _prime_private_fingerprint(value,component["fingerprint"])
        print("WARM_SCREEN_BYPASS_CHECKPOINT_ADMISSION",run_id,branch_id,flush=True)
        return value
    if SCREEN == "bypass-checkpoint-admission":
        _p.decoded_global_checkpoint_component = screen_checkpoint
        for module_name,module in list(sys.modules.items()):
            if module is not None and module_name.startswith("beta_engine."):
                for name,value in list(vars(module).items()):
                    if value is original_checkpoint:
                        setattr(module,name,screen_checkpoint)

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
                record["unobserved_targets"]=list(observer.missing)
                print("WARM_PHASES",json.dumps({"label":label,"kind":kind,
                      "phases":record["detailed_phases"],"gc":record["gc_stats"]}),flush=True)
    harness.Client.call=call

if __name__=="__main__":
    # Use the timing harness mode in both cases; observer supplies detailed
    # warm phase measurements only. Avoid duplicate wrapper instrumentation.
    raise SystemExit(harness.main())
