"""Opt-in: prove with binary content that a finished match has not changed.

One command fingerprints the same terminal matches several times. Every reuse of
a known digest first proves the complete current match again. So far that proof
is the canonical JSON text of the match and its SHA-256, about 1 MB for each.

This guard is the SHA-256 of the same complete content in a plain binary form:
every class, field, value, item and order, floats by their bits. It is written
from the live objects at every use and never remembered for an object. Equal
bytes mean equal content, so equal canonical text. It is only compared with
other guards of this process and never stored or shown.

A match with anything but declared fields of ordinary models gets no guard, and
the caller proves its canonical text as before.

``SQUASH_GEN2_CONTENT_GUARD=1`` enables it where the compiled extension offers
it. A Replay uses it without the switch, ``0`` returns to the texts. ``verify``
also builds the canonical text at every use and fails if one guard ever stands
for two different texts.
"""

import hashlib
import os

from beta_engine.domain.canonical_records import dumped_bytes
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.experiment_gen2.graph_codec import class_table
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_CONTENT_GUARD"


class ContentGuard:
    def __init__(self, native, *, verify=False):
        self.verify = verify
        self.uses = 0
        self._native = native
        self._table, _ = class_table(native, CalendarContinuationMatch)
        self._texts = {}  # guard -> digest of the canonical text, only for ``verify``

    def __call__(self, record):
        content = self._native.content_bytes(self._table, record)
        if content is None:
            return None
        self.uses += 1
        guard = hashlib.sha256(content).digest()
        if self.verify:
            text = hashlib.sha256(dumped_bytes(record)).digest()
            if self._texts.setdefault(guard, text) != text:
                raise G2IntegrityError("One content guard stands for two canonical texts")
        return guard


def configured_guard(current=None, *, default=None):
    """The guard of the current switch, or of ``default`` without one, or None."""
    mode = os.environ.get(FLAG) or default
    if mode not in {"1", "verify"}:
        return None
    if current is not None and current.verify == (mode == "verify"):
        return current
    try:
        from beta_engine.experiment_gen2.native_module import native_module

        _g2_canonical = native_module()
        _g2_canonical.content_bytes, _g2_canonical.graph_table
    except (ImportError, AttributeError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled extension") from error
        return None
    return ContentGuard(_g2_canonical, verify=mode == "verify")
