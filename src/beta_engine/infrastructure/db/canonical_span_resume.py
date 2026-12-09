"""Resumable SHA-256 of large proven canonical spans inside one operation.

A large span at the same path of consecutive Saved texts (an append-only
history such as a sporting checkpoint) usually starts with a long run of the
same bytes. Inside one operation scope, the SHA-256 state of the most recent
such span is kept at every ``_SPAN_STATE_STEP`` bytes, with that text's encoded
bytes. A later span at the same path resumes from the longest saved state whose
ENTIRE prefix is byte-for-byte equal to its own prefix (compared here with
memcmp, never inferred from a layout, a declared hash or a key), and hashes only
the rest: SHA-256 is a stream, so the digest is exactly the digest of the whole
span. The caller (``canonical_text``) passes only proven ASCII bytes of a
proven canonical text and the records of its current operation scope; nothing
is kept outside that scope.
"""

import hashlib

RESUMABLE_SPAN_CHARACTERS = 4 * 1024 * 1024
SPAN_STATES = "span_hash_states"
_SPAN_STATE_STEP = 8 * 1024 * 1024


def resumed_span_digest(record, text, data, node):
    """``(hex SHA-256 of data[node.start:node.end], record)`` for one span.

    ``data`` is the ASCII encoding of ``text`` (so character offsets are byte
    offsets); ``record`` is this operation's most recent record for the same
    path, or None. The returned record replaces it; it is None (and the digest
    is None) when the span has a \\u escape, so the caller drops its record.
    """
    start, end = node.start, node.end
    length = end - start
    states, shared = _shared_span_states(record, data, start, length)
    # A record exists only for a span without any \\u escape (see below), and
    # the first ``shared`` bytes here equal its first ``shared`` bytes, so an
    # escape can start only at the last shared byte or later.
    if text.find("\\u", start + max(shared - 1, 0), end) != -1:
        return None, None
    view = memoryview(data)
    state = states[-1][1].copy()  # saved states are never updated in place
    position = shared
    while position < length:
        step_end = min((position // _SPAN_STATE_STEP + 1) * _SPAN_STATE_STEP, length)
        state.update(view[start + position:start + step_end])
        position = step_end
        if position < length:
            states.append((position, state.copy()))
    return state.hexdigest(), (data, start, length, states)


def _shared_span_states(record, data, start, length):
    """Saved ``(offset, state)`` pairs valid for ``data[start:start + length]``.

    Returns those states (offset 0 first) and the largest saved offset whose
    whole prefix equals the recorded span's prefix, by direct byte comparison.
    """
    states = [(0, hashlib.sha256())]
    if record is None:
        return states, 0
    known_data, known_start, known_length, known_states = record
    usable = [(offset, state) for offset, state in known_states
              if 0 < offset <= min(length, known_length)]
    # Compare consecutive steps from the start: each shared byte is compared
    # once, and the first differing step ends the shared prefix.
    known_view = memoryview(known_data)
    shared, previous = 0, 0
    for offset, state in usable:
        if not data.startswith(known_view[known_start + previous:known_start + offset], start + previous):
            break
        states.append((offset, state))
        shared = previous = offset
    return states, shared
