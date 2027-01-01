"""Parity of the optional C++ block loop against the independent Python loop."""

import os
import random
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

import native
import variants


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    if "U_NATIVE" in os.environ:
        return os.environ["U_NATIVE"]
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None or os.name != "posix":
        pytest.skip("Optional U native tests require a local build or POSIX C++17")
    target = tmp_path_factory.mktemp("u-native") / "restore.so"
    subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-O3",
            "-shared",
            "-fPIC",
            "-fvisibility=hidden",
            "-Wall",
            "-Wextra",
            "-Wconversion",
            "-Werror",
            "-pedantic",
            str(Path(__file__).with_name("restore.cpp")),
            "-o",
            str(target),
        ],
        check=True,
    )
    return str(target)


@pytest.mark.parametrize("mode", ["columns", "token"])
def test_dispatch_and_parity(mode, monkeypatch, library):
    rows = [
        b'{"a_hash":"A0","b_hash":"B0","name":"value","n":-0.00}',
        b'{"b_hash":"B1","a_hash":"A1","name":"value","n":1.00e-30}',
        '{"name":"příliš 🏸","b_hash":"","x":null}'.encode(),
    ]
    raw = b"[" + b",".join(rows * 200) + b"]"
    frame = variants.encode(mode, raw)
    monkeypatch.delenv("U_NATIVE", raising=False)
    assert variants.decode(mode, frame, len(raw)) == raw
    monkeypatch.setenv("U_NATIVE", library)
    assert variants.encode(mode, raw) == frame
    calls = []
    expand = native.load(library)

    def observed(data, size, ids):
        calls.append((size, bool(ids)))
        return expand(data, size, ids)

    monkeypatch.setattr(native, "load", lambda _: observed)
    assert variants.decode(mode, frame, len(raw)) == raw
    assert calls == [(len(raw), mode == "columns")]


def _outcome(*args):
    try:
        return bytes(variants._restore(*args))
    except ValueError:
        return None


@pytest.mark.parametrize("columns", [False, True])
def test_mutated_payloads(columns, library):
    raw = b'{"first_hash":"abc","second_hash":"def","other":42.0}' * 40
    transform = variants._separate if columns else variants._tokenize
    data = transform(raw)
    assert len(data) < len(raw)
    expand = native.load(library)
    rng = random.Random(2495)
    rejected = 0
    for i in range(len(data)):
        b = bytearray(data)
        b[i] ^= 1 << rng.randrange(8)
        changed = bytes(b)
        for candidate in (data[:i], changed):
            expected = _outcome(candidate, len(raw), columns)
            assert _outcome(candidate, len(raw), columns, expand) == expected
            rejected += expected is None
    assert rejected >= len(data)


def _record(data):
    return struct.pack(">I", len(data)) + data


def test_value_limits_and_remainders(library):
    expand = native.load(library)
    mask = b"\xff\x00" * 100
    prefix = b'\x01\x08"field":' + _record(mask)
    for n in (1, 194, 195):
        values = (b"A" * n + b"\x00") * 100
        expected = (b'"field":' + b"A" * n) * 100
        payload = prefix + _record(values)
        target = expected if n <= 194 else None
        for loop in (None, expand):
            assert _outcome(payload, len(expected), True, loop) == target
            for extra in (values + b"q\x00", values[:-1], values + b"\x00"):
                assert (
                    _outcome(prefix + _record(extra), len(expected), True, loop) is None
                )


def test_native_bounds(library):
    expand = native.load(library)
    data = b'\x01\x08"field":' + b"\xff\x00" * 4
    assert expand(data, 32, b"") == b'"field":' * 4
    for size in (True, 1, 31, 33, (1 << 20) + 1, 1 << 40):
        with pytest.raises(ValueError):
            expand(data, size, b"")
    for ids in (b"\x01", b"\x00\x01", bytes(256), None):
        with pytest.raises(ValueError):
            expand(data, 32, ids)
    for malformed in (b"", data[:-1], data + b"\xff", b"\x00", b"\xff"):
        with pytest.raises(ValueError):
            expand(malformed, 32, b"")


def test_absent_requested_build(monkeypatch, tmp_path):
    frame = b"UT1" + struct.pack(">I", 1) + _record(zlib.compress(b"x"))
    monkeypatch.delenv("U_NATIVE", raising=False)
    assert variants.decode("token", frame, 1) == b"x"
    for target in ("", "relative.so", str(tmp_path / "does-not-exist.so")):
        monkeypatch.setenv("U_NATIVE", target)
        with pytest.raises(ValueError, match="U_NATIVE"):
            variants.decode("token", frame, 1)
