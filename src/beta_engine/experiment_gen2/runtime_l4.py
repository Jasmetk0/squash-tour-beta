"""EXPERIMENT — DO NOT MERGE. Gen II-L4: segmented history and bounded cold open.

L4 opens the SAME physical ``g2.ledger.l2.v1`` store as L2/L3, but its cold
open never holds the whole history in RAM at once. The checkpoint history (the
only component whose size grows with every played match) is separated into

* the **current sporting state**: the events of the current week, fully
  decoded, plus every value a step needs (players, tournament results, the
  production prefix-hash chain of the history, ranking inputs);
* **closed history segments**: one ledger entry per closed event. Their bytes
  stay in the authenticated ledger; RAM keeps the sporting results of their
  matches (``_Evicted`` tripwires for rally/timeline/stamina logs) and a
  ``_TextRef`` instead of the text. ``match_detail`` and Restore re-read and
  re-authenticate the entry on demand.

Three separate verification levels (each named in ``runtime.levels``):

``physical``
    Every byte reachable from HEAD is re-hashed against the root: revision
    headers, every blob (historical blobs are hashed and dropped, never
    retained), every chain entry. The checkpoint chain is first authenticated
    STRUCTURALLY (``walk_links``: link = H(run, parent, seq, digest)) and each
    body is re-hashed against its bound digest when the forward decode reads it.
``decode``
    Each event is decoded exactly as production ``parse_checkpoint_json``
    decodes it (per-part strict ``model_validate_json`` dispatched by schema;
    the outer ``GlobalCompetitionCheckpoint.model_validate`` of the decoded
    parts), one event at a time. The production prefix-hash chain hashes every
    event while it is still complete; at each closed week the completed
    tournaments and both fingerprints of their results are derived from the
    complete matches, then the closed week's detail leaves RAM. The model
    fingerprint AND the hash of the stored text must both equal the declared
    checkpoint fingerprint.
``semantic`` (``G2_L4_AUDIT``)
    ``full``: the production sporting fold of the complete HEAD (needs the
    complete history in RAM once, like L2/L3); ``none``: no sporting re-derivation
    (the runtime is NOT verified and K-17 attestation is not written);
    ``stream``: Gen II-L4 bounded fold (``audit_l4.py``, contract K-18);
    ``defer``: the ``stream`` fold of exactly this HEAD runs in a separate
    process while the runtime answers reads; every write (Execute, Save, Fork,
    Restore) waits for it and is refused if it failed (K-18 + K-20).

Contracts that differ from production are listed in the Phase 7 report.
"""

from __future__ import annotations

import collections
import contextlib
import json
import os
import subprocess
import sys
import time

from beta_engine.experiment_gen2.l2 import CP_KEY, component_parts, ref_digests, ref_seqs, render_text
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError, VerifiedLineage, u_text
from beta_engine.experiment_gen2 import runtime_l2 as _l2
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported, L2Runtime, Seq, _seq_frame

V13 = "calendar_sporting_checkpoint.v13"
GLOBAL_SLOT_SCHEMAS = frozenset(f"calendar_global_slot.v{i}" for i in range(1, 5))
NATIVE_WEEK_SCHEMA = "calendar_native_sporting_week.v1"
AUDIT_MODES = ("full", "none", "stream", "defer")
HISTORY_LRU = int(os.environ.get("G2_L4_LRU", "4"))  # decoded historical events kept for queries
HISTORIC_BLOB_BATCH = 64
# Share equal decoded values while streaming (G2_SHARE=1 required); G2_L4_STREAM_SHARE=0 restores
# the Phase 7 first cut (sharing only at the end of the open) for comparison.
STREAM_SHARE = os.environ.get("G2_L4_STREAM_SHARE", "1") == "1"


class _TourParseMemo:
    """Exact-text memo of ``parse_tour_json`` for ONE cold open (bounded lifetime).

    Production decodes the whole Tour authority (every receipt re-builds its
    Draw) once in the runtime decode and again in ``load_saved_lifecycle``,
    each time from the same ``json.dumps`` text. The result is a pure function
    of that text outside a replay scope, and every Tour state type is a frozen
    model, so equal text may share one decoded value. Not cached: failures,
    calls inside ``replay_value_scope`` (its identity memo is context), and a
    result whose type is not frozen. ``G2_L4_TOUR_MEMO=0`` disables it.
    """

    def __init__(self, original):
        self.original, self.values = original, {}
        self.stats = {"calls": 0, "hits": 0, "bypassed": 0}

    def __call__(self, raw):
        from beta_engine.domain.replay_scope import active_memo

        self.stats["calls"] += 1
        if active_memo() is not None or not isinstance(raw, str):
            self.stats["bypassed"] += 1
            return self.original(raw)
        value = self.values.get(raw)
        if value is not None:
            self.stats["hits"] += 1
            return value
        value = self.original(raw)
        if type(value).model_config.get("frozen"):
            self.values[raw] = value
        return value


@contextlib.contextmanager
def tour_parse_memo():
    from beta_engine.domain.tournaments import calendar_tour

    original = calendar_tour.parse_tour_json
    memo = _TourParseMemo(original)
    if os.environ.get("G2_L4_TOUR_MEMO", "1") != "1" or isinstance(original, _TourParseMemo):  # off, or nested
        memo.stats["disabled"] = True
        yield memo
        return
    calendar_tour.parse_tour_json = memo
    try:
        yield memo
    finally:
        calendar_tour.parse_tour_json = original
        memo.values.clear()


def enabled():
    return os.environ.get("G2_L4") == "1"


def runtime_class():
    """The runtime class the experiment scripts open (``G2_L4=1`` selects L4)."""
    return L4Runtime if enabled() else L2Runtime


def audit_mode():
    mode = os.environ.get("G2_L4_AUDIT", "full")
    if mode not in AUDIT_MODES:
        raise ValueError(f"G2_L4_AUDIT must be one of {AUDIT_MODES}")
    return mode


def verify_lineage_bounded(store, run_id, pointer_id, *, head=None):
    """Physical verification of every byte reachable from HEAD in bounded RAM.

    Returns a ``VerifiedLineage`` whose ``blobs`` hold only HEAD's blobs,
    ``head_seqs`` hold the texts of HEAD's small sequences, and ``cp_links``
    the structurally authenticated links of HEAD's checkpoint events (bodies
    are re-hashed by the forward decode).
    """
    headers = store.walk_headers(run_id, pointer_id, head=head)
    head_digests = _digests(headers[:1])
    blobs = store.fetch_blobs(run_id, sorted(head_digests), {})
    historic = sorted(_digests(headers[1:]) - head_digests)
    for start in range(0, len(historic), HISTORIC_BLOB_BATCH):
        store.fetch_blobs(run_id, historic[start:start + HISTORIC_BLOB_BATCH], {})  # hashed, dropped
    lineage = VerifiedLineage(run_id, pointer_id, headers, blobs)
    _walk_head_sequences(store, lineage, headers[0][2])
    for _, _, header in headers[1:]:
        for ref in _refs(header):
            for _, part in ref_seqs(ref):
                # Stops at a link HEAD already authenticated; a diverging
                # historical suffix is re-hashed entry by entry and dropped.
                store.walk_chain(run_id, part["link"], part["length"], lineage.chain, collect=False)
    lineage.historic_blobs = len(historic)
    return lineage


def _digests(headers):
    out = set()
    for _, _, header in headers:
        for ref in _refs(header):
            out.update(ref_digests(ref))
    return out


def _walk_head_sequences(store, lineage, head_header):
    """HEAD's small sequences are collected; its checkpoint chain is authenticated by structure only."""
    lineage.head_seqs, lineage.cp_links, lineage.cp_digests = {}, None, None
    for name, ref in head_header["components"]["content"].items():
        for index, part in ref_seqs(ref):
            if name == CP_KEY and index == 0:
                lineage.cp_links, lineage.cp_digests = store.walk_links(
                    lineage.run_id, part["link"], part["length"], lineage.chain)
            else:
                lineage.head_seqs[(name, index)] = store.walk_chain(
                    lineage.run_id, part["link"], part["length"], lineage.chain, collect=True)


def _refs(header):
    out = [d for d in header["components"]["top"].values() if d is not None]
    out.extend(header["components"]["content"].values())
    return out


def _event_model(entry):
    from beta_engine.domain.players.calendar_followup_knockout import CalendarFollowupKnockout
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    if not isinstance(entry, dict):
        raise TypeError("Global checkpoint event must be a versioned object")
    if "schema_version" not in entry:
        # Production then re-validates the WHOLE checkpoint through the Union
        # validator; L4 does not stream that legacy input contract.
        raise G2Unsupported("Checkpoint event without schema_version (legacy Union path)")
    version = entry["schema_version"]
    return (GlobalSlot if version in GLOBAL_SLOT_SCHEMAS
            else CalendarNativeSportingWeek if version == NATIVE_WEEK_SCHEMA
            else CalendarFollowupKnockout)


class L4Runtime(L2Runtime):
    """Gen II-L4 runtime: L3 stepping over a streamed, bounded cold open."""

    def __init__(self, store, run_id, branch_id, *, pointer=None):
        if not (_l2.EVICT_TEXT and os.environ.get("G2_EVICT") == "1"):
            raise G2Unsupported("Gen II-L4 requires G2_EVICT=1 and G2_EVICT_TEXT=1")
        super().__init__(store, run_id, branch_id, pointer=pointer)
        self.head_comp = None
        self.levels = {}
        self.segment_stats = {}
        self.match_index = {}  # match_id -> checkpoint position (closed-history segment index)
        self._history_lru = collections.OrderedDict()  # (position, link) -> authenticated event text
        self.history_stats = {"hits": 0, "misses": 0}
        self._audit = None  # deferred audit process
        self.mode = audit_mode()

    @classmethod
    def open(cls, store, run_id, branch_id, *, semantic=True, recover=True, pointer=None):
        return super().open(store, run_id, branch_id, semantic=semantic, recover=recover, pointer=pointer)

    def _warm_and_evict(self):
        """The streamed decode already derived and evicted every closed week."""
        return 0

    # ------------------------------------------------------------- physical

    def _load_head(self, *, semantic, head=None):
        started = time.perf_counter()
        self.lineage = verify_lineage_bounded(self.store, self.run_id, self.pointer_id, head=head)
        self.timers["physical_lineage"] = self.timers.get("physical_lineage", 0.0) + time.perf_counter() - started
        rid, root, header = self.lineage.headers[0]
        if self.pointer_id != self.branch_id:
            forks = [h for _, _, h in self.lineage.headers
                     if h.get("kind") == _l2.FORK_KIND and h["branch_id"] == self.pointer_id]
            if len(forks) != 1 or forks[0]["fork"].get("sporting_branch_id") != self.branch_id:
                raise G2IntegrityError("Branch pointer has no authenticated fork from this sporting Branch")
        self.levels = {"physical": "complete"}
        with tour_parse_memo() as memo:
            self._decode(rid, root, header, semantic=semantic)
        self.tour_parse_stats = memo.stats

    # ------------------------------------------------------------- decode

    def _decode_components(self, header):
        """Payload and components of HEAD; the checkpoint stays unrendered."""
        blobs = self.lineage.blobs
        content = header["components"]["content"]
        payload = {k: json.loads(blobs[d]) for k, d in header["components"]["top"].items() if k != "content"}
        payload["content"] = {}
        self.comp = {}
        for name, ref in content.items():
            if isinstance(ref, str):
                self.comp[name] = {"text": blobs[ref]}
                payload["content"][name] = json.loads(blobs[ref])
                continue
            if name == CP_KEY:
                continue
            seqs = {i: self.lineage.head_seqs[(name, i)] for i, _ in ref_seqs(ref)}
            frame, parts = component_parts(ref, blobs, {i: s[0] for i, s in seqs.items()})
            self.comp[name] = {"frame": frame, "parts": parts,
                               "seqs": {i: Seq(list(s[0]), list(s[1])) for i, s in seqs.items()}}
            payload["content"][name] = json.loads(render_text(frame, parts))
        ref = content[CP_KEY]
        if isinstance(ref, str) or not ref["parts"] or ref["parts"][0] is None or self.lineage.cp_links is None:
            raise G2Unsupported("Gen II-L4 requires a split checkpoint event sequence")
        texts = []  # filled by the streamed decode
        frame, parts = component_parts(ref, blobs, {0: texts})
        self.comp[CP_KEY] = {"frame": frame, "parts": parts,
                             "seqs": {0: Seq(texts, list(self.lineage.cp_links))}}
        self._cp_component = None
        return payload

    def _checkpoint_frame(self):
        """Declared fingerprint, frame state, top-level values (with the decoded root) and the root part."""
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

        comp = self.comp[CP_KEY]
        outer = json.loads(comp["frame"])
        declared, state = outer.get("fingerprint"), outer.get("state")
        if not isinstance(state, dict) or state.get("schema_version") != V13:
            raise G2Unsupported("Gen II-L4 streams only calendar_sporting_checkpoint.v13")
        if state.get("events") != _l2.sentinel(0):
            raise G2IntegrityError("Checkpoint frame lacks its event sequence slot")
        root_part = comp["parts"][1] if len(comp["parts"]) > 1 else None
        root_body = json.loads(root_part[1]) if root_part is not None else state.get("competition_root")
        if not isinstance(root_body, dict):
            raise TypeError("Global checkpoint part must be a versioned object")
        if "schema_version" not in root_body:
            raise G2Unsupported("Checkpoint root without schema_version (legacy Union path)")
        values = {k: v for k, v in state.items() if k not in ("events", "competition_root")}
        values["competition_root"] = parse_checkpoint_json(json.dumps(root_body))
        return declared, state, values, root_part

    def _read_event(self, index, links):
        """Authenticated body of checkpoint position ``index`` and its strict production decode."""
        _, parent, body = self.store.verify_entry(self.run_id, links[index], expected_seq=index + 1)
        if parent != (links[index - 1] if index else GENESIS):
            raise G2IntegrityError("Ledger entry is not at its authenticated chain position")
        entry = json.loads(body)
        return body, _event_model(entry).model_validate_json(json.dumps(entry))

    def _stream_events(self, values, states):
        """Forward decode of every event; each closed week is settled while its matches are complete."""
        from beta_engine.domain.tournaments.calendar_global_slots import (
            GlobalCompetitionCheckpoint,
            completed_tournaments,
        )

        seq = self.comp[CP_KEY]["seqs"][0]
        texts, links = seq.texts, seq.links
        share = None
        if _l2.SHARE and STREAM_SHARE:
            from beta_engine.experiment_gen2.intern import StreamShare

            share = StreamShare()  # one table for this open; equal values shared while streaming
        self.cp = self.saved = GlobalCompetitionCheckpoint.model_construct(**values, events=())
        events, week, settles, peak_full = [], self.cp.week.ordinal, 0, 0
        for index in range(len(links)):
            body, event = self._read_event(index, links)
            texts.append(body)
            hasher = states[-1].copy()
            hasher.update((("," if index else "") + body).encode())
            states.append(hasher)
            del body
            if share is not None:
                share.root(event)
            events.append(event)
            for match in getattr(event, "accepted", ()) or ():
                self.match_index[match.match_id] = index
            self.cp = self.saved = GlobalCompetitionCheckpoint.model_construct(**values, events=tuple(events))
            if self.cp.week.ordinal != week:
                week = self.cp.week.ordinal
                peak_full = max(peak_full, self._full_events())
                self._settle(completed_tournaments)
                settles += 1
                events = list(self.cp.events)
        self._settle(completed_tournaments)
        self.stream_share_stats = share.stats if share is not None else None
        return settles, peak_full

    def _decode_checkpoint(self):
        """Stream HEAD's checkpoint events: verify, decode, hash, settle closed weeks."""
        import hashlib

        from beta_engine.domain.tournaments.calendar_global_slots import GlobalCompetitionCheckpoint

        started = time.perf_counter()
        comp = self.comp[CP_KEY]
        declared, state, values, root_part = self._checkpoint_frame()
        root = values["competition_root"]
        parts = {0: ("seq", comp["seqs"][0].texts)}
        if root_part is not None:
            parts[1] = root_part
        prefix, suffix = _seq_frame(u_text(state), parts, 0)
        states = [hashlib.sha256(prefix.encode())]
        comp["seqhash"] = (prefix, states, None)  # completed below
        self.cp_fp = None
        settles, peak_full = self._stream_events(values, states)
        final = states[-1].copy()
        final.update(suffix.encode())
        text_fp = final.hexdigest()
        comp["seqhash"] = (prefix, states, text_fp)
        events = self.cp.events
        cp = GlobalCompetitionCheckpoint.model_validate({**values, "events": events})
        if len(cp.events) != len(events) or any(a is not b for a, b in zip(cp.events, events)):
            raise G2Unsupported("Checkpoint validation copied decoded events")
        if cp.competition_root is not root:
            raise G2Unsupported("Checkpoint validation copied the decoded root")
        self.cp = self.saved = cp
        with self._step_scope():
            model_fp = cp.fingerprint
        if model_fp != declared or text_fp != declared:
            raise G2IntegrityError("Checkpoint text is not the canonical encoding of its model")
        self.cp_fp = declared
        self.levels["decode"] = "complete"
        self.segment_stats = {"events": len(cp.events), "settles": settles, "evicted_matches": self.evicted_matches,
                              "evicted_texts": self.evicted_texts, "max_full_events_at_settle": peak_full,
                              "historic_blobs": self.lineage.historic_blobs}
        self.timers["stream_decode"] = self.timers.get("stream_decode", 0.0) + time.perf_counter() - started
        return cp, declared

    def _full_events(self):
        return sum(1 for e in self.cp.events for m in (getattr(e, "accepted", ()) or ())
                   if type(getattr(m.result, "rally_log", None)) is not _l2._Evicted)

    def _settle(self, completed_tournaments):
        """While every new event is complete: tournaments, result fingerprints, chain; then evict."""
        with self._step_scope():
            completed_tournaments(self.cp.events)
        self.evict_detail(partial=True)
        self.saved = self.cp

    # ------------------------------------------------------------- semantic

    def _semantic_check(self, rid, root, payload, cp, evidence, *, semantic):
        self.attested = False
        if not semantic:
            self.levels["semantic"] = "skipped"
            return False
        from beta_engine.experiment_gen2.attest import attest_key, attested_by

        by = attested_by(self.store.db, attest_key(), run_id=self.run_id, pointer_id=self.pointer_id,
                         branch_id=self.branch_id, revision_id=rid, root=root)
        self.attested = by is not None
        if self.attested:
            self.levels["semantic"] = f"attested (K-17, by {by})"
            self.verifier = by
            return True
        mode = self.mode
        if mode == "none":
            self.levels["semantic"] = "none"
            return False
        if mode == "defer":
            self._start_audit(rid, root)
            return False
        started = time.perf_counter()
        if mode == "full":
            self._full_fold(payload, evidence)
        else:
            from beta_engine.experiment_gen2.audit_l4 import stream_fold

            self.audit_stats = stream_fold(self, payload, evidence)
        self.timers["semantic_fold"] = self.timers.get("semantic_fold", 0.0) + time.perf_counter() - started
        self.levels["semantic"] = mode
        self.verifier = f"l4-{mode}"
        return True

    def _full_fold(self, payload, evidence):
        """Production fold of the complete HEAD: re-reads the history once (O(H) RAM)."""
        from beta_engine.infrastructure.db.calendar_native_competition import verify_competition_payload
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

        comp = self.comp[CP_KEY]
        texts = [self._cp_text(i) for i in range(len(comp["seqs"][0].texts))]
        text = render_text(comp["frame"], [("seq", texts), *comp["parts"][1:]])
        del texts
        component = json.loads(text)
        full_cp = parse_checkpoint_json(u_text(component["state"]))
        if full_cp.fingerprint != self.cp_fp or component["fingerprint"] != self.cp_fp:
            raise G2IntegrityError("Re-read checkpoint differs from the streamed decode")
        full = {**payload, "content": {**payload["content"], CP_KEY: component}}
        del text
        verify_competition_payload(full, full_cp, evidence)

    # ------------------------------------------------------------- deferred audit (K-20)

    def _start_audit(self, rid, root):
        self._stop_audit()
        env = {**os.environ, "G2_L4": "1", "G2_L4_AUDIT": "stream"}
        args = [sys.executable, "-m", "beta_engine.experiment_gen2.runtime_l4", "audit", self.store.path,
                self.run_id, self.branch_id, self.pointer_id, rid, root]
        self._audit = {"proc": subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                text=True),
                       "head": (rid, root), "started": time.perf_counter()}
        self.levels["semantic"] = "deferred: running"

    def _stop_audit(self):
        if self._audit is not None and self._audit["proc"].poll() is None:
            self._audit["proc"].kill()
            self._audit["proc"].wait()
        self._audit = None

    def audit_pending(self):
        return self._audit is not None and self._audit["proc"].poll() is None

    def await_audit(self):
        """Block until the deferred sporting fold of the open HEAD finished; fail closed."""
        audit = self._audit
        if audit is None:
            if self.levels.get("semantic", "").startswith("deferred: failed"):
                raise G2IntegrityError("Deferred sporting audit of this HEAD failed")
            return
        out, err = audit["proc"].communicate()
        self.timers["deferred_audit_wait"] = self.timers.get("deferred_audit_wait", 0.0) + \
            max(0.0, time.perf_counter() - audit["started"])
        self._audit = None
        lines = [line for line in out.splitlines() if line.startswith("{")]
        result = json.loads(lines[-1]) if lines else {"ok": False, "error": err[-300:]}
        if not result.get("ok") or (result.get("head"), result.get("root")) != audit["head"] \
                or audit["head"] != (self.head_id, self.head_root):
            self.levels["semantic"] = "deferred: failed"
            self._verified = False
            raise G2IntegrityError(f"Deferred sporting audit failed: {result.get('error', '')[:200]}")
        self.audit_stats = result.get("audit")
        self.levels["semantic"] = "deferred: stream complete"
        self.verifier = "l4-stream"
        self._verified = True

    def execute(self, request_json, *, journal=True):
        self.await_audit()
        return super().execute(request_json, journal=journal)

    def save(self, revision_id, *, kind="calendar_tour_authority"):
        self.await_audit()
        return super().save(revision_id, kind=kind)

    def fork(self, new_pointer_id, revision_id, *, display_name=None):
        self.await_audit()
        return super().fork(new_pointer_id, revision_id, display_name=display_name)

    def restore(self, target_revision_id, revision_id, **kwargs):
        self.await_audit()
        return super().restore(target_revision_id, revision_id, **kwargs)

    def _restore_probe(self):
        """A Restore target is folded BEFORE any write, synchronously even under ``defer``."""
        probe = super()._restore_probe()
        if probe.mode == "defer":
            probe.mode = "stream"
        return probe

    def close(self):
        self._stop_audit()
        super().close()

    # ------------------------------------------------------------- historical queries

    def match_detail(self, match_id):
        """Indexed lookup in the closed-history segments, then the generic scan."""
        index = self.match_index.get(match_id)
        if index is not None and index < len(self.cp.events):
            event = self.cp.events[index]
            match = next((m for m in getattr(event, "accepted", ()) or () if m.match_id == match_id), None)
            if match is not None:
                return self._rehydrate(index, event, match)
        return super().match_detail(match_id)

    def _decoded_event(self, index, model):
        """A fresh decode of a complete historical event; its AUTHENTICATED text is LRU-cached.

        The cache holds immutable ``str`` (keyed by position and ledger link),
        never a decoded model. The production event models are ``frozen``, but
        a shared cached model would still rely on nothing bypassing that
        (``object.__setattr__``, a nested mutable container; K-14); a fresh
        decode does not. A hit saves the ledger read and its re-authentication,
        not the decode.
        """
        key = (index, self.comp[CP_KEY]["seqs"][0].links[index])
        text = self._history_lru.get(key)
        if text is not None:
            self._history_lru.move_to_end(key)
            self.history_stats["hits"] += 1
        else:
            self.history_stats["misses"] += 1
            text = self._cp_text(index)
            self._history_lru[key] = text
            while len(self._history_lru) > HISTORY_LRU:
                self._history_lru.popitem(last=False)
        return model.model_validate_json(text)


def _audit_main(argv):
    """Child process of a deferred audit: stream-fold exactly the given HEAD."""
    from beta_engine.experiment_gen2.l2 import L2Store

    store_path, run_id, branch_id, pointer_id, rid, root = argv
    try:
        rt = L4Runtime(L2Store(store_path), run_id, branch_id, pointer=pointer_id)
        rt._load_head(semantic=True, head=(rid, root))
        ok = rt._verified and rt.levels.get("semantic") == "stream"
        print(json.dumps({"ok": ok, "head": rt.head_id, "root": rt.head_root, "audit": getattr(rt, "audit_stats", None)}))
    except BaseException as exc:  # noqa: BLE001 - reported to the parent, which fails closed
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}))


if __name__ == "__main__":
    if sys.argv[1:2] == ["audit"]:
        _audit_main(sys.argv[2:])
