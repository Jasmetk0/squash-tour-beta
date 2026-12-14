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


def test_only_the_original_child_seed_material_reaches_the_kernel():
    from beta_engine.core.rng import derive_child_seed

    received = []
    sampler = native.SegmentSampler(received.append, {})
    for number in (-1, 0, 1, 2**96 - 1, 2**128 - 1, 10**80):
        source = DeterministicRng(number)
        reference = random.Random(number)
        assert source.random() == reference.random()
        assert sampler(source, IDS) is source
        expected = b"".join(
            derive_child_seed(number, SeedScope.MATCH, *path).value.to_bytes(16, "big")
            for path in PATHS
        )
        assert received.pop() == expected
        assert source.random() == reference.random()
        assert sampler(source, (1, 2)) is source
        assert not received


def test_rejected_batch_cannot_escape_the_step():
    parent = DeterministicRng(231)
    sampler = native.SegmentSampler(lambda _: (0.0,) * 7, {}, verify=True)
    with pytest.raises(RuntimeError, match="differ from Python"):
        with native.active_sampler(sampler):
            copied = copy_context()
            for_segment(parent, IDS)
    assert for_segment(parent, IDS) is parent
    assert copied.run(for_segment, parent, IDS) is parent
    assert not sampler.stats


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


def test_opt_in_and_python_match_over_the_complete_benchmark_set(kernel):
    """Report within-build timings. Only output equivalence and use of the sampler gate CI."""
    from time import perf_counter

    expected = None
    samples = []
    for enabled in (False, True, True, False):
        cases = bench.match_set()
        assert len(cases) == 24
        stats = {}
        sampler = native.SegmentSampler(kernel, stats) if enabled else None
        with native.active_sampler(sampler):
            start = perf_counter()
            results = [bench.production_match(*case) for case in cases]
            seconds = perf_counter() - start
        fingerprint = bench.digest(results)
        if expected is None:
            expected = fingerprint
        assert fingerprint == expected
        draws = stats.get("segment_draws", 0)
        assert (draws > 0) == enabled
        samples.append(draws)
        print("SEGMENT_MATCH_SET", enabled, len(cases), seconds, draws, fingerprint)
        del results
    assert samples[1] == samples[2]
