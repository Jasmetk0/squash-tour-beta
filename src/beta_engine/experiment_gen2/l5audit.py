"""Gen II-L5 deferred audit pieces (K-20 for L5): re-derive stored facts from bytes.

Each check streams closed segments one at a time (bounded memory, O(H) time)
and compares a fact that the warm path trusts with its re-derivation:

* ``audit_checkpoint``: the K-24 checkpoint fingerprint of a revision, i.e. the
  production ``canonical_hash`` of the complete checkpoint (closed + window
  events), and the stored SHA-256 state at the closed boundary.

A failed check names the revision; nothing is repaired or re-signed.
"""

from __future__ import annotations

import hashlib
import json

from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5hash import CheckpointHash, checkpoint_suffix
from beta_engine.experiment_gen2.l5store import ClosedSeq
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _canon(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def audit_checkpoint(store, run_id, revision_id, root):
    header = store.read_header(run_id, revision_id, root)
    summary = store.get_json(header["summary"])
    manifest = store.get_json(header["components"][CP_KEY])
    frame = manifest["frame"]
    part = manifest["seqs"]["cp.events"]
    data = summary["closed"]["cp.events"]
    seq = ClosedSeq("cp.events", data["base"], data["pages"], data["tail"])
    root_text = store.get_blob(manifest["root_cp"]).encode()
    state = hashlib.sha256(b'{"branch_id":' + _canon(frame["branch_id"]) + b',"competition_root":'
                           + root_text + b',"events":[')
    count = 0
    for segment_digest in seq.segments(store):
        segment = store.get_json(segment_digest)
        texts = store.get_blobs(segment["elements"])
        for digest in segment["elements"]:
            state.update((b"," if count else b"") + texts[digest].encode())
            count += 1
    if count != seq.base:
        raise G2IntegrityError(f"{revision_id}: closed events do not add up to their base")
    suffix = checkpoint_suffix(type("F", (), frame))
    saved = CheckpointHash.from_json(summary["cp_hash"], None)
    boundary = state.copy()
    boundary.update(suffix)
    if saved.closed != count or saved.base.copy().update(suffix).hexdigest() != boundary.hexdigest():
        raise G2IntegrityError(f"{revision_id}: stored checkpoint hash state differs from the closed events")
    texts = store.get_blobs(part["window"])
    for digest in part["window"]:
        state.update((b"," if count else b"") + texts[digest].encode())
        count += 1
    actual = state.copy()
    actual.update(suffix)
    if actual.hexdigest() != header["checkpoint_fingerprint"]:
        raise G2IntegrityError(f"{revision_id}: checkpoint fingerprint differs from its complete events")
    return {"revision_id": revision_id, "events": count, "fingerprint": header["checkpoint_fingerprint"]}
