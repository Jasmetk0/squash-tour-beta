"""Opt-in: finished matches of the open checkpoint window take a fraction of the memory.

The closing policy keeps every event back to the opening week of the earliest
Edition that is still connected with an open one. In the FAX season that chain
reaches 88 slots with 1.26 GB of canonical JSON (S1 W18), and every value of it
is decoded into its own Python object. A match log repeats itself a lot: 1.65
million floats of eight slots of S1 W3 hold 0.46 million distinct values.

Two changes, both below the level of any value:

* Equal deep-immutable values within a batch or event can share an object: floats by their
  bit pattern, exact strings, tuples, and frozen models of the same class with
  the same field name set, no private and no extra content. Dicts, lists and
  models that can change are never merged. Only an equal immutable value
  below them can be replaced by the one object that stands for it.
* A model keeps the same names, order and values in a dictionary over the key
  table CPython shares between instances of one class, where that is smaller.

Nothing is removed, evicted, summarized or decoded again. Every reader, hash
and validator meets complete ordinary models. Tables live for one event, so
nothing outlives the closing of the window. The event itself keeps its
identity.

``SQUASH_GEN2_COMPACT_HISTORY=1`` enables it, together with the shared field
name sets it builds on, where the compiled extension offers both. ``verify``
also compares the complete typed content of every event before and after.
"""

from contextlib import contextmanager, nullcontext
import hashlib
import os
import threading

from pydantic import BaseModel

from beta_engine.experiment_gen2 import shared_field_sets
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_COMPACT_HISTORY"
_SLOTS = tuple(BaseModel.__dict__[name] for name in (
    "__pydantic_fields_set__", "__pydantic_extra__", "__pydantic_private__"))
_WARM_INSTANCES = 40
# One description per model class for the whole process. A runtime freezes its
# objects out of cyclic collection, so new shapes per reload would never go away.
_CLASSES = {}  # filled by the extension, which borrows the shapes while it works
_SHAPES = {}  # keeps the first description alive when two threads ask at once
_SHAPES_LOCK = threading.Lock()


def _describe(model):
    """Whether equal values of a class may be one object, and its shape class.

    Instances of the empty shape class own the key table that the compact
    dictionaries of this model class share. CPython sizes the values of a new
    instance by the space left in that table and gives a little of it up with
    every instance, so the first ones only settle its size.
    """
    with _SHAPES_LOCK:
        if model not in _SHAPES:
            _SHAPES[model] = _new_description(model)
        return _SHAPES[model]


def _new_description(model):
    shape = type("Shape", (), {})
    for _ in range(_WARM_INSTANCES):
        settled = shape()
        for name in model.model_fields:
            object.__setattr__(settled, name, None)
    # Neither the merge nor ``verify`` compares values in additional slots.
    slots = any(vars(base).get("__slots__") for base in model.__mro__ if base is not BaseModel)
    return bool(model.model_config.get("frozen")) and not slots, shape


def _content(root):
    """Digest of types, names, order and exact values; other objects count by identity."""
    digest = hashlib.sha256()
    pending = [root]
    while pending:
        value = pending.pop()
        kind = type(value)
        head = f"{kind.__module__}.{kind.__qualname__}"
        if isinstance(value, BaseModel):
            fields = value.__dict__
            row = (head, tuple(fields), tuple(sorted(value.model_fields_set)),
                   repr(value.__pydantic_extra__), repr(value.__pydantic_private__))
            pending.extend(fields.values())
        elif kind in (tuple, list):
            row = (head, len(value))
            pending.extend(value)
        elif kind is dict:
            row = (head, tuple(value))
            pending.extend(value.values())
        elif kind is float:
            row = (head, value.hex())
        elif kind in (str, int, bool, bytes, type(None)):
            row = (head, value)
        else:
            row = (head, id(value))
        digest.update(repr(row).encode("utf-8", "surrogatepass"))
    return digest.digest()


class CompactHistory:
    """The same interface as ``FieldSets``, which it owns and applies first."""

    def __init__(self, compact, field_sets, *, verify=False):
        self.verify = verify
        self.merged = self.compacted = 0
        self._compact = compact
        self._field_sets = field_sets
        self._finished = ()

    def require_unchanged(self):
        self._field_sets.require_unchanged()

    def finished(self, models):
        """Results already compacted in a worker or a local batch of this event."""
        self._finished = tuple(models)

    def take_finished(self):
        """The same for a slot that is accepted later, see ``L5Runtime.apply_ahead``."""
        finished, self._finished = self._finished, ()
        return finished

    def named(self, model, names):
        return self._field_sets.named(model, names)

    @staticmethod
    def shape(model):
        """The class whose instances give this model class its compact dictionaries."""
        return _describe(model)[1]

    def share(self, root):
        """Compact the graph below ``root``, which keeps its identity; returns ``root``."""
        # Not at the top: a match worker imports this module, but never the database.
        from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

        finished, self._finished = self._finished, ()
        before = _content(root) if self.verify else None
        self._field_sets.share(root)
        with paused_cyclic_gc():
            merged, compacted = self._compact(root, _CLASSES, _describe, BaseModel, *_SLOTS, finished)
        self.merged += merged
        self.compacted += compacted
        if before is not None and _content(root) != before:
            raise G2IntegrityError("Compacting changed the content of an event")
        return root


def share_result_names(history):
    """Release duplicate sets as each match completes or decodes.

    For this path only names are shared early. Keep the complete event pass, including
    verification and value compaction, at the usual acceptance boundary.
    """
    if not isinstance(history, CompactHistory):
        return nullcontext()
    from beta_engine.domain.players.calendar_continuation_match import observe_validated_results

    return observe_validated_results(history._field_sets.share)


_RESULT_BATCH = 8


def live_slot_results(history, slot, *, fresh):
    if not fresh or not isinstance(history, CompactHistory) or len(slot.scheduled) < _RESULT_BATCH:
        return share_result_names(history)
    return compact_slot_results(history, {item.match_id for item in slot.scheduled})


@contextmanager
def compact_slot_results(history, remaining):
    """Bound temporary tables while a fresh serial slot is still growing.

    Validation also visits prior slots and revisits current results. Only
    the first result for each scheduled ID is eligible. Keep the actual
    objects for the native identity check. Any other instance and any
    short tail get the normal event pass. A list preserves result roots.
    """
    from beta_engine.domain.players.calendar_continuation_match import observe_validated_results

    finished, batch = [], []

    def observe(result):
        if result.match_id not in remaining:
            return
        remaining.remove(result.match_id)
        batch.append(result)
        if len(batch) == _RESULT_BATCH:
            history.share(batch)
            finished.extend(batch)
            batch.clear()

    with observe_validated_results(observe):
        yield
    history.finished(finished)


def configured_history(current=None):
    """The compaction, or only the shared name sets, of the current switches."""
    mode = os.environ.get(FLAG)
    if mode not in {"1", "verify"}:
        return shared_field_sets.configured_field_sets(
            current if isinstance(current, shared_field_sets.FieldSets) else None)
    verify = mode == "verify"
    verify_names = verify or os.environ.get(shared_field_sets.FLAG) == "verify"
    if (isinstance(current, CompactHistory)
            and (current.verify, current._field_sets.verify) == (verify, verify_names)):
        return current
    try:
        from beta_engine.experiment_gen2.native_module import native_module

        _g2_canonical = native_module()
        compact, share = _g2_canonical.compact_values, _g2_canonical.share_field_sets
    except (ImportError, AttributeError) as error:
        if verify:
            raise RuntimeError("Requested verification requires the compiled extension") from error
        return shared_field_sets.configured_field_sets()
    return CompactHistory(compact, shared_field_sets.FieldSets(share, verify=verify_names), verify=verify)
