"""Opt-in local byte writer for a private L5 command. Never build on import."""

from contextlib import contextmanager, nullcontext
import json
import os
import sys
from threading import get_ident

from beta_engine.domain.canonical_records import internal_step, scoped_writer
from beta_engine.experiment_gen2.native_target import supported_target


class LocalWriter:
    def __init__(self, encoder, verify, stats, models=None):
        self.encoder = encoder
        self.models = models  # optional ModelEncoder of the same compiled build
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

    def model(self, value, exclude=()):
        """Canonical bytes of ``value.model_dump(mode="json", exclude=set(exclude))``, or None.

        None means the caller has to dump the model itself. It is not an error
        and says nothing about the value.
        """
        raw = self.models(value, exclude) if self.models is not None else None
        if raw is None:
            return None
        if type(raw) is not bytes:
            raise TypeError("Invalid native canonical result type")
        if self.verify:
            dump = value.model_dump(mode="json", exclude=set(exclude))
            if raw != json.dumps(dump, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode():
                raise ValueError("Native canonical model encoding mismatch")
            self.stats["verified"] = self.stats.get("verified", 0) + 1
        self.stats["calls"] = self.stats.get("calls", 0) + 1
        self.stats["models"] = self.stats.get("models", 0) + 1
        self.stats["bytes"] = self.stats.get("bytes", 0) + len(raw)
        return raw


def _load():
    if not supported_target():
        raise ImportError("Unsupported CPython build or platform")
    from beta_engine.experiment_gen2 import _g2_canonical

    if _g2_canonical.WRITER_API != 1 or _g2_canonical.PY_MINOR != sys.version_info.minor:
        raise ImportError("Incompatible canonical writer")
    return _g2_canonical.encode


def _load_models():
    """The model encoder of this build, or None for a build that predates it."""
    from beta_engine.experiment_gen2 import _g2_canonical

    if getattr(_g2_canonical, "MODEL_API", None) != 1:
        return None
    from beta_engine.experiment_gen2.model_encoding import ModelEncoder

    return ModelEncoder(_g2_canonical)


def configured_writer(store):
    mode = os.environ.get("G2_CPP_CANONICAL")
    if mode not in {"on", "verify"}:
        return None
    try:
        encoder = _load()
    except (ImportError, AttributeError, OSError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled canonical writer") from error
        return None
    return LocalWriter(encoder, mode == "verify", store.serial_encoding_stats, _load_models())


def process_writer(mode):
    """The writer of ``canonical_records.current_writer`` outside an internal step."""
    if mode not in {"on", "verify"}:
        # Not a ValueError: the first hash may happen inside a model validator.
        raise RuntimeError(f"Unknown compiled canonical mode: {mode}")
    try:
        encoder = _load()
    except (ImportError, AttributeError, OSError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled canonical writer") from error
        return None
    return LocalWriter(encoder, mode == "verify", {}, _load_models())


@contextmanager
def _activate(writer):
    # Context copies retain the bound function. Invalidate the captured
    # reference on exit as well as resetting this caller's ContextVar.
    owner = get_ident()

    def current(value):
        return writer(value) if writer is not None and get_ident() == owner else None

    def current_model(value, exclude=()):
        # Any other registered writer is a plain callable without this method.
        encode = getattr(writer, "model", None)
        return encode(value, exclude) if encode is not None and get_ident() == owner else None

    current.model = current_model
    token = scoped_writer.set(current if writer is not None else None)
    step = internal_step.set(True)
    try:
        yield
    finally:
        writer = None
        internal_step.reset(step)
        scoped_writer.reset(token)


def active_writer(writer):
    if writer is None and scoped_writer.get() is None and internal_step.get():
        return nullcontext()
    return _activate(writer)
