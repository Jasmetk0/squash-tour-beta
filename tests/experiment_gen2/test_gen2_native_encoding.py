"""Exact historical bytes, grammar fallback, lifetime and isolation for the optional experiment."""
import json
import random
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from beta_engine.domain.canonical_records import canonical_bytes, scoped_writer
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer


def reference(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def test_writer_scope_is_local_and_restored_on_mismatch():
    broken = LocalWriter(lambda value: b"bad", True, {})
    with pytest.raises(ValueError, match="encoding mismatch"):
        with active_writer(broken):
            with active_writer(None):
                assert canonical_bytes({"x": 1}) == b'{"x":1}'
            canonical_bytes({"x": 1})
    assert scoped_writer.get() is None


@pytest.fixture
def native():
    return pytest.importorskip("beta_engine.experiment_gen2._g2_canonical").encode


def test_native_exact_shapes_and_numbers(native):
    controls = "".join(map(chr, range(128)))
    special = {"": 0.0, "Ž": -0.0, controls: controls, "𝄞": [True, False, None], "a": 5e-324,
               "a\\": 1.7976931348623157e308, "a\x00": 1e-5, "a\n": [-2**63, 2**63 - 1]}
    assert native(special) == reference(special)
    rng = random.Random(231)
    for _ in range(500):
        rows = []
        for i in range(13):
            keys = rng.sample(list(special), 5)
            if i % 4:
                keys = ["player", "result", "week", "é", "č"]
            rows.append({k: [rng.random() * 10**rng.randint(-80, 80), special[rng.choice(list(special))]]
                         for k in keys})
        assert native(rows) == reference(rows)


def test_native_declines_unsupported_values(native):
    class Foreign(dict):
        pass

    deep = {}
    for _ in range(66):
        deep = [deep]
    for value in (deep, Foreign(), {42: True}, float("inf"), float("nan"), 2**90, -2**90):
        assert native(value) is None
        with active_writer(LocalWriter(native, False, {})):
            assert canonical_bytes(value) == reference(value)
    cycle = []
    cycle.append(cycle)
    assert native(cycle) is None


def test_native_no_shared_layout_or_statistics(native):
    barrier = Barrier(2)

    def exercise(label):
        stats = {}
        value = [{label: n, "common": [n / 20, -0.0]} for n in range(30)]
        with active_writer(LocalWriter(native, True, stats)):
            barrier.wait(timeout=10)
            for _ in range(50):
                assert canonical_bytes(value) == reference(value)
        assert scoped_writer.get() is None
        return stats

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(exercise, ["a", "š"])
    assert a["calls"] == b["calls"] == a["verified"] == b["verified"] == 50
    assert a["bytes"] != b["bytes"]


def test_copied_context_does_not_keep_evidence_or_writer_alive():
    from contextvars import copy_context
    import weakref

    stats = {}
    writer = LocalWriter(reference, True, stats)
    identity = weakref.ref(writer)
    with active_writer(writer):
        context = copy_context()
        assert context.run(canonical_bytes, [12]) == b"[12]"
    del writer
    assert identity() is None
    assert context.run(canonical_bytes, [14]) == b"[14]"
    assert stats["verified"] == stats["calls"] == 1


def test_verification_cannot_silently_run_without_an_extension(monkeypatch):
    from beta_engine.experiment_gen2 import native_encoding

    def missing():
        raise ImportError("unavailable in this test")

    monkeypatch.setattr(native_encoding, "_load", missing)
    monkeypatch.setenv("G2_CPP_CANONICAL", "on")
    assert native_encoding.configured_writer(None) is None
    monkeypatch.setenv("G2_CPP_CANONICAL", "verify")
    with pytest.raises(RuntimeError, match="requires the compiled"):
        native_encoding.configured_writer(None)


def test_native_recursion_limit_and_unicode_errors(native):
    value = 0
    for _ in range(63):
        value = [value]
    assert native(value) == reference(value)
    assert native([value]) is None
    for encode in (reference, native):
        with pytest.raises(UnicodeEncodeError):
            encode({"s": "\ud800"})
