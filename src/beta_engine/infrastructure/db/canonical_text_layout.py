"""Verify that stored JSON has its canonical form and record exact spans."""

from __future__ import annotations

import json
from json.decoder import scanstring
from json.encoder import encode_basestring_ascii

from beta_engine.infrastructure.db.text_regions import regions_equal

# Only containers at least this long get a recorded layout (and are descended
# into when they differ from the reference); smaller values are re-encoded.
LAYOUT_THRESHOLD = 16 * 1024
MAX_DEPTH = 8

_decoder = json.JSONDecoder()


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class Layout:
    """Spans of one proven-canonical text; children only for large containers."""

    __slots__ = ("start", "end", "keys", "items", "same")

    def __init__(self, start, end, keys=None, items=None, same=False):
        self.start = start
        self.end = end
        self.keys = keys    # dict: key -> Layout (objects)
        self.items = items  # list[Layout] (arrays)
        # True only where THIS proof found the span byte-identical to the
        # reference proof's value at the same path (see decode_sharing).
        self.same = same

    def child(self, key):
        if isinstance(key, int):
            return self.items[key] if self.items is not None and 0 <= key < len(self.items) else None
        return self.keys.get(key) if self.keys is not None else None


class _NotCanonical(Exception):
    pass


def _leaf(text, pos):
    """Decode one value and require its canonical re-encoding at ``pos``."""
    try:
        value, end = _decoder.raw_decode(text, pos)
    except (ValueError, RecursionError) as exc:
        raise _NotCanonical from exc
    try:
        encoded = _canonical(value)
    except (TypeError, ValueError, RecursionError) as exc:
        raise _NotCanonical from exc
    if end - pos != len(encoded) or not text.startswith(encoded, pos):
        raise _NotCanonical
    return end


def _same(text, pos, ref_text, ref):
    """Byte-equal to a proven-canonical reference value at ``pos``."""
    length = ref.end - ref.start
    end = pos + length
    if length <= 0 or end > len(text):
        return False
    # Numbers are not self-delimiting ("1" is a prefix of "12"): the value at
    # ``pos`` is exactly the reference segment only if a delimiter follows.
    if end < len(text) and text[end] not in ",]}":
        return False
    if length <= 64:
        return text[pos:end] == ref_text[ref.start:ref.end]
    # Piecewise for large spans: the same comparison without copying the
    # whole (up to ~100 MB) reference span into a new string first.
    return regions_equal(text, ref_text, (pos, ref.start), length)


def _value(text, pos, ref_text, ref, depth, hint=None):
    """Verify the value starting at ``pos``; return (end, Layout or None).

    ``hint`` (only without ``ref``) is a layout of a SIMILAR earlier value, for
    example the reference's last element of an array this value was appended
    to. It is a shape only: nothing is compared with or taken from it.
    """
    if ref is not None and _same(text, pos, ref_text, ref):
        end = pos + (ref.end - ref.start)
        # A reference value is a complete JSON value; the container grammar of
        # the caller checks the delimiter that must follow it.
        relocated = _relocated(ref, pos - ref.start)
        # Mark the match on a node of this proof (never on the reference's).
        return end, Layout(relocated.start, relocated.end, relocated.keys, relocated.items, same=True)
    if pos >= len(text):
        raise _NotCanonical
    opener = text[pos]
    if depth < MAX_DEPTH and opener == "{" and ref is not None and ref.keys is not None:
        return _object(text, pos, ref_text, ref, depth)
    if depth < MAX_DEPTH and opener == "[" and ref is not None and ref.items is not None:
        return _array(text, pos, ref_text, ref, depth)
    if (depth < MAX_DEPTH and hint is not None
            and (opener == "{" and hint.keys is not None or opener == "[" and hint.items is not None)):
        # A new value shaped like a large sibling: verify it in ONE walk with
        # the same strict container grammar as the reference path (each small
        # member re-encoded once). Decoding it whole first and then once more
        # for every enclosing layout level (``_container_layout``) decided the
        # same property with several decodes of the same characters. The
        # layout is kept with the original rule: large values only.
        end, layout = (_object if opener == "{" else _array)(text, pos, None, None, depth, _hint=hint)
        return end, (layout if end - pos >= LAYOUT_THRESHOLD else None)
    if depth < MAX_DEPTH and opener in "{[":
        # No usable reference: still record a layout for large containers so
        # that LATER texts can reuse this one. Small ones are re-encoded whole.
        end = _leaf(text, pos)
        if end - pos >= LAYOUT_THRESHOLD:
            return _container_layout(text, pos, end, depth)
        return end, None
    return _leaf(text, pos), None


def _relocated(ref, shift):
    if shift == 0:
        return ref
    keys = None if ref.keys is None else {k: _relocated(v, shift) for k, v in ref.keys.items()}
    items = None if ref.items is None else [_relocated(v, shift) for v in ref.items]
    return Layout(ref.start + shift, ref.end + shift, keys, items)


def _container_layout(text, start, end, depth):
    """Layout of an ALREADY re-encode-verified large container (spans only)."""
    if text[start] == "{":
        stop, layout = _object(text, start, None, None, depth, _verified=True)
    else:
        stop, layout = _array(text, start, None, None, depth, _verified=True)
    if stop != end:
        raise _NotCanonical
    return end, layout


def _verified_child(text, start, depth):
    """Record the shape of a large child of an already-proven container."""
    end = _skip(text, start)
    if end - start >= LAYOUT_THRESHOLD and depth < MAX_DEPTH and text[start] in "{[":
        return _container_layout(text, start, end, depth)
    return end, None


def _object(text, pos, ref_text, ref, depth, _verified=False, _hint=None):
    start = pos
    pos += 1
    keys = {}
    previous = None
    ref_keys = (ref.keys or {}) if ref is not None else {}
    hint_keys = (_hint.keys or {}) if _hint is not None else {}
    if text.startswith("}", pos):
        return pos + 1, Layout(start, pos + 1, keys=keys)
    while True:
        if not text.startswith('"', pos):
            raise _NotCanonical
        try:
            key, after_key = scanstring(text, pos + 1, True)
        except ValueError as exc:
            raise _NotCanonical from exc
        if encode_basestring_ascii(key) != text[pos:after_key]:
            raise _NotCanonical
        if previous is not None and not previous < key:
            raise _NotCanonical  # unsorted or duplicate key
        previous = key
        if not text.startswith(":", after_key):
            raise _NotCanonical
        value_start = after_key + 1
        if _verified:
            value_end, child = _verified_child(text, value_start, depth + 1)
        else:
            ref_child = ref_keys.get(key)
            value_end, child = _value(text, value_start, ref_text, ref_child, depth + 1,
                                      hint_keys.get(key) if ref_child is None else None)
        keys[key] = child if child is not None else Layout(value_start, value_end)
        if text.startswith(",", value_end):
            pos = value_end + 1
            continue
        if text.startswith("}", value_end):
            end = value_end + 1
            return end, Layout(start, end, keys=keys)
        raise _NotCanonical


def _array(text, pos, ref_text, ref, depth, _verified=False, _hint=None):
    start = pos
    pos += 1
    items = []
    ref_items = (ref.items or []) if ref is not None else []
    # Shapes for elements beyond the reference (an appended history entry):
    # the hint's element at the same index, else the last known element.
    hint_items = ((_hint.items or []) if _hint is not None else []) or ref_items
    if text.startswith("]", pos):
        return pos + 1, Layout(start, pos + 1, items=items)
    index = 0
    while True:
        if _verified:
            value_end, child = _verified_child(text, pos, depth + 1)
        elif index < len(ref_items):
            value_end, child = _value(text, pos, ref_text, ref_items[index], depth + 1)
        else:
            value_end, child = _value(text, pos, ref_text, None, depth + 1, _array_hint(hint_items, index))
        items.append(child if child is not None else Layout(pos, value_end))
        index += 1
        if text.startswith(",", value_end):
            pos = value_end + 1
            continue
        if text.startswith("]", value_end):
            end = value_end + 1
            return end, Layout(start, end, items=items)
        raise _NotCanonical


def _array_hint(items, index):
    if items:
        return items[min(index, len(items) - 1)]
    return None


def _skip(text, pos):
    """End of the value at ``pos`` inside text already proven canonical."""
    try:
        return _decoder.raw_decode(text, pos)[1]
    except (ValueError, RecursionError) as exc:
        raise _NotCanonical from exc


def canonical_layout(text, ref_text, ref):
    """Return the exact layout of a complete canonical string, or None."""
    try:
        end, layout = _value(text, 0, ref_text, ref, 0)
    except _NotCanonical:
        return None
    if end != len(text):
        return None
    return layout if layout is not None else Layout(0, end)
