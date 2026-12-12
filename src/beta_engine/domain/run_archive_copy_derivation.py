"""Bounded reuse of a pure expected archive derivation, never of live validity."""

from __future__ import annotations

from beta_engine.domain.run_branch_archive import decode, encode

MAX_DERIVATION_BYTES = 16 * 1024 * 1024


class CopyOriginDerivations:
    """One immutable expectation, owned by a caller's existing read scope.

    The caller keys this value by the complete actual boundary record. Every
    use still reads and compares the current Saved rows and audits. Serialized
    storage prevents a consumer from changing the next caller's expectation.
    """

    def __init__(self):
        self._entry = None

    def get(self, signature):
        if self._entry is None:
            return None
        key, encoded = self._entry
        if key != signature:
            return None
        return decode(encoded)

    def put(self, signature, expected):
        encoded = encode(expected)
        self._entry = None
        if len(encoded) <= MAX_DERIVATION_BYTES:
            self._entry = signature, encoded
