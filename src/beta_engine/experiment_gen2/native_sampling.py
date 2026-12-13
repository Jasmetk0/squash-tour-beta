"""Opt-in first samples of exactly seven independent streams in one live segment."""

from contextlib import contextmanager, nullcontext
import os
import sys
from threading import get_ident

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.matches.segment_stream import segment_provider
from beta_engine.experiment_gen2.native_target import supported_target


class _First:
    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value

    def random(self):
        value, self.value = self.value, None
        if value is None:
            raise RuntimeError("Segment child requested a second draw")
        return value

    def uniform(self, lower, upper):
        return lower + (upper - lower) * self.random()


class _Segment:
    __slots__ = ("paths", "values", "index", "child")

    def __init__(self, paths, values):
        self.paths, self.values = paths, values
        self.index, self.child = 0, None

    def branch(self, scope, *parts):
        if self.child is not None and self.child.value is not None:
            raise RuntimeError("Unused segment draw")
        if scope is not SeedScope.MATCH or self.index >= len(self.paths) or self.paths[self.index] != parts:
            raise RuntimeError("Unexpected segment branch or draw order")
        self.child = _First(self.values[self.index])
        self.index += 1
        return self.child


class SegmentSampler:
    """Derive in the ordinary order, then consume in place in the existing rally loop."""

    def __init__(self, batch, stats, verify=False):
        self.batch = batch
        self.stats = stats
        self.verify = verify

    def __call__(self, source, player_ids):
        paths = (("effort", player_ids[0]), ("effort", player_ids[1]), ("transition",),
                 ("pace",), ("shots",), ("duration",), ("closure",))
        if type(source) is not DeterministicRng or not all(type(pid) is str for pid in player_ids):
            return source
        packed = source.child_digest_bytes(SeedScope.MATCH, paths)
        values = self.batch(packed)
        if values is None:
            self.stats["segment_fallback"] = self.stats.get("segment_fallback", 0) + 1
            return source
        if type(values) is not tuple or len(values) != len(paths) or not all(
            type(x) is float and 0.0 <= x < 1.0 for x in values
        ):
            raise RuntimeError("Invalid native segment values")
        if self.verify:
            seeds = tuple(source.derive(SeedScope.MATCH, *path) for path in paths)
            if packed != b"".join(seed.value.to_bytes(16, "big") for seed in seeds):
                raise RuntimeError("Segment seed material differs from Python")
            expected = tuple(DeterministicRng(seed).random() for seed in seeds)
            if values != expected:
                raise RuntimeError("Native segment values differ from Python")
            self.stats["segment_verified"] = self.stats.get("segment_verified", 0) + len(values)
        self.stats["segment_draws"] = self.stats.get("segment_draws", 0) + len(values)
        return _Segment(paths, values)


def _load():
    if not supported_target():
        raise ImportError("Unsupported CPython build or platform")
    from beta_engine.experiment_gen2 import _g2_segment
    if _g2_segment.SAMPLER_API != 1 or _g2_segment.PY_MINOR != sys.version_info.minor:
        raise ImportError("Incompatible segment kernel")
    return _g2_segment.first_draws


def configured_sampler(store):
    mode = os.environ.get("G2_CPP_SEGMENT_DRAWS")
    if mode not in {"on", "verify"}:
        return None
    try:
        batch = _load()
    except (ImportError, OSError, AttributeError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the segment kernel") from error
        return None
    return SegmentSampler(batch, store.serial_encoding_stats, mode == "verify")


@contextmanager
def _activate(sampler):
    owner = get_ident()

    def scoped(source, player_ids):
        if sampler is None or get_ident() != owner:
            return source
        return sampler(source, player_ids)

    token = segment_provider.set(scoped if sampler is not None else None)
    try:
        yield
    finally:
        sampler = None
        segment_provider.reset(token)


def active_sampler(sampler):
    return nullcontext() if sampler is None and segment_provider.get() is None else _activate(sampler)
