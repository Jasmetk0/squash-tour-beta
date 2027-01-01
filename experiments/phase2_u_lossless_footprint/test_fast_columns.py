"""Cross-check UC1 transforms before compression, down to every byte."""

import ctypes
import os
import random
import shutil
import subprocess
from pathlib import Path

import pytest

import fast_columns
import variants


@pytest.fixture(scope="module")
def compiler_path(tmp_path_factory):
    if "U_ENCODER" in os.environ:
        return os.environ["U_ENCODER"]
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None or os.name != "posix":
        pytest.skip("Optional U_ENCODER tests need a local build or POSIX C++17")
    target = tmp_path_factory.mktemp("u-encoder") / "separate.so"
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
            str(Path(__file__).with_name("separate.cpp")),
            "-o",
            str(target),
        ],
        check=True,
    )
    return str(target)


@pytest.fixture
def check(monkeypatch, compiler_path):
    monkeypatch.setenv("U_ENCODER", compiler_path)

    def verify(raw):
        expected = variants._separate(raw)
        transformed = fast_columns.separate(raw)
        assert type(transformed) is bytes and transformed == expected
        if b"\xff" not in raw and len(transformed) < len(raw):
            assert variants._restore(transformed, len(raw), True) == raw

    return verify


def test_order_selection(check):
    rng = random.Random(2495)
    keys = [b'"k_%d":' % i for i in range(500)]
    for count in (1, 2, 254, 255, 256, 500):
        selected = keys[:count]
        rng.shuffle(selected)
        row = b",".join(k + b'""' for k in selected)
        check((row + b",") * 2)
        check((row + b",") * 2 + b"".join(k + b"0," for k in selected[-7:]))
    check(b'{"x_hash":"abc","z_hash":"","key":123,"_hash":false,"hash":"plain"}' * 40)


def test_ranges_and_block_edges(check):
    for n in (0, 1, 62, 63, 64):
        key = b'"' + b"x" * n + b'":'
        for size in (0, 1, 127, 128, 129, 191, 192, 193):
            for value in (b"0" * size, b'"' + b"X" * size + b'"'):
                check((key + value + b",") * 32)
    source = b'{"a":1,"b":true,"q":"./:-_","kkk":"\x00"}'
    for i in range(len(source) + 1):
        check(source * 8 + source[:i])
        check(source[i:] + source * 8)
    check((b'"a":1,' * 174763)[: 1 << 20])
    check(bytes(range(256)) * 4096)


def test_synthetic_combinations(check):
    rng = random.Random(12345)
    fields = [
        b'"a":1,',
        b'"a":true,',
        b'"a":false}',
        b'"a":null]',
        b'"A":2.4e-11,',
        b'"A":-0.00,',
        b'"A":1E+3,',
        b'"_":1.',
        b'"x":["',
        b'"x":"x\\n",',
        b'"bad-key":"z",',
        b'"field":"_+-",',
        b'"a":1x,',
        b'"a":""}',
        b'"a":000,',
        b'"a":"ZZ',
        b'"x":"a":"b",',
        "č🏸".encode(),
    ]
    for _ in range(150):
        check(b"".join(rng.choices(fields, k=120)) + rng.randbytes(400))


def test_guarded_output_and_ceiling(compiler_path):
    fn = fast_columns._load(compiler_path)
    target = (ctypes.c_ubyte * 1024)()
    assert fn(b"x", 1, target, 0) == -1
    assert fn(None, 0, target, 1) == -1
    raw = b'{"abc":"xyz"}' * 200
    assert fn(raw, len(raw), target, 4) == -1
    assert bytes(target)[4:] == bytes(1020)
    for invalid in (bytearray(), None, b"a" * ((4 << 20) + 1)):
        with pytest.raises(ValueError):
            fast_columns.separate(invalid)


def test_absent_settings(monkeypatch, tmp_path):
    for path in ("", "relative.so", str(tmp_path / "does-not-exist.so")):
        monkeypatch.setenv("U_ENCODER", path)
        with pytest.raises(ValueError, match="U_ENCODER"):
            fast_columns.separate(b"")


def test_full_wide_block(check):
    record = b'{"choice":-3.0004e-9,"a_hash":"abc"}'
    size = 4 << 20
    check((record * (1 + size // len(record)))[:size])
