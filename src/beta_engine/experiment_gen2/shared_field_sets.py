"""Opt-in: equal ``__pydantic_fields_set__`` sets of models are one object.

Every decoded or simulated model owns a Python set of the names of its fields.
A set takes 216 to 728 bytes and more, and an open checkpoint of S1 W15 holds
4.45 million of them (2.1 GB of 4.3 GB) with only 77 distinct contents.

Only the set object is shared, never a model or a value:

* pydantic only ever adds the name of an assigned field to the set. A frozen
  model rejects the assignment. A model that can change takes part only while
  its set already names every declared field, so there is nothing to add;
  classes that allow extra names are left alone. ``model_copy``, ``copy`` and
  ``deepcopy`` copy the set before they change it.
* The new set is equal to the one it replaces, so ``exclude_unset`` dumps,
  comparisons and validators see the same names.
* The shared sets are private copies. Every call first proves that none of
  them has changed since it was created and fails closed otherwise.

``SQUASH_GEN2_SHARED_FIELD_SETS=1`` enables it. Without the compiled extension
Python does the same, because an open window of a late season does not fit into
a computer with 8 GB otherwise. ``verify`` also compares every model's names
before and after and requires the extension.
"""

import os

from pydantic import BaseModel

from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_SHARED_FIELD_SETS"
_SLOT = BaseModel.__dict__["__pydantic_fields_set__"]
_VALUES = frozenset((float, int, str, bool, type(None)))


def _entry(model):
    """What ``share_field_sets`` may do with one class, see its native source."""
    if model.model_config.get("frozen"):
        return ()
    if model.model_config.get("extra") == "allow":
        return None
    return [set(model.model_fields)]


def _models(root):
    pending, seen = [root], set()
    while pending:
        value = pending.pop()
        if isinstance(value, BaseModel):
            if id(value) not in seen:
                seen.add(id(value))
                yield value
                pending.extend(value.__dict__.values())
        elif type(value) in (tuple, list):
            pending.extend(value)
        elif type(value) is dict:
            pending.extend(value.values())


def _share_in_python(root, table, base, slot, entry_of):
    """``share_field_sets`` of the extension, see its native source."""
    replaced, pending = 0, [root]
    while pending:
        value = pending.pop()
        kind = type(value)
        if kind in _VALUES:
            continue
        if kind is tuple or kind is list:
            pending.extend(value)
            continue
        if kind is dict:
            pending.extend(value.values())
            continue
        if not issubclass(kind, base):
            continue
        known = table.get(kind, table)
        if known is table:
            known = table[kind] = entry_of(kind)
        current = getattr(value, "__pydantic_fields_set__", None)
        if known is not None and type(current) is set:
            shared = next((names for names in known if names is current or names == current), None)
            if shared is current:
                continue  # visited before, and so were its values
            if shared is None and type(known) is tuple:
                shared = set(current)
                table[kind] = (*known, shared)
            if shared is not None:
                slot.__set__(value, shared)
                replaced += 1
        pending.extend(value.__dict__.values())
    return replaced


class FieldSets:
    """Shared sets of one runtime, bounded by the number of model classes."""

    def __init__(self, share, *, verify=False):
        self.verify = verify
        self.replaced = 0
        self._share = share
        self._table = {}  # class -> its shared sets, None for a class left alone
        self._expected = {}  # class -> frozen copies of the same sets

    def require_unchanged(self):
        """Fail closed when any shared set differs from its creation."""
        for model, names in self._expected.items():
            if tuple(self._table[model]) != names:
                raise G2IntegrityError("A shared set of model field names was changed")

    def named(self, model, names):
        """The shared set with these names, or None if instances of ``model`` keep their own."""
        if model not in self._table:
            self._table[model] = _entry(model)
        sets = self._table[model]
        if sets is None:
            return None
        shared = next((known for known in sets if known == names), None)
        if shared is None and type(sets) is tuple:
            shared = set(names)
            sets = self._table[model] = (*sets, shared)
        # A set that is already known keeps its first proof, so a change stays visible.
        known = self._expected.get(model, ())
        self._expected[model] = (*known, *(frozenset(added) for added in tuple(sets)[len(known):]))
        return shared

    def share(self, root):
        """Share the sets of the models below ``root``; returns ``root``."""
        self.require_unchanged()
        before = [(model, frozenset(model.model_fields_set)) for model in _models(root)] if self.verify else ()
        try:
            self.replaced += self._share(root, self._table, BaseModel, _SLOT, _entry)
        finally:  # an interrupted walk has shared sets too, which are not "changed"
            for model, sets in self._table.items():
                if sets is not None and len(self._expected.get(model, ())) != len(sets):
                    self._expected[model] = tuple(frozenset(names) for names in sets)
        if any(model.model_fields_set != names for model, names in before):
            raise G2IntegrityError("Sharing changed the field names of a model")
        return root


def configured_field_sets(current=None):
    """The runtime's ``FieldSets`` under the current switch, or None without it."""
    mode = os.environ.get(FLAG)
    if mode not in {"1", "verify"}:
        return None
    if current is not None and current.verify == (mode == "verify"):
        return current
    try:
        from beta_engine.experiment_gen2.native_module import native_module

        _g2_canonical = native_module()
        share = _g2_canonical.share_field_sets
    except (ImportError, AttributeError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled extension") from error
        share = _share_in_python
    return FieldSets(share, verify=mode == "verify")
