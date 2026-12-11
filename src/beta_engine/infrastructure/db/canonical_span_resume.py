"""Resumable SHA-256 of large proven canonical spans inside one operation.

A large span at the same path of consecutive Saved texts (an append-only
history such as a sporting checkpoint) usually starts with a long run of the
same bytes. Inside one operation scope, the SHA-256 state of the most recent
such span is kept at every ``_SPAN_STATE_STEP`` characters, with that text. A
later span at the same path resumes from the longest saved state whose ENTIRE
prefix is character-for-character equal to its own prefix (compared here, never
inferred from a layout, a declared hash or a key), and hashes only the rest:
SHA-256 is a stream, so the digest is exactly the digest of the whole span. The
caller (``canonical_text``) passes only an ASCII proven canonical text (so its
character offsets are byte offsets of its UTF-8 encoding) and the records of
its current operation scope; nothing is kept outside that scope. Comparison and
hashing run piecewise (``text_regions``) without copying whole regions.
"""

import hashlib

from beta_engine.infrastructure.db.text_regions import regions_equal, sha256_update_text

RESUMABLE_SPAN_CHARACTERS = 4 * 1024 * 1024
SPAN_STATES = "span_hash_states"
_SPAN_STATE_STEP = 8 * 1024 * 1024


def resumed_span_digest(record, text, node):
    """``(hex SHA-256 of text[node.start:node.end] as UTF-8, record)`` for one span.

    ``text`` is an ASCII proven canonical text; ``record`` is this operation's
    most recent record for the same path, or None. The returned record replaces
    it; it is None (and the digest is None) when the span has a \\u escape, so
    the caller drops its record.
    """
    start, end = node.start, node.end
    length = end - start
    states, shared = _shared_span_states(record, text, start, length)
    # A record exists only for a span without any \\u escape (see below), and
    # the first ``shared`` characters here equal its first ``shared``
    # characters, so an escape can start only at the last shared one or later.
    if text.find("\\u", start + max(shared - 1, 0), end) != -1:
        return None, None
    state = states[-1][1].copy()  # saved states are never updated in place
    position = shared
    while position < length:
        step_end = min((position // _SPAN_STATE_STEP + 1) * _SPAN_STATE_STEP, length)
        sha256_update_text(state, text, start + position, start + step_end)
        position = step_end
        if position < length:
            states.append((position, state.copy()))
    return state.hexdigest(), (text, start, length, states)


def _shared_span_states(record, text, start, length):
    """Saved ``(offset, state)`` pairs valid for ``text[start:start + length]``.

    Returns those states (offset 0 first) and the largest saved offset whose
    whole prefix equals the recorded span's prefix, by direct comparison.
    """
    states = [(0, hashlib.sha256())]
    if record is None:
        return states, 0
    known_text, known_start, known_length, known_states = record
    usable = [(offset, state) for offset, state in known_states
              if 0 < offset <= min(length, known_length)]
    # Compare consecutive steps from the start: each shared character is
    # compared once, and the first differing step ends the shared prefix.
    shared, previous = 0, 0
    for offset, state in usable:
        starts = (start + previous, known_start + previous)
        if not regions_equal(text, known_text, starts, offset - previous):
            break
        states.append((offset, state))
        shared = previous = offset
    return states, shared
