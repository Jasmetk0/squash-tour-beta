"""Cold HTTP diagnostic only; no production changes and no persistent proofs.

Run in a fresh process against a disposable, independently verified SQLite copy.
The old pinned HTTP harness supplies exactly the real ApiServer and Tour request.
Instrumentation is NOT used for timing acceptance. Counters report direct
string/bytes arguments and results, not recursively estimated Python object sizes.
"""
from __future__ import annotations

import time
IMPORT_START = time.monotonic_ns()

import argparse
import collections
import functools
import gc
import hashlib
import importlib
import json
import os
import pstats
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import profile_native_tour_inspection as harness

stats = collections.defaultdict(lambda: collections.Counter())
local = threading.local()
lock = threading.Lock()
checkpoint_inputs = collections.Counter()
checkpoint_sizes = {}
sql = collections.Counter()
missing = []
active = False


def sizes(values):
    chars = ascii_bytes = binary = 0
    for value in values:
        if isinstance(value, str):
            chars += len(value)
            if value.isascii():
                ascii_bytes += len(value)
        elif isinstance(value, (bytes, bytearray)):
            binary += len(value)
    return chars, ascii_bytes, binary


def measure(label, function, args, kwargs, *, checkpoint=False, fetched=False):
    if not active:
        return function(*args, **kwargs)
    stack = getattr(local, "stack", None)
    if stack is None:
        stack = local.stack = []
    raw = args[0] if args else kwargs.get("raw")
    # Extra read-only hash work belongs exclusively to this diagnostic. Hash
    # large raw checkpoint strings in chunks to identify repeated actual bytes;
    # neither hold the source nor authorize anything from this hash.
    overhead = 0
    if checkpoint and isinstance(raw, str) and len(raw) >= 1 << 20:
        t = time.perf_counter_ns()
        h = hashlib.sha256()
        for start in range(0, len(raw), 1 << 20):
            h.update(raw[start:start + (1 << 20)].encode("utf-8"))
        digest = h.hexdigest()
        overhead = time.perf_counter_ns() - t
        with lock:
            checkpoint_inputs[digest] += 1
            checkpoint_sizes[digest] = len(raw)
    chars, ascii_bytes, binary = sizes((*args, *kwargs.values()))
    frame = [0, 0]
    stack.append(frame)
    wall = time.perf_counter_ns()
    cpu = time.thread_time_ns()
    result = None
    try:
        result = function(*args, **kwargs)
        return result
    finally:
        w = time.perf_counter_ns() - wall
        c = time.thread_time_ns() - cpu
        stack.pop()
        if stack:
            stack[-1][0] += w
            stack[-1][1] += c
        out_chars, out_ascii, out_binary = sizes((result,))
        rows = 0
        if fetched and isinstance(result, dict):
            rows = len(result)
            out_chars, out_ascii, out_binary = sizes(result.values())
        with lock:
            s = stats[label]
            s.update(calls=1, inclusive_wall_ns=w, inclusive_thread_cpu_ns=c,
                     self_observed_wall_ns=max(0, w-frame[0]),
                     self_observed_thread_cpu_ns=max(0, c-frame[1]),
                     input_text_chars=chars, input_ascii_bytes=ascii_bytes,
                     input_binary_bytes=binary, output_text_chars=out_chars,
                     output_ascii_bytes=out_ascii, output_binary_bytes=out_binary,
                     fetched_rows=rows, diagnostic_digest_overhead_ns=overhead)
            if checkpoint:
                s.update(raw_calls=int(isinstance(raw, str)),
                         decoded_body_calls=int(kwargs.get("_decoded") is not None),
                         proven_body_calls=int(kwargs.get("_proven") is not None))


def wrap(owner, name, label, *, checkpoint=False, fetch_factory=False):
    if not hasattr(owner, name):
        missing.append(label)
        return
    descriptor = vars(owner).get(name)
    static = isinstance(descriptor, staticmethod)
    classmethod_ = isinstance(descriptor, classmethod)
    original = descriptor.__func__ if static or classmethod_ else getattr(owner, name)

    @functools.wraps(original)
    def observed(*args, **kwargs):
        result = measure(label, original, args, kwargs, checkpoint=checkpoint)
        if fetch_factory:
            inner = result
            def measured_fetch(*a, **kw):
                return measure("sqlite.saved_v2_node_fetch", inner, a, kw, fetched=True)
            return measured_fetch
        return result

    setattr(owner, name, staticmethod(observed) if static else classmethod(observed) if classmethod_ else observed)
    if not isinstance(owner, type):
        # Most gates import functions directly. Replace already imported exact
        # aliases too; future imports receive the wrapped original automatically.
        for module_name, module in list(sys.modules.items()):
            if module is None or not module_name.startswith("beta_engine."):
                continue
            for key, value in list(vars(module).items()):
                if value is original:
                    setattr(module, key, observed)


def install_observers():
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    from beta_engine.application import calendar_tour_service as tour
    from beta_engine.application.calendar_standalone_match_service import CalendarStandaloneMatchService
    from beta_engine.infrastructure.db import repositories, canonical_text, saved_v2_store
    from beta_engine.infrastructure.db import calendar_sporting_checkpoint as cp
    from beta_engine.infrastructure.db import calendar_standalone_match_state as matches
    from beta_engine.infrastructure.db import native_fork_runtime_state as runtime
    from beta_engine.infrastructure.db import native_fork_source_projection as projection
    from beta_engine.infrastructure.db import calendar_global_slot_origins as origins
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain import run_packages
    from fastapi import routing
    from fastapi.responses import JSONResponse

    # SQL trace includes actual driver statements (including the direct Saved
    # v2 node reader), not only ORM cursor executions. Never retain SQL text.
    def connected(dbapi, _record):
        def trace(statement):
            if active:
                kind = statement.lstrip().split(None, 1)[0].upper() if statement.strip() else "EMPTY"
                with lock:
                    sql[kind] += 1
        dbapi.set_trace_callback(trace)
    event.listen(Engine, "connect", connected)

    repo = repositories.SimulationPersistenceRepository
    targets = [
        (tour.CalendarTourService, "inspect", "http.service"),
        (tour.CalendarTourService, "_context", "tour.context"),
        (tour.CalendarTourService, "_context_from_saved", "tour.context_from_saved"),
        (CalendarStandaloneMatchService, "_context", "saved.lineage_world"),
        (repo, "_validated_branch_revision_state_in_session", "saved.revision_state"),
        (repo, "_validated_branch_revision_lineage_core_in_session", "saved.lineage"),
        (repo, "_prevalidate_cold_global_lineage", "saved.cold_prevalidation"),
        (repo, "_prevalidate_oldest_first_in_scope", "saved.prevalidate_replay_and_ancestors"),
        (repo, "_prevalidate_unproven_oldest_first", "saved.prevalidate_ancestors"),
        (repo, "_validated_saved_revision_core_in_session", "saved.validate_revision"),
        (repo, "_validate_saved_revision_once", "saved.validate_revision_once"),
        (repo, "_to_branch_saved_revision", "saved.to_revision"),
        (saved_v2_store, "read_payload", "physical.read_payload"),
        (saved_v2_store, "stored_text_sha256", "physical.stored_text_sha256"),
        (saved_v2_store, "authenticated_nodes", "physical.authenticated_nodes"),
        (saved_v2_store, "materialize", "physical.materialize"),
        (saved_v2_store, "_materialize_nodes", "physical.flatten"),
        (saved_v2_store, "parse_node", "physical.parse_node"),
        (saved_v2_store, "sha256_hex", "physical.sha256_hex"),
        (runtime, "actual_dependency_signature", "physical.dependency_signature"),
        (runtime, "assert_current_saved_row", "physical.assert_current_row"),
        (runtime, "release_snapshot_saved_text", "saved.release_text"),
        (canonical_text.CanonicalTextProofs, "prove", "canonical.prove"),
        (canonical_text, "verify_canonical_text", "canonical.verify_text"),
        (canonical_text, "decode_sharing", "canonical.decode_sharing"),
        (canonical_text, "span_canonical_hash", "canonical.span_hash"),
        (canonical_text, "composite_proven_hash", "canonical.composite_hash"),
        (origins, "is_global_slot_row", "saved.route_global_slot"),
        (origins, "_shared_decode", "saved.shared_decode"),
        (origins, "verify_saved_global_origins", "saved.global_origins"),
        (matches, "load_saved_calendar_sources", "component.load_saved_sources"),
        (matches, "load_saved_calendar_match", "component.load_saved_match"),
        (matches, "decode_prevalidated_calendar_sources", "component.decode_prevalidated"),
        (cp, "saved_checkpoint", "checkpoint.saved"),
        (cp, "_parsed_global_part", "checkpoint.strict_part"),
        (cp, "load_checkpoint", "checkpoint.live"),
        (cp, "_decode_checkpoint_row", "checkpoint.decode_live"),
        (projection, "decoded_global_tour_source", "projection.saved_tour"),
        (projection, "decoded_global_checkpoint_component", "projection.saved_checkpoint"),
        (projection, "_copy_decoded_value", "projection.copy_value"),
        (projection, "_value_identity", "projection.value_identity"),
        (projection, "decoded_live_calendar_component", "projection.live_component"),
        (run_packages, "canonical_hash", "hash.canonical"),
        (slots, "_replay_fingerprint", "replay.fingerprint"),
        (slots, "_incremental_checkpoint_fingerprint", "replay.incremental_checkpoint"),
        (slots, "_incremental_tour_fingerprint", "replay.incremental_tour"),
        (tour.CalendarTourService, "_project_inspection", "tour.project_inspection"),
        (routing, "serialize_response", "http.serialize_response"),
        (JSONResponse, "render", "http.json_render"),
    ]
    for owner, name, label in targets:
        # FastAPI serialization is async; the HTTP thread CPU attribution and
        # JSONResponse render remain measured, but wrapping a coroutine would
        # otherwise measure only its construction. Skip it explicitly.
        if label == "http.serialize_response":
            missing.append(label + ": async; see request and render totals")
            continue
        wrap(owner, name, label)
    wrap(cp, "parse_checkpoint_json", "checkpoint.strict_parse", checkpoint=True)
    wrap(saved_v2_store, "connection_fetch", "sqlite.node_fetch_factory", fetch_factory=True)


def install_fingerprint_observers():
    """Track actual encoded bytes and private prefix hit rates; no reuse."""
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain import run_packages
    original_dumps = json.dumps
    original_hash = run_packages.canonical_hash
    hashes = collections.defaultdict(collections.Counter)
    encodings = collections.defaultdict(collections.Counter)
    prefix = collections.Counter()
    tracked = {
        ("calendar_global_slots.py", "encode"),
        ("calendar_global_slots.py", "_canonical_bytes"),
        ("calendar_native_competition.py", "_verify_competition_payload"),
        ("calendar_sporting_checkpoint.py", "saved_checkpoint"),
        ("calendar_sporting_checkpoint.py", "_parsed_global_part"),
        ("calendar_sporting_checkpoint.py", "parse_checkpoint_json"),
        ("calendar_standalone_match_state.py", "load_saved_calendar_sources"),
        ("run_packages.py", "canonical_hash"),
    }

    def source(frame):
        return os.path.basename(frame.f_code.co_filename), frame.f_code.co_name

    @functools.wraps(original_dumps)
    def observed_dumps(*args, **kwargs):
        if not active:
            return original_dumps(*args, **kwargs)
        caller = sys._getframe(1)
        location = source(caller)
        if location not in tracked:
            return original_dumps(*args, **kwargs)
        if location == ("run_packages.py", "canonical_hash"):
            # Preserve the original caller despite the diagnostic hash wrapper.
            caller = caller.f_back
            if caller.f_code.co_name == "observed_hash":
                caller = caller.f_back
            location = source(caller)
        start = time.thread_time_ns()
        value = original_dumps(*args, **kwargs)
        cpu = time.thread_time_ns() - start
        if len(value) >= 1 << 20:
            hstart = time.thread_time_ns()
            digest = hashlib.sha256()
            byte_count = 0
            for i in range(0, len(value), 1 << 20):
                part = value[i:i+(1 << 20)].encode("utf-8")
                byte_count += len(part)
                digest.update(part)
            overhead = time.thread_time_ns() - hstart
            encodings[("/".join(location), digest.hexdigest())].update(
                calls=1, total_bytes=byte_count, cpu_ns=cpu, diagnostic_hash_cpu_ns=overhead)
        return value

    @functools.wraps(original_hash)
    def observed_hash(*args, **kwargs):
        if not active:
            return original_hash(*args, **kwargs)
        location = source(sys._getframe(1))
        start = time.thread_time_ns()
        digest = original_hash(*args, **kwargs)
        hashes[("/".join(location), digest)].update(calls=1, cpu_ns=time.thread_time_ns()-start)
        return digest

    json.dumps = observed_dumps
    for module_name, module in list(sys.modules.items()):
        if module is None or not module_name.startswith("beta_engine."):
            continue
        for key, value in list(vars(module).items()):
            if value is original_hash:
                setattr(module, key, observed_hash)
    original_incremental = slots._incremental_checkpoint_fingerprint

    @functools.wraps(original_incremental)
    def observed_incremental(value, scope):
        if not active or not isinstance(value, slots.GlobalCompetitionCheckpoint):
            return original_incremental(value, scope)
        cache = scope.get("checkpoint_prefixes", {})
        key = (id(value.competition_root), value.run_id, value.branch_id, value.schema_version)
        entry = cache.get(key)
        root_hit = entry is not None and entry["root"] is value.competition_root
        first = value.events[0] if value.events else None
        chain = entry["chains"].get(id(first)) if root_hit else None
        chain_hit = chain is not None and chain["first"] is first
        shared = 0
        if chain_hit:
            for a,b in zip(chain["events"], value.events):
                if a is not b:
                    break
                shared += 1
        prefix.update(calls=1, root_hits=int(root_hit), chain_hits=int(chain_hit),
                      events_total=len(value.events), shared_events=shared,
                      events_to_encode=len(value.events)-shared,
                      auxiliary_requested=int(scope.get("collect_checkpoint_value_hashes",False)))
        return original_incremental(value, scope)

    slots._incremental_checkpoint_fingerprint = observed_incremental

    def report():
        def rows(table):
            return [{"caller":caller,"sha256":digest,**dict(values)}
                    for (caller,digest),values in table.items()]
        return {"canonical_hash_outputs":rows(hashes),"large_json_encodings":rows(encodings),
                "incremental_checkpoint_prefix":dict(prefix),
                "notes":"Actual encoded UTF-8 bytes >=1 MiB, extra digest overhead measured. Identical bytes do not imply safe reuse across mutable objects or validation boundaries."}
    return report


def install_identity_observers():
    """Conservative shadow cache of exact private objects, never used to return values.

    Retain weak references to the source models only, so the observer cannot
    extend their lifetime. Scope-local metadata disappears with the existing
    private replay scope. A dead source is a miss (under-counts feasible reuse).
    Actual fingerprint/serialization still runs on EVERY original call.
    """
    import inspect
    import weakref
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    counts = collections.Counter()
    enc = collections.Counter()
    descriptor = slots.GlobalSlot.__dict__["snapshot_fingerprint"]
    original = descriptor.fget
    original_dumps = json.dumps
    source_lines, first = inspect.getsourcelines(slots._incremental_checkpoint_fingerprint)
    event_line, = [first+i for i,line in enumerate(source_lines)
                   if "encoded = encode(event.model_dump(mode='json'))" in line]

    @functools.wraps(original)
    def observed_snapshot(value):
        if not active:
            return original(value)
        scope = slots._replay_projections.get()
        counts["calls"] += 1
        if scope is None:
            counts["outside_scope"] += 1
            return original(value)
        memo = scope["fingerprints"]
        known = memo.get((id(value), "slot_snapshot"))
        if known is not None and known[0] is value:
            counts["existing_hits"] += 1
            return original(value)
        counts["actual_scoped_computations"] += 1
        # The snapshot is a function ONLY of these scalar fields, week, players
        # and authorities. accepted/scheduled/walkovers do not participate.
        scalar = (value.schema_version == "calendar_global_slot.v4", value.run_id,
                  value.branch_id, value.number, value.source_checkpoint_fingerprint,
                  value.source_health_fingerprint)
        objects = (value.week, value.players, value.authorities)
        index = (scalar, tuple(id(x) for x in objects))
        shadow = scope.setdefault("_diag_snapshot_identity", {})
        prior = shadow.get(index)
        old = prior[0]() if prior else None
        hit = old is not None and old.week is value.week and old.players is value.players and old.authorities is value.authorities
        # More permissive exact-element key, useful if Pydantic reconstructed
        # only a tuple wrapper. Still compare identity of every constituent.
        member_key = (scalar, id(value.week), tuple(map(id,value.players)),
                      tuple(map(id,value.authorities)))
        members = scope.setdefault("_diag_snapshot_members", {})
        prior_m = members.get(member_key)
        old_m = prior_m[0]() if prior_m else None
        hit_m = (old_m is not None and old_m.week is value.week
                 and len(old_m.players)==len(value.players) and len(old_m.authorities)==len(value.authorities)
                 and all(a is b for a,b in zip(old_m.players,value.players))
                 and all(a is b for a,b in zip(old_m.authorities,value.authorities)))
        start = time.thread_time_ns()
        result = original(value)
        cpu = time.thread_time_ns()-start
        counts["actual_scoped_cpu_ns"] += cpu
        if hit:
            counts["same_tuple_hits"] += 1
            counts["same_tuple_cpu_ns"] += cpu
            if result != prior[1]:
                counts["same_tuple_digest_mismatch"] += 1
        if hit_m:
            counts["same_member_hits"] += 1
            counts["same_member_cpu_ns"] += cpu
            if result != prior_m[1]:
                counts["same_member_digest_mismatch"] += 1
        try:
            ref = weakref.ref(value)
        except TypeError:
            counts["weakref_unavailable"] += 1
        else:
            shadow[index] = (ref,result)
            members[member_key] = (ref,result)
            for table in (shadow,members):
                while len(table)>128:
                    table.pop(next(iter(table)))
        return result

    slots.GlobalSlot.snapshot_fingerprint = property(observed_snapshot, descriptor.fset, descriptor.fdel, descriptor.__doc__)

    @functools.wraps(original_dumps)
    def observed_dumps(*args, **kwargs):
        if not active:
            return original_dumps(*args, **kwargs)
        caller = sys._getframe(1)
        if caller.f_code.co_name != "encode" or caller.f_back is None:
            return original_dumps(*args, **kwargs)
        outer = caller.f_back
        if outer.f_code.co_name != "_incremental_checkpoint_fingerprint" or outer.f_lineno != event_line:
            return original_dumps(*args, **kwargs)
        event = outer.f_locals["event"]
        scope = outer.f_locals["scope"]
        start = time.thread_time_ns()
        value = original_dumps(*args, **kwargs)
        cpu = time.thread_time_ns()-start
        raw = value.encode("utf-8")
        size = len(raw)
        digest = hashlib.sha256(raw).digest()
        enc.update(calls=1,bytes=size,cpu_ns=cpu)
        try:
            ref = weakref.ref(event)
        except TypeError:
            enc["weakref_unavailable"] += 1
            return value
        # Simulate several bounded byte budgets with metadata ONLY. A hit is
        # counted only for same live object and exactly equal actual encoding.
        for limit in (16,32,64):
            table = scope.setdefault(f"_diag_event_lru_{limit}", collections.OrderedDict())
            prior = table.pop(id(event),None)
            if prior is not None and prior[0]() is event:
                if prior[1] == digest and prior[2] == size:
                    enc.update({f"hit_{limit}":1,f"hit_bytes_{limit}":size,f"hit_cpu_ns_{limit}":cpu})
                else:
                    enc[f"digest_mismatch_{limit}"] += 1
            if size <= limit*1024*1024:
                table[id(event)] = (ref,digest,size)
                while sum(x[2] for x in table.values()) > limit*1024*1024 or len(table)>128:
                    table.popitem(last=False)
        return value

    json.dumps = observed_dumps
    return lambda: {"slot_snapshot":dict(counts),"event_encoding":dict(enc),
                    "notes":"Weak references, scope-local identity shadow only, all actual work runs unchanged. Byte budgets count hypothetical canonical event bytes, not retained objects or auxiliary encodings. CPU excludes model_dump and diagnostic overhead; hits are conservative due to weak refs."}


def install_replay_observers():
    """Explain actual replay boundaries and whether an existing cache hits.

    Never bypass the component gate, change a scope, or return cached outputs.
    Only record counts, digests and durations. Recomputed diagnostic input
    keys are observational, not authentication.
    """
    from beta_engine.infrastructure.db import calendar_native_competition as comp
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    gate = collections.Counter()
    misses = collections.Counter()
    replay_rows = []
    matches = collections.Counter()
    match_keys = collections.Counter()
    raw_inputs = collections.Counter()
    original_gate = comp.has_replayed_global_components
    original_replay = comp._verify_competition_payload
    original_match = slots._simulate_slot_match
    original_raw = comp._raw_global_inputs

    @functools.wraps(original_gate)
    def observed_gate(payload, proofs, *, _payload_proof=None):
        if not active:
            return original_gate(payload,proofs,_payload_proof=_payload_proof)
        known = (proofs or {}).get("_prefixes",{}).get("_global_replayed_values",{})
        content = payload.get("content",{})
        cp = content.get("calendar_player_sporting_checkpoint",{})
        tour = content.get("calendar_tour_authority",{})
        identity = (cp.get("fingerprint"),tour.get("fingerprint")) if isinstance(cp,dict) and isinstance(tour,dict) else None
        candidate = identity in known if identity is not None else False
        start = time.thread_time_ns()
        result = original_gate(payload,proofs,_payload_proof=_payload_proof)
        gate.update(calls=1, accepted=int(result), candidate_present=int(candidate),
                    proof_present=int(_payload_proof is not None),
                    cpu_ns=time.thread_time_ns()-start)
        if not result:
            misses["candidate_value_mismatch" if candidate else "candidate_absent"] += 1
        return result

    @functools.wraps(original_raw)
    def observed_raw(*args, **kwargs):
        if not active:
            return original_raw(*args, **kwargs)
        start = time.thread_time_ns()
        result = original_raw(*args, **kwargs)
        raw_inputs.update(calls=1,cpu_ns=time.thread_time_ns()-start)
        return result

    @functools.wraps(original_replay)
    def observed_replay(payload, checkpoint, evidence=None, *, verified_global_prefix=None, source_proofs=None):
        if not active:
            return original_replay(payload,checkpoint,evidence,
                                   verified_global_prefix=verified_global_prefix,source_proofs=source_proofs)
        body=payload.get("content",{}).get("calendar_tour_authority",{})
        state=body.get("state",{}) if isinstance(body,dict) else {}
        entry={"checkpoint_schema":getattr(checkpoint,"schema_version",None),
               "event_count":len(getattr(checkpoint,"events",())),
               "receipt_count":len(state.get("receipts",())),
               "prefix_event_count":len(getattr(verified_global_prefix[0],"events",())) if verified_global_prefix is not None else None,
               "prefix_receipt_count":len(getattr(verified_global_prefix[1],"receipts",())) if verified_global_prefix is not None else None,
               "match_calls_before":matches["calls"]}
        start=time.thread_time_ns()
        try:
            result=original_replay(payload,checkpoint,evidence,
                                   verified_global_prefix=verified_global_prefix,source_proofs=source_proofs)
            entry["success"]=True
            return result
        finally:
            entry["cpu_ns"]=time.thread_time_ns()-start
            entry["match_calls_during"]=matches["calls"]-entry["match_calls_before"]
            replay_rows.append(entry)

    @functools.wraps(original_match)
    def observed_match(context, *, seed, anchor, health):
        if not active:
            return original_match(context,seed=seed,anchor=anchor,health=health)
        start=time.thread_time_ns()
        key=(seed,anchor,context.model_dump_json().encode(),health.model_dump_json().encode())
        # Exact byte comparison uses the same key as the existing production
        # memo, with a length-framed diagnostic digest solely for aggregation.
        digest=hashlib.sha256()
        for part in (str(seed).encode(),anchor.encode(),key[2],key[3]):
            digest.update(len(part).to_bytes(8,"big"))
            digest.update(part)
        scope=slots._replay_projections.get()
        cache=scope.get("match_results") if scope is not None else None
        matches.update(calls=1,cache_enabled=int(cache is not None),
                       existing_hits=int(cache is not None and key in cache),
                       diagnostic_cpu_ns=time.thread_time_ns()-start)
        match_keys[digest.hexdigest()]+=1
        start=time.thread_time_ns()
        result=original_match(context,seed=seed,anchor=anchor,health=health)
        matches["original_cpu_ns"]+=time.thread_time_ns()-start
        return result

    comp.has_replayed_global_components=observed_gate
    comp._raw_global_inputs=observed_raw
    comp._verify_competition_payload=observed_replay
    slots._simulate_slot_match=observed_match
    return lambda: {"component_gate":dict(gate),"gate_misses":dict(misses),
                    "replays":replay_rows,"raw_inputs":dict(raw_inputs),
                    "match_memo":dict(matches),
                    "match_key_unique":len(match_keys),
                    "match_key_repeated":sum(n-1 for n in match_keys.values()),
                    "notes":"Candidate presence only selects diagnostics; mismatch is not a classified integrity failure. Prefix lengths describe supplied prefix, not necessarily accepted prefix. No original checks skipped."}


def install_prewarm_handoff_observers():
    """Observe feasibility of a detached proof handoff, never use one.

    Each digest is independently computed over actual text only for diagnostics.
    No layouts, proof objects, row models or text strings are retained by the
    observer; size estimates count the complete layout graph of EACH proof,
    overcounting shared allocations. Actual existing proof machinery runs.
    """
    from beta_engine.infrastructure.db import canonical_text as ct
    from beta_engine.infrastructure.db import native_fork_runtime_state as rt
    from beta_engine.infrastructure.db.exact_text_digest import DIGESTS
    from sqlalchemy import inspect as orm_inspect

    original_prove = ct.CanonicalTextProofs.prove
    original_verify = ct.verify_canonical_text
    prewarm = {}
    later = []
    counts = collections.defaultdict(collections.Counter)
    proof_context = threading.local()

    def locate_model(text):
        frame = sys._getframe(1)
        while frame is not None:
            name = frame.f_code.co_name
            if name in ("_prevalidate_cold_global_lineage", "_prevalidate_unproven_oldest_first"):
                model = frame.f_locals.get("model")
                if model is not None and orm_inspect(model).dict.get("payload_json") is text:
                    return ("prewarm" if name == "_prevalidate_cold_global_lineage" else "oldest"), model
            frame = frame.f_back
        return "other", None

    def digest_text(text):
        start = time.thread_time_ns()
        h = hashlib.sha256()
        for i in range(0,len(text),1<<20):
            h.update(text[i:i+(1<<20)].encode("utf-8"))
        return h.hexdigest(), time.thread_time_ns()-start

    def layout_size(root):
        seen = set()
        stack = [root]
        total = nodes = 0
        while stack:
            obj = stack.pop()
            if id(obj) in seen:
                continue
            seen.add(id(obj))
            total += sys.getsizeof(obj)
            if type(obj) is ct.Layout:
                nodes += 1
                stack.extend((obj.start,obj.end,obj.keys,obj.items,obj.same))
            elif type(obj) is dict:
                stack.extend(obj.keys())
                stack.extend(obj.values())
            elif type(obj) is list:
                stack.extend(obj)
        return total,nodes

    @functools.wraps(original_verify)
    def observed_verify(text, reference=None):
        stage = getattr(proof_context,"stage","other")
        start = time.thread_time_ns()
        result = original_verify(text, reference)
        cpu = time.thread_time_ns()-start
        if active:
            counts[stage].update(actual_verify_calls=1,actual_verify_cpu_ns=cpu)
            proof_context.last_verify = cpu
        return result

    @functools.wraps(original_prove)
    def observed_prove(self,text,*,scope):
        if not active:
            return original_prove(self,text,scope=scope)
        stage,model = locate_model(text)
        previous = getattr(proof_context,"stage","other")
        previous_cpu = getattr(proof_context,"last_verify",None)
        proof_context.stage = stage
        proof_context.last_verify = None
        start = time.thread_time_ns()
        try:
            proof = original_prove(self,text,scope=scope)
            cpu = time.thread_time_ns()-start
            verify_cpu = proof_context.last_verify
        finally:
            proof_context.stage = previous
            proof_context.last_verify = previous_cpu
        counts[stage].update(prove_calls=1,prove_cpu_ns=cpu)
        if proof is None or model is None or type(text) is not str:
            return proof
        key = (model.run_id,model.revision_id)
        if stage == "prewarm" and key not in prewarm:
            start = time.thread_time_ns()
            size,nodes = layout_size(proof.layout)
            census_cpu = time.thread_time_ns()-start
            digest,extra_cpu = digest_text(text)
            reference = proof.reference() if proof.reference is not None else None
            # Metadata only; ids are for observation, never used to bind proof.
            prewarm[key] = {"run_id":key[0],"revision_id":key[1],
                            "chars":len(text),"sha256":digest,"layout_bytes_upper":size,
                            "layout_nodes":nodes,"proof_id":id(proof),
                            "reference_id":id(reference) if reference is not None else None,
                            "verify_cpu_ns":verify_cpu,"census_cpu_ns":census_cpu,
                            "diagnostic_sha_cpu_ns":extra_cpu}
        if stage == "oldest" and key in prewarm and verify_cpu is not None:
            digest,extra_cpu = digest_text(text)
            state = orm_inspect(model)
            memo = rt._proofs.get()
            entry = memo.get(("native_dependency_physical_rows",state.session)) if memo is not None else None
            cache = entry[1] if entry is not None else {}
            bound = cache.get(DIGESTS,{}).get((*key,"payload_json"))
            refreshed = cache.get("refreshed_texts",{}).get(key)
            later.append({"run_id":key[0],"revision_id":key[1],"chars":len(text),
                          "same_actual_digest":digest==prewarm[key]["sha256"],
                          "exact_digest_memo_binding":bound is not None and bound[0] is text and bound[1].hex()==digest,
                          "exact_refresh_identity":refreshed is text,
                          "verify_cpu_ns":verify_cpu,"diagnostic_sha_cpu_ns":extra_cpu})
        return proof

    ct.verify_canonical_text = observed_verify
    ct.CanonicalTextProofs.prove = observed_prove
    return lambda: {"stages":dict(counts),"prewarm":list(prewarm.values()),"oldest_reproved":later,
                    "notes":"Layout footprint sums per-proof reachable Python allocations, deliberately double-counts cross-proof shared metadata; excludes ticket overhead and text. Diagnostic SHA/census overhead separate. Exact digest equality alone never grants integrity or reuse. No proof/text retained by observer, no production gate bypass."}


def read_memory():
    m = harness.memory_kib()
    return {key: round(m.get(key, 0) / 1024, 3) for key in ("VmRSS", "VmHWM")}


def main():
    global active
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--mode", choices=("timing", "phases", "profile", "alloc", "fingerprints", "identities", "replay", "prewarm"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.root = args.root.resolve()
    database = args.root / "run.db"
    assert database.is_file()
    launch = int(os.environ.get("COLD_LAUNCH_NS", IMPORT_START))
    if args.mode == "phases":
        # Import app first so exact aliases can be observed before startup.
        from tests.api.test_saved_revision_history_api import ApiServer
        install_observers()
    fingerprints = None
    if args.mode == "fingerprints":
        from tests.api.test_saved_revision_history_api import ApiServer
        fingerprints = install_fingerprint_observers()
    identities = None
    if args.mode == "identities":
        from tests.api.test_saved_revision_history_api import ApiServer
        identities = install_identity_observers()
    replay = None
    if args.mode == "replay":
        from tests.api.test_saved_revision_history_api import ApiServer
        replay = install_replay_observers()
    prewarm = None
    if args.mode == "prewarm":
        from tests.api.test_saved_revision_history_api import ApiServer
        prewarm = install_prewarm_handoff_observers()
    hargs = SimpleNamespace(sha256=args.sha256, scenario="states", mode=args.mode if args.mode in ("profile", "alloc") else "timing", root=args.root)
    server, client, log = harness.serve(database, hargs, stage="cold-diagnostic")
    samples = []
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            samples.append({"t_s": round((time.monotonic_ns()-launch)/1e9, 3), **read_memory()})
            if stop.wait(.2):
                break

    thread = threading.Thread(target=sample, daemon=True)
    # No extra sampling thread in timing-only trials.
    if args.mode != "timing":
        thread.start()
    try:
        with server:
            ready = time.monotonic_ns()
            before = read_memory()
            gc_before = gc.get_stats()
            allocated_before = getattr(sys, "getallocatedblocks", lambda: None)()
            active = args.mode in ("phases", "fingerprints", "identities", "replay", "prewarm")
            request_start = time.monotonic_ns()
            try:
                view = harness.Tour(client, "run", "branch").inspect("first-after-restart")
            finally:
                done = time.monotonic_ns()
                active = False
            after = read_memory()
            allocated_after = getattr(sys, "getallocatedblocks", lambda: None)()
            gc_after = gc.get_stats()
    finally:
        stop.set()
        if args.mode != "timing":
            thread.join()
    assert len(log) == 1 and log[0]["status"] == 200 and view["saved"]
    result = {
        "mode": args.mode, "snapshot_sha256": args.sha256,
        "process_launch_to_ready_s": (ready-launch)/1e9,
        "process_launch_to_complete_s": (done-launch)/1e9,
        "http_wall_s": log[0]["wall"], "http_process_cpu_s": log[0]["process_cpu"],
        "request_wall_including_client_json_s": (done-request_start)/1e9,
        "over_standard_120s": log[0]["wall"] > 120,
        "response_bytes": log[0]["response_bytes"],
        "complete_json_sha256": hashlib.sha256(json.dumps(view, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest(),
        "memory_before": before, "memory_after": after, "rss_samples": samples,
        "allocated_blocks_before": allocated_before, "allocated_blocks_after": allocated_after,
        "gc_before": gc_before, "gc_after": gc_after,
        "phases": dict(stats), "sql_statement_counts": dict(sql), "unobserved_targets": missing,
        "repeated_large_raw_checkpoint_inputs": [{"sha256": key, "chars": checkpoint_sizes[key], "calls": n} for key,n in checkpoint_inputs.items()],
        "profiler": log[0].get("profiler"),
        "notes": "Self time excludes only nested observed spans; direct text chars and ASCII bytes are lower bounds, not recursively estimated model sizes. Diagnostic hashes and tracing add overhead. HTTP 120s remains unchanged; long diagnostic transport measures timeout violations.",
    }
    if fingerprints is not None:
        args.out.with_name("fingerprints.json").write_text(json.dumps(fingerprints(), indent=2))
    if identities is not None:
        args.out.with_name("identities.json").write_text(json.dumps(identities(), indent=2))
    if replay is not None:
        args.out.with_name("replay.json").write_text(json.dumps(replay(), indent=2))
    if prewarm is not None:
        args.out.with_name("prewarm.json").write_text(json.dumps(prewarm(), indent=2))
    args.out.write_text(json.dumps(result, indent=2))
    print("COLD_RESULT", json.dumps({k:v for k,v in result.items() if k not in ("rss_samples","phases","repeated_large_raw_checkpoint_inputs")}), flush=True)
    if args.mode == "profile":
        prof = args.root / "inspect-000.prof"
        assert prof.is_file()
        import shutil
        shutil.copyfile(prof, args.out.with_suffix(".prof"))
        with args.out.with_suffix(".pstats.txt").open("w") as stream:
            for sort in ("cumulative", "tottime"):
                pstats.Stats(str(prof), stream=stream).strip_dirs().sort_stats(sort).print_stats(100)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
