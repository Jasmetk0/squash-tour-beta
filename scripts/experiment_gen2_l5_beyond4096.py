"""Gen II-L5: checkpoint history beyond the production 4,096-event prefix limit.

EXPERIMENT — DO NOT MERGE. Two checks, both on temporary copies:

1. **Fingerprint.** On real events small enough to hold in RAM, K-24 equals the
   production ``GlobalCompetitionCheckpoint.fingerprint`` and every stored event text
   is its canonical production encoding. Then the real events are repeated to N
   events (N > 4,096; one event is ≈ 1.6 MB of canonical text, so such a checkpoint
   cannot be materialised at all): K-24 after segment closes, a saved/resumed state
   and a window must equal one streamed SHA-256 pass over the same canonical bytes,
   also after one more appended event. Production above 4,096 events falls back to
   ``canonical_hash`` of the whole dump on every step.

2. **Segments.** A ``ClosedSeq`` with many thousand elements in an in-memory store:
   pages freeze, membership answers are exact (no Bloom false positive accepted),
   the element order is contiguous and the root changes when any element does.

Usage: experiment_gen2_l5_beyond4096.py STORE [--sizes 4500,12000]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
)
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5hash import CheckpointHash
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store


def _event_texts(store):
    run_id = store.run_id
    rid, root = store.branch_head(run_id, "branch")
    header = store.read_header(run_id, rid, root)
    summary = store.get_json(header["summary"])
    manifest = store.get_json(header["components"][CP_KEY])
    data = summary["closed"]["cp.events"]
    seq = ClosedSeq("cp.events", data["base"], data["pages"], data["tail"])
    digests = seq.element_digests(store) + list(manifest["seqs"]["cp.events"]["window"])
    texts = store.get_blobs(digests)
    return manifest["frame"], store.get_blob(manifest["root_cp"]), [texts[d] for d in digests]


def _checkpoint(frame, root_text, texts):
    body = ('{"branch_id":' + json.dumps(frame["branch_id"]) + ',"competition_root":' + root_text
            + ',"events":[' + ",".join(texts) + '],"run_id":' + json.dumps(frame["run_id"])
            + ',"schema_version":' + json.dumps(frame["schema_version"]) + "}")
    return GlobalCompetitionCheckpoint.model_validate_json(body)


def _text_of(event):
    return json.dumps(event.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def check_production(frame, root_text, texts, size):
    """K-24 equals the production fingerprint on a checkpoint small enough to materialise."""
    cp = _checkpoint(frame, root_text, texts[:size])
    for event, text in zip(cp.events, texts[:size]):
        if _text_of(event) != text:  # stored text is the canonical production encoding
            return {"events": size, "texts_canonical": False}
    k24 = CheckpointHash.start(cp, _text_of)
    k24.close(cp.events, size - 4)
    fingerprint = k24.fingerprint(cp.model_copy(update={"events": cp.events[size - 4:]}))
    t = time.perf_counter()
    production = cp.fingerprint
    t_production = time.perf_counter() - t
    return {"events": size, "texts_canonical": True,
            "k24_equals_production": fingerprint == production == canonical_hash(cp.model_dump(mode="json")),
            "production_fingerprint_s": round(t_production, 3)}


class _Frame:
    """Only what K-24 reads from a checkpoint: its events and its trailing fields."""

    def __init__(self, frame, events):
        self.run_id, self.schema_version, self.events = frame["run_id"], frame["schema_version"], events


def check_beyond(cp_head, frame, texts, size, segment=64):
    """N > 4,096 events, streamed: K-24 (segment closes, saved state, window) vs one full pass.

    The full pass is SHA-256 over the exact bytes ``canonical_hash`` hashes (the stored
    event texts are the canonical encodings, checked by ``check_production``).
    """
    events = tuple((texts * -(-size // len(texts)))[:size])
    prefix = CheckpointHash.start(cp_head, lambda text: text)
    suffix_frame = _Frame(frame, events)
    t = time.perf_counter()
    full = prefix.base.copy()
    for index, text in enumerate(events):
        full.update((b"," if index else b"") + text.encode())
    from beta_engine.experiment_gen2.l5hash import checkpoint_suffix
    reference = full.copy().update(checkpoint_suffix(suffix_frame)).hexdigest()
    t_full = time.perf_counter() - t
    k24 = CheckpointHash.start(cp_head, lambda text: text)
    closed = 0
    while size - closed > 4:
        count = min(segment, size - closed - 4)
        k24.close(events[closed:], count)
        closed += count
    resumed = CheckpointHash.from_json(json.loads(json.dumps(k24.to_json())), lambda text: text)
    fingerprint = resumed.fingerprint(_Frame(frame, events[closed:]))
    t = time.perf_counter()
    grown = resumed.fingerprint(_Frame(frame, (*events[closed:], events[0])))
    t_append = time.perf_counter() - t
    full.update(b"," + events[0].encode())
    grown_reference = full.update(checkpoint_suffix(suffix_frame)).hexdigest()
    return {"events": size, "closed": closed, "text_mb": round(sum(map(len, events)) / 1e6),
            "k24_equals_full": fingerprint == reference, "k24_append_equals_full": grown == grown_reference,
            "full_stream_s": round(t_full, 2), "k24_one_append_s": round(t_append, 4)}


def check_segments(count, segment=64):
    with tempfile.TemporaryDirectory() as tmp:
        store = L5Store(os.path.join(tmp, "s.l5"), create=True, run_id="r")
        seq = ClosedSeq("synthetic")
        keys = [f"k{i:07d}" for i in range(count)]
        elements = [store.put_blob(json.dumps({"i": i})) for i in range(count)]
        for start in range(0, count, segment):
            seq.append(store, elements[start:start + segment], keys[start:start + segment], start=start)
        reopened = ClosedSeq("synthetic", **seq.to_json())
        reopened.load(store)
        in_order = reopened.element_digests(store) == elements
        hits = all(reopened.contains(store, keys[i]) for i in range(0, count, max(1, count // 97)))
        misses = sum(reopened.contains(store, f"x{i:07d}") for i in range(500))
        changed = ClosedSeq("synthetic", **seq.to_json())
        changed.tail = list(changed.tail)
        changed.pages = list(changed.pages)
        if len(changed.pages) > 1:
            changed.pages[0] = changed.pages[-1]
        else:
            changed.tail[0] = changed.tail[-1]
        root_moves = changed.root != seq.root
        result = {"elements": count, "pages": len(seq.pages), "tail_segments": len(seq.tail),
                  "order_exact": in_order, "member_hits": hits, "false_members": misses,
                  "root_binds_pages": root_moves, "bloom_positive_loads": store.counters.bloom_positive}
        store.close()
        return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("store")
    parser.add_argument("--sizes", default="4500,12000")
    args = parser.parse_args(argv)
    store = L5Store(args.store)
    frame, root_text, texts = _event_texts(store)
    store.close()
    ok = True
    row = check_production(frame, root_text, texts, min(48, len(texts)))
    ok &= row["texts_canonical"] and row["k24_equals_production"]
    print(json.dumps({"check": "production", **row}), flush=True)
    cp_head = _checkpoint(frame, root_text, [])
    for size in (int(x) for x in args.sizes.split(",")):
        row = check_beyond(cp_head, frame, texts, size)
        ok &= row["k24_equals_full"] and row["k24_append_equals_full"]
        print(json.dumps({"check": "beyond_4096", **row}), flush=True)
    for count in (5000, 20000):
        row = check_segments(count)
        ok &= row["order_exact"] and row["member_hits"] and not row["false_members"] and row["root_binds_pages"]
        print(json.dumps({"check": "segments", **row}), flush=True)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
