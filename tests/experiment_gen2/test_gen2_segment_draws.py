"""The optional kernel must reproduce every originally consumed draw and full result."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from hashlib import blake2b
import random
from types import SimpleNamespace
import weakref

import pytest

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.domain.matches.segment_stream import for_segment
from beta_engine.experiment_gen2 import native_sampling as native
from scripts import benchmark_match_engine as bench

IDS = ("a|Ž", "🥎\u0000")
PATHS = (("effort", IDS[0]), ("effort", IDS[1]), ("transition",),
         ("pace",), ("shots",), ("duration",), ("closure",))


@pytest.fixture
def kernel():
    return pytest.importorskip("beta_engine.experiment_gen2._g2_segment").first_draws


def test_exact_first_values_and_short_seed_fallback(kernel):
    for sample in range(4096):
        keys = [blake2b(f"stream|{sample}|{i}".encode(), digest_size=16).digest() for i in range(7)]
        if sample == 0:
            keys[0] = (2**96).to_bytes(16, "big")
            keys[1] = (2**128 - 1).to_bytes(16, "big")
        expected = tuple(random.Random(int.from_bytes(key, "big")).random() for key in keys)
        assert kernel(b"".join(keys)) == expected
    for i in range(7):
        short = list(keys)
        short[i] = (2**96 - 1).to_bytes(16, "big")
        assert kernel(b"".join(short)) is None
    for invalid in (None, b"", bytes(111), bytes(113), memoryview(bytes(112)), bytearray(112)):
        with pytest.raises(ValueError):
            kernel(invalid)


def test_seven_one_shot_streams_match_the_injected_rng(kernel):
    source = DeterministicRng(85203)
    stats = {}
    sampler = native.SegmentSampler(kernel, stats, verify=True)
    with native.active_sampler(sampler):
        for index in range(128):
            parent = source.branch(SeedScope.MATCH, "segment", index)
            accelerated = for_segment(parent, IDS)
            for path in PATHS:
                child = accelerated.branch(SeedScope.MATCH, *path)
                original = parent.branch(SeedScope.MATCH, *path)
                if path in (("pace",), ("duration",)):
                    assert child.uniform(-0.15, 0.15) == original.uniform(-0.15, 0.15)
                else:
                    assert child.random() == original.random()
                with pytest.raises(RuntimeError, match="second draw"):
                    child.random()
        assert stats["segment_draws"] == stats["segment_verified"] == 128 * 7
    assert source.random() == random.Random(85203).random()


def test_bounds_and_misordered_draws_fail_before_use():
    parent = DeterministicRng(892)
    for result in ((1.0,) * 7, (0.0,) * 6, (float("nan"),) * 7, (0,) * 7, [0.0] * 7):
        with pytest.raises(RuntimeError, match="Invalid native"):
            native.SegmentSampler(lambda _: result, {})(parent, IDS)
    with pytest.raises(RuntimeError, match="differ from Python"):
        native.SegmentSampler(lambda _: (0.0,) * 7, {}, verify=True)(parent, IDS)
    segment = native.SegmentSampler(lambda _: (0.0,) * 7, {})(parent, IDS)
    with pytest.raises(RuntimeError, match="draw order"):
        segment.branch(SeedScope.MATCH, *PATHS[-1])
    segment.branch(SeedScope.MATCH, *PATHS[0])
    with pytest.raises(RuntimeError, match="Unused"):
        segment.branch(SeedScope.MATCH, *PATHS[1])
    assert native.SegmentSampler(lambda _: None, {})(parent, IDS) is parent


def test_copy_context_and_thread_do_not_keep_sampler_alive():
    class Custom(DeterministicRng):
        pass

    sampler = native.SegmentSampler(lambda _: (0.0,) * 7, {})
    original = DeterministicRng(1)
    custom = Custom(2)
    identity = weakref.ref(sampler)
    with native.active_sampler(sampler):
        copied = copy_context()
        assert for_segment(original, IDS) is not original
        assert for_segment(custom, IDS) is custom
        with native.active_sampler(None):
            assert for_segment(original, IDS) is original
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(copied.run, for_segment, original, IDS).result() is original
        assert for_segment(original, IDS) is not original
    del sampler
    assert identity() is None
    assert copied.run(for_segment, original, IDS) is original


def test_missing_extension_does_not_claim_verified_draws(monkeypatch):
    def missing():
        raise ImportError("Unavailable for this build")

    monkeypatch.setattr(native, "_load", missing)
    monkeypatch.setenv("G2_CPP_SEGMENT_DRAWS", "on")
    assert native.configured_sampler(None) is None
    monkeypatch.setenv("G2_CPP_SEGMENT_DRAWS", "verify")
    with pytest.raises(RuntimeError, match="requires the segment"):
        native.configured_sampler(None)
    monkeypatch.delenv("G2_CPP_SEGMENT_DRAWS")
    assert native.configured_sampler(None) is None


def test_full_matches_retirements_health_and_stepwise_states(kernel, monkeypatch):
    monkeypatch.setenv("G2_CPP_SEGMENT_DRAWS", "verify")
    stats = {}
    sampler = native.configured_sampler(SimpleNamespace(serial_encoding_stats=stats))
    with native.active_sampler(sampler):
        assert bench.digest(bench.edge_case_outputs()) == "70b082cb3046a6b4d9e46fdb012e266fd1c7001d993a7eb73eaf56fa96e00a69"
    assert stats["segment_draws"] == stats["segment_verified"] > 0


def test_packed_children_preserve_full_digest_and_parent_state():
    from beta_engine.core.rng import derive_child_seed

    paths = PATHS + ((), ("",), ("a|b", "c"), ("a", "b|c"), ("💚", "\x00"), PATHS[0])
    for number in (-1, 0, 1, 2**96 - 1, 2**128 - 1, 10**80):
        source = DeterministicRng(number)
        reference = random.Random(number)
        assert source.random() == reference.random()
        for scope in SeedScope:
            expected = b"".join(
                derive_child_seed(number, scope, *path).value.to_bytes(16, "big")
                for path in paths
            )
            assert source.child_digest_bytes(scope, paths) == expected
            assert source.child_digest_bytes(scope, ()) == b""
        assert source.random() == reference.random()


def test_verification_checks_all_128_bits_before_exposing_a_value(monkeypatch, kernel):
    source = DeterministicRng(231)
    expected = source.child_digest_bytes(SeedScope.MATCH, PATHS)
    bad = expected[:-1] + bytes([expected[-1] ^ 1])
    monkeypatch.setattr(source, "child_digest_bytes", lambda *_: bad)
    with pytest.raises(RuntimeError, match="seed material"):
        native.SegmentSampler(kernel, {}, verify=True)(source, IDS)
    assert native.SegmentSampler(kernel, {})(source, (1, 2)) is source


def test_internal_profile_requires_an_independent_explicit_opt_in():
    import os
    from unittest.mock import patch

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    for requested in (None, "off", "unknown", "ON", "verify", "on"):
        with patch.dict(os.environ, {"G2_CPP_SEGMENT_DRAWS": "on"}, clear=True):
            if requested is not None:
                os.environ["SQUASH_GEN2_CPP_SEGMENT_DRAWS"] = requested
            configure_internal_runtime()
            expected = requested if requested in {"verify", "on"} else None
            assert os.environ.get("G2_CPP_SEGMENT_DRAWS") == expected
            assert "G2_CPP_CANONICAL" not in os.environ
            os.environ.pop("SQUASH_GEN2_CPP_SEGMENT_DRAWS", None)
            os.environ["SQUASH_GEN2_CPP_CANONICAL"] = "verify"
            configure_internal_runtime()
            assert "G2_CPP_SEGMENT_DRAWS" not in os.environ
            assert os.environ["G2_CPP_CANONICAL"] == "verify"


def test_full_match_consumes_all_seven_draws_in_every_accelerated_segment(kernel):
    segments = []
    stats = {}
    sampler = native.SegmentSampler(kernel, stats, verify=True)

    def capture(source, players):
        segment = sampler(source, players)
        if segment is not source:
            segments.append(segment)
        return segment

    case = bench.match_set()[0]
    reference = bench.production_match(*case)
    with native.active_sampler(capture):
        assert bench.production_match(*case) == reference
    assert stats["segment_draws"] == stats["segment_verified"] == 7 * len(segments) > 0
    assert all(s.index == 7 and s.child.value is None for s in segments)


def test_combined_sampler_and_writer_recover_save_and_replay(tmp_path, kernel):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate, _roundtrip

    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    source = _migrate(tmp_path)
    forward = _roundtrip(
        source, tmp_path / "combined-forward.sqlite", ("off", "verify", "off"), segments=True
    )
    reverse = _roundtrip(
        source, tmp_path / "combined-reverse.sqlite", ("verify", "off", "on"), segments=True
    )
    assert forward == reverse
