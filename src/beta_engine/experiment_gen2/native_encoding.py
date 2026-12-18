"""Opt-in local byte writer for a private L5 command. Never build on import."""

from contextlib import contextmanager, nullcontext
import json
import os
import sys
from threading import get_ident

from beta_engine.domain.canonical_records import scoped_writer
from beta_engine.experiment_gen2.native_target import supported_target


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
        if type(raw) is not bytes:
            raise TypeError("Invalid native canonical result type")
        if self.verify:
            expected = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
            if raw != expected:
                raise ValueError("Native canonical encoding mismatch")
            self.stats["verified"] = self.stats.get("verified", 0) + 1
        self.stats["calls"] = self.stats.get("calls", 0) + 1
        self.stats["bytes"] = self.stats.get("bytes", 0) + len(raw)
        return raw


def _load():
    if not supported_target():
        raise ImportError("Unsupported CPython build or platform")
    from beta_engine.experiment_gen2 import _g2_canonical

    if _g2_canonical.WRITER_API != 1 or _g2_canonical.PY_MINOR != sys.version_info.minor:
        raise ImportError("Incompatible canonical writer")
    return _g2_canonical.encode


def _writer_for(mode, read_stats):
    if mode not in {"on", "verify"}:
        return None
    try:
        encoder = _load()
    except (ImportError, AttributeError, OSError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled canonical writer") from error
        return None
    return LocalWriter(encoder, mode == "verify", read_stats())


def configured_writer(store):
    mode = os.environ.get("G2_CPP_CANONICAL")
    if mode not in {"on", "verify"}:
        return None
    return _writer_for(mode, lambda: store.serial_encoding_stats)


def configured_checkpoint_writer(mode, store):
    """Explicit one-open diagnostic; never changes the private command writer."""
    if mode not in {"off", "on", "verify"}:
        raise ValueError("invalid initial checkpoint writer mode")
    if mode == "off":
        return None
    return _writer_for(mode, lambda: store.initial_checkpoint_encoding_stats)


@contextmanager
def _activate(writer):
    # Context copies retain the bound function. Invalidate the captured
    # reference on exit as well as resetting this caller's ContextVar.
    owner = get_ident()

    def current(value):
        return writer(value) if writer is not None and get_ident() == owner else None

    token = scoped_writer.set(current if writer is not None else None)
    try:
        yield
    finally:
        writer = None
        scoped_writer.reset(token)


def active_writer(writer):
    if writer is None and scoped_writer.get() is None:
        return nullcontext()
    return _activate(writer)
