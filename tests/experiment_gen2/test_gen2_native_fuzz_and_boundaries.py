"""Fuzz, boundary, OpenSSL SHA256_CTX, and diagnostics-tooling tests for Gen II native code.

When ``SQUASH_GEN2_SANITIZED_MODULE_PATH`` is set, tests load that exact
shared object and fail strictly if it is missing, unreadable, or ABI-mismatched.
Otherwise native writer tests use ``pytest.importorskip("..._g2_canonical")``.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.experiment_gen2.l5hash import (
    CTX_BYTES,
    STATE_KIND,
    CheckpointHash,
    Sha256State,
)
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def reference_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _load_module_from_path(raw_path: str):
    path = Path(raw_path)
    if not path.is_file():
        pytest.fail(f"SQUASH_GEN2_SANITIZED_MODULE_PATH does not point to a file: {path}")
    spec = importlib.util.spec_from_file_location("_g2_canonical", str(path))
    if spec is None or spec.loader is None:
        pytest.fail(f"Could not create module spec for sanitized module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if getattr(module, "WRITER_API", None) != 1 or getattr(module, "PY_MINOR", None) != sys.version_info.minor:
        pytest.fail(
            f"Sanitized module ABI mismatch: WRITER_API={getattr(module, 'WRITER_API', None)}, "
            f"PY_MINOR={getattr(module, 'PY_MINOR', None)}"
        )
    return module


@pytest.fixture
def native_module():
    override = os.environ.get("SQUASH_GEN2_SANITIZED_MODULE_PATH")
    if override is not None:
        return _load_module_from_path(override)
    return pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")


@pytest.fixture
def native(native_module):
    return native_module.encode


def _nested_value(depth: int, leaf=0):
    value = leaf
    for _ in range(depth):
        value = [value]
    return value


def _nested_mixed(depth: int, leaf="x"):
    value = leaf
    for i in range(depth):
        if i % 3 == 0:
            value = {"k": value}
        elif i % 3 == 1:
            value = (value,)
        else:
            value = [value]
    return value


def _random_scalar(rng: random.Random):
    choice = rng.randrange(9)
    if choice == 0:
        return None
    if choice == 1:
        return True
    if choice == 2:
        return False
    if choice == 3:
        return rng.choice((-2**63, -2**63 + 1, -1, 0, 1, 2**63 - 1, rng.randint(-10**12, 10**12)))
    if choice == 4:
        return rng.choice((0.0, -0.0, 5e-324, 1e-308, 1.7976931348623157e308, rng.uniform(-1e6, 1e6)))
    if choice == 5:
        return ""
    if choice == 6:
        return "".join(chr(rng.randint(0, 0x7F)) for _ in range(rng.randint(1, 12)))
    if choice == 7:
        alphabet = ["a", "z", "é", "Ž", "č", "中", "𝄞", "\x00", "\n", "\\", '"', "\x1f"]
        return "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 8)))
    return f"dyn_{rng.randint(0, 999999)}"


def _random_value(rng: random.Random, depth: int = 0):
    if depth >= 4:
        return _random_scalar(rng)
    kind = rng.randrange(10)
    if kind < 4:
        return _random_scalar(rng)
    if kind < 6:
        return [_random_value(rng, depth + 1) for _ in range(rng.randint(0, 4))]
    if kind < 7:
        return tuple(_random_value(rng, depth + 1) for _ in range(rng.randint(0, 4)))
    key_pool = [
        "",
        "a",
        "b",
        "aa",
        "player",
        "result",
        "é",
        "Ž",
        "č",
        "中",
        "𝄞",
        "k\x00",
        "k\\\"",
        f"dyn_{rng.randint(0, 9999)}",
    ]
    keys = rng.sample(key_pool, rng.randint(0, 6))
    return {k: _random_value(rng, depth + 1) for k in keys}


def test_native_deterministic_fuzz_and_layout_cache(native):
    rng = random.Random(225501)
    case_count = 0

    # 1. Explicit Layout::collect std::string_view cache stress:
    #    repeated identical keys -> permuted -> shrunk -> grown -> mixed UTF-8.
    base_keys = ["alpha", "beta", "český", "é", "gamma", "𝄞"]
    for i in range(400):
        records = []
        # Identical keys repeated (hits fast path).
        for j in range(4):
            records.append({k: [i, j, _random_scalar(rng)] for k in base_keys})
        # Permuted order (invalidates same check, forces re-sort).
        perm = list(base_keys)
        rng.shuffle(perm)
        records.append({k: i for k in perm})
        # Shrunk keys (vector shrinks).
        records.append({k: j for j, k in enumerate(perm[: rng.randint(0, 3)])})
        # Grown keys with freshly allocated non-interned Unicode keys.
        grown = {f"žluťoučký_{i}_{n}": n for n in range(rng.randint(4, 12))}
        records.append(grown)
        # Empty containers mixed in at the same depth.
        records.extend([{}, [], (), {"": None}])
        assert native(records) == reference_bytes(records)
        case_count += 1

    # 2. General random structured JSON cases (1,800 cases => 2,200 total).
    for _ in range(1800):
        value = _random_value(rng)
        encoded = native(value)
        assert type(encoded) is bytes
        assert encoded == reference_bytes(value)
        case_count += 1

    assert case_count >= 2000


def test_native_exact_depth_and_cycle_boundaries(native):
    for depth in (62, 63):
        val = _nested_value(depth)
        encoded = native(val)
        assert type(encoded) is bytes
        assert encoded == reference_bytes(val)
        mixed = _nested_mixed(depth)
        assert native(mixed) == reference_bytes(mixed)

    for depth in (64, 65):
        assert native(_nested_value(depth)) is None
        assert native(_nested_mixed(depth)) is None

    dict_cycle: dict = {}
    dict_cycle["self"] = dict_cycle
    assert native(dict_cycle) is None

    list_cycle: list = []
    list_cycle.append(list_cycle)
    assert native(list_cycle) is None


def test_native_integer_boolean_and_float_boundaries(native):
    for valid_int in (-2**63, -2**63 + 1, -1, 0, 1, 2**63 - 1):
        encoded = native(valid_int)
        assert type(encoded) is bytes
        assert encoded == reference_bytes(valid_int)

    for overflow_int in (-2**63 - 1, 2**63, -2**100, 2**100):
        assert native(overflow_int) is None

    # Booleans and integers must stay distinct.
    combo = [True, False, 0, 1, {"t": True, "one": 1, "f": False, "zero": 0}]
    assert native(combo) == reference_bytes(combo)
    assert native(combo) == b'[true,false,0,1,{"f":false,"one":1,"t":true,"zero":0}]'

    edge_floats = [
        0.0,
        -0.0,
        5e-324,
        2.2250738585072014e-308,
        1.7976931348623157e308,
        -1.7976931348623157e308,
        math.nextafter(0.0, 1.0),
        math.nextafter(0.0, -1.0),
        math.nextafter(1.0, 0.0),
        math.nextafter(1.0, 2.0),
        math.nextafter(1.7976931348623157e308, 0.0),
    ]
    for f in edge_floats:
        encoded = native(f)
        assert type(encoded) is bytes
        assert encoded == reference_bytes(f)

    for non_finite in (float("nan"), float("inf"), float("-inf")):
        assert native(non_finite) is None
        assert native({"x": non_finite}) is None


def test_native_string_escapes_utf8_and_surrogates(native):
    controls = "".join(chr(c) for c in range(0x20))
    samples = [
        "",
        controls,
        '"\\/\b\f\n\r\t',
        "before\x00middle\x00after",
        "café",           # 2-byte UTF-8
        "Žluťoučký kůň",  # 2-byte UTF-8
        "日本語テスト",     # 3-byte UTF-8
        "𝄞𐀀\U0010ffff",   # 4-byte UTF-8 astral planes
    ]
    for s in samples:
        assert native(s) == reference_bytes(s)
        assert native({s: s}) == reference_bytes({s: s})

    for bad_surrogate in ("\ud800", "\udfff", "ok\ud800tail"):
        with pytest.raises(UnicodeEncodeError):
            native(bad_surrogate)
        with pytest.raises(UnicodeEncodeError):
            native({bad_surrogate: 1})


def test_native_subclasses_and_non_string_keys_fallback(native):
    class MyDict(dict):
        pass

    class MyList(list):
        pass

    class MyTuple(tuple):
        pass

    class MyStr(str):
        pass

    class MyInt(int):
        pass

    class MyFloat(float):
        pass

    unsupported = [
        MyDict({"a": 1}),
        {"nested": MyDict({"a": 1})},
        MyList([1, 2]),
        {"nested": MyList([1, 2])},
        MyTuple((1, 2)),
        {"nested": MyTuple((1, 2))},
        MyStr("hi"),
        {MyStr("k"): 1},
        MyInt(7),
        MyFloat(1.5),
        {1: "int_key"},
        {True: "bool_key"},
        {None: "none_key"},
        {1.5: "float_key"},
        {(1, 2): "tuple_key"},
    ]
    for value in unsupported:
        assert native(value) is None


def test_native_execution_and_fallback_accounting(native):
    supported = [
        {"z": [1, -0.0, True, None], "a": "Ž", "m": -2**63},
        [{}, [], (), {"k": "v\x00\n"}],
        tuple(range(20)),
    ]
    stats: dict[str, int] = {}
    with active_writer(LocalWriter(native, True, stats)):
        for item in supported:
            assert canonical_bytes(item) == reference_bytes(item)
    assert stats["calls"] == stats["verified"] == len(supported)
    assert stats["bytes"] > 0
    assert stats.get("fallback", 0) == 0

    class SubDict(dict):
        pass

    unsupported = [SubDict({"x": 1}), float("inf"), float("nan"), 2**63, {1: 2}]
    fb_stats: dict[str, int] = {}
    with active_writer(LocalWriter(native, True, fb_stats)):
        for item in unsupported:
            assert canonical_bytes(item) == reference_bytes(item)
    assert fb_stats["fallback"] == len(unsupported)
    assert fb_stats.get("calls", 0) == 0


def test_l5hash_chunked_parity_and_midstream_restore():
    lengths = (0, 1, 63, 64, 65, 127, 128, 1000, 10000)
    chunk_sizes = (1, 7, 63, 64, 65)
    for length in lengths:
        payload = bytes((i * 37 + 13) % 256 for i in range(length))
        expected = hashlib.sha256(payload).hexdigest()
        for step in chunk_sizes:
            state = Sha256State()
            for off in range(0, length, step):
                state.update(payload[off : off + step])
            assert state.hexdigest() == expected

        # Mid-stream export/restore continuity across a fresh CheckpointHash instance.
        split = length // 2
        st = Sha256State().update(payload[:split])
        exported = CheckpointHash(st, closed=split, text_of=None).to_json()
        assert exported["kind"] == STATE_KIND
        restored_cp = CheckpointHash.from_json(exported, text_of=None)
        assert restored_cp.closed == split
        assert restored_cp.base.update(payload[split:]).hexdigest() == expected
        # Calling hexdigest() / copy() must not corrupt the original state.
        assert st.hexdigest() == hashlib.sha256(payload[:split]).hexdigest()
        assert st.copy().update(payload[split:]).hexdigest() == expected


def test_l5hash_rejects_corrupted_states():
    st = Sha256State().update(b"squash-gen2-boundary-check")
    valid = CheckpointHash(st, closed=3, text_of=None).to_json()

    # Wrong format / endianness marker.
    opposite = "big" if sys.byteorder == "little" else "little"
    for bad_kind in (f"openssl.sha256_ctx.v1.{opposite}", "openssl.sha256_ctx.v2.little", ""):
        with pytest.raises(ValueError, match="foreign encoding"):
            CheckpointHash.from_json({**valid, "kind": bad_kind}, text_of=None)

    # Truncated and extended state payloads.
    raw = bytearray(st.raw())
    assert len(raw) == CTX_BYTES
    for bad_raw in (bytes(raw[:-1]), bytes(raw) + b"\x00", b""):
        with pytest.raises(ValueError, match="foreign size"):
            CheckpointHash.from_json(
                {**valid, "state": base64.b64encode(bad_raw).decode()}, text_of=None
            )

    # Invalid base64 / hex-like corrupted text.
    for bad_text in ("not!valid!base64!", "deadbeef", valid["state"][:-3]):
        with pytest.raises(ValueError):
            CheckpointHash.from_json({**valid, "state": bad_text}, text_of=None)

    # Length/alignment/digest-size mismatches.
    for offset, bad_val in ((32, 3), (32, 9), (104, 65), (104, 1), (108, 0), (108, 31), (108, 64)):
        corrupt = bytearray(raw)
        corrupt[offset : offset + 4] = bad_val.to_bytes(4, sys.byteorder)
        with pytest.raises(ValueError, match="Invalid checkpoint"):
            CheckpointHash.from_json(
                {**valid, "state": base64.b64encode(corrupt).decode()}, text_of=None
            )


@pytest.mark.pr_critical
def test_sanitizer_tool_helpers_and_cli():
    import check_gen2_native_sanitizers as san

    args = san.build_compile_args(
        Path("/tmp/src.cpp"), Path("/tmp/out.so"), "/usr/include/python3.12", sanitized=True
    )
    assert "-fsanitize=address,undefined" in args
    assert "-fno-sanitize-recover=all" in args
    assert "-O1" in args

    o3_args = san.build_compile_args(
        Path("/tmp/src.cpp"), Path("/tmp/out.so"), "/usr/include/python3.12", sanitized=False
    )
    assert "-O3" in o3_args
    assert "-fsanitize=address,undefined" not in o3_args

    env = san.build_sanitizer_env(
        "/usr/lib/libasan.so",
        ubsan_dso="/usr/lib/libubsan.so",
        base_env={"PATH": "/usr/bin"},
        sanitized_module_path="/tmp/fake.so",
    )
    assert env["LD_PRELOAD"] == "/usr/lib/libasan.so:/usr/lib/libubsan.so"
    assert "detect_leaks=0" in env["ASAN_OPTIONS"]
    assert "halt_on_error=1" in env["UBSAN_OPTIONS"]
    assert env["SQUASH_GEN2_SANITIZED_MODULE_PATH"] == "/tmp/fake.so"

    asan_ok = san.parse_detector_result(
        "asan", -6, "", "ERROR: AddressSanitizer: heap-buffer-overflow on address 0x1"
    )
    assert asan_ok["passed"] is True
    asan_miss = san.parse_detector_result("asan", 0, "", "")
    assert asan_miss["passed"] is False
    ubsan_ok = san.parse_detector_result(
        "ubsan", 1, "", "probe.cpp:10: runtime error: signed integer overflow"
    )
    assert ubsan_ok["passed"] is True

    valid_report = {
        "schema_version": san.SCHEMA_VERSION,
        "compiler": "/usr/bin/g++",
        "compiler_version": "g++ 13.3.0",
        "python_version": "3.12.16",
        "platform": "linux",
        "sanitizer_flags": args,
        "asan_dso": "/usr/lib/libasan.so",
        "asan_options": san.ASAN_OPTIONS,
        "ubsan_options": san.UBSAN_OPTIONS,
        "detect_leaks_note": san.DETECT_LEAKS_NOTE,
        "detector_verification": {"requested": False, "passed": None},
        "pytest": {"passed": True},
        "microbenchmark": {},
        "overhead": {"measured": False},
        "passed": True,
    }
    san.validate_report_schema(valid_report)
    with pytest.raises(ValueError, match="missing keys"):
        san.validate_report_schema({"schema_version": san.SCHEMA_VERSION})

    help_proc = subprocess.run(
        [sys.executable, str(TOOLS_DIR / "check_gen2_native_sanitizers.py"), "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert help_proc.returncode == 0
    assert "--verify-detector" in help_proc.stdout

    bad_proc = subprocess.run(
        [
            sys.executable,
            str(TOOLS_DIR / "check_gen2_native_sanitizers.py"),
            "--bench-iterations",
            "0",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert bad_proc.returncode != 0


@pytest.mark.pr_critical
def test_memray_profiler_helpers_and_cli():
    import profile_gen2_memray as prof

    synthetic_memray_json = {
        "metadata": {"peak_memory": 12_582_912, "total_allocations": 42_000},
        "total_bytes_allocated": 98_765_432,
        "top_allocators_by_size": [
            {"location": "encode:canonical_writer.cpp:97", "size": 4_000_000},
            {"location": "put_blob:l5store.py:160", "size": 2_500_000},
        ],
    }
    parsed = prof.parse_memray_stats_json(json.dumps(synthetic_memray_json))
    assert parsed["peak_memory_bytes"] == 12_582_912
    assert parsed["total_allocations"] == 42_000
    assert parsed["total_bytes_allocated"] == 98_765_432
    assert len(parsed["top_allocators_by_size"]) == 2

    # Alternate memray stats JSON schema shape (top-level peak_memory).
    alt = prof.parse_memray_stats_json({"peak_memory": 1024, "total_allocations": 5})
    assert alt["peak_memory_bytes"] == 1024
    assert alt["total_allocations"] == 5

    valid_report = {
        "schema_version": prof.SCHEMA_VERSION,
        "environment": {"python_version": "3.12.16"},
        "config": {"mode": "python"},
        "baseline_wall_seconds": 0.1,
        "tracemalloc_wall_seconds": 0.2,
        "tracemalloc_overhead_ratio": 2.0,
        "phases": [],
        "serial_encoding_stats": {},
        "store_metrics": {},
        "memray": {"available": False, "reason": "not installed"},
    }
    prof.validate_profile_report(valid_report)
    with pytest.raises(ValueError, match="missing keys"):
        prof.validate_profile_report({"schema_version": prof.SCHEMA_VERSION})

    help_proc = subprocess.run(
        [sys.executable, str(TOOLS_DIR / "profile_gen2_memray.py"), "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert help_proc.returncode == 0
    assert "--keep-profiles" in help_proc.stdout

    bad_proc = subprocess.run(
        [sys.executable, str(TOOLS_DIR / "profile_gen2_memray.py"), "--revisions", "0"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert bad_proc.returncode != 0
