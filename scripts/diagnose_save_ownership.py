"""Diagnostic-only Save liveness census, with explicit roots and no frame locals.

A bounded identity visitor records integer ids, sizes and root-group masks.
It does NOT hold objects between observations, follow frames/functions/weakrefs
or call application properties/model_dump. Python shallow-size sum for supported
containers/models only; it is not RSS, a complete heap census, or proof of
exclusive ownership outside enumerated roots. No release experiment here.
"""
from __future__ import annotations
import ast
from collections import Counter, OrderedDict, defaultdict
from dataclasses import fields, is_dataclass
import json
from pathlib import Path
import sys
import time
import weakref
from pydantic import BaseModel

CAP = 3_000_000
BIG = 4 * 1024 * 1024
CP = "calendar_player_sporting_checkpoint"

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
    names=list(roots)
    # id -> packed (shallow byte size << number of roots) | ownership mask.
    # No object is stored in this map. Distinct groups rewalk only if a new
    # bit is added; each object's bytes are counted once in the union.
    width=len(names)
    mask=(1<<width)-1
    seen={}
    unknown=Counter()
    large_texts={}
    capped=False
    def visit(value,bit,depth=0):
        nonlocal capped
        if depth>80:
            unknown["depth_limit"]+=1
            return
        typ=type(value)
        if value is None or typ is bool or typ is type or isinstance(value,weakref.ReferenceType):
            return
        oid=id(value)
        packed=seen.get(oid)
        if packed is None:
            if len(seen)>=CAP:
                capped=True
                return
            size=sys.getsizeof(value)
            seen[oid]=(size<<width)|bit
        elif packed&bit:
            return
        else:
            seen[oid]=packed|bit
            size=packed>>width
        if typ in (str,bytes,bytearray,int,float,complex):
            if typ in (str,bytes) and size>=BIG:
                large_texts[oid]=(size,seen[oid]&mask)
            return
        if typ is dict or typ is OrderedDict:
            for k,v in value.items():
                visit(k,bit,depth+1)
                visit(v,bit,depth+1)
        elif typ in (tuple,list,set,frozenset):
            for v in value:visit(v,bit,depth+1)
        elif isinstance(value,BaseModel):
            # Real stored fields; don't call Pydantic validators or computed fields.
            visit(object.__getattribute__(value,"__dict__"),bit,depth+1)
            for attr in ("__pydantic_fields_set__","__pydantic_extra__","__pydantic_private__"):
                try:child=object.__getattribute__(value,attr)
                except AttributeError:continue
                visit(child,bit,depth+1)
        elif is_dataclass(value) and not isinstance(value,type):
            if hasattr(value,"__dict__"):
                visit(object.__getattribute__(value,"__dict__"),bit,depth+1)
            else:
                for field in fields(value):
                    visit(object.__getattribute__(value,field.name),bit,depth+1)
        elif typ in (canonical_text.Layout,canonical_text.ProvenCanonicalText):
            for attr in typ.__slots__:
                if attr in ("__weakref__","reference"):continue
                visit(object.__getattribute__(value,attr),bit,depth+1)
        elif typ.__module__=="beta_engine.infrastructure.db.models":
            # Never traverse ORM instance state, mapper, session or descriptors.
            data=object.__getattribute__(value,"__dict__")
            visit(data,bit,depth+1)
        elif isinstance(value,tuple):
            for v in value:visit(v,bit,depth+1)
        else:
            unknown[typ.__module__+"."+typ.__qualname__]+=1
    alias={
        "constructed_checkpoint_is_parent": assembled[0]["content"].get(CP) is predecessor[5],
        "old_payload_is_state_payload":predecessor[1] is predecessor[0].saved_revision.payload,
        "base_content_is_old_content":predecessor[3] is predecessor[1]["content"],
        "previous_checkpoint_is_signed_parent":predecessor[4] is predecessor[5],
        "receipt_payload_is_constructed":receipt[0].payload is assembled[0],
        "receipt_checkpoint_is_constructed":receipt[0].payload["content"].get(CP) is assembled[0]["content"].get(CP),
        "captured_checkpoint_is_checkpoint_read":bool(models[0] is not None and models[1] is not None and models[0].state is models[1][1]),
    }
    for i,name in enumerate(names):
        visit(roots[name],1<<i)
    # Summaries by exact bitmask; no application refs or per-object ids in artifact.
    sums=defaultdict(lambda:[0,0])
    for packed in seen.values():
        row=sums[packed&mask]
        row[0]+=packed>>width
        row[1]+=1
    group_totals={name:sum(v[0] for m,v in sums.items() if m&(1<<i)) for i,name in enumerate(names)}
    candidate_mask=(1<<names.index("assembled"))|(1<<names.index("predecessor"))
    total=sum(v[0] for v in sums.values())
    result={"label":label,"aliases":alias,"unique_objects":len(seen),"capped":capped,
            "unknown_shallow_types":dict(unknown.most_common(30)),
            "group_reachable_bytes":group_totals,"union_bytes":total,
            "exclusive_assembled_bytes":sums[1<<names.index("assembled")][0],
            "exclusive_predecessor_bytes":sums[1<<names.index("predecessor")][0],
            "exclusive_combined_candidate_bytes":sum(v[0] for m,v in sums.items() if m and not m&~candidate_mask),
            "large_text_groups":[{"bytes":size,"groups":[n for i,n in enumerate(names) if m&(1<<i)]}
                                 for size,m in large_texts.values()],
            "ownership_masks":[{"groups":[n for i,n in enumerate(names) if m&(1<<i)],
                                "bytes":v[0],"objects":v[1]} for m,v in sorted(sums.items()) if v[1]],
            "rss_before":before,"rss_with_visitor":memory_kib(),
            "observer_wall":time.monotonic()-start,
            "note":"Known Python container/model reachable sizes only. Exclusive relative to listed roots; hidden owners, native and allocator memory not measured. Unknown types shallow only."}
    del seen,roots,repo_values,orm_values,large_texts
    print("SAVE_OWNERSHIP",json.dumps(result,sort_keys=True),flush=True)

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
