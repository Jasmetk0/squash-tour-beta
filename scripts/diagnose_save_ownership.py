"""Fair, bounded Save root census for container/model bytes and large text.

Small scalar leaves are outside scope. Use integer identities and root masks,
without retaining the objects themselves beyond the temporary walk. Unknown
strong-reference wrappers remain opaque and are grouped by owning root.
"""
from __future__ import annotations

import ast
from collections import Counter, OrderedDict, defaultdict, deque
from dataclasses import fields, is_dataclass
from itertools import islice
import json
from pathlib import Path
import sys
import time
import weakref

from pydantic import BaseModel

CAP = 21_000_000
TEXT_BYTES = 16 * 1024
LARGE_TEXT = 4 * 1024 * 1024
SLICE = 8_192
SECONDS = 70
CP = "calendar_player_sporting_checkpoint"


def measure_roots(roots, treated_slots=(), *, cap=CAP, seconds=SECONDS):
    start = time.monotonic()
    names = list(roots)
    width = len(names)
    mask = (1 << width) - 1
    seen = {}
    unknown = {name: Counter() for name in names}
    max_depth = Counter()
    large_texts = set()
    stop_reason = None

    def visit(value, name, bit, depth):
        nonlocal stop_reason
        typ = type(value)
        if value is None or typ in (bool, int, float, complex, type) or isinstance(value, weakref.ReferenceType):
            return
        if typ in (str, bytes, bytearray) and len(value) < (TEXT_BYTES - 128) // 4:
            return
        if depth > 80:
            max_depth[name] += 1
            return
        oid = id(value)
        packed = seen.get(oid)
        if packed is None:
            size = sys.getsizeof(value)
            if typ in (str, bytes, bytearray) and size < TEXT_BYTES:
                return
            if len(seen) >= cap:
                stop_reason = "identity limit"
                return
            seen[oid] = (size << width) | bit
        elif packed & bit:
            return
        else:
            size = packed >> width
            seen[oid] = packed | bit
        yield None
        if stop_reason:
            return
        if typ in (str, bytes, bytearray):
            if size >= LARGE_TEXT:
                large_texts.add(oid)
            return
        if typ is dict or typ is OrderedDict:
            for k, v in value.items():
                yield from visit(k, name, bit, depth + 1)
                yield from visit(v, name, bit, depth + 1)
                if stop_reason:
                    return
        elif typ in (list, set, frozenset) or isinstance(value, tuple):
            for v in value:
                yield from visit(v, name, bit, depth + 1)
                if stop_reason:
                    return
        elif isinstance(value, BaseModel):
            yield from visit(object.__getattribute__(value, "__dict__"), name, bit, depth + 1)
            for attr in ("__pydantic_fields_set__", "__pydantic_extra__", "__pydantic_private__"):
                try:
                    child = object.__getattribute__(value, attr)
                except AttributeError:
                    continue
                yield from visit(child, name, bit, depth + 1)
        elif is_dataclass(value) and not isinstance(value, type):
            if hasattr(value, "__dict__"):
                yield from visit(object.__getattribute__(value, "__dict__"), name, bit, depth + 1)
            else:
                for field in fields(value):
                    yield from visit(object.__getattribute__(value, field.name), name, bit, depth + 1)
        elif typ in treated_slots:
            for attr in typ.__slots__:
                if attr not in ("__weakref__", "reference"):
                    yield from visit(object.__getattribute__(value, attr), name, bit, depth + 1)
        elif typ.__module__ == "beta_engine.infrastructure.db.models":
            yield from visit(object.__getattribute__(value, "__dict__"), name, bit, depth + 1)
        else:
            unknown[name][typ.__module__ + "." + typ.__qualname__] += 1

    def walk(name, bit):
        for value in roots[name]:
            yield from visit(value, name, bit, 0)

    work = deque((name, walk(name, 1 << idx)) for idx, name in enumerate(names))
    finished = []
    work_counts = Counter()
    while work and not stop_reason:
        name, iterator = work.popleft()
        visited = sum(1 for _ in islice(iterator, SLICE))
        work_counts[name] += visited
        if visited < SLICE and not stop_reason:
            finished.append(name)
        else:
            work.append((name, iterator))
        if work and not stop_reason and time.monotonic() - start > seconds:
            stop_reason = "observer time limit"
    work.clear()
    del iterator

    sums = defaultdict(lambda: [0, 0])
    for packed in seen.values():
        row = sums[packed & mask]
        row[0] += packed >> width
        row[1] += 1
    candidate_mask = (1 << names.index("assembled")) | (1 << names.index("predecessor"))
    complete_supported_walk = not stop_reason and not max_depth
    observed_candidate_only = sum(v[0] for m, v in sums.items() if not m & ~candidate_mask)
    big = sorted(((seen[oid] >> width, seen[oid] & mask) for oid in large_texts), reverse=True)
    return {
        "unique_objects": len(seen),
        "identity_limit": cap,
        "observer_seconds_limit": seconds,
        "stop_reason": stop_reason,
        "depth_cutoffs": dict(max_depth),
        "finished_roots": finished,
        "walk_observations_by_root": dict(work_counts),
        "unknown_by_root": {name: dict(v.most_common(30)) for name, v in unknown.items() if v},
        "complete_supported_walk": complete_supported_walk,
        "candidate_only_bytes_within_supported_walk": observed_candidate_only if complete_supported_walk else None,
        "total_tracked_bytes_observed": sum(v[0] for v in sums.values()),
        "candidate_bytes_observed": sum(v[0] for m, v in sums.items() if m & candidate_mask),
        "candidate_bytes_observed_under_a_retaining_root": sum(v[0] for m, v in sums.items() if m & candidate_mask and m & ~candidate_mask),
        "observed_root_mask_bytes": [
            {"groups": [n for i, n in enumerate(names) if m & (1 << i)], "bytes": v[0], "objects": v[1]}
            for m, v in sorted(sums.items())
        ],
        "large_texts_observed": [
            {"groups": [n for i, n in enumerate(names) if owners & (1 << i)], "bytes": size}
            for size, owners in big[:100]
        ],
        "large_texts_count": len(big),
    }

def census(label, repository, session, assembled, predecessor, models, receipt, canonical, other):
    from beta_engine.infrastructure.db import canonical_text, native_fork_runtime_state as runtime, saved_v2_store
    from process_measurement import memory_kib
    start=time.monotonic()
    before=memory_kib()
    # Read actual references without copying their content. This wrapper's
    # temporary tuples and the visitor are gone before the next production line.
    repo_values=tuple(v for k,v in vars(repository).items()
                      if any(s in k for s in ("cache","proof","projection","fingerprint","hint","reference"))
                      and isinstance(v,(dict,list,tuple,set,frozenset)))
    orm_values=tuple(session.identity_map.values())+tuple(session.new)+tuple(session.dirty)+tuple(session.deleted)
    roots={
        "assembled":assembled,
        "predecessor":predecessor,
        "captured_models":models,
        "receipt":receipt,
        "canonical":canonical,
        "other_locals":other,
        "orm":orm_values,
        "operation_proofs":(runtime._proofs.get(),runtime._append_ancestor_proofs.get(),
                            canonical_text._operation_proofs.get()),
        "repo_cache":repo_values,
        "global_indexes":(canonical_text.PROOFS._entries,saved_v2_store.KNOWN._entries,
                          saved_v2_store.KNOWN._by_prefix,saved_v2_store.KNOWN._roots,
                          saved_v2_store.TEXT_DIGESTS._entries),
    }
    alias={
        "constructed_checkpoint_is_parent": assembled[0]["content"].get(CP) is predecessor[5],
        "old_payload_is_state_payload":predecessor[1] is predecessor[0].saved_revision.payload,
        "base_content_is_old_content":predecessor[3] is predecessor[1]["content"],
        "previous_checkpoint_is_signed_parent":predecessor[4] is predecessor[5],
        "receipt_payload_is_constructed":receipt[0].payload is assembled[0],
        "receipt_checkpoint_is_constructed":receipt[0].payload["content"].get(CP) is assembled[0]["content"].get(CP),
        "captured_checkpoint_is_checkpoint_read":bool(models[0] is not None and models[1] is not None and models[0].state is models[1][1]),
    }
    result = measure_roots(roots, (canonical_text.Layout, canonical_text.ProvenCanonicalText))
    result.update(label=label, aliases=alias, rss_before=before, rss_after_walk=memory_kib(),
                  observer_wall=time.monotonic() - start,
                  note="Container/model sizes plus large scalar text. Opaque wrappers and external owners are not enumerated; no exact freed-byte or RSS claim.")
    print("SAVE_OWNERSHIP", json.dumps(result, sort_keys=True), flush=True)

# Instrument only the already authenticated global Tour path, after all existing
# exact byte, payload and owner equality checks, before staged source gates.
# Explicit arguments prevent frame.f_locals from retaining dead references.
def patch(path):
    path=Path(path)
    text=path.read_text()
    tree=ast.parse(text)
    fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=="save_viewer_branch_selection_atomically")
    marker='                    # The coupled sporting/Tour sources above have already\n'
    assert text.count(marker)==1
    line=text[:text.index(marker)].count("\n")+1
    assert fn.lineno<line<fn.end_lineno
    deletable=("payload","component","state","old_payload","base_payload","base_content","previous_checkpoint","signed_parent_checkpoint")
    remaining={n.id for n in ast.walk(fn) if isinstance(n,ast.Name) and n.lineno>=line and n.id in deletable}
    assert not remaining,remaining
    print("SAVE_STATIC_LAST_USE",json.dumps({"boundary":line,"last_use":{
          name:max(n.lineno for n in ast.walk(fn) if isinstance(n,ast.Name) and n.id==name)
          for name in deletable}}),flush=True)
    injected='''                    if global_append_before is not None:
                        from diagnose_save_ownership import census
                        census("after_exact_receipt_before_source_gates", self, session,
                               (payload, component),
                               (state, old_payload, base_payload, base_content, previous_checkpoint, signed_parent_checkpoint),
                               (checkpoint_read, captured_sources, authenticated_tour,
                                signed_prefix if not replayed else None,
                                _saved_evidence if not replayed else None,
                                _saved_tour if not replayed else None),
                               (verified_native_save_receipt, saved_run, saved_branch),
                               (canonical_payload_json, canonical_change_summary_json),
                               (draft, summary, new_row, run, branch, global_append_before, actual,
                                origin_value_projections, global_append_ancestors))
'''
    changed=text.replace(marker,injected+marker)
    compile(changed,str(path),"exec")
    path.write_text(changed)
if __name__=="__main__":
    patch(sys.argv[1])
