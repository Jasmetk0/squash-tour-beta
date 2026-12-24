"""Exact canonical JSON of sporting-record collections, shared by VALUE in one replay.

A native sporting replay fingerprints the same 57-attribute player records
again and again: every Global Slot freezes the whole roster (its snapshot
fingerprint and its checkpoint event), every sporting week carries four
rosters (completed, developed, recovered, target), and a cold read hashes both
the decoded Saved checkpoint and the replayed one. On the W16 fixture 85,760
records in one checkpoint hold only 16,529 distinct values, yet each was
dumped and canonically encoded separately (about a third of the HEAD replay).
Accepted continuation matches (``CalendarContinuationMatch``) are repeated the
same way between slot events and later checkpoints, and are shared likewise.

The canonical text is unchanged: ``json.dumps(model.model_dump(mode="json"),
sort_keys=True, separators=(",", ":"), ensure_ascii=False)``. It is composed
here from exactly the same pieces:

* A JSON object with sorted keys is ``{`` + ``,``-joined ``key:value`` members
  in sorted key order, each value encoded independently with the same
  settings; an array is ``[`` + ``,``-joined element encodings + ``]``.
* A model field holding a tuple of values of EXACTLY the declared value type
  (no subclass) is serialized by the parent's json-mode serializer as the list
  of each record's own ``model_dump(mode="json")``. Composition is used only
  when the model and the composed field have no custom/computed serializer and
  no ``exclude``/``exclude_if``; anything else takes the original full path.
* A record's canonical bytes are memoized under the SHA-256 of the record's
  CURRENT ``pydantic_core.to_json`` text (by_alias False, NaN/Infinity as
  constants) plus its exact type. ``to_json`` and ``model_dump(mode="json")``
  run the same json-mode serializer, and JSON text is injective on json-mode
  values (``1``/``1.0``/``true`` and ``-0.0``/``0.0`` stay distinct), so equal
  keys mean equal canonical encodings (the same argument as
  ``checkpoint_prefix_memo``). The key is computed from the object as it is
  now; it does not depend on where the object came from or on it never having
  been mutated.

The memo lives only inside ``replay_value_scope`` (the private memo of one
verification replay). Outside it every caller runs its original code. It is
never a validation proof, never decides acceptance, never crosses a replay or
request and is never persisted; it only avoids re-encoding a value already
encoded in this replay. It is bounded by total retained bytes.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import typing
import weakref
from contextvars import ContextVar

from pydantic_core import to_json

from beta_engine.domain.replay_scope import active_memo

MAX_RECORD_BYTES = 256 * 1024 * 1024
MAX_RECORD_IDENTITIES = 262144

_PLAN_CACHE: dict = {}
_PLANS_IN_PROGRESS: set = set()
_TYPE_PREFIX: dict[type, bytes] = {}
_KEY_BYTES_CACHE: dict[str, bytes] = {}
_KEY_BYTES_CACHE_LIMIT = 4096


# Set only inside an explicitly configured internal L5 step.
scoped_writer = ContextVar("scoped_canonical_writer", default=None)
# An internal step alone chooses its encoder. Some of them, like an audit replay,
# choose the ordinary one on purpose, and no process-wide setting may replace it.
internal_step = ContextVar("internal_canonical_step", default=False)

# Opt-in for every other canonical encoding of this process, whichever thread
# asks for it: ``SQUASH_COMPILED_CANONICAL=on|verify``. The compiled writer
# returns the same bytes or declines the value, and ``verify`` compares each
# result with the ordinary encoding. Read once, at the first encoding.
PROCESS_WRITER_SETTING = "SQUASH_COMPILED_CANONICAL"
_UNREAD = object()
_process_writer = _UNREAD


def current_writer():
    """The writer of this internal step, else the opted-in one of the process."""
    global _process_writer
    writer = scoped_writer.get()
    if writer is not None or internal_step.get():
        return writer
    if _process_writer is _UNREAD:
        mode = os.environ.get(PROCESS_WRITER_SETTING) or "off"
        if mode == "off":
            _process_writer = None
        else:
            from beta_engine.experiment_gen2.native_encoding import process_writer

            _process_writer = process_writer(mode)
    return _process_writer


def canonical_bytes(value) -> bytes:
    """The project-wide canonical encoding (``canonical_hash`` input)."""
    writer = current_writer()
    if writer is not None:
        data = writer(value)
        if data is not None:
            return data
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def model_writer():
    """The active writer's exact encoder of complete models, or None.

    ``encoder(model)`` returns ``canonical_bytes(model.model_dump(mode="json"))``
    of the value as it is now, or None where the ordinary dump is needed.
    """
    return getattr(current_writer(), "model", None)


def dumped_bytes(value) -> bytes:
    """``canonical_bytes(value.model_dump(mode="json"))`` without the dump when possible."""
    encode = model_writer()
    data = encode(value) if encode is not None else None
    return canonical_bytes(value.model_dump(mode="json")) if data is None else data


def dumped_hash(value) -> str:
    """``canonical_hash(value.model_dump(mode="json"))`` without the dump when possible."""
    return hashlib.sha256(dumped_bytes(value)).hexdigest()


def _ascii_written(encode, value):
    """The bytes of the active writer where the ASCII form is the same, or None."""
    try:
        data = encode(value) if encode is not None else None
    except UnicodeEncodeError:  # only the escaped form can hold a lone surrogate
        return None
    # ``ensure_ascii`` escapes every character outside of " " to "~".
    return data if data is not None and data.isascii() and b"\x7f" not in data else None


def ascii_hash(value) -> str:
    """SHA-256 of ``json.dumps(value, sort_keys=True, separators=(",", ":"))``, the older ASCII form."""
    data = _ascii_written(scoped_writer.get(), value)
    if data is None:
        data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def ascii_model_hash(value) -> str:
    """``ascii_hash(value.model_dump(mode="json"))`` without the dump when possible."""
    data = _ascii_written(model_writer(), value)
    if data is None:
        return ascii_hash(value.model_dump(mode="json"))
    return hashlib.sha256(data).hexdigest()


_VALUE_TYPES: tuple = ()


def _value_types():
    """Exact element types whose canonical encodings are shared by value."""
    global _VALUE_TYPES
    if not _VALUE_TYPES:
        from beta_engine.domain.players.calendar_continuation_match import (
            CalendarContinuationMatch,
        )
        from beta_engine.domain.players.sporting import PlayerSportingRecord

        _VALUE_TYPES = (PlayerSportingRecord, CalendarContinuationMatch)
    return _VALUE_TYPES


def _record_memo():
    memo = active_memo()
    if memo is None:
        return None
    records = memo.get("canonical_records")
    if records is None:
        records = memo["canonical_records"] = {"values": {}, "bytes": 0, "ids": {}}
    return records


def _plain_record_bytes(record) -> bytes:
    return dumped_bytes(record)


def _entry(record, records):
    """Return a value key and its encoding, without pinning bytes via identities."""
    known = records["ids"].get(id(record))
    if known is not None and known[0]() is record:
        entry = records["values"].get(known[1])
        if entry is not None:
            return known[1], entry
    digest = _value_key(record)
    if digest is None:
        return None, None
    entry = _value_entry(record, digest, records)
    if records["values"].get(digest) is entry:
        _remember_identity(record, digest, records)
    return digest, entry


def _value_key(record):
    """SHA-256 of the record type and its CURRENT json-mode text, or None."""
    try:
        text = to_json(record, by_alias=False, inf_nan_mode="constants")
    except ValueError:  # e.g. a lone surrogate: the original path decides
        return None
    cls = type(record)
    prefix = _TYPE_PREFIX.get(cls)
    if prefix is None:
        prefix = cls.__qualname__.encode() + b"\0"
        _TYPE_PREFIX[cls] = prefix
    digest = hashlib.sha256(prefix)
    digest.update(text)
    return digest.digest()


def _entry_size(entry):
    return len(entry[0]) + len(entry[1] or b"")


def _value_entry(record, digest, records):
    values = records["values"]
    entry = values.get(digest)
    if entry is not None:
        return entry
    entry = [_plain_record_bytes(record), None]
    size = _entry_size(entry)
    if size > MAX_RECORD_BYTES:
        return entry
    while records["bytes"] + size > MAX_RECORD_BYTES and values:
        oldest = values.pop(next(iter(values)))
        records["bytes"] -= _entry_size(oldest)
    values[digest] = entry
    records["bytes"] += size
    return entry


def _remember_identity(record, digest, records):
    ids = records["ids"]
    ids[id(record)] = (weakref.ref(record), digest)
    while len(ids) > MAX_RECORD_IDENTITIES:
        ids.pop(next(iter(ids)))


def _core(digest, entry, records) -> bytes:
    if entry[1] is not None:
        return entry[1]
    core = to_json(json.loads(entry[0]), inf_nan_mode="constants")
    if (records["values"].get(digest) is entry
            and records["bytes"] + len(core) <= MAX_RECORD_BYTES):
        entry[1] = core
        records["bytes"] += len(core)
    return core


def record_bytes(record, records=None) -> bytes:
    """``canonical_bytes(record.model_dump(mode="json"))`` for an exact shared value type."""
    records = records if records is not None else _record_memo()
    _, entry = (_entry(record, records)
                if records is not None and type(record) in _value_types() else (None, None))
    return entry[0] if entry is not None else _plain_record_bytes(record)


def _record_pair(record, records, with_core):
    """``(canonical bytes, core bytes or None)`` of one exact shared value."""
    digest, entry = _entry(record, records)
    if entry is None:
        canonical = _plain_record_bytes(record)
        return canonical, (to_json(json.loads(canonical), inf_nan_mode="constants") if with_core else None)
    return entry[0], (_core(digest, entry, records) if with_core else None)


def _exact_records(items, element=None) -> bool:
    """A tuple whose items all have exactly ``element`` (default: player record) type."""
    element = element if element is not None else _value_types()[0]
    return type(items) is tuple and all(type(item) is element for item in items)


def _written_records(items) -> list | None:
    """The current encoding of every item by the compiled model writer, or None.

    The writer reads a record in less time than the shared memo needs to prove
    that a remembered encoding still belongs to its current value.
    """
    encode = model_writer()
    if encode is None:
        return None
    written = []
    for item in items:
        data = encode(item)
        if data is None:
            return None
        written.append(data)
    return written


def written_records(items) -> list | None:
    """The canonical bytes of each exact player record by the compiled writer, or None."""
    return _written_records(items) if _exact_records(items) else None


def records_array_bytes(items, records=None) -> bytes | None:
    """Canonical JSON array of exact player records, or None (caller takes its original path)."""
    written = written_records(items)
    if written is not None:
        return b"[" + b",".join(written) + b"]"
    if not _exact_records(items):
        return None
    records = records if records is not None else _record_memo()
    if records is None:
        return None
    return b"[" + b",".join(record_bytes(item, records) for item in items) + b"]"


def records_hash(items) -> str | None:
    """``canonical_hash([r.model_dump(mode="json") for r in items])`` or None."""
    encoded = records_array_bytes(items)
    return None if encoded is None else hashlib.sha256(encoded).hexdigest()


def _no_custom_serialization(model) -> bool:
    decorators = model.__pydantic_decorators__
    return not (model.model_computed_fields or decorators.model_serializers or decorators.field_serializers)


def _record_element(annotation):
    """The shared value type of a ``tuple[X, ...]`` annotation, or None."""
    if typing.get_origin(annotation) is not tuple:
        return None
    args = typing.get_args(annotation)
    if args[1:] != (Ellipsis,):
        return None
    return args[0] if args[0] in _value_types() else None


def _nested_model(annotation, owner):
    """``annotation`` when it is exactly a composable model type (not ``owner``), or None."""
    from pydantic import BaseModel

    composable = (isinstance(annotation, type) and issubclass(annotation, BaseModel)
                  and annotation is not owner and _plan(annotation) is not None)
    return annotation if composable else None


def _build_plan(model):
    if not _no_custom_serialization(model):
        return None
    record_fields, nested = [], {}
    for name, field in model.model_fields.items():
        if field.exclude is not None or field.exclude_if is not None:
            continue
        element = _record_element(field.annotation)
        if element is not None:
            record_fields.append((name, element))
        elif _nested_model(field.annotation, model) is not None:
            nested[name] = field.annotation
    return (tuple(record_fields), nested) if record_fields or nested else None


def _plan(model):
    """``(record fields, nested composable fields)`` of an exact model type, or None.

    A nested field is composable when its annotation is exactly a model type
    that itself has a plan (checked recursively; the runtime value must then
    be of exactly that type). A model met again while its own plan is being
    built (self reference) is never composed.
    """
    if model in _PLAN_CACHE:
        return _PLAN_CACHE[model]
    if model in _PLANS_IN_PROGRESS:
        return None
    _PLANS_IN_PROGRESS.add(model)
    try:
        plan = _build_plan(model)
    finally:
        _PLANS_IN_PROGRESS.discard(model)
    _PLAN_CACHE[model] = plan
    return plan


def _scalar_members(value, composed, with_core):
    """Canonical (and core) bytes of every member outside the composed fields, or None."""
    body = value.model_dump(mode="json", exclude=composed)
    if composed & set(body) or not set(body) <= set(type(value).model_fields):
        return None
    members = {key: canonical_bytes(item) for key, item in body.items()}
    cores = ({key: to_json(json.loads(encoded), inf_nan_mode="constants") for key, encoded in members.items()}
             if with_core else None)
    return members, cores


def _record_field(items, element, records, with_core):
    """``(array bytes, core array bytes or None)`` of one record field, or None."""
    if not _exact_records(items, element):
        return None
    written = None if with_core else _written_records(items)
    if written is not None:
        return b"[" + b",".join(written) + b"]", None
    pairs = [_record_pair(item, records, with_core) for item in items]
    canonical = b"[" + b",".join(pair[0] for pair in pairs) + b"]"
    core = b"[" + b",".join(pair[1] for pair in pairs) + b"]" if with_core else None
    return canonical, core


def _nested_field(child, expected, records, with_core):
    """``_compose`` of a nested model of exactly the planned type, or None."""
    return _compose(child, records, with_core) if type(child) is expected else None


def _composed_members(value, plan, records, with_core):
    """Members and cores of ``value`` with every planned field composed, or None."""
    record_fields, nested = plan
    scalar = _scalar_members(value, {name for name, _ in record_fields} | set(nested), with_core)
    if scalar is None:
        return None
    members, cores = scalar
    # Lazy, in plan order: the first field that cannot be composed stops the walk.
    fields = itertools.chain(
        ((name, _record_field(getattr(value, name), element, records, with_core))
         for name, element in record_fields),
        ((name, _nested_field(getattr(value, name), expected, records, with_core))
         for name, expected in nested.items()),
    )
    for name, encoded in fields:
        if encoded is None:
            return None
        members[name] = encoded[0]
        if with_core:
            cores[name] = encoded[1]
    return members, cores


def _compose(value, records, with_core):
    """``(canonical bytes, core bytes or None)`` of ``value``'s json-mode dump, or None.

    ``core`` is ``to_json(json.loads(canonical), inf_nan_mode="constants")``,
    composed from the same members (sorted keys, compact separators).
    """
    plan = _plan(type(value))
    composed = None if plan is None else _composed_members(value, plan, records, with_core)
    if composed is None:
        return None
    members, cores = composed
    core = (b"{" + b",".join(to_json(key) + b":" + cores[key] for key in sorted(cores)) + b"}"
            if with_core else None)
    return join_object(members), core


def _cached_key_bytes(key) -> bytes:
    if type(key) is str:
        cached = _KEY_BYTES_CACHE.get(key)
        if cached is not None:
            return cached
        encoded = json.dumps(key, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        if len(_KEY_BYTES_CACHE) < _KEY_BYTES_CACHE_LIMIT:
            _KEY_BYTES_CACHE[key] = encoded
        return encoded
    return json.dumps(key, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def join_object(members: dict) -> bytes:
    """``{`` + sorted ``key:value`` members + ``}`` (values already encoded)."""
    if scoped_writer.get() is not None:
        return b"{" + b",".join(canonical_bytes(key) + b":" + members[key] for key in sorted(members)) + b"}"
    return b"{" + b",".join(_cached_key_bytes(key) + b":" + members[key] for key in sorted(members)) + b"}"


def model_bytes(value) -> bytes:
    """``canonical_bytes(value.model_dump(mode="json"))``, composed when possible."""
    records = _record_memo()
    if records is not None:
        encoded = _compose(value, records, False)
        if encoded is not None:
            return encoded[0]
    return canonical_bytes(value.model_dump(mode="json"))


def model_hash(value) -> str:
    """``canonical_hash(value.model_dump(mode="json"))``, composed when possible."""
    return hashlib.sha256(model_bytes(value)).hexdigest()


def model_bytes_and_core(value) -> tuple[bytes, bytes]:
    """``(model_bytes(value), to_json(json.loads(model_bytes(value)), inf_nan_mode="constants"))``.

    May raise ``TypeError``/``ValueError`` from ``to_json`` exactly as that
    expression does (callers already handle both).
    """
    records = _record_memo()
    if records is not None:
        encoded = _compose(value, records, True)
        if encoded is not None:
            return encoded
    canonical = canonical_bytes(value.model_dump(mode="json"))
    return canonical, to_json(json.loads(canonical), inf_nan_mode="constants")
