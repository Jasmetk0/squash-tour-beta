"""Exact historical bytes, grammar fallback, lifetime and isolation for the optional experiment."""
import json
import math
import random
import struct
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


def test_native_floats_are_python_repr(native):
    rng = random.Random(20261222)
    edges = [0.0, 1e-4, 1e15, 1e16, 2.0**53, 5e-324, 1.7976931348623157e308, 9.5367431640625e-07]
    values = [sign * near for edge in edges for sign in (1.0, -1.0)
              for near in (edge, math.nextafter(edge, math.inf), math.nextafter(edge, -math.inf))
              if math.isfinite(near)]
    values += [sign * 2.0**power for power in range(-1074, 1024) for sign in (1.0, -1.0)]
    values += [struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0] for _ in range(50_000)]
    values += [math.ldexp(rng.random(), rng.randint(-15, 51)) for _ in range(100_000)]
    values += [round(rng.uniform(-1000, 1000), rng.randint(0, 12)) for _ in range(50_000)]
    values += [float(rng.randint(-10**16, 10**16)) for _ in range(20_000)]
    values = [value for value in values if math.isfinite(value)]
    assert native(values) == reference(values)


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


@pytest.mark.pr_critical
def test_copied_context_cannot_borrow_active_writer_across_threads():
    from contextvars import copy_context

    stats = {}
    writer = LocalWriter(reference, True, stats)
    with ThreadPoolExecutor(max_workers=1) as pool, active_writer(writer):
        context = copy_context()
        assert pool.submit(context.run, canonical_bytes, "remote").result(timeout=10) == b'"remote"'
        assert stats == {}
        assert canonical_bytes("local") == b'"local"'
    assert stats["calls"] == stats["verified"] == 1


@pytest.mark.pr_critical
def test_unsupported_abi_and_stale_build_preserve_reference_path(monkeypatch):
    from types import SimpleNamespace
    from beta_engine import experiment_gen2
    from beta_engine.experiment_gen2 import native_encoding, native_module

    for supported, api, minor in ((False, 1, 11), (True, 0, 11), (True, 1, 100)):
        monkeypatch.setattr(native_module, "supported_target", lambda current=supported: current)
        fake = SimpleNamespace(WRITER_API=api, PY_MINOR=minor, encode=reference)
        monkeypatch.setattr(experiment_gen2, "_g2_canonical", fake, raising=False)
        monkeypatch.setenv("G2_CPP_CANONICAL", "on")
        assert native_encoding.configured_writer(None) is None
        monkeypatch.setenv("G2_CPP_CANONICAL", "verify")
        with pytest.raises(RuntimeError, match="requires the compiled"):
            native_encoding.configured_writer(None)


@pytest.mark.pr_critical
def test_internal_configuration_requires_explicit_request(monkeypatch):
    from beta_engine.experiment_gen2 import internal
    from types import SimpleNamespace

    for selected in (None, "off", "1", "unknown", "on", "verify"):
        environment = {"G2_CPP_CANONICAL": "on"}
        if selected is not None:
            environment["SQUASH_GEN2_CPP_CANONICAL"] = selected
        monkeypatch.setattr(internal, "os", SimpleNamespace(environ=environment))
        internal.configure_internal_runtime()
        expected = selected if selected in {"on", "verify"} else None
        assert environment.get("G2_CPP_CANONICAL") == expected
        assert environment["G2_SERIAL_RESULT_BYTES"] == "1"


@pytest.mark.pr_critical
def test_failed_writer_does_not_leak_into_subsequent_work():
    stats = {}
    with pytest.raises(TypeError, match="result type"):
        with active_writer(LocalWriter(lambda value: bytearray(b"1"), False, stats)):
            canonical_bytes(1)
    assert not stats and scoped_writer.get() is None
    assert canonical_bytes(2) == b"2"


def test_native_matches_extreme_and_adjacent_values(native):
    import math
    import struct

    generator = random.Random(2172)
    rows = []
    for _ in range(4096):
        x, = struct.unpack("!d", generator.getrandbits(64).to_bytes(8, "big"))
        if math.isfinite(x):
            rows.append([x, math.nextafter(x, 0.0), -x])
    records = [{"\x00": rows, "\U00010000": "e\u0301", "\ufffe": "é"}]
    assert native(records) == reference(records)
    assert native([{}, {"k": 0}, {}, [], (), {"b": 0, "a": 2}]) == b'[{},{"k":0},{},[],[],{"a":2,"b":0}]'


@pytest.mark.pr_critical
def test_checkpoint_continuation_verifies_abi_and_buffer_boundaries():
    import base64
    import hashlib
    import sys
    from beta_engine.experiment_gen2.l5hash import CheckpointHash, Sha256State

    for size in (0, 1, 55, 56, 63, 64, 65, 127, 128, 257):
        prefix = bytes(i % 256 for i in range(size))
        state = Sha256State().update(prefix)
        document = CheckpointHash(state, 0, None).to_json()
        resumed = CheckpointHash.from_json(document, None).base
        tail = b"\x00\x01test"
        assert resumed.update(tail).hexdigest() == hashlib.sha256(prefix + tail).hexdigest()
        assert state.hexdigest() == hashlib.sha256(prefix).hexdigest()
    for offset, value in ((32, 1), (104, 64), (104, 0), (108, 28), (108, 33)):
        body = bytearray(state.raw())
        body[offset:offset + 4] = value.to_bytes(4, sys.byteorder)
        with pytest.raises(ValueError, match="Invalid checkpoint"):
            CheckpointHash.from_json({**document, "state": base64.b64encode(body).decode()}, None)
    with pytest.raises(ValueError, match="foreign encoding"):
        CheckpointHash.from_json({**document, "kind": "other"}, None)
    with pytest.raises(ValueError, match="foreign size"):
        CheckpointHash.from_json({**document, "state": "AA=="}, None)
    with pytest.raises(ValueError):
        CheckpointHash.from_json({**document, "state": document["state"] + "!"}, None)
