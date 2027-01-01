"""EXPERIMENT — DO NOT MERGE. Gen II-L2 runtime: every configured Tour command.

Executes real Tour commands through the PRODUCTION application/domain code:

* ``next-slot`` / ``next-match``: ``prepare_global_slot`` -> ``accept_slot`` ->
  ``apply_global_slot(persist=False)`` (as Gen II-L);
* every other command (``create-edition``, ``submit``, ``approve``, ``draw``,
  ``confirm-result``, ``play``, ``transition``, ``season-transition`` ...):
  ``CalendarTourService._prepare_from_context`` and ``_apply(persist=True)``
  exactly like ``_install_prepared``, with the session replaced by an
  in-memory **mirror** of the small live tables (application submissions,
  Tour-entry triggers) and the heavy writes (``replace_checkpoint``,
  ``put_lifecycle``, ``put_health``) **captured** instead of written.

The captured writes become incremental component updates: appended chain
elements (events, lifecycle/health weeks, receipts, rankings, transitions),
a new small frame, and changed edition elements. Small mirror components are
captured by the production capture functions. Nothing is emulated: a command
the runtime cannot represent raises ``G2Unsupported``.

Text of an unchanged list element is reused by object identity (pydantic
models are frozen; ``model_copy`` shares unchanged elements), so a warm step
serializes O(changed elements). Component fingerprints are recomputed from
those texts (byte hashing; the Tour fingerprint is a flat hash of its whole
text, kept as the production contract).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import sys
import time
from types import SimpleNamespace
from unittest import mock

from beta_engine.experiment_gen2.l2 import (
    CP_KEY,
    HEADER_FORMAT_L2,
    HEALTH_KEY,
    LIFECYCLE_KEY,
    SPLITS,
    TOUR_KEY,
    L2Store,
    _ascii,
    component_parts,
    compat_content_hash_l2,
    ref_seqs,
    render_text,
    sentinel,
    sentinel_u,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)
from beta_engine.experiment_gen2.private_copy import private_json_copy
from beta_engine.experiment_gen2.next_preview import share_transition
from beta_engine.experiment_gen2.prepared_application import share_application

SUBMISSIONS_KEY = "tournament_application_submissions"
TRIGGERS_KEY = "player_tour_entry_triggers"
MIRRORED = (SUBMISSIONS_KEY, TRIGGERS_KEY)
TOUR_SUMMARY = "Saved configured Tour, sporting state and Official ranking"
TOUR_SEQS = ("editions", "rankings", "receipts", "transitions")
SHARE = os.environ.get("G2_SHARE") == "1"  # Gen II-L3 value sharing at cold open
INCR = os.environ.get("G2_INCR") == "1"
EVICT_TEXT = os.environ.get("G2_EVICT_TEXT") == "1"  # Gen II-L3: evicted events' texts leave RAM too  # Gen II-L3 incremental validation + Saved-history loaders
CHECK = os.environ.get("G2_CHECK") == "1"  # O(H) cross-checks against the production model


class G2Unsupported(ValueError):
    """The prototype deliberately does not implement this product path."""


_FAULT_HITS = {}


def _fault(name):
    if os.environ.get("G2_FAULT") == name:
        raise RuntimeError(f"g2 fault injection: {name}")
    if os.environ.get("G2_CRASH") == name:
        # G2_CRASH_SKIP=n: crash at the (n+1)-th time this point is reached.
        _FAULT_HITS[name] = _FAULT_HITS.get(name, 0) + 1
        if _FAULT_HITS[name] > int(os.environ.get("G2_CRASH_SKIP", "0")):
            os._exit(91)


class Seq:
    """One chained list: element texts, their chain links, identity cache."""

    __slots__ = ("texts", "links", "objs")

    def __init__(self, texts, links, objs=None):
        self.texts, self.links, self.objs = texts, links, objs

    def advance(self, new_objs, dump):
        """Texts of ``new_objs``; returns (texts, first changed index)."""
        old_objs, old_texts = self.objs or (), self.texts
        n = min(len(old_objs), len(new_objs))
        k = 0
        while k < n and new_objs[k] is old_objs[k]:
            k += 1
        texts = list(old_texts[:k])
        common = k
        for i in range(k, len(new_objs)):
            text = u_text(dump(new_objs[i]))
            texts.append(text)
            if common == i and i < len(old_texts) and text == old_texts[i]:
                common += 1
        return texts, common


def _model_dump(obj):
    return obj.model_dump(mode="json")


class _Mirror:
    """In-memory production tables for the small DB-backed Saved components."""

    def __init__(self, payload, run_id, branch_id, *, native=False):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session

        from beta_engine.infrastructure.db.models import Base
        from beta_engine.infrastructure.db.player_tour_entry_triggers import (
            restore_saved_tour_entry_triggers,
        )
        from beta_engine.infrastructure.db.tournament_application_submissions import (
            restore_saved_application_submissions,
        )

        self.run_id, self.branch_id = run_id, branch_id
        self.engine = create_engine("sqlite://")
        if native:
            # Private in-memory projections for shared Entry and transition rules.
            # No stock Run history, Saved, Working Draft or migration tables.
            from beta_engine.infrastructure.db.models import (
                PlayerTourEntryTriggerModel, RunBranchModel, RunContainerModel,
                RunProspectModel, TournamentApplicationSubmissionAuthorityModel,
                StagedCalendarRankingResultVersionModel, StagedCalendarRankingZeroVersionModel,
            )
            for model in (RunContainerModel, RunBranchModel, RunProspectModel,
                          StagedCalendarRankingResultVersionModel, StagedCalendarRankingZeroVersionModel,
                          PlayerTourEntryTriggerModel, TournamentApplicationSubmissionAuthorityModel):
                model.__table__.create(self.engine)
        else:
            Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
        from beta_engine.infrastructure.db.models import RunBranchModel, RunContainerModel

        run, branch = payload.get("run", {}), payload.get("branch", {})
        # Scope rows only: the stores check Run/Branch existence and writability.
        self.session.add(RunContainerModel(
            run_id=run_id, timeline_start_season=0, timeline_end_season=0, status="working",
            metadata_json=json.dumps({"run_calendar": run.get("run_calendar")})))
        self.session.add(RunBranchModel(branch_id=branch_id, run_id=run_id,
                                        display_name=branch.get("display_name") or branch_id, status="active"))
        self.session.flush()
        empty = {"content": {}}
        restore_saved_application_submissions(self.session, current_payload=empty, target_payload=payload,
                                              run_id=run_id, branch_id=branch_id)
        restore_saved_tour_entry_triggers(self.session, current_payload=empty, target_payload=payload,
                                          run_id=run_id, branch_id=branch_id)
        self.session.commit()

    def capture(self):
        from beta_engine.infrastructure.db.player_tour_entry_triggers import (
            capture_saved_tour_entry_triggers,
        )
        from beta_engine.infrastructure.db.tournament_application_submissions import (
            capture_saved_application_submissions,
        )

        out = {"content": {}}
        capture_saved_application_submissions(self.session, out, run_id=self.run_id, branch_id=self.branch_id)
        capture_saved_tour_entry_triggers(self.session, out, run_id=self.run_id, branch_id=self.branch_id)
        return out["content"]

    def close(self):
        self.session.close()
        self.engine.dispose()


class G2EvictedDetail(BaseException):
    """Evicted historical match detail was needed. Deliberately a BaseException:
    no ``except ValueError``/``except Exception`` fallback may swallow it."""


EVICT_FIELDS = ("rally_log", "timeline_log", "stamina_log")


class _Evicted:
    """Stands in for a historical match log that lives only in the ledger.

    Any attribute read, ``model_dump`` (python or json) or JSON encoding of it
    raises ``G2EvictedDetail``: an evicted value can never be serialized,
    hashed or read silently as if it were the original log.
    """

    __slots__ = ("where",)

    def __init__(self, where):
        object.__setattr__(self, "where", where)

    def __getattr__(self, name):
        raise G2EvictedDetail(f"Evicted match detail of {self.where} accessed ({name})")

    def __repr__(self):
        return f"<evicted match detail {self.where}>"


FORK_KIND = "g2_ledger_fork"


class _TextRef:
    """An authenticated element text that is not held in RAM (re-read from the ledger)."""

    __slots__ = ("index",)

    def __init__(self, index):
        self.index = index

    def __repr__(self):
        return f"<ledger text #{self.index}>"


class _Carrier(str):
    """Stands for one Tour model at the exact production round-trip call site."""


_VALIDATION_PLANS = {}


def _validation_plan(cls):
    """Per field: element types of model fields, or a strict TypeAdapter (Phase 6)."""
    import types as pytypes
    import typing

    from pydantic import BaseModel, ConfigDict, TypeAdapter

    decorators = cls.__pydantic_decorators__
    if (decorators.field_validators or decorators.root_validators or decorators.validators
            or any(d.info.mode != "after" for d in decorators.model_validators.values())):
        return "full"

    def flat(annotation):
        if typing.get_origin(annotation) in (typing.Union, pytypes.UnionType):
            return tuple(x for a in typing.get_args(annotation) for x in flat(a))
        return (annotation,)

    fields = []
    for name, info in cls.model_fields.items():
        annotation = info.annotation
        many = typing.get_origin(annotation) is tuple
        args = typing.get_args(annotation)
        inner = args[0] if many and len(args) == 2 and args[1] is Ellipsis else annotation
        members = flat(inner)
        models = tuple(m for m in members if isinstance(m, type) and issubclass(m, BaseModel))
        if models and not info.metadata and all(m is type(None) or m in models for m in members):
            fields.append((name, "models", (many, models, type(None) in members)))
        else:
            adapter = TypeAdapter(typing.Annotated[annotation, *info.metadata] if info.metadata else annotation,
                                  config=ConfigDict(strict=True))
            fields.append((name, "adapter", adapter))
    validators = [d.func for d in decorators.model_validators.values()]
    return fields, validators


def _tour_elements(state):
    """id -> object of every model element directly held by a Tour authority."""
    from pydantic import BaseModel

    out = {}
    for name in type(state).model_fields:
        value = getattr(state, name)
        for element in (value if isinstance(value, tuple) else (value,)):
            if isinstance(element, BaseModel):
                out[id(element)] = element
    return out


def _freeze_heap(collect=False):
    """Exempt the (immutable) decoded history from CYCLIC garbage collection.

    With ~10^7 frozen model objects alive, every generation-2 collection walked
    all of them (measured 1-2 s pauses at random steps). Reference counting
    still frees every superseded object; only reference cycles created before
    the freeze would stay alive. ``G2_GC_FREEZE=0`` disables it.
    """
    if os.environ.get("G2_GC_FREEZE", "1") != "0":
        import gc

        if collect:
            # Phase 6: collect the step's own cyclic garbage BEFORE freezing it;
            # frozen objects are never collected, so freezing uncollected cycles
            # leaked them for the life of the process. The full collection only
            # walks objects created since the previous freeze (bounded by the
            # step, not by history).
            gc.collect()
        gc.freeze()


@contextlib.contextmanager
def _loading_heap(*, borrowed=False):
    """Decode a Saved head without rescanning its growing graph (Gen II-L5).

    Automatic collections during a load repeatedly walk every model decoded so
    far, and the release of a pause queues all of them in the youngest
    generation. Collect the garbage that existed BEFORE the load, then let the
    loader exempt finished strict decodes with ``_freeze_heap()``. They are
    acyclic frozen models, so only reference counting ever frees them.
    Validation after the decode still ends with the ordinary step collection.
    A failed load returns the heap to the collector, unless the reader borrows
    the heap of a runtime that stays open (see ``L2Runtime.borrows_heap``).
    """
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    with paused_cyclic_gc():
        if os.environ.get("G2_GC_FREEZE", "1") != "0":
            import gc

            gc.collect()
        try:
            yield
        except BaseException:
            if not borrowed:
                _unfreeze_heap()
            raise


def _unfreeze_heap():
    """Phase 6: a closed runtime's heap must become collectable again."""
    if os.environ.get("G2_GC_FREEZE", "1") != "0":
        import gc

        gc.unfreeze()


def _drop_dead(table, live, *, key, value):
    """Delete entries of an identity-keyed memo whose object is not the live one."""
    for k in [k for k, v in table.items() if live.get(key(k)) is not value(v)]:
        del table[k]


def _prune_slot_projections(projections, slots, *, state, checkpoint, head):
    """Keep Preview's exact current inputs, not superseded slot/roster graphs."""
    last = projections.get("last_frozen_slot")
    if last is not None and (
        last[0] != head or last[1][0] is not state or last[1][1] is not checkpoint
    ):
        projections.pop("last_frozen_slot", None)
        last = None

    validated = projections.get("validated_slot_texts")
    if validated:
        live = {id(slot) for slot in slots}
        if last is not None:
            live.add(id(last[2]))
        for digest in list(validated):
            if id(validated[digest]) not in live:
                del validated[digest]


# Experimental bounded retention of pure terminal projections. Keep the
# default path unchanged until same-allocation performance and memory proof.
MAX_RETAINED_TERMINAL_PROJECTIONS = 64


def _retain_terminal_projection_values(composite, slots):
    """Retain only completed canonical projections, never validation proofs.

    Keys name the exact frozen authority and ordered source slots. An
    incomplete result, removed/replaced/reordered slot, foreign owner or
    evicted projection is not retained. The original identity_values lookup
    still checks every argument. No history is reconstructed for pruning.

    In #2367's initial exact ABBA the optional publication cache retained
    zero entries, so publication and all other composite values are discarded.
    """
    if not composite:
        return {}
    slot_positions = {id(slot): index for index, slot in enumerate(slots)}
    retained = {}
    for key, entry in reversed(composite.items()):
        name, _, extra = key
        if name != "canonical_slot_result" or extra != (None,):
            continue
        objects, result = entry
        if result is None or len(objects) < 2:
            continue
        authority, *relevant = objects
        positions = [slot_positions.get(id(slot)) for slot in relevant]
        if (any(position is None for position in positions)
                or any(a >= b for a, b in zip(positions, positions[1:]))
                or not any(a is authority for slot in relevant for a in slot.authorities)):
            continue
        retained[key] = entry
        if len(retained) >= MAX_RETAINED_TERMINAL_PROJECTIONS:
            break
    # Retain original insertion order for deterministic oldest-entry eviction.
    return {key: entry for key, entry in composite.items() if key in retained}


def _prune_tournaments(tournaments, slots):
    for key in list(tournaments):
        held = tournaments[key][0]
        if len(held) != len(slots) or any(a is not b for a, b in zip(held, slots)):
            del tournaments[key]


def _prune_prefixes(prefixes, cp, events):
    first = events[0] if events else None
    for key in list(prefixes):
        entry = prefixes[key]
        if entry["root"] is not getattr(cp, "competition_root", None):
            del prefixes[key]
            continue
        for cid in list(entry["chains"]):
            if entry["chains"][cid]["first"] is not first:
                del entry["chains"][cid]


def _swap(obj, table):
    """The replacement of ``obj`` registered in ``table`` (by identity), else ``obj``."""
    known = table.get(id(obj))
    return known[1] if known is not None and known[0] is obj else obj


def _stripped_events(cp, done):
    """{id: (event, evicted event)} and {id: (match, evicted match)} of closed, derived weeks."""
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    events, matches = {}, {}
    for event in cp.events:
        if (type(event) is not GlobalSlot or event.week.ordinal >= cp.week.ordinal
                or not event.accepted
                or any(m.match_id.rsplit(":", 1)[0] not in done for m in event.accepted)):
            continue
        accepted = []
        for match in event.accepted:
            result = match.result
            logs = {f: _Evicted(match.match_id) for f in EVICT_FIELDS
                    if getattr(result, f) is not None and type(getattr(result, f)) is not _Evicted}
            if not logs:
                accepted.append(match)
                continue
            stripped = match.model_copy(update={"result": result.model_copy(update=logs)})
            matches[id(match)] = (match, stripped)
            accepted.append(stripped)
        if matches and any(id(m) in matches for m in event.accepted):
            events[id(event)] = (event, event.model_copy(update={"accepted": tuple(accepted)}))
    return events, matches


def _repoint_prefix_chains(projections, events):
    """Production checkpoint prefix-hash chains: same hash states, new objects."""
    for entry in (projections.get("checkpoint_prefixes") or {}).values():
        chains = entry["chains"]
        for cid in list(chains):
            chain = chains[cid]
            chain["events"][:] = [_swap(e, events) for e in chain["events"]]
            first = _swap(chain["first"], events)
            if first is not chain["first"]:
                chain["first"] = first
                chains[id(first)] = chains.pop(cid)


class L2Runtime:
    _prepared_application = None  # see prepared_application.py
    _prepared_transition = _applied = None  # see next_preview.py
    _public_preview = False

    def __init__(self, store: L2Store, run_id: str, branch_id: str, *, pointer=None):
        # ``branch_id`` is the SPORTING identity bound inside the authenticated
        # content; ``pointer_id`` is the ledger Branch pointer this runtime moves
        # (they differ only on a Gen II ledger fork, deviation K-13).
        self.store, self.run_id, self.branch_id = store, run_id, branch_id
        self.pointer_id = pointer or branch_id
        self._scope = None
        self._persist = None
        self._result_fps = {}  # id(result) -> (result, {sporting: fingerprint})
        self._evict = os.environ.get("G2_EVICT") == "1"
        self.evicted_texts = 0
        self.evicted_matches = 0
        self._semantic = True
        self._verified = self.attested = False  # K-17
        self.verifier = "production-fold"  # what a K-17 attestation of this runtime's HEADs records
        self.mirror = None
        self.pending = []
        self.draft_link = GENESIS
        self.draft_version = 0
        self.recovery = None
        self.stats = {}
        self.timers = {}

    # ------------------------------------------------------------- open / decode

    @classmethod
    def open(cls, store, run_id, branch_id, *, semantic=True, recover=True, pointer=None):
        self = cls(store, run_id, branch_id, pointer=pointer)
        self._semantic = semantic
        self._load_head(semantic=semantic)
        self._attest_head()
        if recover:
            self.recovery = self._recover_draft()
        if self._evict:
            self._warm_and_evict()
        _freeze_heap()
        return self

    def _attest_head(self):
        """K-17: record that this runtime's HEAD was fully verified (or produced) here."""
        from beta_engine.experiment_gen2.attest import attest_key, write_attestation

        key = attest_key()
        if key is None or not self._verified or self.attested:
            return
        write_attestation(self.store.db, key, run_id=self.run_id, pointer_id=self.pointer_id,
                          branch_id=self.branch_id, revision_id=self.head_id, root=self.head_root,
                          verifier=self.verifier)
        self.attested = True

    def _warm_and_evict(self):
        """Derive the completed tournaments once (full detail), then evict."""
        from beta_engine.domain.tournaments.calendar_global_slots import completed_tournaments

        with self._step_scope():
            completed_tournaments(self.cp.events)
        return self.evict_detail()

    # A disposable reader inside an open runtime. Its close must not return the
    # owner's frozen history to the collector: the next collection would walk
    # all of it. The owner's own close still unfreezes everything.
    borrows_heap = False

    def close(self):
        if self._scope is not None:
            self._scope.__exit__(None, None, None)
            self._scope = None
        self._persist = None
        if self.mirror is not None:
            self.mirror.close()
            self.mirror = None
        if not self.borrows_heap:
            _unfreeze_heap()

    def _enter_scope(self):
        """Gen II-L2 uses one private replay scope PER STEP (see ``_step_scope``)."""

    @contextlib.contextmanager
    def _step_scope(self):
        """A fresh private replay scope primed with the runtime's authenticated values.

        A long-lived scope retained every intermediate model (unbounded RAM);
        production Execute also opens one scope per transaction and primes it.
        """
        from beta_engine.domain import replay_scope
        from beta_engine.domain.tournaments import calendar_global_slots as slots

        if os.environ.get("G2_SCOPE") == "fresh":
            with slots.global_replay_projection_scope():
                self._prime(slots)
                yield
            return
        # Persistent private scope, PRUNED to the current authenticated head at
        # every step boundary: the checkpoint prefix-hash chain of the current
        # event history and the encodings of the current Tour elements survive
        # (both are pure functions of objects the head still holds); every memo
        # that can pin a superseded model is dropped.
        if self._persist is None:
            self._persist = ({"fingerprints": {}, "tournaments": {}}, {"identity": {}})
        projections, values = self._persist
        token = slots._replay_projections.set(projections)
        token2 = replay_scope._memo.set(values)
        original = slots._incremental_result_fingerprint
        memo = self._result_fps

        def result_fingerprint(value, scope, sporting):
            # A tournament result is frozen: its canonical hash is a pure
            # function of the object, remembered while the object is held.
            known = memo.get(id(value))
            if known is not None and known[0] is value and sporting in known[1]:
                return known[1][sporting]
            fingerprint = original(value, scope, sporting)
            if fingerprint is not None:
                if known is None or known[0] is not value:
                    known = memo[id(value)] = (value, {})
                known[1][sporting] = fingerprint
            return fingerprint

        slots._incremental_result_fingerprint = result_fingerprint
        try:
            self._prime(slots)
            yield
        finally:
            slots._incremental_result_fingerprint = original
            slots._replay_projections.reset(token)
            replay_scope._memo.reset(token2)
            self._prune_scope()
            _freeze_heap(collect=True)

    def _prime(self, slots):
        # Only actual authenticated pairs (a cold open in progress has none yet).
        for value, fingerprint in ((getattr(self, "cp", None), getattr(self, "cp_fp", None)),
                                   (getattr(self, "state", None), getattr(self, "tour_fingerprint", None))):
            if value is not None and fingerprint is not None:
                slots._prime_private_fingerprint(value, fingerprint)

    def _prune_scope(self):
        """Drop every memo of the step scope that pins an object the runtime no longer holds."""
        if self._persist is None:
            return
        from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

        projections, values = self._persist
        terminal_values = (values.get("composite") if INCR and
                           os.environ.get("SQUASH_GEN2_COMPLETED_RESULT_REUSE") == "1" else None)
        self._prune_identity(values)
        projections["fingerprints"].clear()
        projections.pop("checkpoint_value_hashes", None)
        events = getattr(self.cp, "events", ())  # a replayed pre-v13 root has none
        slots = tuple(e for e in events if isinstance(e, GlobalSlot))
        _prune_slot_projections(
            projections, slots, state=getattr(self, "state", None),
            checkpoint=self.cp, head=getattr(self, "head_id", None),
        )
        _prune_tournaments(projections["tournaments"], slots)
        if terminal_values and getattr(self, "state", None) is not None:
            retained = _retain_terminal_projection_values(terminal_values, slots)
            if retained:
                values["composite"] = retained
        _prune_prefixes(projections.get("checkpoint_prefixes") or {}, self.cp, events)
        self._prune_tour_json(projections.get("tour_element_json"))
        knockouts = projections.get("completed_knockouts")
        if knockouts:
            # Entries hold (authority, matches, first slot) of the slot ledger;
            # keep those whose authority is still an object of the current one.
            live = {id(a): a for slot in slots for a in slot.authorities}
            _drop_dead(knockouts, live, key=lambda k: k[1], value=lambda v: v[0][0])
        held = {id(v[1]): v[1] for v in (knockouts or {}).values()}
        _drop_dead(self._result_fps, held, key=lambda k: k, value=lambda v: v[0])

    def _prune_identity(self, values):
        # Every table of the replay value scope (identity, composite, checked,
        # birth_history, ...) is keyed by object identity and pins its inputs.
        for name in list(values):
            if name != "identity":
                del values[name]
        if not INCR:
            values["identity"].clear()
            return
        # Gen II-L3: memoized pure values (fingerprints, ...) of objects the
        # current head still holds survive the step; an entry pins only an
        # object that is alive anyway. Everything else is dropped.
        state = getattr(self, "state", None)
        live = _tour_elements(state) if state is not None else {}
        live[id(state)] = state
        live[id(self.cp)] = self.cp
        live.update((id(e), e) for e in getattr(self.cp, "events", ()))
        _drop_dead(values["identity"], live, key=lambda k: k[0], value=lambda v: v[0])

    def _prune_tour_json(self, memo):
        if not memo:
            return
        live = {}
        for name in ("receipts", "rankings", "transitions"):
            live.update((id(x), x) for x in getattr(getattr(self, "state", None), name, ()) or ())
        _drop_dead(memo, live, key=lambda k: k, value=lambda v: v[0])

    def _load_head(self, *, semantic, head=None):
        self._half_adopted = False
        with self._adopting(durable=True):
            self._load_saved_head(semantic=semantic, head=head)

    def _load_saved_head(self, *, semantic, head):
        self.lineage = self.store.verify_lineage(self.run_id, self.pointer_id, head=head)
        rid, root, header = self.lineage.headers[0]
        if self.pointer_id != self.branch_id:
            # A fork pointer is valid only through its own authenticated fork header.
            forks = [h for _, _, h in self.lineage.headers
                     if h.get("kind") == FORK_KIND and h["branch_id"] == self.pointer_id]
            if len(forks) != 1 or forks[0]["fork"].get("sporting_branch_id") != self.branch_id:
                raise G2IntegrityError("Branch pointer has no authenticated fork from this sporting Branch")
        self._decode(rid, root, header, semantic=semantic)

    def _decode(self, rid, root, header, *, semantic):
        from beta_engine.application.calendar_native_tour_context import _verified_health_head
        from beta_engine.domain.calendar.run_calendar import RunCalendar
        from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
        from beta_engine.infrastructure.db.calendar_standalone_match_state import (
            _parse_saved_calendar_match_evidence,
        )
        from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
        from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
        from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source

        content = header["components"]["content"]
        if CP_KEY not in content or TOUR_KEY not in content:
            raise G2Unsupported("Gen II-L2 runtime requires a native checkpoint and Tour authority")
        payload = self._decode_components(header)
        cp, cp_fp = self._decode_checkpoint()
        if cp.schema_version != "calendar_sporting_checkpoint.v13":
            raise G2Unsupported(f"Gen II-L2 runtime does not run checkpoint {cp.schema_version}")
        if (cp.run_id, cp.branch_id) != (self.run_id, self.branch_id):
            raise G2IntegrityError("Checkpoint belongs to another Run/Branch")
        tour_component = payload["content"][TOUR_KEY]
        state = parse_tour_json(json.dumps(tour_component["state"]))
        if (
            state.fingerprint != tour_component["fingerprint"]
            or state.checkpoint_fingerprint != cp_fp
            or (state.run_id, state.branch_id) != (self.run_id, self.branch_id)
            or state.schema_version != "calendar_tour_authority.v5"
        ):
            raise G2IntegrityError("Tour authority does not bind this checkpoint/Run/Branch")
        evidence = _parse_saved_calendar_match_evidence(payload, run_id=self.run_id, branch_id=self.branch_id)
        world = load_saved_initial_world(payload, run_id=self.run_id, branch_id=self.branch_id)
        health = _verified_health_head(payload)
        lifecycle = load_saved_lifecycle(payload, run_id=self.run_id, branch_id=self.branch_id) or ()
        source = load_saved_run_prospect_source(payload, run_id=self.run_id)
        self._verified = self._semantic_check(rid, root, payload, cp, evidence, semantic=semantic)
        if SHARE:
            # Gen II-L3: one decoded instance per equal deep-immutable value.
            from beta_engine.experiment_gen2.intern import share_values

            self.shared_stats = share_values([
                *cp.events, cp, *(e for f in TOUR_SEQS for e in getattr(state, f)), state,
                *lifecycle, *(x for x in (health, world, evidence, source) if x is not None)])
        if INCR:
            from beta_engine.infrastructure.db.player_health_state import load_saved_health

            self._validated = _tour_elements(state)
            self._saved_life = tuple(lifecycle)
            # The production verifier of the whole Saved Health history, once per open.
            self._saved_health = load_saved_health(payload, run_id=self.run_id, branch_id=self.branch_id)
            self._draft_life, self._draft_health = [], []
        # Identity caches: the strictly decoded objects ARE the authenticated texts.
        self._bind_checkpoint(cp)
        for index, field in enumerate(TOUR_SEQS):
            self.comp[TOUR_KEY]["seqs"][index].objs = tuple(getattr(state, field))
        for name in (LIFECYCLE_KEY, HEALTH_KEY):
            self._init_list_hasher(name)
        self.head_id, self.head_root, self.header = rid, root, header
        self.payload = payload
        self.clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
        self.world, self.health, self.evidence, self.source = world, health, evidence, source
        self.lifecycle = {s.week.ordinal: s for s in lifecycle}
        self.cp = self.saved = cp
        self.state = self.signed = state
        self.cp_fp, self.tour_fingerprint = cp_fp, tour_component["fingerprint"]
        self.receipt_ids = {r.command_id: r for r in state.receipts}
        self.head_comp = self._snapshot_comp()
        self.pending, self.draft_link = [], GENESIS
        if self.mirror is not None:
            self.mirror.close()
        self.mirror = _Mirror(payload, self.run_id, self.branch_id)
        if EVICT_TEXT:
            self._release_lineage(header)

    def _decode_components(self, header):
        """Payload (without the checkpoint) and ``self.comp`` of HEAD's components."""
        blobs = self.lineage.blobs
        payload = {k: json.loads(blobs[d]) for k, d in header["components"]["top"].items() if k != "content"}
        payload["content"] = {}
        self.comp = {}
        for name, ref in header["components"]["content"].items():
            if isinstance(ref, str):
                self.comp[name] = {"text": blobs[ref]}
                payload["content"][name] = json.loads(blobs[ref])
                continue
            seqs = {i: self.lineage.head_seqs[(name, i)] for i, _ in ref_seqs(ref)}
            frame, parts = component_parts(ref, blobs, {i: s[0] for i, s in seqs.items()})
            self.comp[name] = {"frame": frame, "parts": parts,
                               "seqs": {i: Seq(list(s[0]), list(s[1])) for i, s in seqs.items()}}
            payload["content"][name] = json.loads(render_text(frame, parts))
        self._cp_component = payload["content"].pop(CP_KEY)
        return payload

    def _decode_checkpoint(self):
        """(checkpoint model, fingerprint): strict production decode of the whole rendered text."""
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

        component = self._cp_component
        cp = parse_checkpoint_json(u_text(component["state"]))
        if cp.fingerprint != component["fingerprint"]:
            raise G2IntegrityError("Checkpoint text is not the canonical encoding of its model")
        return cp, component["fingerprint"]

    def _semantic_check(self, rid, root, payload, cp, evidence, *, semantic):
        """Production sporting fold of HEAD (K-5), unless an opt-in K-17 attestation applies."""
        self.attested = False
        if semantic:
            from beta_engine.experiment_gen2.attest import attest_key, is_attested

            # K-17 (unapproved, opt-in): a HEAD whose re-hashed root carries a valid
            # keyed attestation skips the sporting re-derivation; otherwise the fold.
            self.attested = is_attested(self.store.db, attest_key(), run_id=self.run_id, pointer_id=self.pointer_id,
                                        branch_id=self.branch_id, revision_id=rid, root=root)
        if semantic and not self.attested:
            from beta_engine.infrastructure.db.calendar_native_competition import verify_competition_payload

            full = {**payload, "content": {**payload["content"], CP_KEY: self._cp_component}}
            with self._timed("semantic_fold"):
                verify_competition_payload(full, cp, evidence)  # complete sporting/Tour fold of HEAD
        self._cp_component = None
        return bool(semantic)

    def _bind_checkpoint(self, cp):
        """Identity caches: the strictly decoded objects ARE the authenticated texts."""
        self.comp[CP_KEY]["seqs"][0].objs = tuple(cp.events)
        root_part = self.comp[CP_KEY]["parts"][1]
        self._cp_root = (cp.competition_root, root_part[1]) if root_part is not None else None

    def _release_lineage(self, header):
        """Gen II-L3: after decoding, keep only what the HEAD needs in RAM.

        The cold open authenticated every blob of every ancestor revision and
        the bodies of HEAD's sequences; the runtime holds its own copies of
        HEAD's texts. Historic blobs are re-read and re-hashed from the store
        when an audit or Restore needs them (``fetch_blobs`` verifies digests).
        """
        keep = set()
        for ref in [d for d in header["components"]["top"].values() if d] + list(header["components"]["content"].values()):
            keep.update(_digests_of(ref))
        self.lineage.blobs = {d: t for d, t in self.lineage.blobs.items() if d in keep}
        self.lineage.head_seqs = None
        self.lineage.chain = {}

    def _init_list_hasher(self, name):
        comp = self.comp.get(name)
        if comp is None or "seqs" not in comp:
            return
        hasher = hashlib.sha256(b"[")
        for i, text in enumerate(comp["seqs"][0].texts):
            hasher.update((("," if i else "") + _ascii(text)).encode())
        comp["hasher"] = hasher

    def _snapshot_comp(self):
        out = {}
        for name, comp in self.comp.items():
            if "text" in comp:
                out[name] = {"text": comp["text"]}
            else:
                out[name] = {"frame": comp["frame"], "parts": list(comp["parts"]),
                             "seqs": {i: Seq(s.texts, s.links, s.objs) for i, s in comp["seqs"].items()},
                             **({"hasher": comp["hasher"].copy()} if "hasher" in comp else {})}
        return out

    def _ctx(self):
        rev = SimpleNamespace(
            saved_head_revision_id=self.head_id,
            saved_revision=SimpleNamespace(payload=self.payload),
            working_draft=SimpleNamespace(draft_version=self.draft_version,
                                          status="dirty" if self.pending else "clean"),
        )
        return (self.clock, rev, self.world, self.health, self.cp, self.saved, self.evidence)

    def _native_inputs(self):
        life = self.lifecycle.get(self.cp.week.ordinal)
        if life is None or life.week != self.cp.week:
            raise G2IntegrityError("Saved lifecycle lacks the current checkpoint week")
        return life, self.source

    def _check_head(self):
        """The runtime is current only if the stored branch pointer still names its HEAD.

        One indexed row, read now; never ``PRAGMA data_version`` (which proves
        nothing about bytes). A moved pointer forces a complete reload. The
        store path must still name the very file this runtime opened.
        """
        self._require_adopted()
        self.store.assert_same_file()
        if tuple(self.store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
            self.store.counters.full_reverifications += 1
            if self.pending:
                raise G2ConflictError("Branch HEAD changed underneath unsaved work; reopen and recover")
            self._load_head(semantic=True)

    @contextlib.contextmanager
    def _timed(self, key):
        # No class of its own: a class is a cycle, and one that refers to the runtime is
        # frozen after the step with everything it holds (see ``borrows_heap``).
        started = time.perf_counter()
        try:
            yield
        finally:
            self.timers[key] = self.timers.get(key, 0.0) + time.perf_counter() - started

    # ------------------------------------------------------------- commands

    def _patches(self, captured):
        import beta_engine.application.calendar_tour_service as service_module
        import beta_engine.infrastructure.db.calendar_sporting_checkpoint as checkpoint_module
        import beta_engine.infrastructure.db.player_health_state as health_module

        def replace_checkpoint(_session, *, previous, successor, **_kw):
            captured.setdefault("checkpoint", []).append(successor)

        def put_lifecycle(_session, state):
            captured.setdefault("lifecycle", []).append(state)
            return state

        def put_health(_session, state):
            captured.setdefault("health", []).append(state)
            return state

        def get_lifecycle(_session, *, run_id, branch_id, week):
            found = {**self.lifecycle, **{s.week.ordinal: s for s in captured.get("lifecycle", ())}}.get(week.ordinal)
            return found if found is not None and found.week == week else None

        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(service_module, "replace_checkpoint", replace_checkpoint))
        # A group tie decision resolves the writer from its own module at the call.
        stack.enter_context(mock.patch.object(checkpoint_module, "replace_checkpoint", replace_checkpoint))
        stack.enter_context(mock.patch.object(service_module, "put_lifecycle", put_lifecycle))
        stack.enter_context(mock.patch.object(service_module, "get_lifecycle", get_lifecycle))
        stack.enter_context(mock.patch.object(health_module, "put_health", put_health))
        return stack

    def _preview_cache_key(self, command):
        db = self.store.db
        # These SQLite counters only invalidate reuse; equality does not
        # authenticate history. The normal HEAD and Save checks still apply.
        return (
            self.pointer_id,
            self.head_id,
            self.head_root,
            self.draft_link,
            self.draft_version,
            self.tour_fingerprint,
            self.cp_fp,
            db.total_changes,
            db.execute("PRAGMA data_version").fetchone()[0],
            command.action,
            command.model_dump_json(),
        )

    def preview(self, command):
        # The internal tuple exposes preparation objects to trusted tooling.
        # Never retain these objects for a later Execute after exposing them.
        self._preview_cache = self._prepared_application = None
        self._drop_applied()
        with self._step_scope():
            if command.action in {"next-slot", "next-match"}:
                return self._preview_slot(command)
            return self._preview_general(command)

    def retained_preview(self, command):
        """The Preview kept for the Execute of exactly this command and position, or None."""
        settle = getattr(self, "settle_head_check", None)
        if settle is not None:  # an ordinary Preview reports a failed check of the past too
            settle()
        cached = getattr(self, "_preview_cache", None)
        if cached is None or cached[0] != self._preview_cache_key(command):
            return None
        return private_json_copy(cached[1][0])

    def preview_payload(self, command):
        """Review the public JSON without exposing retained preparation objects."""
        self._preview_cache = None
        if getattr(self, "_replay", False) or getattr(self, "_finals_execution", None) is not None:
            return private_json_copy(self.preview(command)[0])
        key = self._preview_cache_key(command)
        self._public_preview = True
        try:
            prepared = self.preview(command)
        finally:
            self._public_preview = False
        payload = private_json_copy(prepared[0])
        if key == self._preview_cache_key(command):
            self._preview_cache = (key, prepared)
        return payload

    def _preview_general(self, command):
        from beta_engine.application.calendar_tour_service import CalendarTourService

        if command.action in {"initialize", "adopt-saved-draw", "policy", "withdraw-group"}:
            raise G2Unsupported(f"Gen II-L2 does not implement {command.action}")
        captured = {}
        with self._patches(captured), (self._incremental() if INCR else contextlib.nullcontext()):
            service = share_transition(self, share_application(self, CalendarTourService(None), command), command)
            prepared = service._prepare_from_context(
                self.mirror.session, self.run_id, self.branch_id, command, self._ctx(), self.state, self.signed)
        if captured:
            raise G2Unsupported("Preview attempted a write")
        return prepared

    def _validate_tour(self, planned):
        """Validate a Tour authority whose unchanged elements are already validated.

        Phase 6 correction: ``model_validate(dict_of_instances)`` re-runs the
        validators of EVERY nested instance (measured: one ``validate_sources``
        per Edition per call), so the Phase 6 L3 draft was still O(H). Now:

        * every model element not identical to an element of the last
          validated Tour gets the complete production JSON round trip, and
          every element must be an instance of its declared type;
        * every non-model field is validated by a strict ``TypeAdapter`` of its
          exact annotation and constraints;
        * then the model's own ``after`` validators run on the value.

        Any other validator shape (before/wrap/field validators) falls back to
        the complete production validation.
        """
        cls = type(planned)
        plan = _VALIDATION_PLANS.get(cls)
        if plan is None:
            plan = _VALIDATION_PLANS[cls] = _validation_plan(cls)
        if plan == "full":
            return cls.model_validate_json(planned.model_dump_json())
        fields, validators = plan
        known = self._validated
        update = {}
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
                    # The production round trip; its result REPLACES the element,
                    # exactly as production continues with the round-tripped Tour.
                    element = type(element).model_validate_json(element.model_dump_json())
                    changed = True
                out.append(element)
            if changed:
                update[name] = tuple(out) if many else out[0]
        value = planned.model_copy(update=update) if update else planned
        for validator in validators:
            validator(value)
        return value

    @contextlib.contextmanager
    def _incremental(self):
        """Gen II-L3: the step's O(H) production re-validations become O(change)."""
        import beta_engine.infrastructure.db.player_health_state as health_module
        import beta_engine.infrastructure.db.player_lifecycle_state as life_module
        from beta_engine.application.calendar_tour_service import CalendarTourService
        from beta_engine.domain.tournaments.calendar_global_slots import GlobalTourState

        site = CalendarTourService._prepare_from_context.__code__
        dump, validate = GlobalTourState.model_dump_json, GlobalTourState.model_validate_json
        load_life, load_health = life_module.load_saved_lifecycle, health_module.load_saved_health
        runtime = self

        def carrier_dump(obj, *args, **kwargs):
            # Only the preview's ``type(planned).model_validate_json(planned.model_dump_json())``.
            if not args and not kwargs and type(obj) is GlobalTourState and sys._getframe(1).f_code is site:
                carrier = _Carrier()
                carrier.obj = obj
                return carrier
            return dump(obj, *args, **kwargs)

        def carrier_validate(cls, data, *args, **kwargs):
            if isinstance(data, _Carrier):
                if CHECK:
                    # The complete production validation must accept exactly
                    # when the incremental one does, with an equal value.
                    try:
                        full = validate(dump(data.obj))
                    except ValueError:
                        full = None
                    try:
                        value = runtime._validate_tour(data.obj)
                    except ValueError:
                        if full is not None:
                            raise G2IntegrityError("Incremental Tour validation rejected a valid Tour")
                        raise
                    if full is None:
                        raise G2IntegrityError("Incremental Tour validation accepted what production rejects")
                    if full != value:
                        diff = [n for n in type(full).model_fields if getattr(full, n) != getattr(value, n)]
                        raise G2IntegrityError(f"Production validation yields a different Tour value: {diff}")
                    return value
                return runtime._validate_tour(data.obj)
            return validate(data, *args, **kwargs)

        def saved_life(payload, *, run_id, branch_id):
            if payload is runtime.payload and (run_id, branch_id) == (runtime.run_id, runtime.branch_id):
                if CHECK and load_life(payload, run_id=run_id, branch_id=branch_id) != runtime._saved_life:
                    raise G2IntegrityError("Runtime lifecycle history differs from the Saved verifier")
                return runtime._saved_life
            return load_life(payload, run_id=run_id, branch_id=branch_id)

        def saved_health(payload, *, run_id, branch_id):
            if payload is runtime.payload and (run_id, branch_id) == (runtime.run_id, runtime.branch_id):
                if CHECK and load_health(payload, run_id=run_id, branch_id=branch_id) != runtime._saved_health:
                    raise G2IntegrityError("Runtime Health history differs from the Saved verifier")
                return runtime._saved_health
            return load_health(payload, run_id=run_id, branch_id=branch_id)

        with mock.patch.object(GlobalTourState, "model_dump_json", carrier_dump), \
                mock.patch.object(GlobalTourState, "model_validate_json", classmethod(carrier_validate)), \
                mock.patch.object(life_module, "load_saved_lifecycle", saved_life), \
                mock.patch.object(health_module, "load_saved_health", saved_health):
            yield

    def _preview_slot(self, command):
        from beta_engine.application.calendar_global_slot_service import prepare_global_slot
        from beta_engine.application.native_full_simulation_closure import saved_native_closure
        from beta_engine.domain.run_packages import canonical_hash

        cp, state = self.cp, self.state
        if saved_native_closure(self.payload, branch_id=self.branch_id, calendar=self.clock):
            raise ValueError("This native Branch has a Saved final closure; explicitly extend the Run before new Tour work")
        if (self.head_id != command.expected_saved_head or self.cp_fp != command.expected_checkpoint_fingerprint
                or self.tour_fingerprint != command.expected_tour_fingerprint):
            raise ValueError("Source HEAD or sporting/Tour input changed; Save and review again")
        reserved = {e.command_id for e in (*cp.week_events, *cp.continuations, *cp.closures)}
        reserved.update(e.command_id for e in cp.played_continuations)
        evidence = getattr(self.evidence, "knockout", self.evidence)
        if evidence is not None:
            reserved.add(evidence.command_id)
        if command.command_id in reserved:
            raise ValueError("Command ID collides with existing sporting history")
        slot, impact = prepare_global_slot(None, self._ctx(), state, command, signed=self.signed,
                                           native_inputs=self._native_inputs())
        preview = {"schema_version": "calendar_tour_command_preview.v1", "run_id": self.run_id,
                   "branch_id": self.branch_id, "command": command.model_dump(mode="json"),
                   "week": cp.week.model_dump(mode="json"), "edition": None, "impact": impact}
        preview["preview_fingerprint"] = canonical_hash(preview)
        return preview, slot

    def _general_service(self, command):
        from beta_engine.application.calendar_tour_service import CalendarTourService

        return CalendarTourService(None)

    def execute(self, request_json, *, journal=True):
        from beta_engine.application.calendar_tour_contracts import CalendarTourCommit
        from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

        self._check_head()
        request = CalendarTourCommit.model_validate(request_json)
        command = request.command
        found = self.receipt_ids.get(command.command_id)
        if found is not None:
            if not request.matches_request(found.request):
                raise ValueError("Command ID already has a different payload or confirmation")
            return found.result
        captured = {}
        cached = getattr(self, "_preview_cache", None)
        self._preview_cache = self._prepared_transition = None
        use_cached = (
            cached is not None
            and not getattr(self, "_replay", False)
            and getattr(self, "_finals_execution", None) is None
            and cached[0] == self._preview_cache_key(command)
        )
        if not use_cached:
            self._drop_applied()
        with self._step_scope():
            with self._timed("preview"):
                if command.action in {"next-slot", "next-match"}:
                    preview, slot = cached[1] if use_cached else self._preview_slot(command)
                else:
                    preview, ctx, state, authority, transition_successor = (
                        cached[1] if use_cached else self._preview_general(command)
                    )
            if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
                raise ValueError("Confirmation is stale; review the current inputs again")
            with self._timed("apply"):
                if command.action in {"next-slot", "next-match"}:
                    planned, result, successor = (self._take_applied(cached[1]) if use_cached else None) or (
                        self._apply_slot(command, preview, slot))
                    captured["checkpoint"] = [successor]
                else:
                    try:
                        with self._patches(captured):
                            service = share_application(self, self._general_service(command), command)
                            planned, result = service._apply(
                                self.mirror.session, ctx, state, authority, command,
                                transition_candidate=(preview["impact"], transition_successor))
                        self.mirror.session.flush()
                    except BaseException:
                        self.mirror.session.rollback()
                        raise
            tour = planned.model_copy(update={"receipts": planned.receipts + (
                CalendarTourReceipt(command_id=command.command_id, request=request.model_dump(mode="json"),
                                    result=result),)})
            with self._timed("increment"), self._mirror_undo():
                change = self._increment(tour, captured, command)
        with self._adopting(durable=not journal):
            if journal:
                with self._timed("journal"), self._mirror_undo():
                    self._journal(request.model_dump(mode="json"), change)
            self.mirror.session.commit()
            self._accept(tour, captured, change)
            self.pending.append((request.model_dump(mode="json"), change))
            self.draft_version += 1
        return result

    _half_adopted = False
    _durable = False

    @contextlib.contextmanager
    def _adopting(self, *, durable):
        """Adopt a stored change completely, or never use this runtime's state again.

        ``durable`` says that the store already holds the change. ``_journal``
        raises it at its COMMIT, so a failure before that leaves the runtime usable.
        """
        self._durable = durable
        try:
            yield
        except BaseException:
            self._half_adopted = self._half_adopted or self._durable
            raise

    def _require_adopted(self):
        """No read, command, Save or Restore on a partly adopted state."""
        if self._half_adopted:
            raise G2ConflictError("A stored change was not fully adopted; reopen the career to recover it")

    @contextlib.contextmanager
    def _mirror_undo(self):
        """Forget the mirror rows of a step that fails before the journal holds it."""
        try:
            yield
        except BaseException:
            self.mirror.session.rollback()
            raise

    def _take_applied(self, prepared):
        """The slot already calculated for exactly this Preview, or None."""
        return None

    def _drop_applied(self):
        """Nobody will execute it any more."""
        self._applied = None

    def _apply_slot(self, command, preview, slot, *, observe_match=None):
        from beta_engine.application.calendar_global_slot_service import apply_global_slot
        from beta_engine.domain.tournaments.calendar_global_slots import accept_slot

        match_id = preview["impact"]["selected_match_ids"][0] if command.action == "next-match" else None
        if observe_match is None:
            successor, _completed = accept_slot(self.cp, slot, match_id=match_id)
        else:
            successor, _completed = accept_slot(self.cp, slot, match_id=match_id, _observe_match=observe_match)
        life, source = self._native_inputs()
        planned, result = apply_global_slot(None, self._ctx(), self.state, command, persist=False,
                                            native_inputs=(life, source, (slot, successor)))
        return planned, result, successor

    # ------------------------------------------------------------- increments

    def _increment(self, tour, captured, command):
        """Serialize ONLY what changed; return {component: new value spec}."""
        change = {}
        checkpoints = captured.get("checkpoint", ())
        if checkpoints:
            change[CP_KEY] = self._checkpoint_value(checkpoints[-1])
        change[TOUR_KEY] = self._tour_value(tour)
        if captured.get("lifecycle"):
            change[LIFECYCLE_KEY] = self._list_value(LIFECYCLE_KEY, captured["lifecycle"])
        if captured.get("health"):
            change[HEALTH_KEY] = self._list_value(HEALTH_KEY, captured["health"])
        if command.action not in {"next-slot", "next-match"}:
            for name, value in self.mirror.capture().items():
                text = u_text(value)
                if self.comp.get(name, {}).get("text") != text:
                    change[name] = {"text": text}
        return change

    def _checkpoint_value(self, successor):
        comp = self.comp[CP_KEY]
        seq = comp["seqs"][0]
        texts, common = seq.advance(tuple(successor.events), _model_dump)
        split_root = self._cp_root is not None
        exclude = {"events", "competition_root"} if split_root else {"events"}
        state_frame = successor.model_dump(mode="json", exclude=exclude)
        state_frame["events"] = sentinel(0)
        parts = {0: ("seq", texts)}
        root_text = None
        if split_root:
            root_obj, root_text = self._cp_root
            if successor.competition_root is not root_obj:
                root_text = u_text(successor.model_dump(mode="json", include={"competition_root"})["competition_root"])
            state_frame["competition_root"] = sentinel(1)
            parts[1] = ("sub", root_text)
        # Fingerprint over the exact state text (byte hashing, no re-serialization),
        # reusing the hash state after the unchanged element prefix.
        state_text_frame = u_text(state_frame)
        seqhash = _seq_hash(state_text_frame, parts, 0, texts, common, comp.get("seqhash"), self._cp_text)
        fingerprint = seqhash[2]
        if fingerprint != successor.fingerprint:
            raise G2IntegrityError("Checkpoint fingerprint differs from its serialized bytes")
        frame = u_text({"fingerprint": fingerprint, "state": state_frame})
        return {"frame": frame, "parts": [parts[0], parts.get(1)], "fingerprint": fingerprint,
                "seqhash": seqhash,
                "seqs": {0: (texts, common, tuple(successor.events))},
                "root": (successor.competition_root, root_text) if split_root else None, "model": successor}

    def _tour_value(self, tour):
        comp = self.comp[TOUR_KEY]
        state_frame = tour.model_dump(mode="json", exclude=set(TOUR_SEQS))
        parts, seqs = {}, {}
        for index, field in enumerate(TOUR_SEQS):
            objs = tuple(getattr(tour, field))
            texts, common = comp["seqs"][index].advance(objs, _model_dump)
            state_frame[field] = sentinel(index)
            parts[index] = ("seq", texts)
            seqs[index] = (texts, common, objs)
        state_text_frame = u_text(state_frame)
        hasher = hashlib.sha256()
        for piece in _state_pieces(state_text_frame, parts):
            hasher.update(piece.encode())
        fingerprint = hasher.hexdigest()
        if CHECK and fingerprint != tour.fingerprint:
            raise G2IntegrityError("Tour fingerprint differs from its serialized bytes")
        frame = u_text({"fingerprint": fingerprint, "state": state_frame})
        return {"frame": frame, "parts": [parts[i] for i in range(len(TOUR_SEQS))], "seqs": seqs,
                "fingerprint": fingerprint}

    def _list_value(self, name, states):
        comp = self.comp[name]
        seq = comp["seqs"][0]
        texts = list(seq.texts)
        hasher = comp["hasher"].copy()
        last = self._last_week(name)
        for state in states:
            if state.week.ordinal <= last:
                raise G2Unsupported(f"{name}: non-appending week write")
            text = u_text(state.model_dump(mode="json"))
            hasher.update((("," if texts else "") + _ascii(text)).encode())
            texts.append(text)
            last = state.week.ordinal
        final = hasher.copy()
        final.update(b"]")
        fingerprint = final.hexdigest()
        frame = u_text({"fingerprint": fingerprint, "states": sentinel(0)})
        return {"frame": frame, "parts": [("seq", texts)], "seqs": {0: (texts, len(seq.texts), None)},
                "hasher": hasher, "states": states, "fingerprint": fingerprint}

    def _last_week(self, name):
        if name == LIFECYCLE_KEY:
            return max(self.lifecycle) if self.lifecycle else -1
        return self.health.week.ordinal if self.health is not None else -1

    def _accept(self, tour, captured, change):
        """Make the computed increment the runtime's draft state."""
        from beta_engine.infrastructure.db.player_health_state import _parse_health_json

        for name, value in change.items():
            comp = self.comp.setdefault(name, {})
            if "text" in value:
                self.comp[name] = {"text": value["text"]}
                continue
            seqs = {}
            for index, (texts, common, objs) in value["seqs"].items():
                old = comp["seqs"][index]
                seqs[index] = Seq(texts, old.links[:common], objs)
            self.comp[name] = {"frame": value["frame"], "parts": value["parts"], "seqs": seqs,
                               **({"hasher": value["hasher"]} if "hasher" in value else {}),
                               **({"seqhash": value["seqhash"]} if "seqhash" in value else {})}
        week_before = self.cp.week.ordinal
        if CP_KEY in change:
            self.cp = change[CP_KEY].pop("model")
            self.cp_fp = change[CP_KEY]["fingerprint"]
            self._cp_root = change[CP_KEY]["root"]
        if INCR:
            with self._timed("validate"), self._step_scope():  # memoized fingerprints of live objects
                original = tour
                tour = self._validate_tour(tour)
                self._validated = _tour_elements(tour)
            if CHECK and type(original).model_validate_json(original.model_dump_json()) != tour:
                raise G2IntegrityError("Accepted Tour differs from its production round trip")
        self.state = tour
        self.tour_fingerprint = change[TOUR_KEY]["fingerprint"]
        self.receipt_ids[tour.receipts[-1].command_id] = tour.receipts[-1]
        for state in captured.get("lifecycle", ()):
            self.lifecycle[state.week.ordinal] = state
            if INCR:
                from beta_engine.infrastructure.db.player_lifecycle_state import _parse_lifecycle_json

                self._draft_life.append(_parse_lifecycle_json(state.model_dump_json()))
        if captured.get("health"):
            self.health = _parse_health_json(captured["health"][-1].model_dump_json())
            if INCR:
                self._draft_health.extend(_parse_health_json(h.model_dump_json()) for h in captured["health"])
        if self._evict and self.cp.week.ordinal != week_before:
            self.evict_detail()

    # ------------------------------------------------------------- detail eviction

    def evict_detail(self, *, partial=False):
        """EXPERIMENT: keep only sporting results of finished historical matches in RAM.

        A GlobalSlot of an earlier week whose every match belongs to a tournament
        already derived (completed-knockout memo) keeps its players, authorities
        and match results, but its rally/timeline/stamina logs are replaced by a
        tripwire. Their authenticated bytes stay in the ledger. Every memo that
        hashes or derives from those matches is re-pointed to the new objects
        with the values computed from the FULL objects; anything else that would
        need the detail raises ``G2EvictedDetail`` (fail closed).

        ``partial`` (Gen II-L4 streamed cold open): ``self.cp`` is a decoded
        PREFIX of the authenticated history, whose fingerprint is not declared
        anywhere; the prefix-hash chain is extended but compared only at the end.
        """
        if self._persist is None:
            return 0
        projections = self._persist[0]
        knockouts = projections.get("completed_knockouts") or {}
        cp = self.cp
        done = {key[0] for key in knockouts}
        # While every object is still full: the production prefix-hash chain of
        # this checkpoint (successors then hash only appended events) and both
        # fingerprints of every memoized tournament result.
        from beta_engine.domain.tournaments import calendar_global_slots as slots

        with self._step_scope():
            fingerprint = slots._incremental_checkpoint_fingerprint(cp, projections)
            if fingerprint is None:
                raise G2Unsupported("Checkpoint is outside the production prefix-hash chain contract")
            if not partial and fingerprint != self.cp_fp:
                raise G2IntegrityError("Checkpoint prefix chain differs from the authenticated fingerprint")
            for _, result in list(knockouts.values()):
                result.fingerprint, result.sporting_fingerprint
        if EVICT_TEXT and self.comp[CP_KEY].get("seqhash") is None:
            with self._step_scope():  # hash states of every element, from the full texts, once
                self.comp[CP_KEY]["seqhash"] = self._checkpoint_value(cp)["seqhash"]
        events, matches = _stripped_events(cp, done)
        if not events:
            return 0

        def remap(checkpoint):
            return checkpoint.model_copy(update={"events": tuple(_swap(e, events) for e in checkpoint.events)})

        new_cp = remap(cp)
        if EVICT_TEXT:
            self._evict_texts(cp, events)
        self.saved = new_cp if self.saved is cp else remap(self.saved)
        self.cp = new_cp
        for comp in (self.comp[CP_KEY], (self.head_comp or {}).get(CP_KEY)):
            if comp is not None:
                seq = comp["seqs"][0]
                if seq.objs is not None:
                    seq.objs = tuple(_swap(e, events) for e in seq.objs)
        _repoint_prefix_chains(projections, events)
        self._repoint_knockouts(knockouts, events, matches)
        for name in ("result_match_json", "match_results"):
            projections.pop(name, None)
        projections["tournaments"].clear()
        projections["fingerprints"].clear()
        self._persist[1]["identity"].clear()
        self._prune_scope()
        self.evicted_matches += len(matches)
        return len(matches)

    def _evict_texts(self, cp, events):
        """Every in-RAM copy of the sequence (working and HEAD snapshot) drops the evicted
        events' texts; a list shared by both is rewritten once."""
        lists = {}
        for comp in (self.comp[CP_KEY], (self.head_comp or {}).get(CP_KEY)):
            if comp is not None:
                lists[id(comp["seqs"][0].texts)] = comp["seqs"][0].texts
        for texts in lists.values():
            for index, event in enumerate(cp.events[:len(texts)]):
                if id(event) in events and type(texts[index]) is not _TextRef:
                    texts[index] = _TextRef(index)
                    self.evicted_texts += 1

    def _repoint_knockouts(self, knockouts, events, matches):
        """Completed knockouts and their result fingerprints, re-pointed to the evicted objects."""
        for key in list(knockouts):
            (authority, ordered, first), result = knockouts[key]
            new_ordered = tuple(_swap(m, matches) for m in ordered)
            new_first = _swap(first, events)
            if all(a is b for a, b in zip(new_ordered, ordered)) and new_first is first:
                continue
            new_result = result.model_copy(update={"matches": new_ordered})
            known = self._result_fps.get(id(result))
            if known is None or known[0] is not result or set(known[1]) != {False, True}:
                raise G2EvictedDetail("A completed tournament lacks a fingerprint computed from full detail")
            self._result_fps[id(new_result)] = (new_result, dict(known[1]))
            del knockouts[key]
            knockouts[(key[0], key[1], tuple(id(m) for m in new_ordered), id(new_first), key[4])] = (
                (authority, new_ordered, new_first), new_result)

    def _cp_text(self, index):
        """Checkpoint element ``index`` re-read from the ledger and re-authenticated.

        The bytes must hash to the entry digest bound by the in-memory chain link
        of that position, whose parent is the previous authenticated link.
        """
        seq = self.comp[CP_KEY]["seqs"][0]
        text = seq.texts[index]
        if type(text) is not _TextRef:
            return text
        position, parent, body = self.store.verify_entry(self.run_id, seq.links[index], expected_seq=index + 1)
        if parent != (seq.links[index - 1] if index else GENESIS):
            raise G2IntegrityError("Ledger entry is not at its authenticated chain position")
        return body

    def match_detail(self, match_id):
        """Gen II-L3: complete MatchEngine record of a historical match, rehydrated.

        Evicted detail is decoded from its authenticated ledger text with the
        production model, and must agree with the sporting result kept in RAM.
        """
        for index, event in enumerate(self.cp.events):
            for match in getattr(event, "accepted", ()) or ():
                if match.match_id != match_id:
                    continue
                return self._rehydrate(index, event, match)
        raise KeyError(match_id)

    def _rehydrate(self, index, event, match):
        """``match`` of checkpoint event ``index`` with its complete detail."""
        if not any(type(getattr(match.result, f)) is _Evicted for f in EVICT_FIELDS):
            return match
        full = self._decoded_event(index, type(event))
        found = next(m for m in full.accepted if m.match_id == match.match_id)
        if (found.result.winner_player_id != match.result.winner_player_id
                or full.week != event.week or [m.match_id for m in full.accepted]
                != [m.match_id for m in event.accepted]):
            raise G2IntegrityError("Rehydrated match detail differs from the sporting state")
        return found

    def _decoded_event(self, index, model):
        return model.model_validate_json(self._cp_text(index))

    def _journal(self, request, change):
        digests = {name: sha(value["text"]) if "text" in value else sha(value["frame"])
                   for name, value in sorted(change.items())}
        body = u_text({"request": request, "components": digests})
        seq = len(self.pending) + 1
        link = draft_link_of(self.run_id, self.pointer_id, self.head_root, self.draft_link, seq, sha(body))
        db = self.store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            if tuple(self.store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen")
            try:
                db.execute("INSERT INTO g2_drafts VALUES (?,?,?,?,?,?,?)",
                           (self.run_id, self.pointer_id, seq, self.head_root, self.draft_link, link, body.encode()))
            except sqlite3.IntegrityError as exc:
                # The journal admits ONE Working Draft per Branch.
                raise G2ConflictError("Another Working Draft is open on this Branch; Save or recover it first") from exc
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
                    self._durable = db.execute("SELECT 1 FROM g2_drafts WHERE branch_id=? AND link=?",
                                               (self.pointer_id, link)).fetchone() is not None
            raise
        self.draft_link = link
        self._journal_digests = digests

    def _recover_draft(self):
        rows = self.store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM g2_drafts WHERE run_id=? AND branch_id=? ORDER BY seq",
            (self.run_id, self.pointer_id)).fetchall()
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
        for seq, item in enumerate(expected, start=1):
            try:
                self.execute(item["request"], journal=False)
            except Exception as exc:  # noqa: BLE001 - recovery reports, never trusts
                self._load_head(semantic=self._semantic)
                return {"status": "rejected", "reason": f"replay failed: {exc}", "entries": len(rows)}
            _, change = self.pending[-1]
            digests = {name: sha(value["text"]) if "text" in value else sha(value["frame"])
                       for name, value in sorted(change.items())}
            if digests != item["components"]:
                self._load_head(semantic=self._semantic)
                return {"status": "rejected", "reason": f"replay of draft entry {seq} differs", "entries": len(rows)}
        self.draft_link = parent
        return {"status": "recovered", "entries": len(rows)}

    # ------------------------------------------------------------- save / restore

    def save(self, revision_id, *, kind="calendar_tour_authority"):
        if not self.pending:
            raise ValueError("Nothing to Save")
        store, db = self.store, self.store.db
        tour_fp = json.loads(self.comp[TOUR_KEY]["frame"])["fingerprint"]
        change_summary = {"kind": kind, "summary": TOUR_SUMMARY, "tour_fingerprint": tour_fp}
        started = time.perf_counter()
        changed = {name for name, comp in self.comp.items() if self._component_changed(name, comp)}
        # Re-hash the bytes of every unchanged component the new root will
        # reference through a FRESH connection (before this Save takes any
        # lock): the runtime's own connection may serve them from its page
        # cache, which a byte change made outside SQLite does not invalidate.
        kept = [d for name, ref in self.header["components"]["content"].items() if name not in changed
                for d in _digests_of(ref)]
        kept += [d for d in self.header["components"]["top"].values() if d is not None]
        reader = store.fresh_reader()
        try:
            reader.fetch_blobs(self.run_id, sorted(set(kept)), {})
        finally:
            reader.close()
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            if tuple(store.branch_head(self.run_id, self.pointer_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen and review again")
            content = dict(self.header["components"]["content"])
            written = []
            for name, comp in self.comp.items():
                head = self.head_comp.get(name)
                if name not in changed:
                    continue
                if "text" in comp:
                    content[name] = store.put_blob(self.run_id, comp["text"])
                    written.append(content[name])
                    continue
                ref = {"frame": store.put_blob(self.run_id, comp["frame"]), "parts": []}
                written.append(ref["frame"])
                for index, part in enumerate(comp["parts"]):
                    if part is None:
                        ref["parts"].append(None)
                    elif part[0] == "sub":
                        digest = store.put_blob(self.run_id, part[1])
                        ref["parts"].append({"kind": "sub", "digest": digest})
                        written.append(digest)
                    else:
                        seq = comp["seqs"][index]
                        old = head["seqs"][index] if head is not None else Seq([], [])
                        start = len(seq.links)  # links already valid for the common prefix
                        start = min(start, len(old.links))
                        if any(type(t) is _TextRef for t in seq.texts[start:]):
                            raise G2IntegrityError("An evicted ledger text would be written again")
                        links = store.put_seq(self.run_id, old.links, start, seq.texts[start:])
                        seq.links = links
                        ref["parts"].append({"kind": "seq", "length": len(seq.texts),
                                             "link": links[-1] if links else GENESIS})
                content[name] = ref
            _fault("save_after_entries")
            unchanged = [d for name, ref in content.items() for d in _digests_of(ref)
                         if d not in written]
            unchanged += [d for d in self.header["components"]["top"].values() if d is not None]
            # ... and once more inside the write lock on this connection, which
            # covers SQLite commits made between the fresh read and the lock.
            store.fetch_blobs(self.run_id, sorted(set(unchanged)), {})
            header = {
                "format": HEADER_FORMAT_L2, "run_id": self.run_id, "revision_id": revision_id,
                "branch_id": self.pointer_id, "sequence": self._next_sequence(),
                "parent_revision_id": self.head_id, "parent_root": self.head_root, "kind": kind,
                "payload_schema_version": self.header["payload_schema_version"],
                "change_summary": change_summary,
                "components": {"top": dict(self.header["components"]["top"]), "content": content},
            }
            root = store.put_revision(header)
            _fault("save_after_revision")
            store.move_branch(self.run_id, self.pointer_id, revision_id, root, expected=(self.head_id, self.head_root))
            db.execute("DELETE FROM g2_drafts WHERE run_id=? AND branch_id=?", (self.run_id, self.pointer_id))
            store.read_header(self.run_id, revision_id, root)
            store.fetch_blobs(self.run_id, sorted(set(written)), {})
            for name, ref in content.items():
                for index, part in ref_seqs(ref):
                    if part["length"]:
                        store.verify_entry(self.run_id, part["link"], expected_seq=part["length"])
            _fault("save_before_commit")
            if self._verified:
                from beta_engine.experiment_gen2.attest import attest_key, write_attestation

                key = attest_key()
                if key is not None:  # K-17: a Save of steps computed from a verified HEAD
                    write_attestation(db, key, run_id=self.run_id, pointer_id=self.pointer_id,
                                      branch_id=self.branch_id, revision_id=revision_id, root=root,
                                      verifier=self.verifier)
            store.assert_same_file()
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        self.timers["save"] = self.timers.get("save", 0.0) + time.perf_counter() - started
        with self._adopting(durable=True):
            self._after_save(revision_id, root, header)
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"],
                "change_summary": change_summary}

    def _component_changed(self, name, comp):
        head = self.head_comp.get(name)
        if head is None:
            return True
        if "text" in comp:
            return head.get("text") != comp["text"]
        return not (head.get("frame") == comp["frame"] and all(
            comp["seqs"][i].texts is head["seqs"][i].texts or comp["seqs"][i].texts == head["seqs"][i].texts
            for i in comp["seqs"]))

    def _after_save(self, revision_id, root, header):
        changed = [name for name in self.comp
                   if self.head_comp.get(name) is None
                   or header["components"]["content"].get(name) != self.header["components"]["content"].get(name)]
        for name in changed:
            if name == CP_KEY:
                continue
            comp = self.comp[name]
            if name in (LIFECYCLE_KEY, HEALTH_KEY):
                old = self.payload["content"][name]
                head_len = len(self.head_comp[name]["seqs"][0].texts)
                states = old["states"] + [json.loads(t) for t in comp["seqs"][0].texts[head_len:]]
                self.payload["content"][name] = {"fingerprint": json.loads(comp["frame"])["fingerprint"],
                                                 "states": states}
            elif "text" in comp:
                self.payload["content"][name] = json.loads(comp["text"])
            elif INCR and name in SPLITS and "seqs" in self.head_comp.get(name, {}):
                value = self._reparse_split(name, comp, self.head_comp[name], self.payload["content"][name])
                if CHECK and value != json.loads(render_text(comp["frame"], comp["parts"])):
                    raise G2IntegrityError(f"{name}: incremental payload parse differs from the full parse")
                self.payload["content"][name] = value
            else:
                self.payload["content"][name] = json.loads(render_text(comp["frame"], comp["parts"]))
        self.lineage.headers.insert(0, (revision_id, root, header))
        self.head_id, self.head_root, self.header = revision_id, root, header
        self.saved, self.signed = self.cp, self.state
        self.head_comp = self._snapshot_comp()
        self.pending, self.draft_link = [], GENESIS
        if INCR:
            self._saved_life += tuple(self._draft_life)
            self._saved_health = (self._saved_health or ()) + tuple(self._draft_health)
            self._draft_life, self._draft_health = [], []

    @staticmethod
    def _reparse_split(name, comp, head, old_value):
        """Parsed value of a split component, parsing only elements whose text changed.

        An element is reused only when its text is the very same string object
        as the HEAD element at that index (strings are immutable, so the parse
        is equal); every other element and the frame are parsed afresh. The
        reused parsed values are plain JSON data owned by the runtime payload.
        """
        from beta_engine.experiment_gen2.l2 import _get, _set

        value = json.loads(comp["frame"])
        for index, (kind, path) in enumerate(SPLITS[name]):
            part = comp["parts"][index] if index < len(comp["parts"]) else None
            if part is None:
                continue
            if kind == "sub":
                value = _set(value, path, json.loads(part[1]))
                continue
            texts = part[1]
            old_seq = head["seqs"].get(index)
            old_list, ok = _get(old_value, path)
            old_texts = old_seq.texts if old_seq is not None else ()
            if not ok or not isinstance(old_list, list) or len(old_list) != len(old_texts):
                old_texts, old_list = (), []
            limit = min(len(old_texts), len(texts))
            value = _set(value, path, [
                old_list[i] if i < limit and texts[i] is old_texts[i] else json.loads(texts[i])
                for i in range(len(texts))])
        return value

    def _next_sequence(self):
        if self.header["branch_id"] != self.pointer_id:
            raise G2IntegrityError("HEAD header belongs to another Branch pointer")
        return self.header["sequence"] + 1

    def fork(self, new_pointer_id, revision_id, *, display_name=None):
        """EXPERIMENT (K-13): ledger-level fork of the Saved HEAD into a new Branch pointer.

        The fork's first revision has the source HEAD as parent and the
        IDENTICAL component references: no history is copied or re-signed, both
        pointers share the immutable authenticated entries. The SPORTING
        identity (the Run/Branch ids bound inside the content) is kept; the new
        pointer is the isolation unit (own HEAD, Working Draft, journal,
        tasks). Production's native fork instead issues a new sporting Branch
        identity (``native_fork_saved_root.v2``); this is an unapproved deviation.
        """
        if self.pending:
            raise ValueError("Fork requires a clean Working Draft")
        self._check_head()
        store, db = self.store, self.store.db
        header = {
            "format": HEADER_FORMAT_L2, "run_id": self.run_id, "revision_id": revision_id,
            "branch_id": new_pointer_id, "sequence": 1,
            "parent_revision_id": self.head_id, "parent_root": self.head_root,
            "kind": FORK_KIND, "payload_schema_version": self.header["payload_schema_version"],
            "change_summary": {"forked_from_pointer": self.pointer_id, "forked_from_revision_id": self.head_id,
                               "display_name": display_name or new_pointer_id},
            "fork": {"sporting_branch_id": self.branch_id, "source_pointer": self.pointer_id},
            "components": self.header["components"],
        }
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            if store.db.execute("SELECT 1 FROM g2_branches WHERE run_id=? AND branch_id=?",
                                (self.run_id, new_pointer_id)).fetchone():
                raise ValueError("Branch pointer already exists")
            root = store.put_revision(header)
            store.move_branch(self.run_id, new_pointer_id, revision_id, root)
            store.read_header(self.run_id, revision_id, root)
            store.assert_same_file()
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        return {"pointer": new_pointer_id, "revision_id": revision_id, "root": root}

    def restore(self, target_revision_id, revision_id, *, previous_viewer_branch_id, restored_viewer_branch_id,
                semantic=True):
        from beta_engine.domain.run_revisions import (
            BRANCH_RESTORE_SAVED_REVISION_KIND,
            branch_restore_saved_revision_change_summary,
        )

        if self.pending:
            raise ValueError("Restore requires a clean Working Draft")
        self._check_head()
        found = next(((rid, root, h) for rid, root, h in self.lineage.headers if rid == target_revision_id), None)
        if found is None:
            raise ValueError("Restore target is not an authenticated ancestor of this Branch HEAD")
        target = found[2]
        # Phase 6: decode (and with ``semantic`` fold) the target BEFORE any write;
        # an unsupported or invalid boundary leaves the Branch untouched.
        probe = self._restore_probe()  # explicit head: no pointer walk
        try:
            probe._load_head(semantic=semantic, head=found[:2])
        finally:
            probe.close()
        store, db = self.store, self.store.db
        components = self._restore_components(target["components"], restored_viewer_branch_id)
        header = {
            "format": HEADER_FORMAT_L2, "run_id": self.run_id, "revision_id": revision_id,
            "branch_id": self.pointer_id, "sequence": self._next_sequence(),
            "parent_revision_id": self.head_id, "parent_root": self.head_root,
            "kind": BRANCH_RESTORE_SAVED_REVISION_KIND,
            "payload_schema_version": self.header["payload_schema_version"],
            "change_summary": branch_restore_saved_revision_change_summary(
                previous_head_revision_id=self.head_id, target_saved_revision_id=target_revision_id,
                previous_viewer_branch_id=previous_viewer_branch_id,
                restored_viewer_branch_id=restored_viewer_branch_id),
            "components": components,
        }
        db.execute("BEGIN IMMEDIATE")
        try:
            store.assert_same_file()
            for text in self._restore_new_blobs:
                store.put_blob(self.run_id, text)
            root = store.put_revision(header)
            store.move_branch(self.run_id, self.pointer_id, revision_id, root, expected=(self.head_id, self.head_root))
            store.read_header(self.run_id, revision_id, root)
            store.assert_same_file()
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        self._load_head(semantic=semantic)
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"]}

    def _restore_probe(self):
        return type(self)(self.store, self.run_id, self.branch_id)

    def _restore_components(self, target_components, restored_viewer_branch_id):
        """Target components with production's Restore rewrite of ``run``/``branch``."""
        from beta_engine.experiment_gen2.restore_rules import (
            INITIAL_WORLD_KEY,
            SEASON_CLOSURE_KEY,
            restored_top,
        )

        top, content = target_components["top"], target_components["content"]
        population_ref = content.get(INITIAL_WORLD_KEY)
        if population_ref is not None and not isinstance(population_ref, str):
            raise G2Unsupported("Split initial-world component in a Restore target")
        wanted = [top["run"], top["branch"]] + ([population_ref] if population_ref else [])
        blobs = self.store.fetch_blobs(self.run_id, wanted, dict(self.lineage.blobs))
        population = (json.loads(blobs[population_ref]).get("state", {}).get("schema_version")
                      if population_ref else None)
        run, branch = restored_top(
            json.loads(blobs[top["run"]]), json.loads(blobs[top["branch"]]),
            self.payload["run"], self.payload["branch"],
            restored_viewer_branch_id=restored_viewer_branch_id,
            target_population_schema=population, has_season_closure=SEASON_CLOSURE_KEY in content)
        texts = [u_text(run), u_text(branch)]
        self._restore_new_blobs = texts
        return {**target_components, "top": {**top, "run": sha(texts[0].encode()), "branch": sha(texts[1].encode())}}

    # ------------------------------------------------------------- projections

    def compat_content_hash(self):
        """Original production Saved content hash of HEAD (O(H), audit only)."""
        if self.pending:
            raise ValueError("HEAD has unsaved work")
        seqs = {(n, i): c["seqs"][i].texts for n, c in self.head_comp.items() if "seqs" in c for i in c["seqs"]}
        if any(type(t) is _TextRef for t in seqs[(CP_KEY, 0)]):
            seqs[(CP_KEY, 0)] = [self._cp_text(i) if type(t) is _TextRef else t
                                 for i, t in enumerate(seqs[(CP_KEY, 0)])]
        blobs = dict(self.lineage.blobs)
        store_blobs = self.store.fetch_blobs(
            self.run_id, sorted({d for ref in self.header["components"]["content"].values() for d in _digests_of(ref)}
                                | {d for d in self.header["components"]["top"].values() if d}), blobs)
        return compat_content_hash_l2(self.header, store_blobs, seqs)

    def transition_blockers(self, *, season):
        """Production Week/Season Transition blockers of the draft head (inside the scope)."""
        from beta_engine.application.calendar_tour_service import CalendarTourService

        with self._step_scope():
            return CalendarTourService._transition_blockers(self.state, self._ctx(), self.mirror.session, season=season)

    def tour_view(self):
        return {"saved_head_revision_id": self.head_id, "checkpoint_fingerprint": self.cp_fp,
                "tour_fingerprint": self.tour_fingerprint,
                "draft_version": self.draft_version, "week": self.cp.week.model_dump(mode="json")}


def _digests_of(ref):
    from beta_engine.experiment_gen2.l2 import ref_digests

    return ref_digests(ref)


def _seq_hash(frame_text, parts, seq_index, texts, common, cache, resolve=None):
    """SHA-256 of the U-form state text, reusing hash states of an equal prefix.

    ``cache`` is the previous result for the previous element texts, whose first
    ``common`` elements equal ``texts``. Returns (prefix, states, hexdigest);
    ``states[i]`` is the hash state after the prefix and the first i elements.
    """
    prefix, suffix = _seq_frame(frame_text, parts, seq_index)
    if cache is not None and cache[0] == prefix:
        states = cache[1][:common + 1]
    else:
        states = [hashlib.sha256(prefix.encode())]
    for i in range(len(states) - 1, len(texts)):
        state = states[-1].copy()
        text = texts[i]
        if type(text) is _TextRef:
            text = resolve(i)
        state.update((("," if i else "") + text).encode())
        states.append(state)
    final = states[-1].copy()
    final.update(suffix.encode())
    return prefix, states, final.hexdigest()


def _seq_frame(frame_text, parts, seq_index):
    """(prefix, suffix) U-form texts around element sequence ``seq_index`` of a state text."""
    from beta_engine.experiment_gen2.l2 import frame_segments

    segments, tail = frame_segments(frame_text, sorted(parts))
    before, after, seen = [], [], False
    for text, index in segments:
        target = after if seen else before
        target.append(text)
        if index == seq_index:
            seen = True
            continue
        kind, body = parts[index]
        if kind != "sub":
            raise G2Unsupported("Incremental state hash supports one element sequence")
        target.append(body)
    after.append(tail)
    return "".join(before) + "[", "]" + "".join(after)


def _state_pieces(state_frame_text, parts):
    """U-form pieces of a state text whose split parts are given by index."""
    from beta_engine.experiment_gen2.l2 import render_pieces

    full = [parts.get(i) for i in range(max(parts) + 1)]
    return render_pieces(state_frame_text, full, enc=str)


__all__ = ["L2Runtime", "G2Unsupported", "SPLITS", "sentinel_u"]
