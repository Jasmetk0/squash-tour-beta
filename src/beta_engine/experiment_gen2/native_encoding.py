"""Experimental byte writer for a private L5 command. Never build on import."""

from contextlib import contextmanager, nullcontext
import json
import os

from beta_engine.domain.canonical_records import scoped_writer


class LocalWriter:
    def __init__(self, encoder, verify, stats):
        self.encoder = encoder
        self.verify = verify
        self.stats = stats

    def __call__(self, value):
        raw = self.encoder(value)
        if raw is None:
            self.stats["fallback"] = self.stats.get("fallback", 0) + 1
            return None
        if self.verify:
            expected = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
            if raw != expected:
                raise ValueError("Native canonical encoding mismatch")
            self.stats["verified"] = self.stats.get("verified", 0) + 1
        self.stats["calls"] = self.stats.get("calls", 0) + 1
        self.stats["bytes"] = self.stats.get("bytes", 0) + len(raw)
        return raw


def configured_writer(store):
    mode = os.environ.get("G2_CPP_CANONICAL")
    if mode not in {"on", "verify"}:
        return None
    try:
        from beta_engine.experiment_gen2 import _g2_canonical
    except ImportError:
        return None
    return LocalWriter(_g2_canonical.encode, mode == "verify", store.serial_encoding_stats)


@contextmanager
def _activate(writer):
    token = scoped_writer.set(writer)
    try:
        yield
    finally:
        scoped_writer.reset(token)


def active_writer(writer):
    if writer is None and scoped_writer.get() is None:
        return nullcontext()
    return _activate(writer)
