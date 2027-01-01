"""EXPERIMENT — DO NOT MERGE. Gen II-L5 (Phase 8): bounded current state, closed history as segments.

Gen II-L2..L4 keep every production history model in RAM and step it as a
whole: the Tour authority (every Edition with its embedded ranking snapshot,
every receipt, ranking and transition), every checkpoint event and every
lifecycle/Health week. L5 executes the SAME production commands over a
**window**:

* Tour: Editions not yet closed, the last transitions/rankings (plus those
  that announced a still-open Edition), the receipts of the current week;
* checkpoint: the events from the Sporting Week that opened the earliest
  still-open week (``players`` folds from that event, exactly);
* lifecycle / Health: every weekly state (``G2_L5_LIFE``=0, the default). The
  production Health preparation, native birth replay and the Health history
  fingerprint read the complete chain from week 0; this is the remaining
  O(H x P) part of a step (timed as ``life_history``; see the Phase 8 report).
  Opt-in ``G2_K27=1`` closes both prefixes on the first Week or Season
  Transition. See k27.py for the proposed policy and proof boundary.

Everything older is CLOSED at each week boundary into authenticated segments
of the content-addressed store (``l5store``) and leaves RAM. What later steps
still need from closed history is kept as small authenticated **summaries**
(published results of closed Editions that can still count, closed played
continuations, the K-24 hash state) plus closed-only sequences read lazily:
``tour.submissions`` (every application, which production binds) and
``tour.results`` (results of closed Editions, for the ranking input).

New, UNAPPROVED contracts (Phase 8, see the report):

* K-21 split-invariant Tour fingerprint: (count, chained accumulator of element
  digests) per Tour sequence instead of the flat canonical hash. Only the Tour
  fingerprint uses it; nothing sporting is seeded from it.
* K-22 v2 Official ranking ``input_fingerprint``: reproduced BYTE-EXACTLY from
  window results + the closed ``tour.results`` sequence (production hashes every
  result, expired ones included).
* K-23 window validation: the production whole-history validators of the Tour
  run over the window; checks spanning the closed boundary are folded at
  append time (immutable closed elements) or answered by the summaries.
* K-24 checkpoint fingerprint: BYTE-EXACT production ``canonical_hash`` of the
  whole checkpoint from a stored SHA-256 state after the closed events
  (``l5hash``); it seeds development rolls and match command ids. No
  4 096-event limit.
* K-25 ``played_continuations`` length includes the closed count.
* K-26 audit anchor and K-20 write gate (``l5audit``; ``G2_L5_WRITE_GATE``).
* Closing policy ``g2.l5.closing.v1`` (deterministic, part of the contract).

Sporting equivalence to L4 is checked step by step (identical matches,
results, rankings, lifecycle, checkpoint fingerprints); the Tour fingerprint
differs from production by K-21 and is NOT claimed as production equivalence.
"""

from __future__ import annotations

import contextlib
import hashlib
import heapq
import json
import os
import sqlite3
import time
from functools import partial
from threading import RLock
from types import SimpleNamespace
from typing import NamedTuple
from unittest import mock

from beta_engine.domain.canonical_records import model_bytes
from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.domain.tournaments.inspection_inputs import CheckedPlans, DrawPlans, TerminalDigests, inspection_inputs
from beta_engine.experiment_gen2 import (
    archive_facts, closed_ranking, closing_rule, finals_ahead, held_weeks, history_lookup, k27, match_workers, strict_events, verified_heads,
)
from beta_engine.experiment_gen2.compact_history import (
    CompactHistory, configured_history, live_slot_results, share_result_names,
)
from beta_engine.experiment_gen2.content_guard import configured_guard
from beta_engine.experiment_gen2.history_readers import history_readers
from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5hash import CheckpointHash, utf8
from beta_engine.experiment_gen2.match_rng import active_match_rng
from beta_engine.domain.players.sport_rng_v3 import world_stream, selected_stream
from beta_engine.experiment_gen2.match_workers import active_match_workers
from beta_engine.experiment_gen2 import next_preview
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    FAX_SETUP_OPENING_FRAME,
    FAX_SETUP_SCHEMA,
    HEADER_L5,
    NATIVE_CREATION,
    NATIVE_SCHEMA,
    ClosedSeq,
    L5Store,
    digest_text,
    is_native_fork_header,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)
from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc, with_paused_cyclic_gc
from beta_engine.experiment_gen2.prepared_application import share_application
from beta_engine.experiment_gen2.schedule_reuse import ScheduleReuse
from beta_engine.experiment_gen2.window_readers import window_readers
from beta_engine.experiment_gen2.runtime_l2 import (
    TOUR_SEQS,
    TOUR_SUMMARY,
    G2Unsupported,
    L2Runtime,
    _fault,
    _freeze_heap,
    _loading_heap,
    _Mirror,
    _tour_elements,
    _validation_plan,
)
from beta_engine.experiment_gen2.threaded_deflate import Ahead


def _official_bytes(value):
    """``calendar_official._hash`` encoding (note: ASCII-escaped, unlike canonical_hash)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _ORIGINAL_CP_FINGERPRINT(cp):
    """Production fingerprint of a checkpoint that is not this runtime's lineage."""
    from beta_engine.domain.run_packages import canonical_hash

    return canonical_hash(cp.model_dump(mode="json"))


LIFE_WINDOW = int(os.environ.get("G2_L5_LIFE", "0"))  # 0: keep every lifecycle/Health week (production needs week 0)
WRITE_GATE = os.environ.get("G2_L5_WRITE_GATE") == "1"  # K-20: Save only on an audited base (K-26 anchor)
_SESSION_VERIFIED: set = set()  # (path, run, pointer, revision, root) written by this process past the gate
CLOSING_POLICY = closing_rule.V1
SEQ_NAMES = tuple(f"tour.{f}" for f in TOUR_SEQS) + ("cp.events", "lifecycle.states", "health.states")
# Closed-only derived sequences (no live window): every Submission of a closed
# Edition, in Edition order. Production birth replay, Turn Pro and the ranking
# adoption proof bind ALL submission fingerprints, not only the first per player.
CLOSED_ONLY = ("tour.submissions", "tour.results")
# tour.results: one element per closed Edition with published results,
# {"edition_id", "calendar", "results": [...]}, kept after the results expire
# because the production ranking input fingerprint commits to ALL of them.


class ClosedPlayed(tuple):
    """Window continuations whose ``len`` also counts the closed ones (K-25).

    Production numbers a slot's matches from ``len(played_continuations)``;
    iteration yields the window only, closed identities are rejected by the
    closed key check instead (``_check_new_identities``)."""

    closed = 0

    def __len__(self):
        return self.closed + tuple.__len__(self)


class AllSubmissions(tuple):
    """Marks a submissions tuple that already carries the closed prefix."""
FP_DOMAIN = {"tour": "g2.l5.fp.tour.v1", "cp": "g2.l5.fp.checkpoint.v1"}
CHECK = os.environ.get("G2_L5_CHECK") == "1"
TERMINAL = "calendar_terminal_edition_result.v1"
_L5_PLANS = {}
# Match encodings duplicate detailed sporting objects. Bound the retained
# encoded bytes in the long-lived L5 scope as well as the production entry cap.
MAX_L5_RESULT_MATCH_CACHE_BYTES = 128 * 1024 * 1024


def _trim_result_match_cache(memo):
    total = sum(len(encoded) for _, encoded in memo.values())
    while total > MAX_L5_RESULT_MATCH_CACHE_BYTES:
        _, encoded = memo.pop(next(iter(memo)))
        total -= len(encoded)


def enabled():
    return os.environ.get("G2_L5") == "1"


def acc_step(acc, digest):
    return hashlib.sha256(f"g2.l5.acc.v1\x00{acc}\x00{digest}".encode()).hexdigest()


def acc_fold(acc, digests):
    for digest in digests:
        acc = acc_step(acc, digest)
    return acc


def _step_collector():
    """Opt-in, and set by ``internal audit``: no automatic cyclic collection between the start and the end of a step.

    A step builds millions of acyclic frozen models. The automatic collections
    walk all of them again and again and find almost nothing. Reference counting
    is unaffected, and the scope still ends with its own full collection before
    the survivors are frozen (``G2_GC_FREEZE=0`` disables that one, then the
    collector resumes after the step). The pause is bounded, see ``cyclic_gc``.
    """
    if os.environ.get("SQUASH_GEN2_STEP_GC_PAUSE") == "1":
        return paused_cyclic_gc()
    return contextlib.nullcontext()


class _Sink:
    """Blobs written during a step land in the store only inside Save's transaction."""

    def __init__(self, store):
        self.store, self.pending = store, {}
        self.overlay = {}  # directories of held weeks, never stored
        self.counters = store.counters
        self.ahead = Ahead()

    def put_blob(self, text, digest=None):
        digest = digest or hashlib.sha256(utf8(text)).hexdigest()
        if digest not in self.pending and not self.store.has_blob(digest):
            self.pending[digest] = text
        return digest

    def get_blob(self, digest):
        text = self.pending.get(digest)
        if type(text) is bytes:
            return text.decode()
        if text is None and self.overlay:
            text = self.overlay.get(digest)
        return text if text is not None else self.store.get_blob(digest)

    def get_json(self, digest):
        return json.loads(self.get_blob(digest))

    def get_blobs(self, digests):
        out = {d: self.get_blob(d) for d in digests if d in self.pending or d in self.overlay}
        rest = [d for d in digests if d not in out]
        if rest:
            out.update(self.store.get_blobs(rest))
        return out

    def deflate_ahead(self):
        """A Save will store what is staged: compress it while the page is made and read."""
        if self.store.dense is None:  # that format has bodies of its own
            self.ahead.start(self.pending, self.store._compression_level)

    def flush(self):
        for digest, text in self.pending.items():
            body = self.ahead.take(digest, text, self.store._compression_level)
            if body is not None:
                self.store._put_body(digest, body)
            elif type(text) is bytes:
                self.store._put_utf8(text, digest)
            else:
                self.store.put_blob(text, digest)
        self.pending = {}
        self.ahead.clear()


class Window:
    """One logical sequence in RAM: closed (base, acc) + window objects."""

    __slots__ = ("acc", "base", "digests", "objs")

    def __init__(self, base, acc, objs, digests):
        self.base, self.acc, self.objs, self.digests = base, acc, list(objs), list(digests)

    @property
    def count(self):
        return self.base + len(self.objs)


@contextlib.contextmanager
def historical_reader(runtime, sporting, pointer, head, *, semantic, decoded=None):
    """Own a single disposable reader over the caller's authenticated ancestor."""
    probe = type(runtime)(runtime.store, runtime.run_id, sporting, pointer=pointer)
    probe.borrows_heap = True
    probe.may_hold_weeks = getattr(runtime, "may_hold_weeks", False)
    probe.decoded_before = decoded
    try:
        probe._load_head(semantic=semantic, head=head)
        yield probe
    finally:
        try:
            probe.close()
        finally:
            # Drop CheckpointHash.text_of (bound method) and _Receipts.rt
            # before the next request or post-commit load, even without GC.
            probe.cp_hash = probe.receipt_ids = None


class _Receipts:
    """``receipt_ids`` of L2 over window receipts + authenticated closed identities."""

    def __init__(self, runtime):
        self.rt = runtime

    def _window(self):
        return {r.command_id: r for r in self.rt.state.receipts}

    def get(self, command_id, default=None):
        found = self._window().get(command_id)
        if found is not None:
            return found
        if self.rt.closed_has("cmd:" + command_id):
            return self.rt.history_receipt(command_id)
        return default

    def __contains__(self, command_id):
        return self.get(command_id) is not None

    def __setitem__(self, key, value):
        pass  # the window Tour is the source


_CHECKED_PLANS = CheckedPlans()


def _checked_plans(rt):
    """The Draws of past Editions this process has checked, or None. A Replay builds every plan."""
    global _CHECKED_PLANS
    mode = os.environ.get("SQUASH_GEN2_DRAW_PLAN_REUSE")
    if mode not in {"1", "verify"} or rt._replay:
        return None
    if _CHECKED_PLANS.verify != (mode == "verify"):
        _CHECKED_PLANS = CheckedPlans(verify=mode == "verify")
    return _CHECKED_PLANS


GLOBAL_SLOT_SCHEMAS = frozenset(f"calendar_global_slot.v{i}" for i in range(1, 5))
NATIVE_WEEK_SCHEMA = "calendar_native_sporting_week.v1"


def _event_model(entry):
    from beta_engine.domain.players.calendar_followup_knockout import CalendarFollowupKnockout
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    if not isinstance(entry, dict):
        raise TypeError("Global checkpoint event must be a versioned object")
    if "schema_version" not in entry:
        raise G2Unsupported("Checkpoint event without schema_version (legacy Union path)")
    version = entry["schema_version"]
    return (GlobalSlot if version in GLOBAL_SLOT_SCHEMAS
            else CalendarNativeSportingWeek if version == NATIVE_WEEK_SCHEMA
            else CalendarFollowupKnockout)


class _MirrorMemo:
    """K-28: exact incremental capture of the mirrored components.

    Production ``capture_saved_*`` re-reads and re-validates EVERY row of the
    application-submission and Tour-entry-trigger tables after each step (O(H)).
    Here the production row loader (``_load``, a pure function of the row) is
    memoised by the COMPLETE row tuple, so only new or changed rows are validated;
    the component fingerprint is the production ``sha256(json.dumps(list))`` over
    the same per-row encodings. An unchanged table returns the previous value
    object, which the caller does not re-encode. The output is byte-identical to
    the production capture (checked by the L4/L5 equivalence run).
    """

    def __init__(self):
        self.loaded, self.last = {}, {}

    @staticmethod
    def _specs():
        from beta_engine.infrastructure.db import player_tour_entry_triggers as triggers
        from beta_engine.infrastructure.db import (
            tournament_application_submissions as submissions,
        )
        from beta_engine.infrastructure.db.models import (
            PlayerTourEntryTriggerModel,
            TournamentApplicationSubmissionAuthorityModel,
        )

        sub, trig = TournamentApplicationSubmissionAuthorityModel, PlayerTourEntryTriggerModel
        return (
            (submissions.TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY, "submissions", sub,
             (sub.submission_week_ordinal, sub.decision_slot_ordinal, sub.application_id), submissions._load),
            (triggers.PLAYER_TOUR_ENTRY_COMPONENT_KEY, "triggers", trig,
             (trig.trigger_week_ordinal, trig.decision_slot_ordinal, trig.player_id), triggers._load),
        )

    def capture(self, mirror):
        from sqlalchemy import select

        out = {}
        for key, field, model, order, load in self._specs():
            names = [column.key for column in model.__table__.columns]
            columns = [getattr(model, name) for name in names]
            rows = tuple(tuple(r) for r in mirror.session.execute(
                select(*columns).where(model.run_id == mirror.run_id, model.branch_id == mirror.branch_id)
                .order_by(*order)).all())
            previous = self.last.get(key)
            if previous is not None and previous[0] == rows:
                out[key] = previous[1]
                continue
            loaded, items = {}, []
            for row in rows:
                hit = self.loaded.get((key, row))
                if hit is None:
                    dump = load(model(**dict(zip(names, row, strict=True)))).model_dump(mode="json")
                    hit = (dump, json.dumps(dump, sort_keys=True, separators=(",", ":")))
                loaded[(key, row)] = hit
                items.append(hit)
            self.loaded = {k: v for k, v in self.loaded.items() if k[0] != key} | loaded
            fingerprint = hashlib.sha256(("[" + ",".join(t for _, t in items) + "]").encode()).hexdigest()
            value = {"fingerprint": fingerprint, field: [d for d, _ in items]}
            self.last[key] = (rows, value)
            out[key] = value
        return out


# Existing L5 adapters temporarily patch imported production functions. Keep
# independent stores from observing each other's adapters during a step.
_STEP_LOCK = RLock()


@contextlib.contextmanager
def _idle_step():
    """The step lock if no other career of this process is in a step. Never waits."""
    idle = _STEP_LOCK.acquire(blocking=False)
    try:
        yield idle
    finally:
        if idle:
            _STEP_LOCK.release()


def _sport_scope(method):
    """Cover inspection and validation outside the inner command step."""
    from functools import wraps

    @wraps(method)
    def scoped(self, *args, **kwargs):
        stream = world_stream(getattr(self, "world", None))
        if stream is None:
            return method(self, *args, **kwargs)
        with active_match_rng(replay=self._replay, stream=stream):
            return method(self, *args, **kwargs)

    return scoped


class L5Runtime(L2Runtime):
    """Gen II-L5 runtime (see module docstring)."""

    native_fax_reference = None
    _native_writer = None
    _terminal_digest_memo = None
    _content_guard = None
    _draw_plan_memo = None
    _schedule_reuse = None  # see schedule_reuse.py
    _week_text = None
    _entry_evidence = None  # see entry_evidence.py
    _field_sets = None  # see compact_history.py and shared_field_sets.py
    display_only = False  # a reader of saved_reader.py, never a source of any command
    kept_reader = None  # (key, reader) of saved_reader.py
    shown_facts = shown_at = None  # values of its pages and the position they belong to
    shown_applications = None  # of the last Saved decision, native_entry_portfolio._shown_applications
    saved_parts = None  # (Saved head, source, parts) of closed_seasons.saved_part
    verifies_in_background = False  # only the Admin asks for it, see head_check.py
    head_check = None
    decoded_before = None  # events for the next load, see strict_events.py
    strictly_decoded = None  # of the last load

    def __init__(self, store: L5Store, run_id: str, branch_id: str, *, pointer=None):
        from beta_engine.experiment_gen2 import runtime_l2

        if not runtime_l2.INCR or runtime_l2.CHECK:
            raise G2Unsupported("Gen II-L5 needs G2_INCR=1 and not G2_CHECK (use G2_L5_CHECK)")
        super().__init__(store, run_id, branch_id, pointer=pointer)
        self.native_fax_reference = None
        self._slot_encoding = None
        self._finals_execution = None
        self._native_writer = configured_writer(store)
        self.reuse_result_bytes = os.environ.get("G2_SERIAL_RESULT_BYTES") == "1"
        self.k27_enabled = os.environ.get("G2_K27") == "1"
        if self.k27_enabled and (not enabled() or LIFE_WINDOW):
            raise G2Unsupported("K-27 needs G2_L5=1 and no G2_L5_LIFE override")
        self._activate_k27 = self.k27_enabled
        self._evict = False
        self._mirror_memo, self._mirror_seen = _MirrorMemo(), {}
        self._digests = {}  # id(obj) -> (obj, digest)
        self.sink = _Sink(store)
        self.closed = {}
        self.summary = {}
        self._ranking_results = {}
        self.public_admissions = {}  # command -> (portfolio, row digest, public part)
        self.closings = []
        self.counters = store.counters

    # ================================================================ open
    @classmethod
    def open(cls, store, run_id, branch_id, *, semantic=True, recover=True, pointer=None, background=False,
             decoded=None, may_hold_weeks=False):
        self = cls(store, run_id, branch_id, pointer=pointer)
        self.verifies_in_background = background
        self.may_hold_weeks = may_hold_weeks
        self.decoded_before = decoded
        self._semantic = semantic
        try:
            return self._opened(semantic=semantic, recover=recover)
        except BaseException:
            self._end_head_check()  # nobody closes a career that did not open
            raise

    def _opened(self, *, semantic, recover):
        store, run_id = self.store, self.run_id
        started = time.perf_counter()
        self._load_head(semantic=semantic)
        self.timers["open"] = time.perf_counter() - started
        if WRITE_GATE:
            from beta_engine.experiment_gen2.l5audit import verification_status

            self.verification = verification_status(store, run_id, self.pointer_id, (self.head_id, self.head_root))
            own = (store.path, run_id, self.pointer_id, self.head_id, self.head_root) in _SESSION_VERIFIED
            self._write_ok = self.verification["status"] == "audited" or own
            if own:
                self.verification = {**self.verification, "status": "verified-in-process"}
        if recover:
            self.recovery = self._recover_draft()
            if self.recovery:
                self.recovery_saved_identity = (self.head_id, self.head_root)
        return self

    def checks_in_background(self):
        """Start the complete verification of the head being loaded in a child, if this runtime may."""
        if not self.verifies_in_background or getattr(self, "_historical_decode_anchor", None) is not None:
            return False
        from beta_engine.experiment_gen2 import head_check

        if self.head_check is not None and self.head_check.head == (self.head_id, self.head_root):
            return True  # the same Saved head again, after a draft that could not be repeated
        self._end_head_check()
        self.head_check = head_check.start(self)
        if self.head_check is None:
            return False
        self.store.write_guard = self.head_check.require_passed
        return True

    def settle_head_check(self, *, wait=False):
        """Never call it inside a step: without an answer this process verifies the head itself."""
        if self.head_check is not None and not self._replaying_draft:  # not to be taken for a bad draft
            self.head_check.settle(self, wait=wait)

    def _end_head_check(self):
        check, self.head_check = self.head_check, None
        if check is not None:
            check.stop()  # the store keeps refusing revisions unless this check has passed

    def past_is_verified(self):
        """The head of this runtime has just passed in this process."""
        self._end_head_check()
        self.store.write_guard = None

    def _terminal_digests(self):
        """Digests of terminal results, reused only for equal current content.

        Opt-in for a live career. A Replay always keeps them: it publishes the
        same finished Editions again at every Week Transition, and what it
        keeps it has calculated itself. ``0`` calculates each one again.
        """
        mode = os.environ.get("SQUASH_GEN2_TERMINAL_DIGEST_REUSE") or ("1" if self._replay else None)
        if mode not in {"1", "verify"}:
            return None
        memo = self._terminal_digest_memo
        if mode == "verify" and getattr(self._native_writer, "model", None) is None:
            raise RuntimeError("Requested verification requires the compiled model encoder")
        wanted = {"verify": mode == "verify", "own_awards": not self._replay}
        if memo is None or any(getattr(memo, name) != value for name, value in wanted.items()):
            memo = self._terminal_digest_memo = TerminalDigests(**wanted)
        return memo

    def _draw_plans(self):
        """Opt-in Draw plans, reused only for equal current inputs. A Replay builds its own."""
        mode = os.environ.get("SQUASH_GEN2_DRAW_PLAN_REUSE")
        if mode not in {"1", "verify"} or self._replay:
            return None
        if self._draw_plan_memo is None or self._draw_plan_memo.verify != (mode == "verify"):
            self._draw_plan_memo = DrawPlans(verify=mode == "verify")
        return self._draw_plan_memo

    def _kept_schedule(self):
        """The last slot schedule, under the switch of the Draw plans it is made from."""
        plans = self._draw_plans()
        if plans is None:
            return None
        if self._schedule_reuse is None or self._schedule_reuse.verify != plans.verify:
            self._schedule_reuse = ScheduleReuse(verify=plans.verify)
        return self._schedule_reuse

    def _match_guard(self):
        """Binary guards of terminal matches, see content_guard.py.

        Opt-in for a live career. A Replay uses them wherever the compiled
        extension is present, and otherwise compares the canonical texts.
        """
        self._content_guard = configured_guard(self._content_guard, default="1" if self._replay else None)
        return self._content_guard

    def _ready_field_sets(self):
        """Resolve the switch and prove the shared sets before anything is journaled."""
        self._field_sets = configured_history(self._field_sets)
        if self._field_sets is not None:
            self._field_sets.require_unchanged()
        return self._field_sets

    def _discard_retained_terminal_projections(self):
        """A reloaded Saved head owns a new private terminal projection epoch.

        The live cache is only a pure optimization. Do not retain terminal
        projections from a discarded draft or pre-Restore history even if
        an identical object would be reachable; reopening must recompute them.
        Other existing memo families keep their original lifetime rules.
        """
        self._prepared_application = self._week_text = self._entry_evidence = self._field_sets = None
        self._draw_plan_memo = self._schedule_reuse = None
        memo = getattr(self, "_terminal_digest_memo", None)
        if memo is not None:
            memo.clear()
        if self._persist is None:
            return
        composite = self._persist[1].get("composite")
        if composite:
            for key in tuple(composite):
                if key[0] == "canonical_slot_result":
                    del composite[key]

    def _load_head(self, *, semantic, head=None):
        self._discard_retained_terminal_projections()
        self._preview_cache = self._prepared_transition = None  # of the head that is left, its memory belongs to the load
        self._drop_applied()
        match_workers.abandon(self.store)
        self._half_adopted = False  # Everything below is decoded again from the store.
        # Lent events are the same objects as before a Restore, so what was derived from them would be found again.
        self._persist = None
        with self._adopting(durable=True):
            self._load_saved_head(semantic=semantic, head=head)

    def _load_saved_head(self, *, semantic, head):
        store = self.store
        self._ancestor_anchor = None
        rid, root = head if head is not None else store.branch_head(self.run_id, self.pointer_id)
        header = store.read_header(self.run_id, rid, root)
        if header.get("payload_schema_version") == FAX_SETUP_SCHEMA:
            raise G2Unsupported("Native FAX setup has no verified sporting activation")
        if self.pointer_id != self.branch_id and head is None:
            fork = header.get("fork") or {}
            chain_ok = fork.get("sporting_branch_id") == self.branch_id or header.get("sporting_branch_id") == self.branch_id
            if not chain_ok:
                raise G2IntegrityError("Branch pointer has no authenticated fork from this sporting Branch")
        if header.get("sporting_branch_id", self.branch_id) != self.branch_id:
            raise G2IntegrityError("Revision belongs to another sporting Branch")
        if head is None:
            self._decode(rid, root, header, expected_head=(rid, root))
            return
        # A Restore/Fork probe decodes an ancestor before publishing anything.
        # Its closed matches must authenticate against that ancestor's prefix,
        # while concurrent changes to the actual Branch HEAD still fail closed.
        anchor = tuple(store.branch_head(self.run_id, self.pointer_id))
        self._historical_decode_anchor = (anchor, store.db.execute("PRAGMA data_version").fetchone())
        try:
            self._decode(rid, root, header, expected_head=anchor)
            history_lookup.check_history_head(self)
            # Only for the explicit later scope of history_lookup.ancestor_receipts.
            self._ancestor_anchor = self._historical_decode_anchor
        finally:
            self._historical_decode_anchor = None
            self._absent_matches = ()

    def _decode(self, rid, root, header, *, expected_head, fax_frame_inspection=False):
        from beta_engine.domain.tournaments.inspection_inputs import saved_load_inputs

        # Every slot of an Edition embeds the same signed Draw. Rebuild its plan
        # once per distinct complete content, within this load only.
        # Archived Finals sources are strict event reads too, so the encoder is
        # scoped to the complete cold verification.
        with (_loading_heap(borrowed=self.borrows_heap), saved_load_inputs(checked_plans=_checked_plans(self)),
              active_writer(self._native_writer)):
            self._decode_head(rid, root, header, expected_head=expected_head,
                              fax_frame_inspection=fax_frame_inspection)

    def _decode_head(self, rid, root, header, *, expected_head, fax_frame_inspection):
        if is_native_fork_header(header):
            raise G2IntegrityError("Native fork migration needs its dedicated internal draft reader")
        summary = self.store.get_json(header["summary"])
        origin = summary.get("facts", {}).get("native_creation", {})
        command = origin.get("command", {})
        stream = selected_stream(command.get("weekly_rng"), command.get("generation", {}).get("seed"),
                                 command.get("numerics"))
        with active_match_rng(replay=self._replay, stream=stream):
            self._decode_components(rid, root, header, summary, expected_head=expected_head,
                                    fax_frame_inspection=fax_frame_inspection)

    def _decode_components(self, rid, root, header, summary, *, expected_head, fax_frame_inspection):
        if fax_frame_inspection and (
            header.get("payload_schema_version") != FAX_SETUP_SCHEMA
            or header.get("kind") != FAX_SETUP_OPENING_FRAME
            or (header["run_id"], header["branch_id"]) != (self.run_id, self.branch_id)
            or expected_head != (rid, root)
            or self.pointer_id != self.branch_id
            or self.store.db.execute("PRAGMA query_only").fetchone() != (1,)
        ):
            raise G2IntegrityError("Fax frame decode requires its owned, read-only inspection")
        from beta_engine.application.saved_initial_world_component import (
            load_saved_initial_world,
        )
        from beta_engine.domain.calendar.run_calendar import RunCalendar
        from beta_engine.domain.players.saved_calendar_match_evidence import (
            _parse_saved_calendar_match_evidence,
        )
        from beta_engine.domain.saved_run_prospect_source import (
            load_saved_run_prospect_source,
        )

        store = self.store
        self.sink.ahead.clear()
        self.sink = _Sink(store)
        self.held, self.stored_head = None, True
        self._absent_matches = ()
        self._closed_results = None
        self._ranking_results = {}
        self.public_admissions = {}  # command -> (portfolio, row digest, public part)
        self.shown_applications = None
        self._digests = {}
        comps = header["components"]
        if (summary.get("kind") != "g2.l5.summary.v1"
                or summary.get("closing_policy") != closing_rule.policy_of(summary)):
            raise G2IntegrityError("Closed-history summary has a foreign identity")
        if "k27" in summary and not self.k27_enabled:
            raise G2Unsupported("This K-27 revision requires G2_K27=1")
        self.summary = summary
        self.cp_hash = CheckpointHash.from_json(summary["cp_hash"], self._event_text)
        self.closed = {}
        self._closed_subs = None
        for name in SEQ_NAMES + CLOSED_ONLY:
            data = summary["closed"][name]
            seq = ClosedSeq(name, data["base"], data["pages"], data["tail"])
            seq.load(store, keys=name in ("tour.receipts", "tour.editions", "cp.events"))
            self.closed[name] = seq
        if self.cp_hash.closed != self.closed["cp.events"].base:
            raise G2IntegrityError("Checkpoint hash state does not cover exactly the closed events")
        top = store.get_blobs([d for d in header["top"].values() if d])
        payload = {k: (json.loads(top[d]) if d else None) for k, d in header["top"].items()}
        payload["content"] = {}
        manifests = {}
        texts = {}
        for name, digest in comps.items():
            text = store.get_blob(digest)
            if name in (TOUR_KEY, CP_KEY, LIFECYCLE_KEY, HEALTH_KEY):
                manifests[name] = json.loads(text)
            else:
                texts[name] = text
                payload["content"][name] = json.loads(text)
        self.comp_texts = texts
        self.manifest_digests = dict(comps)
        windows = {}
        for name, manifest in manifests.items():
            for seq_name, part in manifest["seqs"].items():
                closed = self.closed[seq_name]
                if part["base"] != closed.base or part["closed_root"] != closed.root:
                    raise G2IntegrityError(f"{seq_name}: manifest and closed summary disagree")
                if (part["count"] != part["base"] + len(part["window"])
                        or acc_fold(part["closed_acc"], part["window"]) != part["acc"]):
                    raise G2IntegrityError(f"{seq_name}: window does not extend its closed accumulator")
                windows[seq_name] = part
        # Authenticate and parse each window in bounded batches rather than
        # holding all inflated JSON alongside the reconstructed models.
        self.windows = {}
        tour = {f: windows[f"tour.{f}"] for f in TOUR_SEQS}
        # Which weeks are still needed is a matter of the Editions, so they come first there.
        state = self._decode_tour(manifests[TOUR_KEY], tour) if held_weeks.wanted(self) else None
        cp = self._decode_cp(manifests[CP_KEY], windows["cp.events"],
                             needed=None if state is None else held_weeks.first_needed(state.editions, state.week.ordinal))
        state = state or self._decode_tour(manifests[TOUR_KEY], tour)
        life, life_docs = self._decode_list(windows["lifecycle.states"], "lifecycle.states")
        health, health_docs = self._decode_list(windows["health.states"], "health.states")
        _freeze_heap()
        # Preserve the old reader's physical integrity coverage even for
        # extra manifest sequences not consumed by the ordinary projections.
        for name, part in windows.items():
            if name not in self.windows:
                for _ in store.iter_blobs(part["window"]):
                    pass
        self.payload = payload
        payload["content"][LIFECYCLE_KEY] = {"fingerprint": comps[LIFECYCLE_KEY],
                                             "states": life_docs}
        payload["content"][HEALTH_KEY] = {"fingerprint": comps[HEALTH_KEY],
                                          "states": health_docs}
        self.clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
        self.world = load_saved_initial_world(payload, run_id=self.run_id, branch_id=self.branch_id)
        self.evidence = _parse_saved_calendar_match_evidence(payload, run_id=self.run_id, branch_id=self.branch_id)
        self.source = load_saved_run_prospect_source(payload, run_id=self.run_id)
        self.health = health[-1] if health else None
        self.lifecycle = {s.week.ordinal: s for s in life}
        self._saved_life, self._saved_health = tuple(life), tuple(health)
        self._draft_life, self._draft_health = [], []
        self.cp = self.saved = cp
        self.state = self.signed = state
        closing_rule.check_window(self, cp.events)
        if "k27" in summary:
            k27.check_head(self)
        elif self.k27_enabled and any(self.closed[k].base for k in (k27.LIFE, k27.HEALTH)):
            raise G2IntegrityError("K-27 refuses an unverified partial L5 history")
        self.head_id, self.head_root, self.header = rid, root, header
        self._validated = _tour_elements(state)
        if fax_frame_inspection:
            from beta_engine.experiment_gen2.fax_opening_decode_context import (
                verified_w1_validation_summary,
            )

            # The exact audited on-disk frame predates these ordinary validation
            # inputs. Derive only a temporary context for the strict window checks.
            self.summary = verified_w1_validation_summary(
                summary, state, cp, self.windows, rid,
            )
        try:
            with self._step_scope():
                state = self._validate_tour(state)  # K-23 window validation of the decoded HEAD
        finally:
            if fax_frame_inspection:
                self.summary = summary
        # Always hash complete validated models, never a remembered blob
        # digest. With the compiled writer ``_decode_cp`` already hashed each
        # frozen event right after its validation. The optional encoder is scoped to this cold verification.
        self.cp_fp = self.cp_fingerprint(cp, opening=True)
        self.tour_fingerprint = self.tour_fingerprint_of(state)
        if (state.checkpoint_fingerprint != self.cp_fp or (state.run_id, state.branch_id) != (self.run_id, self.branch_id)
                or state.schema_version != "calendar_tour_authority.v5"):
            raise G2IntegrityError("Tour authority does not bind this checkpoint/Run/Branch")
        if self.tour_fingerprint != header["tour_fingerprint"] or self.cp_fp != header["checkpoint_fingerprint"]:
            raise G2IntegrityError("HEAD fingerprints differ from the decoded window")
        self.receipt_ids = _Receipts(self)
        self.pending, self.draft_link, self.draft_version = [], GENESIS, 0
        self._journal_digests = None
        if self.mirror is not None:
            self.mirror.close()
        native = header["payload_schema_version"] == NATIVE_SCHEMA
        if not native and world_stream(self.world) is not None:
            raise G2IntegrityError("Sport RNG v3 requires a native origin")
        if (native != ("native_creation" in summary["facts"])
                or native != (cp.competition_root.schema_version == "native_sporting_root.v1")
                or (header["kind"] == NATIVE_CREATION and not native)):
            raise G2IntegrityError("Inconsistent native opening authority")
        self.native_edition = self.native_qmain = self.native_fax_reference = None
        if native:
            from beta_engine.experiment_gen2.native_creation import validate_origin
            from beta_engine.experiment_gen2.native_qmain import QMAIN_PACKAGES
            from beta_engine.experiment_gen2.native_fax_v03_reference import NativeFaxV03Reference

            edition = validate_origin(self, expected_head=expected_head)
            if isinstance(edition, NativeFaxV03Reference):
                self.native_fax_reference = edition
            elif isinstance(edition, QMAIN_PACKAGES):
                self.native_qmain = edition
            else:
                self.native_edition = edition
        elif any(
            getattr(authority.canonical_binding, "schema_version", None) in (
                "native_canonical_draw_binding.v2", "native_canonical_draw_binding.v3",
                "native_canonical_draw_binding.v4", "native_canonical_draw_binding.v5",
            )
            for authority in self.state.editions
        ):
            raise G2IntegrityError("Synthetic Q/Main requires its parentless native Package")
        if self.state.ranking_amendments:
            from beta_engine.experiment_gen2.native_ranking_amendment import verify_saved_amendments

            verify_saved_amendments(self)
        if "native_edition_drafts" in self.comp_texts:
            from beta_engine.experiment_gen2.edition_drafts import validate_saved_component

            validate_saved_component(self)
        if fax_frame_inspection:
            # Read-only frame inspection never initializes sporting persistence.
            self.mirror = None
        else:
            self.mirror = _Mirror(
                payload, self.run_id, self.branch_id,
                native=native or isinstance(self, FaxW1PilotRuntime),
            )
            if self.k27_enabled and self.source is not None:
                k27.mirror_prospects(self)
        self._mirror_seen = {}  # comp_texts were just reloaded: compare the next capture again
        self._verified = False

    def _strict(self, text, model):
        from pydantic import TypeAdapter

        if isinstance(model, type) and hasattr(model, "model_validate_json"):
            return model.model_validate_json(text)
        return TypeAdapter(model).validate_json(text)

    @with_paused_cyclic_gc
    def _decode_cp(self, manifest, part, *, needed=None):
        from beta_engine.domain.tournaments.calendar_global_slots import (
            GlobalCompetitionCheckpoint,
        )

        cls = GlobalCompetitionCheckpoint
        root = self._strict(self.store.get_blob(manifest["root_cp"]), cls.model_fields["competition_root"].annotation)
        (decoded, sets), self.decoded_before = self.decoded_before or ({}, None), None
        if sets is not None:
            self._field_sets = sets  # it owns the name sets which these events share
        for digest in decoded.keys() - part["window"]:  # its lender has closed or holds them itself
            del decoded[digest]
        field_sets = self._ready_field_sets()
        events = []

        def decode(raw):
            with share_result_names(field_sets):
                return history_lookup.decode_checkpoint_event(raw, _event_model)

        window = part["window"]
        self.windows["cp.events"] = Window(part["base"], part["closed_acc"], (), ())
        if needed is not None:
            window = window[held_weeks.load(self, window, needed, decode):]
        pending = [digest for digest in window if digest not in decoded]
        with window_readers(self, pending, field_sets, decode) as read_ahead:
            for digest, raw in self.store.iter_utf8_bytes(window):
                event, encoded = decoded.get(digest), None
                if event is not None:
                    encoded = (utf8(self._canonical_text(event)) if self._native_writer is None
                               else self._decoded_event_bytes(event))
                    if encoded != raw:
                        event = encoded = None
                compacted = event is not None
                # Most of this graph stays live until the next closing. Avoid
                # repeatedly scanning it as the window grows. Re-enter the shared
                # pause at each event so long loads service its collection budget.
                with paused_cyclic_gc():
                    if event is None:
                        event, encoded, compacted = read_ahead(digest, raw) or (decode(raw), None, False)
                    del raw  # release before compaction and independent re-encoding
                    if not compacted and field_sets is not None:
                        field_sets.share(event)
                self._remember(event, digest)
                events.append(event)
                # A later budgeted collection need not walk this event again.
                _freeze_heap()
                if self._native_writer is not None:
                    # Re-encode the validated event while it is still in the CPU
                    # caches. The opening fingerprint continues the same chain.
                    self.cp_hash.extend(events, encode=self._decoded_event_bytes if encoded is None
                                        else lambda _, encoded=encoded: encoded)
        frame = manifest["frame"]
        cp = cls.model_construct(**{k: frame[k] for k in ("schema_version", "run_id", "branch_id")},
                                 competition_root=root, events=tuple(events))
        for validator in cls.__pydantic_decorators__.model_validators.values():
            validator.func(cp)
        self._remember(root, manifest["root_cp"])
        self.windows["cp.events"].objs, self.windows["cp.events"].digests = events[:], list(window)
        strict_events.decoded(self, events, window)
        return cp

    def _decode_tour(self, manifest, parts):
        from pydantic import TypeAdapter

        from beta_engine.domain.tournaments.calendar_global_slots import GlobalTourState

        cls = GlobalTourState
        fields = cls.model_fields
        values = {}
        for name, value in manifest["frame"].items():
            values[name] = TypeAdapter(fields[name].annotation).validate_json(u_text(value))
        root = self._strict(self.store.get_blob(manifest["root_tour"]), fields["competition_root_tour"].annotation)
        self._remember(root, manifest["root_tour"])
        values["competition_root_tour"] = root
        for f in TOUR_SEQS:
            element_type = fields[f].annotation.__args__[0]
            objs = []
            for digest, text in self.store.iter_blobs(parts[f]["window"]):
                obj = self._strict(text, element_type)
                self._remember(obj, digest)
                objs.append(obj)
            values[f] = tuple(objs)
            self.windows[f"tour.{f}"] = Window(parts[f]["base"], parts[f]["closed_acc"], objs, parts[f]["window"])
        missing = set(fields) - set(values)
        if missing - {k for k, v in fields.items() if not v.is_required()}:
            raise G2IntegrityError(f"Tour frame lacks {sorted(missing)}")
        return cls.model_construct(**values)

    def _decode_list(self, part, seq_name):
        from beta_engine.domain.players.saved_week_state import (
            _parse_health_json, _parse_lifecycle_json,
        )

        parse = _parse_lifecycle_json if seq_name == "lifecycle.states" else _parse_health_json
        objs, documents = [], []
        for digest, text in self.store.iter_blobs(part["window"]):
            obj = parse(text)
            self._remember(obj, digest)
            objs.append(obj)
            # The mirror consumes the original JSON document, not a model dump
            # that might normalize optional/default fields.
            documents.append(json.loads(text))
        self.windows[seq_name] = Window(part["base"], part["closed_acc"], objs, part["window"])
        return objs, documents

    # ================================================================ digests / fingerprints
    def _remember(self, obj, digest):
        self._digests[id(obj)] = (obj, digest, None)

    def digest_of(self, obj, *, put=False):
        """Digest of an element's production canonical text; ``put`` stages the text for Save."""
        known = self._digests.get(id(obj))
        if known is not None and known[0] is obj:
            if put and known[2] is not None:
                self.sink.put_blob(known[2], known[1])
                self._digests[id(obj)] = (obj, known[1], None)
            return known[1]
        text = self._take_week_text(obj)
        if text is None:
            text = self._canonical_text(obj)
        digest = hashlib.sha256(utf8(text)).hexdigest()
        if put:
            self.sink.put_blob(text, digest)
        self._digests[id(obj)] = (obj, digest, None if put else text)
        return digest

    def _seq_commit(self, seq_name, objs):
        window = self.windows[seq_name]
        return {"count": window.base + len(objs), "acc": acc_fold(window.acc, [self.digest_of(o) for o in objs])}

    def tour_manifest(self, state, *, physical=False):
        frame = state.model_dump(mode="json", exclude={*TOUR_SEQS, "competition_root_tour"})
        seqs = {}
        for f in TOUR_SEQS:
            objs = getattr(state, f)
            seqs[f"tour.{f}"] = self._seq_commit(f"tour.{f}", objs)
            if physical:
                seqs[f"tour.{f}"].update(self._physical(f"tour.{f}", objs))
        return {"kind": FP_DOMAIN["tour"], "frame": frame,
                "root_tour": self.digest_of(state.competition_root_tour, put=physical),
                "seqs": seqs}

    def cp_manifest(self, cp, *, physical=False):
        frame = {"schema_version": cp.schema_version, "run_id": cp.run_id, "branch_id": cp.branch_id}
        seq = self._seq_commit("cp.events", cp.events)
        if physical:
            seq.update(self._physical("cp.events", cp.events))
        return {"kind": FP_DOMAIN["cp"], "frame": frame, "root_cp": self.digest_of(cp.competition_root, put=physical),
                "seqs": {"cp.events": seq}}

    def _physical(self, seq_name, objs):
        window, closed = self.windows[seq_name], self.closed[seq_name]
        digests = [self.digest_of(o, put=True) for o in objs]
        if seq_name == "cp.events" and self.held is not None:
            return self.held.location(digests)
        return {"base": window.base, "closed_acc": window.acc, "closed_root": closed.root, "window": digests}

    @staticmethod
    def _logical(manifest):
        """The fingerprinted value: physical location fields removed (K-21)."""
        out = dict(manifest)
        out["seqs"] = {k: {"count": v["count"], "acc": v["acc"]} for k, v in manifest["seqs"].items()}
        return out

    def tour_fingerprint_of(self, state):
        return digest_text(u_text(self.tour_manifest(state)))

    def cp_fingerprint(self, cp, *, opening=False):
        """The production checkpoint fingerprint, byte-exact (K-24, see l5hash)."""
        if cp.competition_root is not self.cp.competition_root or (cp.run_id, cp.branch_id) != (self.run_id,
                                                                                                self.branch_id):
            return _ORIGINAL_CP_FINGERPRINT(cp)
        if opening and self._native_writer is not None:
            return self.cp_hash.fingerprint(cp, encode=self._decoded_event_bytes)
        return self.cp_hash.fingerprint(cp)

    def _decoded_event_bytes(self, event):
        encoded = self._native_writer.model(event)
        if encoded is not None:
            return encoded
        data = event.model_dump(mode="json")
        encoded = self._native_writer(data)
        return encoded if encoded is not None else u_text(data).encode()

    def _event_text(self, event):
        known = self._digests.get(id(event))
        if known is not None and known[0] is event and known[2] is not None:
            return known[2]
        text = self._canonical_text(event)
        if self._slot_encoding is not None:
            self._slot_encoding.note_checkpoint(event, text)
        elif (type(event) is CalendarNativeSportingWeek and self._persist is not None
              and os.environ.get("SQUASH_GEN2_WEEK_TEXT_REUSE") == "1"):
            self._week_text = (event, text)
        return text

    def _take_week_text(self, obj):
        """Stage the very text whose bytes already entered the checkpoint fingerprint.

        A transition encoded its new sporting week inside the step and then
        dumped it again, without the step's record memo, to stage the blob.
        Only the last encoded week is held, for the same object, and it is
        consumed once. ``_accept`` still encodes the accepted week afresh and
        rejects the step when its fingerprint differs from these bytes.
        """
        held, self._week_text = self._week_text, None
        if held is None or held[0] is obj:
            return None if held is None else held[1]
        self._week_text = held
        return None

    def _canonical_text(self, obj):
        encode = getattr(self._native_writer, "model", None)
        encoded = encode(obj) if encode is not None else None
        if encoded is not None:
            # The two serializations still run independently. Keep the
            # immutable ASCII subset of UTF-8 through Save. Other texts
            # retain the strict decode and the existing str interface.
            if self._slot_encoding is not None and encoded.isascii():
                from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

                if type(obj) is GlobalSlot:
                    return encoded
            return encoded.decode("utf-8")
        if self._slot_encoding is not None:
            text = self._slot_encoding.compose(self, obj)
            if text is not None:
                return text
        if type(obj) is CalendarNativeSportingWeek and (
            self._native_writer is None
            or os.environ.get("SQUASH_GEN2_CPP_WEEK_COMPOSITION") == "1"
        ):
            # One live transition carries four copies/variants of the 57-attribute
            # roster. Reuse its exact canonical record encoding within the step,
            # as native replay already does; no saved bytes or validation change.
            # The opt-in experiment also composes the week with the existing
            # scoped compiled writer enabled. Its default full-dump path stays.
            return model_bytes(obj).decode("utf-8")
        return u_text(obj.model_dump(mode="json"))

    def list_manifest(self, seq_name, objs):
        seq = self._seq_commit(seq_name, objs)
        seq.update(self._physical(seq_name, objs))
        return {"kind": f"g2.l5.list.{seq_name}.v1", "seqs": {seq_name: seq}}

    # ================================================================ production patches (one step)
    @contextlib.contextmanager
    def _step_scope(self):
        with (_STEP_LOCK, _step_collector(), active_writer(self._native_writer),
              active_match_rng(replay=self._replay, stream=world_stream(getattr(self, "world", None))),
              super()._step_scope(), self._l5_patches()):
            yield

    @contextlib.contextmanager
    def inspection_scope(self):
        """The scope of one page read: like a command, it derives each Draw plan of an open Edition once.

        A page asks for the next slot and for both kinds of transition blockers,
        and each of them needs the plans, sources and terminal digests again.
        Every use of a plan still digests its complete current input. What outlives
        the read are the opt-in memos of the commands, under their own switches, and
        the last slot schedule for the very same objects, see schedule_reuse.py.
        """
        self.settle_head_check()
        with (inspection_inputs(draws=128, match_guard_budget=64 * 1024 * 1024,
                                terminal_digests=self._terminal_digests(),
                                match_guard=self._match_guard(),
                                draw_plans=self._draw_plans()),
              self._step_scope(), self._patches({})):
            yield

    @contextlib.contextmanager
    def _l5_patches(self):
        import beta_engine.application.calendar_official_ranking_preview as ranking_preview
        import beta_engine.application.calendar_tour_service as service
        import beta_engine.application.native_fork_runtime_reducer as fork_reducer
        import beta_engine.domain.players.calendar_native_ranking_bridge as bridge
        import beta_engine.domain.rankings.calendar_official as official
        import beta_engine.domain.tournaments.calendar_native_tour_week as tour_week
        from beta_engine.domain.tournaments import calendar_tour
        from beta_engine.domain.tournaments.calendar_global_slots import (
            GlobalCompetitionCheckpoint,
            GlobalTourState,
        )

        runtime = self
        original_rank = official.calculate_calendar_official_ranking

        def l5_official(**kwargs):
            snapshot = original_rank(**kwargs)
            exact = runtime.ranking_input(kwargs)
            if exact == snapshot.input_fingerprint:
                return snapshot
            return snapshot.model_copy(update={"input_fingerprint": exact})

        def timed(original):
            def patched(*args, **kwargs):
                started = time.perf_counter()
                try:
                    return original(*args, **kwargs)
                finally:
                    runtime.timers["life_history"] = (runtime.timers.get("life_history", 0.0)
                                                      + time.perf_counter() - started)
            return patched

        def with_all(original, position):
            def patched(*args, **kwargs):
                if "submissions" in kwargs:
                    kwargs["submissions"] = runtime.all_submissions(kwargs["submissions"])
                elif len(args) > position:
                    args = (*args[:position], runtime.all_submissions(args[position]), *args[position + 1:])
                return original(*args, **kwargs)
            return patched

        def l5_confirmed(state, checkpoint, target, clock):
            return runtime.ranking_results(state, checkpoint, target, clock)

        stack = contextlib.ExitStack()
        with stack:
            # Every importer of the name: the weekly native ranking comes from the bridge.
            for module in (official, calendar_tour, tour_week, service, bridge, ranking_preview, fork_reducer):
                if hasattr(module, "calculate_calendar_official_ranking"):
                    stack.enter_context(mock.patch.object(module, "calculate_calendar_official_ranking", l5_official))
            stack.enter_context(mock.patch.object(calendar_tour, "calculate_tour_ranking", self.calculate_tour_ranking))
            stack.enter_context(mock.patch.object(service, "calculate_tour_ranking", self.calculate_tour_ranking))
            if "k27" in self.summary:
                k27.install(self, stack, tour_week, bridge)
            for name, position in (("_native_turn_pro", 99), ("advance_calendar_lifecycle", 2),
                                   ("advance_calendar_lifecycle_with_prospects", 2),
                                   ("calculate_native_ranking_from_signed_lifecycle", 99)):
                stack.enter_context(mock.patch.object(tour_week, name, with_all(getattr(tour_week, name), position)))
            stack.enter_context(mock.patch.object(tour_week, "_native_confirmed_results", l5_confirmed))
            # Time the active verifiers, including both Preview and Execute.
            import beta_engine.domain.players.calendar_native_birth_replay as birth_replay
            import beta_engine.domain.players.calendar_native_health_transition as health_transition

            for module, name in ((birth_replay, "verify_calendar_native_birth_history"),
                                 (bridge, "verify_calendar_native_birth_history"),
                                 (health_transition, "prepare_native_health_history"),
                                 (tour_week, "prepare_native_health_history")):
                stack.enter_context(mock.patch.object(module, name, timed(getattr(module, name))))
            # Production extends a remembered hashlib state by one event and otherwise
            # re-encodes every event of ``previous``: the K-24 state already does this.
            import beta_engine.domain.tournaments.calendar_global_slots as global_slots

            stack.enter_context(mock.patch.object(global_slots, "appended_checkpoint_fingerprint",
                                                  lambda previous, successor: successor.fingerprint))
            schedule = self._kept_schedule()
            if schedule is not None:
                import beta_engine.application.calendar_global_slot_service as slot_service
                import beta_engine.domain.tournaments.native_cross_week as cross_week

                for module in (global_slots, slot_service):
                    stack.enter_context(mock.patch.object(
                        module, "next_schedule", partial(schedule.next_schedule, module.next_schedule)))
                stack.enter_context(mock.patch.object(
                    cross_week, "due_qualification_complete",
                    partial(schedule.qualification_complete, cross_week.due_qualification_complete)))
            original_played = GlobalCompetitionCheckpoint.played_continuations.fget

            def l5_played(checkpoint):
                value = ClosedPlayed(original_played(checkpoint))
                value.closed = held_weeks.played(runtime)
                return value

            stack.enter_context(mock.patch.object(GlobalCompetitionCheckpoint, "played_continuations",
                                                  property(l5_played)))

            def l5_played_count(checkpoint):
                # K-25: the materialized window does not contain closed
                # matches, but the next sequence must include their count.
                # Call the unpatched window projection so nested scopes do
                # not add the closed summary twice.
                return checkpoint._window_played_continuation_count() + held_weeks.played(runtime)

            stack.enter_context(mock.patch.object(GlobalCompetitionCheckpoint, "played_continuation_count",
                                                  property(l5_played_count)))
            stack.enter_context(mock.patch.object(GlobalTourState, "fingerprint",
                                                  property(lambda s: runtime.tour_fingerprint_of(s))))
            stack.enter_context(mock.patch.object(GlobalCompetitionCheckpoint, "fingerprint",
                                                  property(lambda s: runtime.cp_fingerprint(s))))
            yield

    def _prime(self, slots):
        """L5 fingerprints come from the patched properties, never from the production memo."""

    # ---------------------------------------------------------------- K-22 ranking
    def ranking_input(self, kwargs):
        """K-22 v2: the production ``input_fingerprint`` byte-exact, over ALL results.

        Production hashes ``{"players", "results", "run_calendar"}`` with every
        result passed in, sorted by (Edition, player), expired ones included.
        The caller receives the unexpired ones only (enough for the rows); the
        closed Editions' encoded results come from ``tour.results``."""
        if kwargs.get("disciplinary_zeros"):
            raise G2Unsupported("Gen II-L5 does not reproduce disciplinary-zero ranking inputs yet")
        meta = kwargs["run_calendar"].to_metadata()
        closed = self.closed_result_texts(meta)
        window = sorted((r.edition_id, r.player_id, _official_bytes(r.model_dump(mode="json")))
                        for r in kwargs["results"] if r.edition_id not in closed[1])
        merged = heapq.merge(closed[0], window, key=lambda item: (item[0], item[1]))
        players = [p.model_dump(mode="json") for p in sorted(kwargs["players"], key=lambda p: p.player_id)]
        text = (b'{"players":' + _official_bytes(players) + b',"results":['
                + b",".join(item[2] for item in merged) + b'],"run_calendar":' + _official_bytes(meta) + b"}")
        return hashlib.sha256(text).hexdigest()

    def closed_result_texts(self, meta):
        """Sorted (edition_id, player_id, bytes) of every closed result, and the closed Edition ids."""
        self._closed_results = closed_ranking.results(self, getattr(self, "_closed_results", None), meta, _official_bytes)
        return self._closed_results.value[:2]

    def ranking_results(self, state, checkpoint, target, clock):
        """Production ``_native_confirmed_results`` over the window + closed results that can still count."""
        from beta_engine.domain.tournaments.calendar_tour import (
            published_edition_results,
        )

        events = {t.tournament_id: t for t in checkpoint.tournaments}
        window = tuple(r for a in state.editions
                       if a.result_confirmed and a.edition.week.ordinal < target.ordinal
                       for r in published_edition_results(a, events[a.edition.edition_id], clock))
        return self.closed_results(clock, target.ordinal) + window

    def published_results_for_editions(self, target, edition_ids):
        """Read exact source Edition awards at a historical Saved publication.

        Unlike ranking_results(), this is not a live-ranking eligibility
        projection: expired awards remain in the authenticated tour.results
        archive. Callers must name the complete expected source set. Never
        reconstruct a historical Race from the current rolling summary.
        """
        from beta_engine.domain.rankings.calendar_official import CalendarRankingResult
        from beta_engine.domain.tournaments.calendar_tour import published_edition_results

        if self.pending or self.state != self.signed or target.ordinal > self.signed.week.ordinal:
            raise ValueError("Historical Edition results require a clean Saved publication")
        if target.calendar != self.clock:
            raise ValueError("Historical Edition results have a foreign Run calendar")
        required = frozenset(edition_ids)
        if not required:
            return ()
        closed_rows, closed_ids = self.closed_result_texts(self.clock.to_metadata())
        # Preserve the live summary's integrity check, but do not require
        # expired source Editions to still be present there.
        closed_ranking.verify_summary(self._closed_results, self.summary["ranking_results"])
        active = {a.edition.edition_id: a for a in self.signed.editions
                  if a.edition.edition_id in required}
        if (set(active) & closed_ids
                or len(active) != sum(a.edition.edition_id in required for a in self.signed.editions)):
            raise G2IntegrityError("Duplicate historical Edition authority")
        results = []
        for eid, pid, encoded in closed_rows:
            if eid not in required:
                continue
            row = CalendarRankingResult.model_validate_json(encoded)
            if (row.edition_id, row.player_id) != (eid, pid):
                raise G2IntegrityError("Detached historical Edition award")
            results.append(row)
        live_ids = {eid for eid, a in active.items()
                    if a.result_confirmed and a.edition.week.ordinal < target.ordinal}
        if live_ids:
            events = (self.cp.tournaments_for(live_ids) if hasattr(self.cp, "tournaments_for")
                      else self.cp.tournaments)
            by_id = {e.tournament_id: e for e in events if e.tournament_id in live_ids}
            if set(by_id) != live_ids:
                raise G2IntegrityError("Historical Edition is missing a confirmed played result")
            for eid in sorted(live_ids):
                results.extend(published_edition_results(active[eid], by_id[eid], self.clock))
        seen = set()
        for row in results:
            key = (row.edition_id, row.player_id)
            if (row.edition_id not in required or key in seen
                    or self.clock.ordinal(row.completed_week.season_index, row.completed_week.week) >= target.ordinal
                    or self.clock.ordinal(row.first_publication_week.season_index, row.first_publication_week.week) > target.ordinal):
                raise G2IntegrityError("Duplicate or future historical Edition award")
            seen.add(key)
        if {eid for eid, _ in seen} != required:
            raise G2IntegrityError("Missing historical Edition awards")
        return tuple(sorted(results, key=lambda row: (row.edition_id, row.player_id)))

    def closed_results(self, calendar, target_ordinal):
        from beta_engine.domain.rankings.calendar_official import CalendarRankingResult
        from beta_engine.domain.rankings.calendar_terminal_result import (
            CalendarTerminalRankingResult,
        )

        # Production ranking input binds EVERY confirmed result, so all closed results are needed
        # each week (O(results), K-22 v2). The projection is pruned to the current
        # summary and cleared whenever a different head is decoded.
        meta = calendar.to_metadata()
        if self.summary["ranking_results"]:
            self.closed_result_texts(meta)
            closed_ranking.verify_summary(self._closed_results, self.summary["ranking_results"])
        out, cache, live = [], self._ranking_results, {}
        for entry in self.summary["ranking_results"]:
            if entry["week"] >= target_ordinal:
                continue
            if entry["calendar"] != meta:
                raise G2Unsupported("Run calendar changed after an Edition closed (lazy re-derivation not implemented)")
            decoded = cache.get(entry["digest"])
            if decoded is None:
                decoded = tuple((CalendarTerminalRankingResult if r.get("schema_version") == TERMINAL
                                 else CalendarRankingResult).model_validate_json(u_text(r)) for r in entry["results"])
            live[entry["digest"]] = decoded
            out.extend(decoded)
        self._ranking_results = live
        return tuple(out)

    def closed_submissions(self):
        """Revalidate closed inputs and decode only the authenticated suffix."""
        self._closed_subs = closed_ranking.submissions(self, self._closed_subs)
        return self._closed_subs.value

    def all_submissions(self, window_submissions):
        if isinstance(window_submissions, AllSubmissions):
            return window_submissions
        return AllSubmissions((*self.closed_submissions(), *window_submissions))

    def calculate_tour_ranking(self, state, checkpoint, *, target, retired=(), lifecycle=None):
        """Production ``calculate_tour_ranking`` with history from the summaries (K-22)."""
        from beta_engine.domain.tournaments.calendar_tour import (
            effective_policy,
            professional_ranking_players,
            ranking_players,
            ranking_week,
        )

        results = self.ranking_results(state, checkpoint, target, target.calendar)
        submissions = tuple(s for s in self.all_submissions(
            tuple(s for a in state.editions for s in a.submissions)) if s.submission_week.ordinal < target.ordinal)
        import beta_engine.domain.rankings.calendar_official as official

        return official.calculate_calendar_official_ranking(
            run_id=state.run_id, branch_id=state.branch_id, run_calendar=target.calendar,
            week=ranking_week(target), policy=effective_policy(state, target).ranking,
            players=(professional_ranking_players(lifecycle, before=target, retired=retired)
                     if lifecycle is not None and lifecycle.policy.requires_turn_pro
                     else ranking_players(state, submissions, retired=retired)),
            results=results, previous=state.rankings[-1])

    # ---------------------------------------------------------------- K-23 window validation
    def _validate_tour(self, planned):
        cls = type(planned)
        plan = _L5_PLANS.get(cls)
        if plan is None:
            plan = _validation_plan(cls)
            if plan == "full":
                raise G2Unsupported(f"{cls.__name__}: no window validation plan")
            fields, validators = plan
            replaced = {"validate_state": l5_validate_state, "unchanged_competition_root": l5_unchanged_root}
            validators = [replaced.get(v.__name__, v) for v in validators]
            plan = _L5_PLANS[cls] = (fields, validators)
        fields, validators = plan
        known, update = self._validated, {}
        for name, kind, check in fields:
            value = getattr(planned, name)
            if kind == "adapter":
                check.validate_python(value, strict=True)
                continue
            many, types, optional = check
            elements = value if many else (value,)
            if many and type(value) is not tuple:
                raise G2IntegrityError(f"Tour field {name} is not a tuple")
            out, changed = [], False
            for element in elements:
                if element is None and optional and not many:
                    out.append(element)
                    continue
                if not isinstance(element, types):
                    raise G2IntegrityError(f"Tour field {name} holds a foreign value")
                if known.get(id(element)) is not element:
                    element = type(element).model_validate_json(element.model_dump_json())
                    changed = True
                out.append(element)
            if changed:
                update[name] = tuple(out) if many else out[0]
        value = planned.model_copy(update=update) if update else planned
        for validator in validators:
            if validator in (l5_validate_state, l5_unchanged_root):
                validator(value, self)
            else:
                validator(value)
        self._check_new_identities(value)
        return value

    def _check_new_identities(self, state):
        """Duplicate Edition/command identities across the closed boundary (K-23)."""
        known = {id(x) for x in self._validated.values()}
        for authority in state.editions:
            if id(authority) not in known and self.closed_has("ed:" + authority.edition.edition_id):
                raise ValueError("Duplicate Edition or command identity")
        for receipt in state.receipts:
            if id(receipt) not in known and self.closed_has("cmd:" + receipt.command_id):
                raise ValueError("Duplicate Edition or command identity")

    def closed_has(self, key):
        seqs = {"cmd": ("tour.receipts", "cp.events"), "ed": ("tour.editions",),
                "match": ("cp.events",)}[key.split(":", 1)[0]]
        return any(self.closed[name].contains(self.sink, key) for name in seqs)

    # ================================================================ commands
    def _check_head(self):
        self._require_adopted()
        if self._replay:
            return
        self.store.assert_same_file()
        if tuple(self.store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
            # Reopen at a chosen Saved head. Do not recover another writer's in-memory draft.
            raise G2ConflictError("Gen II Branch HEAD changed; restart on the current Saved revision")

    def _require_entry(self):
        if self.state.week.ordinal >= 1 and getattr(self.state, "opening_finals_race", None) is not None:
            from beta_engine.experiment_gen2.saved_draw import require_resolved_entry

            require_resolved_entry(self)

    def _general_service(self, command):
        if self.native_fax_reference is not None:
            from beta_engine.experiment_gen2.native_fax_v03_publication import ReferencePublisher
            self._require_reference_transition(command)
            if command.action == "resolve-live-entry":
                from beta_engine.experiment_gen2.native_fax_v03_second_entry import COMMAND_ID, SecondMainEntry

                if self.native_fax_reference.second_entry_enabled and command.command_id == COMMAND_ID:
                    return SecondMainEntry(self)
                from beta_engine.experiment_gen2.native_fax_v03_first_entry import FirstMainEntry

                return FirstMainEntry(self)
            return ReferencePublisher(self)
        from beta_engine.experiment_gen2 import edition_promotion, native_auto_entry, native_entry_portfolio, native_qmain, saved_draw

        if command.action == "policy" and command.data.get("schema_version") == "native_best_n_change.v1":
            from beta_engine.experiment_gen2.native_ranking_amendment import RankingAmendmentService

            return RankingAmendmentService(self)
        if native_entry_portfolio.is_portfolio(command):
            return native_entry_portfolio.PortfolioEntryService(self)
        if native_auto_entry.is_auto(command):
            return native_auto_entry.AutoEntryService(self)
        if edition_promotion.is_promotion(command):
            return edition_promotion.PromoteEditionDraftService(self)
        if native_qmain.is_adoption(command):
            return native_qmain.NativeQMainService(self)
        if (
            command.action == "transition" and self.state.week.ordinal == 58
            and not getattr(self.native_qmain, "configured", False)
        ):
            from beta_engine.experiment_gen2.fax_finals_notice import FinalsPublisher

            return FinalsPublisher(self)
        if command.action == "resolve-live-entry" and self.state.week.ordinal == 60:
            from beta_engine.experiment_gen2.fax_finals_entry import FinalsEntry

            return self._finals_execution or FinalsEntry(self)
        if command.action == "resolve-live-entry" and self.state.week.ordinal >= 2:
            from beta_engine.experiment_gen2.fax_regular_entry import RegularEntry

            return RegularEntry(self)

        if command.action == "resolve-live-entry" and self.state.week.ordinal == 1:
            from beta_engine.experiment_gen2.fax_week_two import SecondWeekEntry

            return SecondWeekEntry(self)

        if command.action == "adopt-saved-draw" and saved_draw.has_saved_draw_sources(self):
            return saved_draw.SavedDrawService(self, command)
        return super()._general_service(command)

    def _preview_general(self, command):
        if self.native_fax_reference is not None:
            from beta_engine.experiment_gen2.native_fax_v03_publication import include_preview
            self._require_reference_transition(command)
            if self.closed_has("cmd:" + command.command_id):
                raise ValueError("Command ID collides with existing sporting history")
            if command.action == "resolve-live-entry":
                self._check_head()
                return self._general_service(command)._prepare_from_context(
                    None, self.run_id, self.branch_id, command, self._ctx(), self.state, self.signed,
                    _validate_planned=self._validate_tour,
                )
            return include_preview(self, super()._preview_general(command))
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        from beta_engine.experiment_gen2.native_qmain import (
            NativeQMainMixedCampaign,
            NativeQMainPair,
            NativeQMainReviewedCampaign,
            NativeQMainTwoSeason,
            is_adoption,
            pair_review_blocker,
        )

        from beta_engine.experiment_gen2 import native_auto_entry, native_entry_portfolio
        from beta_engine.experiment_gen2.edition_promotion import is_promotion

        if command.edition_id is not None and "native_edition_drafts" in self.comp_texts:
            current = next((a for a in self.state.editions if a.edition.edition_id == command.edition_id), None)
            if current is not None and current.draft_promotion is not None and current.canonical_binding is None:
                raise ValueError("Scheduled Q/Main awaits its exact public Saved Entry; generic Entry and Draw are unavailable")
        if (isinstance(self.native_qmain, native_entry_portfolio.EntryPortfolio)
                and self.native_qmain.finals_for(command.edition_id) is not None):
            blocker = native_entry_portfolio.finals_admission_blocker(self)
            if blocker or command.action not in {"confirm-result", "resolve-group-tie"}:
                raise ValueError(blocker or "Package-owned Finals requires its exact automatic admission and Draw")
        if command.action in {"transition", "season-transition"} and (blocker := native_entry_portfolio.finals_admission_blocker(self)):
            raise ValueError(blocker)
        if isinstance(self.native_qmain, native_entry_portfolio.EntryPortfolio) and (
            command.action in {"create-edition", "adopt-saved-draw"}
            or (command.action == "resolve-live-entry" and not native_entry_portfolio.is_portfolio(command))
            or (command.edition_id in {e.edition_id for e in self.native_qmain.editions}
                and command.action in {"submit", "approve", "draw", "play"})
        ):
            raise ValueError("Entry Portfolio owns this Edition; manual roster adoption is unavailable")
        if isinstance(self.native_qmain, native_auto_entry.AutoQMainSpec):
            if command.action == "create-edition" or (
                command.edition_id == self.native_qmain.edition_id
                and command.action in {"submit", "approve", "draw", "play"}
            ):
                raise ValueError("Automatic Entry owns this Edition; manual roster adoption is unavailable")
        if (is_adoption(command) or is_promotion(command) or native_auto_entry.is_auto(command)
                or native_entry_portfolio.is_portfolio(command)):
            self._check_head()
            return share_application(self, self._general_service(command), command)._prepare_from_context(
                None, self.run_id, self.branch_id, command, self._ctx(), self.state, self.signed,
                _validate_planned=self._validate_tour,
            )
        if command.action == "create-edition" and self.native_qmain is not None:
            if isinstance(self.native_qmain, NativeQMainReviewedCampaign):
                raise ValueError("Reviewed Q/Main campaign permits only its owned exact Package Editions")
            if isinstance(self.native_qmain, NativeQMainMixedCampaign):
                raise ValueError("Mixed Q/Main campaign permits only its six reviewed Package Editions")
            if isinstance(self.native_qmain, NativeQMainTwoSeason):
                raise ValueError("Two-season Q/Main source permits only its four reviewed Package Editions")
            if isinstance(self.native_qmain, NativeQMainPair):
                raise ValueError("Configured Q/Main pair permits only adoption of its two reviewed Package Editions")
            raise ValueError("Synthetic Q/Main pilot permits only adoption of its one reviewed Package Edition")
        if command.action in {"transition", "season-transition"} and (pending := native_entry_portfolio.pending(self) or native_auto_entry.pending(self)):
            raise ValueError(f"Save automatic Entry stage {pending['stage']} before advancing")
        if command.action in {"transition", "season-transition"} and (blocker := pair_review_blocker(self)):
            raise ValueError(blocker)
        if (
            command.action == "create-edition"
            and self.native_edition is not None
            and command.data.get("edition_id") == self.native_edition.edition_id
        ):
            from beta_engine.domain.tournaments.calendar_tour import CalendarTourEdition

            if CalendarTourEdition.model_validate_json(u_text(command.data)) != self.native_edition:
                raise ValueError("Edition differs from the frozen native Package")
        if command.action == "resolve-live-entry" and self.state.week.ordinal >= 1:
            self._check_head()
            return self._general_service(command)._prepare_from_context(
                None, self.run_id, self.branch_id, command, self._ctx(), self.state, self.signed,
                _validate_planned=self._validate_tour,
            )
        self._require_entry()
        if command.action != "adopt-saved-draw":
            from beta_engine.experiment_gen2.saved_draw import require_signed_draws

            require_signed_draws(self)
        if command.action == "adopt-saved-draw":
            from beta_engine.experiment_gen2 import saved_draw

            if saved_draw.has_saved_draw_sources(self):
                self._check_head()
                return self._general_service(command)._prepare_from_context(
                    None, self.run_id, self.branch_id, command, self._ctx(), self.state, self.signed,
                    _validate_planned=self._validate_tour,
                )
        if command.action == "policy" and command.data.get("schema_version") == "native_best_n_change.v1":
            return self._general_service(command).prepare(command)
        prepared = super()._preview_general(command)
        if self.state.ranking_amendments and command.action in {"transition", "season-transition"}:
            event = self.state.ranking_amendments[-1]
            if (event.decided_week == self.state.week
                    and prepared[0]["impact"]["ranking_fingerprint"] != event.proposed_fingerprint):
                raise ValueError("RANKING_AMENDMENT_PUBLICATION_MISMATCH")
        if (
            command.action == "transition" and self.state.week.ordinal == 58
            and not getattr(self.native_qmain, "configured", False)
        ):
            from beta_engine.experiment_gen2.fax_finals_notice import include_preview

            return include_preview(self, prepared)
        return prepared

    def transition_blockers(self, *, season):
        if self.native_fax_reference is not None:
            from beta_engine.experiment_gen2.native_fax_v03_publication import can_advance
            from beta_engine.experiment_gen2.native_fax_v03_reference import BLOCKER
            if season or not can_advance(self.native_fax_reference, self.state.week):
                return [BLOCKER]
            if self.native_fax_reference.second_entry_enabled:
                from beta_engine.experiment_gen2.native_fax_v03_second_entry import FIRST_SLOT_BLOCKER, first_slot_blocks_advance

                if first_slot_blocks_advance(self, self.native_fax_reference):
                    return [FIRST_SLOT_BLOCKER]
            return super().transition_blockers(season=season)
        from beta_engine.experiment_gen2 import native_auto_entry, native_entry_portfolio

        if blocker := native_entry_portfolio.finals_admission_blocker(self):
            return [*super().transition_blockers(season=season), blocker]
        if pending := native_entry_portfolio.pending(self) or native_auto_entry.pending(self):
            return [*super().transition_blockers(season=season), f"native_auto_entry:{pending['stage']}"]
        from beta_engine.experiment_gen2.native_qmain import pair_review_blocker

        if blocker := pair_review_blocker(self):
            return [*super().transition_blockers(season=season), blocker]
        if self.k27_enabled and self.source is not None:
            # The prospect check needs the live lifecycle, just as Preview does.
            with _STEP_LOCK, self._patches({}):
                return super().transition_blockers(season=season)
        return super().transition_blockers(season=season)

    def _require_executable_reference(self):
        if self.native_fax_reference is not None:
            from beta_engine.experiment_gen2.native_fax_v03_reference import BLOCKER
            raise G2ConflictError(BLOCKER)

    def _require_reference_transition(self, command):
        from beta_engine.experiment_gen2.native_fax_v03_publication import can_advance
        from beta_engine.experiment_gen2.native_fax_v03_reference import BLOCKER
        source = self.native_fax_reference
        if source.entry_enabled and command.action == "resolve-live-entry":
            from beta_engine.experiment_gen2.native_fax_v03_first_entry import AUTO_SCHEMA, COMMAND_ID, SCHEMA

            if (
                self.state.week.ordinal == source.announcement.ordinal + 1
                and command.command_id == COMMAND_ID and command.edition_id is None
                and command.data.get("schema_version") == (AUTO_SCHEMA if source.automatic_entry_enabled else SCHEMA)
            ):
                return
        if source.second_entry_enabled:
            from beta_engine.experiment_gen2.native_fax_v03_second_entry import (
                COMMAND_ID as SECOND_ID, SCHEMA as SECOND_SCHEMA, FIRST_SLOT_BLOCKER, first_slot_blocks_advance,
            )

            if (command.action == "resolve-live-entry"
                    and self.state.week.ordinal == source.announcement.ordinal + 2
                    and command.command_id == SECOND_ID and command.edition_id is None
                    and command.data.get("schema_version") == SECOND_SCHEMA):
                return
            if command.action == "transition" and first_slot_blocks_advance(self, source):
                raise G2ConflictError(FIRST_SLOT_BLOCKER)
        if (
            command.action != "transition" or command.data or command.edition_id is not None
            or not can_advance(source, self.state.week)
            or (source.entry_enabled and self.state.week == source.announcement and self.state != self.signed)
        ):
            raise G2ConflictError(BLOCKER)

    def _reject_unverified_draft_writes(self):
        self._require_adopted()
        if self.native_fax_reference is not None and not self.native_fax_reference.publication_enabled:
            self._require_executable_reference()
        if getattr(self, "recovery", None):
            from beta_engine.experiment_gen2.native_draft_recovery_status import (
                REQUIRES_REVIEW,
                native_draft_recovery_rejected,
            )

            if native_draft_recovery_rejected(self):
                raise G2ConflictError(REQUIRES_REVIEW)

    @_sport_scope
    def preview(self, command):
        self._require_adopted()
        self.settle_head_check()
        with _idle_step() as idle:
            if idle:
                match_workers.prepare(self)
        if command.action in {"next-slot", "next-match"}:
            with inspection_inputs(match_guard_budget=0, draw_plans=self._draw_plans()):
                return super().preview(command)
        match_workers.abandon(self.store)
        if command.action in {"transition", "season-transition", "confirm-result"}:
            # Publication or explicit confirmation verifies the complete
            # canonical tournament and derives ranking awards from its matches.
            # Reuse only guarded match digests within this Preview.
            with inspection_inputs(match_guard_budget=64 * 1024 * 1024,
                                   terminal_digests=self._terminal_digests(),
                                   match_guard=self._match_guard(),
                                   draw_plans=self._draw_plans()):
                return super().preview(command)
        return super().preview(command)

    @_sport_scope
    def execute(self, request_json, *, journal=True):
        from beta_engine.application.calendar_tour_contracts import CalendarTourCommit

        self.settle_head_check()
        if self.native_fax_reference is not None:
            if not self.native_fax_reference.publication_enabled:
                self._require_executable_reference()
            self._require_reference_transition(CalendarTourCommit.model_validate(request_json).command)
        if journal:
            self._reject_unverified_draft_writes()
        self._ready_field_sets()
        if isinstance(request_json, dict) and request_json.get("schema_version") == "native_edition_draft_commit.v1":
            from beta_engine.experiment_gen2.edition_drafts import DraftCommit, execute

            self._drop_applied()
            with _STEP_LOCK:
                return execute(self, DraftCommit.model_validate_json(u_text(request_json)), journal=journal)
        from beta_engine.experiment_gen2.native_entry_portfolio import COMMAND_SCHEMAS

        command = request_json.get("command") if isinstance(request_json, dict) else None
        data = command.get("data") if isinstance(command, dict) else None
        if (journal and isinstance(command, dict) and command.get("action") == "resolve-live-entry"
                and self.state.week.ordinal == 60
                and (not isinstance(data, dict) or data.get("schema_version") not in COMMAND_SCHEMAS)):
            from beta_engine.experiment_gen2.finals_execution import confirming

            with _STEP_LOCK, confirming(self):
                try:
                    return super().execute(request_json, journal=True)
                finally:
                    self._absent_matches = ()
        # The checkpoint guard is required even with result reuse switched off.
        # Create evidence only after slot validation. It must survive through
        # _accept but never cross a command boundary, even during draft replay.
        # Share verified Draw plans across preparation, projection and Tour
        # validation. Terminal match bytes are streamed once for both the
        # tournament and awards, with bounded, exact nested mutation guards.
        action = command.get("action") if isinstance(command, dict) else None
        if isinstance(request_json, CalendarTourCommit):
            action = request_json.command.action
        # Week/Season publication and explicit confirmation also verify and
        # hash terminal results. Each Execute owns a fresh scope;
        # no match hash from Preview or another command is trusted here. The
        # opt-in terminal memo only answers for equal, freshly hashed content.
        inputs = (self._execute_inputs()
                  if action in ("next-slot", "next-match", "transition", "season-transition", "confirm-result")
                  else contextlib.nullcontext())
        with _STEP_LOCK, inputs:
            previous, self._slot_encoding = self._slot_encoding, None
            try:
                return super().execute(request_json, journal=journal)
            finally:
                current, self._slot_encoding = self._slot_encoding, previous
                if current is not None:
                    self._release_slot_encoding(current)

    @_sport_scope
    def apply_ahead(self, command):
        """Calculate the slot of the retained Preview, which its Execute would do first. Writes nothing."""
        cached, applied = self._preview_cache, self._applied
        if cached is None or cached[0] != self._preview_cache_key(command) or self._replay:
            return
        if applied is not None and applied.prepared is cached[1]:
            return  # the same Preview, opened once more
        self._drop_applied()
        preview, slot = cached[1]
        history = self._ready_field_sets()
        with _STEP_LOCK, self._execute_inputs(), self._step_scope():
            previous, self._slot_encoding = self._slot_encoding, None
            try:
                values, reads = next_preview.recorded(
                    self.store, lambda: self._apply_slot(command, preview, slot))
                if reads is not None:
                    finished = history.take_finished() if isinstance(history, CompactHistory) else ()
                    self._applied = next_preview.Applied.of(
                        cached[1], self.state, self.cp, values, reads, (self._slot_encoding, history, finished))
            finally:
                current, self._slot_encoding = self._slot_encoding, previous
                if self._applied is None:
                    self.cp_hash.keep(self.cp.events)
                    if current is not None:
                        self._release_slot_encoding(current)

    def _drop_applied(self):
        if self._applied is not None:
            self._applied = None
            self.cp_hash.keep(self.cp.events)  # it has gone on over the calculated slot

    def _take_applied(self, prepared):
        applied = self._applied
        try:
            if applied is None or not applied.fits(self, prepared):
                return None
            self._applied = None
        finally:
            self._drop_applied()
        self._slot_encoding = applied.encoding
        if isinstance(self._field_sets, CompactHistory) and self._field_sets is applied.history:
            self._field_sets.finished(applied.finished)
        return applied.values

    def _execute_inputs(self):
        return inspection_inputs(match_guard_budget=64 * 1024 * 1024,
                                 terminal_digests=self._terminal_digests(),
                                 match_guard=self._match_guard(),
                                 draw_plans=self._draw_plans())

    def _release_slot_encoding(self, encoding):
        # Keep a verified partial slot only while it owns the live tail.
        # A rejected Execute never installed its successor there.
        key = id(encoding.checkpoint_event)
        staged = self._digests.get(key)
        if staged is not None and staged[2] is not None:
            events = self.windows["cp.events"].objs
            if not events or events[-1] is not encoding.checkpoint_event:
                self._digests.pop(key)
        encoding.clear()
        if isinstance(self._field_sets, CompactHistory):
            # A failed check or journal never reached the event pass.
            self._field_sets.finished(())

    def _verify_slot_encoding(self, event):
        encoding = self._slot_encoding
        if encoding is None or encoding.checkpoint_event is not event:
            raise G2IntegrityError("Slot identity changed after checkpoint calculation")
        # Stage the normal ledger encoding early, while the journal is untouched.
        # The live window, closure and Save all use this exact digest and text.
        digest = self.digest_of(event)
        if not encoding.agrees(digest, self._digests[id(event)][2]):
            raise G2IntegrityError("Slot content changed after checkpoint calculation")

    def _apply_slot(self, command, preview, slot):
        from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

        self._slot_encoding = SlotEncoding(self, self.store.serial_encoding_stats, source=slot)
        reuse = self.reuse_result_bytes and command.action == "next-slot" and not slot.accepted
        # A complete direct encoding costs no more than one guard comparison.
        if getattr(self._native_writer, "model", None) is not None:
            reuse = False
        with active_match_workers(self) as playing:  # their results arrive finished
            observer = self._slot_encoding.capture if reuse and not playing else None
            fresh = command.action == "next-slot" and not slot.accepted and not playing
            with live_slot_results(self._field_sets, slot, fresh=fresh):
                return super()._apply_slot(command, preview, slot, observe_match=observer)

    def _preview_slot(self, command):
        self._require_executable_reference()
        from beta_engine.experiment_gen2.saved_draw import require_signed_draws

        self._require_entry()
        require_signed_draws(self)
        if self.closed_has("cmd:" + command.command_id):
            raise ValueError("Command ID collides with existing sporting history")
        preview, slot = super()._preview_slot(command)
        from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

        pilot = self.native_qmain
        if isinstance(pilot, EntryPortfolio) and any(
            pilot.finals_for(a.edition.edition_id) is not None for a in slot.authorities
        ) and not pilot.owns_shared_slot(slot):
            raise G2IntegrityError("Finals shared slot differs from its owned reservation and Draw")
        if command.action == "next-slot":
            with _idle_step() as idle:
                if idle:
                    match_workers.begin(self, slot)
        return preview, slot

    def _increment(self, tour, captured, command):
        change = {}
        checkpoints = captured.get("checkpoint", ())
        if checkpoints:
            change[CP_KEY] = {"model": checkpoints[-1]}
            if self._slot_encoding is not None:
                self._verify_slot_encoding(checkpoints[-1].events[-1])
        change[TOUR_KEY] = {"model": tour}
        if captured.get("lifecycle"):
            change[LIFECYCLE_KEY] = {"states": tuple(captured["lifecycle"])}
        if captured.get("health"):
            change[HEALTH_KEY] = {"states": tuple(captured["health"])}
        if command.action not in {"next-slot", "next-match"}:
            # _accept marks these values as seen. The journal can still refuse the
            # step, and its repetition must find the same change again.
            seen = captured["mirror"] = {}
            for name, value in self._mirror_memo.capture(self.mirror).items():
                if self._mirror_seen.get(name) is value:
                    continue  # the same rows as at the last capture: nothing to encode or compare
                text = u_text(value)
                if self.comp_texts.get(name) != text:
                    change[name] = {"text": text}
                seen[name] = value
        if checkpoints:
            held_weeks.verify_closing(self, checkpoints[-1], tour)
        return change

    def _accept(self, tour, captured, change):
        from beta_engine.domain.players.saved_week_state import (
            _parse_health_json, _parse_lifecycle_json,
        )

        week_before = self.cp.week.ordinal
        if CP_KEY in change:
            self.cp = change[CP_KEY]["model"]
            if self._field_sets is not None:
                # Earlier events were shared when they were decoded or accepted.
                self._field_sets.share(self.cp.events[-1])
        for name, value in change.items():
            if "text" in value:
                self.comp_texts[name] = value["text"]
                self.payload["content"][name] = json.loads(value["text"])
        self._mirror_seen.update(captured.get("mirror", {}))
        with self._timed("validate"), self._step_scope():
            tour = self._validate_tour(tour)
            self._validated = _tour_elements(tour)
        self.state = tour
        for state in captured.get("lifecycle", ()):
            parsed = _parse_lifecycle_json(state.model_dump_json())
            self.lifecycle[parsed.week.ordinal] = parsed
            self._draft_life.append(parsed)
        if captured.get("health"):
            parsed = [_parse_health_json(h.model_dump_json()) for h in captured["health"]]
            self.health = parsed[-1]
            self._draft_health.extend(parsed)
        self._sync_lists()
        if self.cp.week.ordinal != week_before:
            with self._timed("close"), self._step_scope():
                self._close_history()
            self._sync_lists()
        with self._step_scope():
            self.cp_fp = self.cp_fingerprint(self.cp)
            self.tour_fingerprint = self.tour_fingerprint_of(self.state)
        if self.state.checkpoint_fingerprint != self.cp_fp:
            raise G2IntegrityError("Tour does not bind the accepted checkpoint (K-21 split invariance broken)")
        self._prune_digests()
        if not self._replay and not self._replaying_draft:
            self.sink.deflate_ahead()

    def _sync_lists(self):
        """Window objects of every sequence after a step (lifecycle/Health: last weeks)."""
        self._set_window("cp.events", self.cp.events)
        for f in TOUR_SEQS:
            self._set_window(f"tour.{f}", getattr(self.state, f))
        life = tuple(self._saved_life) + tuple(self._draft_life)
        health = tuple(self._saved_health) + tuple(self._draft_health)
        self._set_window("lifecycle.states", life)
        self._set_window("health.states", health)

    def _set_window(self, seq_name, objs):
        window = self.windows[seq_name]
        # Next Match replaces the incomplete tail of cp.events. Keep its bytes
        # in the identity cache until _physical (Save/replay) or _close stages
        # them. _prune_digests releases replaced tails without deleting any
        # shared sink entry. Receipts and all other sequences stage normally.
        defer = None
        if seq_name == "cp.events" and self._slot_encoding is not None:
            event = self._slot_encoding.checkpoint_event
            if event is not None and event.remaining:
                defer = event
        window.objs, window.digests = list(objs), [self.digest_of(o, put=o is not defer) for o in objs]

    def _prune_scope(self):
        """L2 pruning plus the production memos that L2 leaves bounded but large.

        ``result_match_json`` keeps up to 4,096 encoded matches together with the
        match objects (and so their whole rally/stamina detail): at 1,040 players
        that is gigabytes of closed history. Entries survive only while some other
        object still references the match (CPython reference count: the memo
        tuple and the call argument are the only other holders). Also cap the
        retained canonical bytes of still-live matches; eviction only removes
        computed encodings, never sporting evidence or authenticated state."""
        import sys

        if self._schedule_reuse is not None:
            self._schedule_reuse.prune(getattr(self, "state", None), self.cp)
        super()._prune_scope()
        if self._persist is None:
            return
        memo = self._persist[0].get("result_match_json")
        if memo:
            for key in [k for k, (item, _) in memo.items() if sys.getrefcount(item) <= 3]:
                del memo[key]
            _trim_result_match_cache(memo)

    def _prune_digests(self):
        live = {}
        for obj in self._validated.values():
            live[id(obj)] = obj
        for window in self.windows.values():
            live.update((id(o), o) for o in window.objs)
        for root in (self.state.competition_root_tour, self.cp.competition_root):
            live[id(root)] = root
        self._digests = {k: v for k, v in self._digests.items() if live.get(k) is v[0]}

    # ================================================================ closing policy g2.l5.closing.v1
    def _close_history(self):
        from beta_engine.domain.tournaments.calendar_tour import (
            published_edition_results,
        )

        week = self.cp.week.ordinal
        state, cp = self.state, self.cp
        tournaments = {t.tournament_id: t for t in cp.tournaments}
        editions = state.editions
        n_ed = held_weeks.finished(editions, week)
        record = {"week": week}
        if n_ed:
            summary = self.summary
            entries = list(summary["ranking_results"])
            closed_results = []
            for authority in editions[:n_ed]:
                event = tournaments.get(authority.edition.edition_id)
                if event is None:
                    raise G2IntegrityError("A confirmed Edition has no played tournament in the window")
                results = published_edition_results(authority, event, self.clock)
                if results:
                    dumped = [r.model_dump(mode="json") for r in results]
                    closed_results.append(self.sink.put_blob(u_text({
                        "edition_id": authority.edition.edition_id, "calendar": self.clock.to_metadata(),
                        "results": dumped})))
                    entries.append({"edition_id": authority.edition.edition_id, "week": authority.edition.week.ordinal,
                                    "calendar": self.clock.to_metadata(), "results": dumped,
                                    "digest": digest_text(u_text(dumped)),
                                    "expires": max(self._expiry(r) for r in results)})
            summary["ranking_results"] = [e for e in entries if e["expires"] > week]
            subs = [s for authority in editions[:n_ed] for s in authority.submissions]
            if subs:
                closed_subs = self.closed["tour.submissions"]
                closed_subs.append(self.sink, [self.digest_of(s, put=True) for s in subs], [], start=closed_subs.base)
            if closed_results:
                seq = self.closed["tour.results"]
                seq.append(self.sink, closed_results, [], start=seq.base)
            self._close("tour.editions", editions[:n_ed], ["ed:" + a.edition.edition_id for a in editions[:n_ed]])
            record["editions"] = n_ed
        open_ids = {a.edition.edition_id for a in editions[n_ed:]}
        transitions = state.transitions
        k = len(transitions) - 1 if transitions else 0
        for i, t in enumerate(transitions):
            # Keep the W60 announcement in the window until the W61 Draw
            # has been taken up and all seven matches and confirmations finish.
            if t.target_week.ordinal + 1 == week and "fax_finals_announcement" in t.public_event:
                k = min(k, i)
                break
            if (self.native_fax_reference is not None and self.native_fax_reference.entry_enabled
                    and "fax_v03_season_announcement" in t.public_event):
                k = min(k, i)
                break
            if open_ids & set(t.public_event.get("announced_edition_ids", [])) and t.target_week.ordinal <= week:
                k = min(k, i)
                break
        if k > 0:
            self._close("tour.transitions", transitions[:k], [])
            self._close("tour.rankings", state.rankings[:k], [])
            record["transitions"] = k
        receipts = state.receipts
        last = max((i for i, r in enumerate(receipts)
                    if r.request["command"]["action"] in {"transition", "season-transition"}), default=0)
        if self.native_fax_reference is not None and self.native_fax_reference.entry_enabled:
            notice_ids = {t.command_id for t in transitions if "fax_v03_season_announcement" in t.public_event}
            last = min([last, *(i for i, receipt in enumerate(receipts) if receipt.command_id in notice_ids)])
        if last > 0:
            self._close("tour.receipts", receipts[:last], ["cmd:" + r.command_id for r in receipts[:last]])
            record["receipts"] = last
        self.state = state.model_copy(update={"editions": editions[n_ed:], "transitions": transitions[k:],
                                              "rankings": state.rankings[k:], "receipts": receipts[last:]})
        self._validated = _tour_elements(self.state)
        self._close_events(week, record)
        self._close_lists(record)
        self.closings.append(record)

    def _expiry(self, result):
        """First week ordinal at which ``result`` can no longer count (conservative)."""
        week = getattr(result, "first_publication_week", None) or getattr(result, "completed_week", None)
        if week is None:
            return 10 ** 9
        ordinal = getattr(week, "ordinal", None)
        if ordinal is None:
            ordinal = self.clock.ordinal(week.season_index, week.week)
        validity = getattr(result, "validity_weeks", None) or self.clock.weeks_per_year
        return ordinal + validity + 1

    def _close_events(self, week, record):
        events, held = self.cp.events, self.held
        rows = [held_weeks.row_of(event) for event in events]
        first_week = held_weeks.first_needed(self.state.editions, week)
        if held is None and held_weeks.wanted(self):
            held = held_weeks.HeldWeeks(self)
        tight = held is not None or closing_rule.is_tight(self.summary)
        start = held_weeks.first_kept(rows, first_week, tight=tight)
        if held is not None:
            closed = held_weeks.first_kept([*held.rows, *rows], first_week, tight=False)
            if start:
                digests = [self.digest_of(event, put=True) for event in events[:start]]
                self.cp_hash.extend(events[:start])
                held.hold(self, rows[:start], digests, [state for _, state in self.cp_hash.chain], decoded=True)
                window = self.windows["cp.events"]
                if window.digests[:start] != digests:
                    raise G2IntegrityError("cp.events: closing a non-prefix")
                window.objs, window.digests = window.objs[start:], window.digests[start:]
                self.cp = self.cp.model_copy(update={"events": events[start:]})
            if closed:
                held.close(self, closed)
                record["events"] = closed
            return
        if not start:
            return
        self.cp_hash.close(events, start)
        self._close("cp.events", events[:start], [key for row in rows[:start] for key in row.keys])
        archive_facts.learn_closed_events(self, _event_model, events[:start], map(self.digest_of, events[:start]))
        self.summary["closed_played"] = self.summary.get("closed_played", 0) + sum(row.played for row in rows[:start])
        self.cp = self.cp.model_copy(update={"events": events[start:]})
        record["events"] = start

    def _close_lists(self, record):
        # Migration and old revisions keep the original layout. Only a genuine
        # transition, after both full verifiers have succeeded, opts into K-27.
        if self._activate_k27 and self._draft_life:
            k27.close_history(self, record)
            return
        for seq_name, saved_attr, draft_attr in (("lifecycle.states", "_saved_life", "_draft_life"),
                                                 ("health.states", "_saved_health", "_draft_health")):
            saved, draft = tuple(getattr(self, saved_attr)), tuple(getattr(self, draft_attr))
            items = saved + draft
            if not LIFE_WINDOW or len(items) <= LIFE_WINDOW:
                continue
            cut = len(items) - LIFE_WINDOW
            self._close(seq_name, items[:cut], [])
            kept_saved = max(0, len(saved) - cut)
            setattr(self, saved_attr, items[cut:cut + kept_saved])
            setattr(self, draft_attr, list(items[cut + kept_saved:]))
            record[seq_name] = cut
        self.lifecycle = {s.week.ordinal: s for s in (*self._saved_life, *self._draft_life)}

    def _close(self, seq_name, objs, keys):
        window = self.windows[seq_name]
        digests = [self.digest_of(o, put=True) for o in objs]
        if window.digests[:len(digests)] != digests or any(a is not b for a, b in zip(window.objs, objs)):
            raise G2IntegrityError(f"{seq_name}: closing a non-prefix")
        segment = self.closed[seq_name].append(self.sink, digests, keys, start=window.base)
        window.acc = acc_fold(window.acc, digests)
        window.base += len(digests)
        window.objs, window.digests = window.objs[len(objs):], window.digests[len(objs):]
        self.summary.setdefault("_index", []).extend(
            (k.split(":", 1)[0], k.split(":", 1)[1], segment, i) for i, k in enumerate(keys))

    # ================================================================ journal / Save
    def _journal(self, request, change):
        digests = {name: sha(value["text"]) if "text" in value else name for name, value in sorted(change.items())}
        body = u_text({"request": request, "components": sorted(digests)})
        seq = len(self.pending) + 1
        link = draft_link_of(self.run_id, self.pointer_id, self.head_root, self.draft_link, seq, sha(body))
        db = self.store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            if self._finals_execution is not None:
                self._finals_execution.require_same()
            if tuple(self.store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen")
            try:
                db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)",
                           (self.pointer_id, seq, self.head_root, self.draft_link, link, body.encode()))
            except Exception as exc:
                if "UNIQUE" in str(exc):
                    raise G2ConflictError("Another Working Draft is open on this Branch; Save or recover it first") from exc
                raise
            _fault("draft_before_commit")
            self._durable = True
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
                self._durable = False
            else:
                # SQLite undid a failed COMMIT itself, or the COMMIT did succeed. The row tells.
                with contextlib.suppress(sqlite3.Error):
                    self._durable = db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? AND link=?",
                                               (self.pointer_id, link)).fetchone() is not None
            raise
        self.draft_link = link

    def _recover_draft(self):
        rows = self.store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM l5_drafts WHERE branch_id=? ORDER BY seq",
            (self.pointer_id,)).fetchall()
        if not rows:
            return None
        parent, expected = GENESIS, []
        for seq, base_root, parent_link, link, body in rows:
            body = body.decode() if isinstance(body, bytes) else body
            if (seq != len(expected) + 1 or base_root != self.head_root or parent_link != parent
                    or draft_link_of(self.run_id, self.pointer_id, base_root, parent, seq, sha(body)) != link):
                return {"status": "rejected", "reason": "draft journal does not authenticate against HEAD",
                        "entries": len(rows)}
            expected.append(json.loads(body))
            parent = link
        from beta_engine.experiment_gen2 import native_finals_admission

        requests = [item["request"] for item in expected]
        failure = self._repeat_draft(requests)
        if failure is not None and any(map(native_finals_admission.is_admission, requests)):
            # The draft may hold a Finals admission confirmed before retired players were
            # passed over. Its confirmation proves whether the earlier rule made it.
            self.earlier_finals_rule = True
            try:
                if self._repeat_draft(requests) is None:
                    failure = None
            finally:
                self.earlier_finals_rule = False
        if failure is not None:
            return {"status": "rejected", "reason": f"replay failed: {failure}", "entries": len(rows)}
        self.draft_link = parent
        return {"status": "recovered", "entries": len(rows)}

    def _repeat_draft(self, requests):
        """Execute the journaled requests again; on a failure return its text and keep only the Saved HEAD."""
        self._replaying_draft = True
        try:
            for request in requests:
                try:
                    self.execute(request, journal=False)
                except Exception as exc:  # noqa: BLE001 - recovery reports, never trusts
                    self._load_head(semantic=self._semantic)
                    return str(exc)  # the exception refers to frames which refer to this runtime
            return None
        finally:
            self._replaying_draft = False

    _replay = False
    _replaying_draft = False  # only while re-executing the authenticated Working Draft
    stored_head = False  # whether this runtime was loaded from a Saved revision
    held = None  # weeks of the stored window that are not decoded, see held_weeks.py
    may_hold_weeks = False  # only the Admin and the public pages ask for it, never a verification
    replayed_admission = None  # see native_finals_admission.replayed
    earlier_finals_rule = False  # only while _recover_draft repeats an unsaved admission
    _absent_matches = ()
    _write_ok = True  # open() computes it under the K-20 write gate; migration/replay never pass open()

    def _put_summary(self):
        closed = {**self.closed, "cp.events": held_weeks.stored_events(self)}
        return self.sink.put_blob(u_text({
            **self.summary, "kind": "g2.l5.summary.v1", "closing_policy": closing_rule.policy_of(self.summary),
            "cp_hash": self.cp_hash.to_json() if self.held is None else self.held.hash_json(self.cp_hash),
            "closed": {name: seq.to_json() for name, seq in closed.items()}}))

    def _save_parts(self):
        """Component manifests, summary and step blobs of the revision Save would write."""
        with self._step_scope():
            tour_manifest = self.tour_manifest(self.state, physical=True)
            cp_manifest = self.cp_manifest(self.cp, physical=True)
        life_manifest = self.list_manifest("lifecycle.states", self.windows["lifecycle.states"].objs)
        health_manifest = self.list_manifest("health.states", self.windows["health.states"].objs)
        components = dict(self.manifest_digests)
        for name, manifest in ((TOUR_KEY, tour_manifest), (CP_KEY, cp_manifest),
                               (LIFECYCLE_KEY, life_manifest), (HEALTH_KEY, health_manifest)):
            text = u_text(manifest)
            components[name] = self.sink.put_blob(text)
        if digest_text(u_text(self._logical(tour_manifest))) != self.tour_fingerprint:
            raise G2IntegrityError("Saved Tour manifest does not reproduce the Tour fingerprint")
        for name, text in self.comp_texts.items():
            components[name] = self.sink.put_blob(text)
        index_rows = self.summary.pop("_index", [])
        summary_digest = self._put_summary()
        steps = [self.sink.put_blob(u_text(request)) for request, _ in self.pending]
        return components, summary_digest, steps, index_rows

    def save(self, revision_id, *, kind="calendar_tour_authority"):
        if self.native_fax_reference is not None and kind != "calendar_tour_authority":
            self._require_executable_reference()
        self._reject_unverified_draft_writes()
        self._drop_applied()
        if not self.pending:
            raise ValueError("Nothing to Save")
        if self._replay:
            raise G2ConflictError("A replay audit runtime cannot Save")
        if WRITE_GATE and not self._write_ok:
            # K-20/K-26: no Save on top of a HEAD that no replay audit has reached.
            raise G2ConflictError("Base revision is not audited (K-20 write gate); run the replay audit first")
        self.settle_head_check(wait=True)
        store, db = self.store, self.store.db
        started = time.perf_counter()
        # Both history layouts stage blobs and index rows before COMMIT.
        # Keep their references even if preparation or BEGIN itself fails.
        staged_blobs = self.sink.pending
        staged_index = self.summary.get("_index")
        began = False
        try:
            with active_writer(self._native_writer):
                components, summary_digest, steps, index_rows = self._save_parts()
            db.execute("BEGIN IMMEDIATE")
            began = True
            store.assert_same_file()
            if tuple(store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen and review again")
            tail = db.execute(
                "SELECT seq, base_root, link FROM l5_drafts WHERE branch_id=? ORDER BY seq DESC LIMIT 1",
                (self.pointer_id,),
            ).fetchone()
            if tail != (len(self.pending), self.head_root, self.draft_link):
                raise G2ConflictError("Working Draft journal changed; reopen and review again")
            if isinstance(self, FaxW1PilotRuntime):
                self._require_exact_pilot_journal()
            self.sink.flush()
            store.index_put(index_rows)
            _fault("save_after_entries")
            header = {"format": HEADER_L5, "run_id": self.run_id, "revision_id": revision_id,
                      "branch_id": self.pointer_id, "sporting_branch_id": self.branch_id,
                      "sequence": self.header["sequence"] + 1 if self.header["branch_id"] == self.pointer_id else 1,
                      "parent_revision_id": self.head_id, "parent_root": self.head_root, "kind": kind,
                      "payload_schema_version": self.header["payload_schema_version"],
                      "change_summary": {"kind": kind, "summary": TOUR_SUMMARY,
                                         "tour_fingerprint": self.tour_fingerprint},
                      "top": dict(self.header["top"]), "components": components, "summary": summary_digest,
                      "steps": steps, "tour_fingerprint": self.tour_fingerprint,
                      "checkpoint_fingerprint": self.cp_fp}
            root = store.put_revision(header)
            _fault("save_after_revision")
            store.move_branch(self.run_id, self.pointer_id, revision_id, root, expected=(self.head_id, self.head_root))
            db.execute("DELETE FROM l5_drafts WHERE branch_id=?", (self.pointer_id,))
            store.read_header(self.run_id, revision_id, root)
            _fault("save_before_commit")
            store.assert_same_file()
            db.execute("COMMIT")
        except BaseException:
            self.sink.pending = staged_blobs
            if staged_index is not None:
                self.summary["_index"] = staged_index
            if began and db.in_transaction:
                db.execute("ROLLBACK")
            raise
        self.timers["save"] = self.timers.get("save", 0.0) + time.perf_counter() - started
        previous = self.head_root, self.header
        with self._adopting(durable=True):
            self._after_save(revision_id, root, header, components)
        verified_heads.saved(self, *previous)
        if WRITE_GATE:
            # Written by THIS process on an audited (or own) base: trusted for later opens in
            # this process only. Process memory, not the store file, so a file writer cannot
            # forge it; a new process must replay these revisions (K-26 anchor) again.
            _SESSION_VERIFIED.add((store.path, self.run_id, self.pointer_id, revision_id, root))
        finals_ahead.after_save(self)
        if store.dense is not None:
            store.dense.replace(store)
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"],
                "change_summary": header["change_summary"]}

    def replay_check(self, header, root):
        """K-20 (L5): the re-executed steps must rebuild exactly the stored revision."""
        components, summary_digest, steps, _ = self._save_parts()
        problems = [name for name in sorted(set(components) | set(header["components"]))
                    if components.get(name) != header["components"].get(name)]
        if summary_digest != header["summary"]:
            problems.append("summary")
        if steps != header["steps"]:
            problems.append("steps")
        if (self.tour_fingerprint, self.cp_fp) != (header["tour_fingerprint"], header["checkpoint_fingerprint"]):
            problems.append("fingerprints")
        if problems:
            raise G2IntegrityError(f"Replay of {header['revision_id']} differs: {', '.join(problems)}")
        self.sink.pending = {}  # identical content-addressed blobs are already stored
        self._after_save(header["revision_id"], root, header, components)

    def _after_save(self, revision_id, root, header, components):
        self.manifest_digests = components
        self.head_id, self.head_root, self.header = revision_id, root, header
        self.saved, self.signed = self.cp, self.state
        # The payload copies grow by the new states only (they were re-dumped in full on every Save).
        for key, saved, draft in ((LIFECYCLE_KEY, "_saved_life", "_draft_life"),
                                  (HEALTH_KEY, "_saved_health", "_draft_health")):
            prior, new = tuple(getattr(self, saved)), tuple(getattr(self, draft))
            states = self.payload["content"][key]["states"]
            if len(states) != len(prior):
                states = [s.model_dump(mode="json") for s in prior]
            setattr(self, saved, prior + new)
            self.payload["content"][key] = {"fingerprint": components[key],
                                            "states": [*states, *(s.model_dump(mode="json") for s in new)]}
        self._draft_life, self._draft_health = [], []
        self.pending, self.draft_link = [], GENESIS

    # ================================================================ fork / restore
    @contextlib.contextmanager
    def _clean_branch_write(self, *, checked_version=None):
        """Recheck the source under the same writer lock as publication.

        An Execute in a different process can add an unsaved journal without
        moving the Saved HEAD. Never strand that journal under a new root.
        """
        if self._replay:
            raise G2ConflictError("A replay audit runtime cannot edit a Branch")
        store, db = self.store, self.store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            self._check_head()
            if db.execute("SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (self.pointer_id,)).fetchone():
                raise G2ConflictError("Another Working Draft is open on this Branch")
            if checked_version is not None and db.execute("PRAGMA data_version").fetchone() != checked_version:
                raise G2ConflictError("Saved history changed during Restore verification")
            store.read_header(self.run_id, self.head_id, self.head_root)
            yield
            store.assert_same_file()
            db.execute("COMMIT")
        except BaseException:
            db.rollback()
            raise

    def fork(self, new_pointer_id, revision_id, *, display_name=None, target_saved=None,
             reviewed_version=None, managed_receipt=None):
        """Create a new pointer on the clean HEAD or an exact authenticated ancestor."""
        self._require_executable_reference()
        self._reject_unverified_draft_writes()
        if self.pending:
            raise ValueError("Fork requires a clean Working Draft")
        self.settle_head_check(wait=True)
        self._check_head()
        store, db = self.store, self.store.db
        source_id, source_root = (self.head_id, self.head_root)
        source = self.header
        verified = None
        if target_saved is not None:
            current_version = db.execute("PRAGMA data_version").fetchone()[0]
            if reviewed_version != current_version:
                raise G2ConflictError("Saved history changed since Fork review")
            selected = next(((rid, root, h) for rid, root, h in store.authenticated_lineage(
                self.run_id, self.pointer_id, expected_head=(self.head_id, self.head_root),
            ) if (rid, root) == target_saved), None)
            if selected is None:
                raise G2ConflictError("Fork target is not an authenticated Saved ancestor")
            source_id, source_root, source = selected
            if (source_id, source_root) != (self.head_id, self.head_root):
                verified = self._verify_ancestor((source_id, source_root), semantic=True)
        if source_id == self.head_id:
            held_weeks.verify(self)

        owner = source["branch_id"]
        change = {"forked_from_pointer": owner, "forked_from_revision_id": source_id,
                  "display_name": display_name or new_pointer_id}
        if managed_receipt is not None:
            change["managed_fork_receipt"] = managed_receipt
        header = {**source, "revision_id": revision_id, "branch_id": new_pointer_id, "sequence": 1,
                  "parent_revision_id": source_id, "parent_root": source_root, "kind": "g2_ledger_fork",
                  "steps": [], "fork": {"sporting_branch_id": self.branch_id, "source_pointer": owner},
                  "change_summary": change}
        with self._clean_branch_write(checked_version=None if reviewed_version is None else (reviewed_version,)):
            if db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (new_pointer_id,)).fetchone():
                raise ValueError("Branch pointer already exists")
            if target_saved is not None:
                store.read_header(self.run_id, source_id, source_root)
            if managed_receipt is not None:
                from beta_engine.domain.run_branches import normalize_branch_display_name
                from beta_engine.domain.run_containers import INITIAL_BRANCH_DISPLAY_NAME

                names = {INITIAL_BRANCH_DISPLAY_NAME}
                for rid, branch, revision_root in db.execute(
                    "SELECT r.revision_id,r.branch_id,r.root FROM l5_revisions r "
                    "JOIN l5_branches b ON b.branch_id=r.branch_id WHERE r.sequence=1"
                ):
                    if branch != self.branch_id:
                        origin = store.read_header(self.run_id, rid, revision_root)
                        if origin["kind"] == COMPACT_SNAPSHOT_BASE:
                            continue
                        avail_name = normalize_branch_display_name(origin["change_summary"]["display_name"])
                        names.add(avail_name)
                if change["display_name"] in names:
                    raise G2ConflictError("That exact Branch name is already in use")
            root = store.put_revision(header)
            store.move_branch(self.run_id, new_pointer_id, revision_id, root)
            store.read_header(self.run_id, revision_id, root)
        if managed_receipt is not None:
            strict_events.offer(strict_events.career_of(store, self.run_id), verified)
        return {"pointer": new_pointer_id, "revision_id": revision_id, "root": root}

    def ancestors(self):
        """Authenticated newest-first reachable revisions, including shared fork ancestry."""
        return [(rid, root) for rid, root, _ in self.store.authenticated_lineage(
            self.run_id, self.pointer_id, expected_head=(self.head_id, self.head_root))]

    def _verify_ancestor(self, found, *, semantic):
        """Fully verify on a disposable reader before taking the writer lock.

        Returns the checkpoint events it decoded, by digest, for a Restore that
        loads the same content next (``verified_heads``), else None.
        """
        with history_readers(self, found), historical_reader(
            self, self.branch_id, self.pointer_id, found, semantic=semantic,
            decoded=strict_events.events_of(self),
        ) as probe:
            held_weeks.verify(probe)
            if "k27" in probe.summary:
                k27.audit_history(probe)
            if verified_heads.mode() not in ("process", "background", "stored"):
                return None
            window = probe.windows["cp.events"]
            return dict(zip(window.digests, window.objs, strict=True)), probe._field_sets

    def restore(self, target_revision_id, revision_id, *, previous_viewer_branch_id=None,
                restored_viewer_branch_id=None, semantic=True, expected_data_version=None):
        """Restore ANY Saved ancestor: its header carries its complete window and closed summary."""
        self._require_executable_reference()
        self._reject_unverified_draft_writes()
        if self.pending:
            raise ValueError("Restore requires a clean Working Draft")
        self.settle_head_check(wait=True)
        self._check_head()
        checked_version = self.store.db.execute("PRAGMA data_version").fetchone()
        if expected_data_version is not None and checked_version != (expected_data_version,):
            raise G2ConflictError("Saved history changed since Restore review")
        found = next(((rid, root) for rid, root in self.ancestors() if rid == target_revision_id), None)
        if found is None:
            raise ValueError("Restore target is not an authenticated ancestor of this Branch HEAD")
        target = self.store.read_header(self.run_id, *found)
        decoded = self._verify_ancestor(found, semantic=semantic)
        store = self.store
        header = {**target, "revision_id": revision_id, "branch_id": self.pointer_id,
                  "sequence": self.header["sequence"] + 1, "parent_revision_id": self.head_id,
                  "parent_root": self.head_root, "kind": "branch_restore_saved_revision", "steps": [],
                  "change_summary": {"previous_head_revision_id": self.head_id,
                                     "target_saved_revision_id": target_revision_id}}
        header.pop("fork", None)
        with self._clean_branch_write(checked_version=checked_version):
            root = store.put_revision(header)
            store.move_branch(self.run_id, self.pointer_id, revision_id, root, expected=(self.head_id, self.head_root))
            store.read_header(self.run_id, revision_id, root)
        # The committed content is read and proven again, see strict_events.py.
        self.decoded_before = decoded
        try:
            self._load_head(semantic=semantic)
        finally:
            self.decoded_before = None
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"]}

    # ================================================================ history (lazy, bounded)
    def history_at(self, ordinal):
        """Return the authenticated Lifecycle and Health pair for a Run week."""
        if not self.k27_enabled:
            raise G2Unsupported("K-27 history reads require G2_K27=1")
        return k27.history_at(self, ordinal)

    def _segment_element(self, seq_name, key):
        return history_lookup.locate(self, seq_name, key)

    def history_receipt(self, command_id):
        return L5Runtime.history_receipt_row(self, command_id)[1]

    def history_receipt_row(self, command_id):
        from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

        return history_lookup.receipt_row(self, command_id, CalendarTourReceipt)

    def has_history_receipt(self, command_id):
        """Membership among the authenticated closed keys, without decoding the receipt."""
        likely = {segment for segment, _ in self.store.index_get("cmd", command_id)}
        return self.closed["tour.receipts"].contains(self.sink, "cmd:" + command_id, likely=likely)

    def history_edition(self, edition_id):
        from beta_engine.domain.tournaments.calendar_tour import (
            CalendarEditionAuthority,
        )

        for a in self.state.editions:
            if a.edition.edition_id == edition_id:
                return a
        segment = self._segment_element("tour.editions", "ed:" + edition_id)
        if segment is None:
            return None
        for digest in segment["elements"]:
            authority = CalendarEditionAuthority.model_validate_json(history_lookup.read(self.sink, digest))
            if authority.edition.edition_id == edition_id:
                return authority
        return None

    def iter_history_editions(self, edition_ids):
        """Read a set of exact Edition authorities with one bounded archive traversal."""
        from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority

        return history_lookup.iter_editions(self, edition_ids, CalendarEditionAuthority)

    def iter_history_receipts(self, command_ids):
        """Read exact signed receipts from one authenticated prefix traversal."""
        from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

        return history_lookup.iter_receipts(self, command_ids, CalendarTourReceipt)

    def ranking_at(self, ordinal):
        """Official ranking published for a week ordinal (window or closed segments)."""
        return self.rankings_at((ordinal,)).get(ordinal)

    def rankings_at(self, ordinals, *, identity_only=False):
        """Authenticate a single archive prefix for a bounded set of exact publications.

        Consume the same closed blobs and owner checks as individual ordered
        lookups up to the latest requested match. Keep only the requested
        snapshots, and no cache across calls, Saved roots or Working Drafts.
        ``identity_only`` reduces each requested snapshot, after its complete
        checks, to its ``week`` and ``fingerprint``: one season of publications
        takes about 300 MiB. A text that this open store has validated before
        (see archive_facts.py) is then not decoded again, and never where it is
        not one of the requested publications.
        """
        from beta_engine.domain.rankings.calendar_official import (
            CalendarOfficialRankingSnapshot,
            CalendarRankingWeek,
        )

        model, facts = CalendarOfficialRankingSnapshot, archive_facts.archive_facts(self)
        pending = set(ordinals)
        resolved = {}

        def publish(ordinal, snapshot):
            if ordinal in pending:
                resolved[ordinal] = (SimpleNamespace(week=snapshot.week, fingerprint=snapshot.fingerprint)
                                     if identity_only else snapshot)
                pending.remove(ordinal)

        def ordinal_of(snapshot):
            return self.clock.ordinal(snapshot.week.season_index, snapshot.week.week)

        if not pending:
            return resolved
        for snapshot in self.state.rankings:
            publish(ordinal_of(snapshot), snapshot)
            if not pending:
                return resolved
        for digest in self.closed["tour.rankings"].element_digests(self.sink):
            known = facts.ranking(self, model, digest) if facts is not None else None
            if known is not None and (identity_only or known.ordinal not in pending):
                facts.prove_row(self.store, digest)
                publish(known.ordinal, SimpleNamespace(
                    week=CalendarRankingWeek(season_index=known.week[0], week=known.week[1]),
                    fingerprint=known.fingerprint))
            else:
                snapshot = model.model_validate_json(history_lookup.read(self.sink, digest))
                history_lookup.owned(self, snapshot)
                if facts is not None:
                    facts.learn_ranking(self, model, digest, ordinal_of(snapshot), snapshot)
                publish(ordinal_of(snapshot), snapshot)
            if not pending:
                break
        return resolved

    @_sport_scope
    def match_detail(self, match_id):
        match = history_lookup.window_match(self, match_id)
        return match if match is not None else history_lookup.closed_match(self, match_id, _event_model)

    @_sport_scope
    def match_details(self, match_ids, *, saved_revision=None, named_only=False):
        """Read an ordered batch; historical callers must authorize the lineage first."""
        return history_lookup.match_batch(
            self, match_ids, _event_model, saved_revision=saved_revision, named_only=named_only)

    @_sport_scope
    def grouped_match_details(self, match_ids, *, named_only=False):
        """Private, one-position Finals read; only the opt-in archive facts outlive it."""
        return history_lookup.grouped_matches(self, match_ids, _event_model, named_only=named_only)

    # ================================================================ misc
    def events_total(self):
        return self.windows["cp.events"].count

    def receipts_total(self):
        return self.windows["tour.receipts"].count

    def tour_view(self):
        return {"saved_head_revision_id": self.head_id, "checkpoint_fingerprint": self.cp_fp,
                "tour_fingerprint": self.tour_fingerprint, "draft_version": self.draft_version,
                "week": self.cp.week.model_dump(mode="json")}

    def evict_detail(self, *, partial=False):
        return 0

    def close(self):
        self._end_head_check()
        if self.kept_reader is not None or self.shown_facts is not None:
            from beta_engine.experiment_gen2 import saved_reader

            saved_reader.drop(self)
        self.sink.ahead.clear()
        super().close()
        self._preview_cache = self._prepared_transition = self._applied = None
        # They refer back to this runtime. Without them it goes when its owner drops
        # it, and the collection before the next load does not walk its history.
        self.cp_hash = self.receipt_ids = None
        self._digests = {}
        self._ranking_results = {}
        self.public_admissions = {}  # command -> (portfolio, row digest, public part)
        self.shown_applications = self._schedule_reuse = None


# ==================================================================== K-23 validators

def l5_validate_state(self, runtime):
    """Production ``CalendarTourState.validate_state`` over the window (K-23).

    Identical checks on window elements. Checks that span the closed boundary:
    * ranking/transition lineage of the first window pair was validated when it
      was appended (closed elements are immutable and authenticated);
    * counts use the closed bases; the initial empty ranking and the first
      policy date use facts of the closed summary;
    * identities against closed Editions/receipts: ``_check_new_identities``.
    """
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.tournaments.calendar_tour import ranking_week

    if not self.rankings or not self.policies:
        raise ValueError("Native Tour lacks initial policy/ranking authority")

    def basis(c):
        return (c.weeks_per_year, c.season_start_year_week, c.start_year)

    if any(basis(p.effective_week.calendar) != basis(self.week.calendar)
           or p.effective_week.calendar.season_count > self.week.calendar.season_count for p in self.policies):
        raise ValueError("Policy has a foreign Run calendar")
    ids = [e.edition.edition_id for e in self.editions]
    if any((a.ranking_authority.run_id, a.ranking_authority.branch_id) != (self.run_id, self.branch_id)
           for a in self.editions if a.ranking_authority):
        raise ValueError("Edition ranking binding has a foreign Run/Branch")
    if any((a.finals_draw_evidence.selection.run_id, a.finals_draw_evidence.selection.branch_id) != (self.run_id, self.branch_id)
           for a in self.editions if a.finals_draw_evidence):
        raise ValueError("Finals Draw has a foreign Run/Branch")
    if any(s.submission_week.ordinal > self.week.ordinal for a in self.editions for s in a.submissions):
        raise ValueError("Tour authority contains a future application")
    commands = [r.command_id for r in self.receipts]
    if len(ids) != len(set(ids)) or len(commands) != len(set(commands)):
        raise ValueError("Duplicate Edition or command identity")
    accepted = set()
    for authority in self.editions:
        if authority.field:
            for pid in authority.field.direct_main_player_ids:
                key = (authority.edition.week.ordinal, pid)
                if key in accepted and authority.edition.schema_version.endswith(".v1"):
                    raise ValueError("Week Tournament Lock conflict in approved native fields")
                if authority.edition.schema_version.endswith(".v1"):
                    accepted.add(key)
    facts = runtime.summary["facts"]
    ordinals = [p.effective_week.ordinal for p in self.policies]
    if ordinals != sorted(set(ordinals)) or ordinals[0] > facts["initial_ranking_ordinal"]:
        raise ValueError("Policy effective dates are not canonical")
    closed_r, closed_t = runtime.windows["tour.rankings"].base, runtime.windows["tour.transitions"].base
    if closed_r + len(self.rankings) != closed_t + len(self.transitions) + 1 or closed_r != closed_t:
        raise ValueError("Each Week Transition must own exactly one Official ranking")
    for i, snapshot in enumerate(self.rankings):
        snapshot_clock = RunCalendar.from_metadata(snapshot.run_calendar)
        if ((snapshot.run_id, snapshot.branch_id) != (self.run_id, self.branch_id)
                or basis(snapshot_clock) != basis(self.week.calendar)
                or snapshot_clock.season_count > self.week.calendar.season_count):
            raise ValueError("Foreign Official ranking")
        if i and (snapshot.previous_fingerprint != self.rankings[i - 1].fingerprint
                  or self.transitions[i - 1].ranking_fingerprint != snapshot.fingerprint
                  or ranking_week(self.transitions[i - 1].target_week) != snapshot.week):
            raise ValueError("Official ranking lineage mismatch")
        if i:
            transition = self.transitions[i - 1]
            previous = self.rankings[i - 1].week
            if (ranking_week(transition.completed_week) != previous
                    or transition.target_week.ordinal != transition.completed_week.ordinal + 1
                    or basis(transition.completed_week.calendar) != basis(self.week.calendar)
                    or transition.completed_week.calendar != transition.target_week.calendar):
                raise ValueError("Week/Season Transition chronology differs from Official history")
            crosses = (transition.completed_week.week == transition.completed_week.calendar.weeks_per_year
                       and transition.target_week.week == 1
                       and transition.target_week.season_index == transition.completed_week.season_index + 1)
            if crosses and self.schema_version == "calendar_tour_authority.v1":
                raise ValueError("Historical Tour v1 cannot gain a Season Transition")
            if not crosses and transition.completed_week.season_index != transition.target_week.season_index:
                raise ValueError("Official Tour cannot skip a season")
            if transition.public_event.get("kind") != (
                    "season_transition_completed" if crosses else "week_transition_completed"):
                raise ValueError("Native transition kind disagrees with Run calendar")
    if self.schema_version == "calendar_tour_authority.v2":
        raise G2Unsupported("Tour v2 under L5")
    if closed_r == 0:
        self._validate_initial_ranking()
    if self.rankings[-1].week != ranking_week(self.week):
        raise ValueError("Official ranking and global native clock differ")
    return self


def l5_unchanged_root(self, runtime):
    """``unchanged_competition_root`` with the root prefix bound by migration facts (K-23)."""
    root = self.competition_root_tour
    facts = runtime.summary["facts"]
    if ((self.run_id, self.branch_id) != (root.run_id, root.branch_id) or self.week.ordinal < root.week.ordinal
            or self.policies != root.policies):
        raise ValueError("Native competition cannot rewrite its historical Tour root")
    for f in ("receipts", "transitions", "rankings"):
        base, need = runtime.windows[f"tour.{f}"].base, len(getattr(root, f))
        if base < need:
            if getattr(self, f)[:need - base] != getattr(root, f)[base:]:
                raise ValueError("Native competition cannot rewrite its historical Tour root")
        elif not facts["root_prefix_verified"]:
            raise ValueError("Native competition root prefix is not verified")
    base = runtime.windows["tour.receipts"].base
    need = len(root.receipts)
    if need >= base and need - base < len(self.receipts):
        first = self.receipts[need - base].request.get("command")
        actual = first.get("expected_saved_head") if isinstance(first, dict) else None
        if actual != self.competition_root_saved_head:
            # A native first command may follow a verified administrative
            # prefix, including Restore to the actual unopened sporting root.
            # Physical history is not removed and still has to replay exactly.
            if actual is None or "native_creation" not in facts:
                raise ValueError("Native competition lacks its actual Saved root")
            from beta_engine.experiment_gen2.edition_drafts import transparent_sporting_root

            if not transparent_sporting_root(runtime, actual_root=self.competition_root_saved_head,
                                             first_saved_head=actual):
                raise ValueError("Native competition lacks its actual Saved root")
    return self


# ==================================================================== migration L4 -> L5

def migrate_from_l2(l2_path, l5_path, *, run_id="run", branch_id="branch", semantic=True, saved_draw_events=()):
    """Start an L5 store at the HEAD of an L2/L3/L4 store (the migration boundary).

    The source HEAD is opened with the complete production verification
    (``semantic``), its whole-history facts are recorded, every element is
    written as a content-addressed blob, and the closing policy is applied once.
    HEAD's fingerprints are re-bound to K-21 (``checkpoint_fingerprint`` of the
    Tour); the history before the boundary keeps its production fingerprints.
    """
    from beta_engine.experiment_gen2.l2 import L2Store

    if os.environ.get("G2_EVICT") == "1":
        raise G2Unsupported("Migration needs the complete events (unset G2_EVICT)")
    if saved_draw_events and not semantic:
        raise G2Unsupported("Saved Draw migration requires semantic verification")
    with contextlib.ExitStack() as stack:
        source_store = stack.enter_context(contextlib.closing(L2Store(l2_path)))
        # recover=False intentionally does not populate src.pending. Bind the
        # physical journal check and all L2 reads to one SQLite snapshot.
        source_store.db.execute("BEGIN")
        stack.callback(source_store.db.rollback)
        if source_store.db.execute(
            "SELECT 1 FROM g2_drafts WHERE run_id=? AND branch_id=? LIMIT 1", (run_id, branch_id),
        ).fetchone():
            raise G2Unsupported("Migrate a clean Saved HEAD only")
        src = L2Runtime.open(source_store, run_id, branch_id, semantic=semantic, recover=False)
        stack.callback(src.close)
        draw_plans = None
        if saved_draw_events:
            from beta_engine.experiment_gen2 import saved_draw

            draw_plans = saved_draw.capture_migration_plans(src, saved_draw_events)
        store = stack.enter_context(contextlib.closing(L5Store(l5_path, create=True, run_id=run_id)))
        # Retain Run numbering across the migration boundary.
        count = source_store.db.execute("SELECT count(*) FROM g2_revisions").fetchone()[0]
        store.set_revision_offset(count - 1)
        rt = stack.enter_context(contextlib.closing(L5Runtime(store, run_id, branch_id)))
        return _materialize_migration(src, rt, run_id, branch_id, semantic, draw_plans)


def _materialize_migration(src, rt, run_id, branch_id, semantic, draw_plans):
    state = src.state
    root = state.competition_root_tour
    facts = {"initial_ranking_ordinal": src.clock.ordinal(state.rankings[0].week.season_index,
                                                          state.rankings[0].week.week),
             "root_prefix_verified": bool(semantic), "migrated_from": {"revision_id": src.head_id,
                                                                    "root": src.head_root, "format": "g2.l2"},
             "root_counts": {f: len(getattr(root, f)) for f in ("receipts", "transitions", "rankings")}}
    if draw_plans is not None:
        from beta_engine.experiment_gen2 import saved_draw

        facts[saved_draw.KEY] = draw_plans
    return write_initial_root(src, rt, run_id, branch_id, facts, kind="g2_l5_migration",
                              change={"migrated_from": facts["migrated_from"]},
                              payload_schema=src.header["payload_schema_version"])



class FaxW1PilotRuntime(L5Runtime):
    """Explicit local W1 pilot only; never used by the normal product loader."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(store, run_id, branch_id, expected_head)

    def _bind_opening(self, frame):
        from beta_engine.application.fax_opening_draw import DRAWS
        from beta_engine.application.fax_opening_history import CALENDAR
        from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
        from beta_engine.domain.saved_run_package_component import load_saved_run_package_state

        rid, root, header = frame
        self._fax_review_heads = ()
        self._decode(rid, root, header, expected_head=(rid, root))
        packages = load_saved_run_package_state(self.payload, run_id=self.run_id, branch_id=self.branch_id)
        if packages is None or packages.fingerprint != self.cp.competition_root.package_fingerprint:
            raise G2IntegrityError("W1 pilot does not reproduce its signed Package")
        (draw,) = [row for row in packages.package_versions if row.package_id == DRAWS]
        plan = opening_plan_for(packages, CALENDAR)
        if not plan or len(plan["edition_ids"]) != 2 or len(set(plan["edition_ids"])) != 2:
            raise G2IntegrityError("W1 pilot requires the reviewed opening pair")
        self._fax_draws = tuple(plan["edition_ids"])
        self._fax_draw_package = draw.source_fingerprint
        self._bind_draw_proof()

    def _validate_tour(self, planned):
        from beta_engine.experiment_gen2.fax_opening_decode_context import verified_w1_validation_summary

        original = self.summary
        if not hasattr(self, "_fax_validation_facts"):
            overlay = verified_w1_validation_summary(
                original, planned, self.cp, self.windows, self.head_id
            )
            self._fax_validation_facts = overlay["facts"]
        self.summary = {**original, "facts": self._fax_validation_facts}
        try:
            return super()._validate_tour(planned)
        finally:
            self.summary = original

    def _bind_draw_proof(self):
        from beta_engine.experiment_gen2.saved_draw import AuthenticatedFaxW1Draw

        head = self.head_id, self.head_root
        self._fax_review_heads += (head,)
        self._authenticated_fax_w1_draw = AuthenticatedFaxW1Draw(
            self.run_id, self.branch_id, head, self.clock, self.cp_fp,
            self.tour_fingerprint, self.saved.competition_root.package_fingerprint,
            self._fax_draw_package, self.signed, self.saved.competition_root, self._fax_review_heads,
        )

    def _reject_existing_pilot_draft(self):
        if self.store.db.execute(
            "SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (self.pointer_id,)
        ).fetchone():
            raise G2ConflictError("Experimental W1 refuses a Working Draft tail")

    def _pilot_command(self, command):
        self._check_head()
        if not self._replay and not self.pending:
            self._reject_existing_pilot_draft()
        position = self.header["sequence"] - 9
        if self.pending or position not in (0, 1, 2) or self.state.week.ordinal != 0:
            raise G2Unsupported("Experimental W1 allows one command per Save in the opening pilot")
        if position < 2:
            edition = self._fax_draws[position]
            allowed = (
                command.action == "adopt-saved-draw"
                and command.data.get("event_id") == edition
                and command.edition_id in (None, edition)
            )
        else:
            allowed = command.action == "next-slot" and command.edition_id is None and not command.data
        if not allowed:
            raise G2Unsupported("Experimental W1 requires the original Draw pair, then its first slot")
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Experimental W1 command has a stale Saved head")

    def preview(self, command):
        self._pilot_command(command)
        return super().preview(command)

    def execute(self, request_json, *, journal=True):
        from beta_engine.application.calendar_tour_contracts import CalendarTourCommit

        if journal == self._replay:
            raise G2Unsupported("Experimental W1 already requires its dedicated replay/write mode")
        request = CalendarTourCommit.model_validate(request_json)
        self._pilot_command(request.command)
        return super().execute(request_json, journal=journal)

    def _require_exact_pilot_journal(self):
        (request, changes), = self.pending
        body = u_text({"request": request, "components": sorted(changes)}).encode()
        rows = self.store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM l5_drafts WHERE branch_id=?",
            (self.pointer_id,),
        ).fetchall()
        if rows != [(1, self.head_root, GENESIS, self.draft_link, body)]:
            raise G2ConflictError("Experimental W1 Working Draft no longer binds the executed command")

    def _require_single_pilot_step(self):
        if len(self.pending) != 1 or self.header["sequence"] not in (9, 10, 11):
            raise G2Unsupported("Experimental W1 requires exactly one bounded pending command")
        if self.header["sequence"] == 11:
            from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

            if (
                len(self.cp.events) != 1
                or not isinstance(self.cp.events[0], GlobalSlot)
                or not self.cp.events[0].accepted
            ):
                raise G2IntegrityError("Experimental W1 first slot must contain actual accepted matches")
        elif self.cp.events:
            raise G2IntegrityError("Experimental W1 Draw changed the zero-game checkpoint")

    def save(self, revision_id):
        from beta_engine.experiment_gen2.l5store import FAX_W1_PILOT_SAVE

        self._require_single_pilot_step()
        return super().save(revision_id, kind=FAX_W1_PILOT_SAVE)

    def _after_save(self, revision_id, root, header, components):
        super()._after_save(revision_id, root, header, components)
        self._bind_draw_proof()

    def fork(self, *args, **kwargs):
        raise G2Unsupported("Experimental W1 pilot cannot Fork")

    def restore(self, *args, **kwargs):
        raise G2Unsupported("Experimental W1 pilot cannot Restore")



class FaxW1CompletionRuntime(FaxW1PilotRuntime):
    """Separate explicit continuation; does not change the first-slot pilot."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, completion=True,
        )

    def _pilot_command(self, command):
        if self.header["sequence"] < 12:
            return super()._pilot_command(command)
        from beta_engine.experiment_gen2.fax_w1_completion import require_completion_command

        self._check_head()
        if self.pending or self.state.week.ordinal != 0:
            raise G2Unsupported("Experimental W1 completion requires a clean Saved W1")
        if not self._replay:
            self._reject_existing_pilot_draft()
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Experimental W1 completion command has a stale Saved head")
        require_completion_command(self, command)

    def _require_single_pilot_step(self):
        if self.header["sequence"] < 12:
            return super()._require_single_pilot_step()
        from beta_engine.experiment_gen2.fax_w1_completion import require_completion_successor

        if len(self.pending) != 1:
            raise G2Unsupported("Experimental W1 completion requires one executed command per Save")
        (request, _), = self.pending
        require_completion_successor(self, request["command"])

    def save(self, revision_id):
        from beta_engine.experiment_gen2.l5store import FAX_W1_COMPLETION_SAVE

        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_W1_COMPLETION_SAVE)



class FaxW2PublicationRuntime(FaxW1CompletionRuntime):
    """Separate terminal publication mode. This is not a W2 play runtime."""

    @classmethod
    def open(cls, store, run_id, branch_id, *, expected_head):
        from beta_engine.experiment_gen2.l5audit import _open_verified_fax_w1_pilot

        return _open_verified_fax_w1_pilot(
            store, run_id, branch_id, expected_head, completion=True, publication=True,
        )

    def _pilot_command(self, command):
        from beta_engine.experiment_gen2.fax_w2_publication import SOURCE_SEQUENCE, require_publication_command

        if self._replay and self.header["sequence"] < SOURCE_SEQUENCE:
            return super()._pilot_command(command)
        self._check_head()
        if not self._replay:
            self._reject_existing_pilot_draft()
        if command.expected_saved_head != self.head_id:
            raise G2ConflictError("Experimental publication command has a stale Saved head")
        require_publication_command(self, command)

    def _require_single_pilot_step(self):
        from beta_engine.experiment_gen2.fax_w2_publication import SOURCE_SEQUENCE, require_publication_successor

        if self._replay and self.header["sequence"] < SOURCE_SEQUENCE:
            return super()._require_single_pilot_step()
        require_publication_successor(self)

    def save(self, revision_id):
        from beta_engine.experiment_gen2.l5store import FAX_W2_PUBLICATION_SAVE

        self._require_single_pilot_step()
        return L5Runtime.save(self, revision_id, kind=FAX_W2_PUBLICATION_SAVE)


class _StartingFrame(NamedTuple):
    top: dict[str, str | None]
    components: dict[str, str]
    summary: str
    checkpoint_fingerprint: str
    tour_fingerprint: str
    index_rows: list[tuple[str, str, str, int]]


def prepare_starting_frame(src, rt, run_id, branch_id, facts, *, use_stock_mirror: bool, closing=None):
    """Encode validated starting authority in an unopened, throwaway runtime.

    The caller chooses whether to build the stock mirror. Without one, the
    runtime must be fresh (e.g. native W1, with no games yet). Update the
    in-memory authority and queue content blobs, but leave the ledger, branch
    pointer and transaction untouched. The caller owns header and publication.
    """
    state, cp = src.state, src.cp.model_copy(update={"events": tuple(src.cp.events)})
    rt.summary = {"ranking_results": [], "facts": facts, **(closing or {})}
    rt.closed = {name: ClosedSeq(name) for name in SEQ_NAMES + CLOSED_ONLY}
    rt._closed_subs = None
    life = tuple(src.lifecycle[k] for k in sorted(src.lifecycle))
    health = tuple(src._saved_health) if getattr(src, "_saved_health", None) else (src.health,)
    rt.windows = {f"tour.{f}": Window(0, GENESIS, getattr(state, f), []) for f in TOUR_SEQS}
    rt.windows["cp.events"] = Window(0, GENESIS, cp.events, [])
    rt.windows["lifecycle.states"] = Window(0, GENESIS, life, [])
    rt.windows["health.states"] = Window(0, GENESIS, health, [])
    rt.payload = {k: v for k, v in src.payload.items() if k != "content"}
    rt.comp_texts = {name: u_text(value) for name, value in src.payload["content"].items()
                     if name not in (TOUR_KEY, CP_KEY, LIFECYCLE_KEY, HEALTH_KEY)}
    rt.payload["content"] = {name: json.loads(text) for name, text in rt.comp_texts.items()}
    rt.clock, rt.world, rt.evidence, rt.source = src.clock, src.world, src.evidence, src.source
    rt.health, rt.lifecycle = src.health, dict(src.lifecycle)
    rt._saved_life, rt._saved_health, rt._draft_life, rt._draft_health = life, health, [], []
    rt.state, rt.cp = state, cp
    rt._validated = _tour_elements(state)
    if use_stock_mirror:
        rt.mirror = _Mirror(src.payload, run_id, branch_id)
    rt.cp_hash = CheckpointHash.start(cp, rt._event_text)
    production_cp = src.state.checkpoint_fingerprint
    with rt._step_scope():
        if rt.cp_fingerprint(rt.cp) != production_cp:
            raise G2IntegrityError("K-24 state does not reproduce the production checkpoint fingerprint")
        rt._sync_lists()
        rt._close_history()
        rt._sync_lists()
        cp_fp = rt.cp_fingerprint(rt.cp)
        if cp_fp != production_cp:
            raise G2IntegrityError("Closing changed the production checkpoint fingerprint")
        rt.cp_fp, rt.tour_fingerprint = cp_fp, rt.tour_fingerprint_of(rt.state)
        tour_manifest = rt.tour_manifest(rt.state, physical=True)
        cp_manifest = rt.cp_manifest(rt.cp, physical=True)
    top = {k: (rt.sink.put_blob(u_text(v)) if v is not None else None)
           for k, v in src.payload.items() if k != "content"}
    components = {TOUR_KEY: rt.sink.put_blob(u_text(tour_manifest)), CP_KEY: rt.sink.put_blob(u_text(cp_manifest)),
                  LIFECYCLE_KEY: rt.sink.put_blob(u_text(rt.list_manifest("lifecycle.states",
                                                                          rt.windows["lifecycle.states"].objs))),
                  HEALTH_KEY: rt.sink.put_blob(u_text(rt.list_manifest("health.states",
                                                                       rt.windows["health.states"].objs)))}
    for name, text in rt.comp_texts.items():
        components[name] = rt.sink.put_blob(text)
    index_rows = rt.summary.pop("_index", [])
    return _StartingFrame(top, components, rt._put_summary(),
                          rt.cp_fp, rt.tour_fingerprint, index_rows)


def write_initial_root(src, rt, run_id, branch_id, facts, *, kind, change, payload_schema):
    """Serialize validated starting authority into a fresh L5 ledger."""
    store = rt.store
    native = kind == NATIVE_CREATION
    frame = prepare_starting_frame(src, rt, run_id, branch_id, facts, use_stock_mirror=not native,
                                   closing=closing_rule.chosen() if native else None)
    header = {"format": HEADER_L5, "run_id": run_id, "revision_id": src.head_id, "branch_id": branch_id,
              "sporting_branch_id": branch_id, "sequence": 1, "parent_revision_id": None, "parent_root": None,
              "kind": kind, "payload_schema_version": payload_schema,
              "change_summary": {"kind": kind, **change},
              "top": frame.top, "components": frame.components, "summary": frame.summary, "steps": [],
              "tour_fingerprint": frame.tour_fingerprint, "checkpoint_fingerprint": frame.checkpoint_fingerprint}
    db = store.db
    db.execute("BEGIN IMMEDIATE")
    try:
        rt.sink.flush()
        store.index_put(frame.index_rows)
        root_digest = store.put_revision(header)
        store.move_branch(run_id, branch_id, src.head_id, root_digest)
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    return {"revision_id": src.head_id, "root": root_digest, "closings": rt.closings}
