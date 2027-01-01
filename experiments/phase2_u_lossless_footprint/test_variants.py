"""Byte-level differential and rejection checks, independent of domain parsing."""

import hashlib
import itertools
import random
import struct
import zlib

import pytest

import variants

ROW = (
    b'{"event_hash":"fce","current":-0.00,"previous_event_hash":"abd",'
    b'"after":[false,null],"player_id":"id:1","winner":null}'
)
MANY = b"[" + b",".join([ROW] * 100) + b"]"


def _roundtrip(mode, raw, base=b""):
    encoded = variants.encode(mode, raw, base)
    decoded = variants.decode(mode, encoded, len(raw), base)
    assert type(decoded) is bytes and decoded == raw
    assert hashlib.sha256(decoded).digest() == hashlib.sha256(raw).digest()
    assert variants.encode(mode, raw, base) == encoded
    return encoded


@pytest.mark.parametrize("mode", variants.MODES)
def test_byte_identity(mode):
    rows = [
        b"",
        b"{}",
        b"null",
        b"[]",
        b'[{"a":1,"b":2},{"b":2,"a":1}]',
        (
            b"[1,1.0,1e0,1E+002,-0,-0.0,5e-324,1.7976931348623157e+308,"
            b"9223372036854775808,-9223372036854775809,18446744073709551616]"
        ),
        b'{"a":"\\u010d\\n\\t\\\\\\"","empty":"","zero":"\\u0000"}',
        '{"W":52,"label":"příliš žluťoučký 🏸","alias":"é/é"}'.encode(),
        b'{"W":61,"season":[],"policy":{"compact":false}}',
        bytes(range(256)),
        MANY,
        b"a" * 8193,
        b"\x00" * 257,
    ]
    rng = random.Random(2495)
    for i, raw in enumerate(rows):
        _roundtrip(mode, raw, rows[i - 1])
    for _ in range(50):
        raw = b"".join(rng.choices(rows, k=6))
        _roundtrip(mode, raw, rows[0])
        _roundtrip(mode, raw, raw[:-1] + rng.randbytes(1))


@pytest.mark.parametrize("mode", variants.MODES)
def test_cross_block_and_utf8_split(mode):
    raw = b" " * ((1 << 20) - 1) + "🏸".encode() + MANY
    _roundtrip(mode, raw, raw[:200] + b"!" + raw[201:])
    _roundtrip(mode, b"\xff" * (1 << 20))


@pytest.mark.parametrize("mode", variants.MODES)
def test_reject_bad_envelope(mode):
    packed = _roundtrip(mode, MANY, ROW)
    for index in (0, 1, 2, 3, 5, 6, 7, len(packed) - 1):
        changed = bytearray(packed)
        changed[index] ^= 1
        with pytest.raises(ValueError):
            variants.decode(mode, bytes(changed), len(MANY), ROW)
    for data in (b"", packed + b"!", packed[:-1], packed * 2):
        with pytest.raises(ValueError):
            variants.decode(mode, data, len(MANY), ROW)
    for size in (True, -1, 1.0, len(MANY) - 1, len(MANY) + 1, (64 << 20) + 1):
        with pytest.raises(ValueError):
            variants.decode(mode, packed, size, ROW)
    with pytest.raises(ValueError):
        variants.encode(mode, bytearray())
    with pytest.raises(ValueError):
        variants.encode(mode, b"", None)
    with pytest.raises(ValueError):
        variants.encode("future", b"")
    for other in set(variants.MODES) - {mode}:
        with pytest.raises(ValueError):
            variants.decode(other, packed, len(MANY), ROW)


def test_one_exact_base_only():
    for a, b in itertools.product((b"", b"x", b"ab", b"abx", b"xab"), repeat=2):
        _roundtrip("base", a, b)
    prior = ROW * 1000
    edge = 32769
    data = prior[:edge] + b"other" + prior[edge:]
    packed = _roundtrip("base", data, prior)
    assert len(packed) < 100
    with pytest.raises(ValueError):
        variants.decode("base", packed, len(data), prior + b"!")
    bad = packed[:39] + struct.pack(">II", len(prior), 1) + packed[47:]
    with pytest.raises(ValueError):
        variants.decode("base", bad, len(data), prior)


def _record(data):
    return struct.pack(">I", len(data)) + data


@pytest.mark.parametrize("tag,mode", [(b"UT1", "token"), (b"UC1", "columns")])
def test_invalid_blocks(tag, mode):
    raw_length = 1024
    header = tag + struct.pack(">I", raw_length)
    key = b'\x08"field":'
    for transform in [
        b"",
        b"\x01",
        b"\x00",
        b"\x02" + 2 * key,
        b"\x01" + key + b"\xff\x04",
        b"\x01" + key + b"\xff\x00" * 200,
        b"\x01" + key + _record(b"\xff\x00") + _record(b"missing_nul"),
        b"\x01" + key + _record(b"\xff\x00") + _record(b"q\x00extra\x00"),
        b"z" * 1000000,
    ]:
        with pytest.raises(ValueError):
            variants.decode(
                mode, header + _record(zlib.compress(transform)), raw_length
            )
    literal = zlib.compress(b"z" * raw_length)
    with pytest.raises(ValueError):
        variants.decode(mode, header + _record(literal + literal), raw_length)


@pytest.mark.parametrize("mode", ("token", "columns"))
def test_dictionary_reached(mode):
    raw = (
        b"["
        + b",".join(
            b'{"field_%03d":"text_%03d"}' % (i, i) for _ in range(6) for i in range(300)
        )
        + b"]"
    )
    frame = _roundtrip(mode, raw)
    transformed = zlib.decompress(frame[11:])
    assert len(transformed) < len(raw)
    assert transformed[0] == 255


def test_hash_channel_order_and_values():
    # A and B have different multiplicities. Empty values stay quoted.
    a = b'{"a_hash":"A0","b_hash":"B0","s":-0.00}'
    b = b'{"b_hash":"B1","a_hash":"A1","s":1.00e-30}'
    c = b'{"a_hash":"","s":1.0}'
    raw = b"[" + b",".join([a, b, c] * 40) + b"]"
    frame = _roundtrip("columns", raw)
    values = zlib.decompress(frame[11:])
    assert b'"A0"\0"B0"\0"B1"\0"A1"\0""\0' in values


def test_reject_column_surplus_even_when_exact_output_length():
    size = 8 * 80 + 80
    header = b"UC1" + struct.pack(">I", size)
    transform = b'\x01\x08"field":' + _record(b"\xff\x00" * 80)
    for count in (79, 81):
        body = transform + _record(b"1\x00" * count)
        with pytest.raises(ValueError):
            variants.decode("columns", header + _record(zlib.compress(body)), size)


def test_caps_checked_before_work(monkeypatch):
    monkeypatch.setattr(variants, "MAX_RAW", 16)
    for mode in variants.MODES:
        with pytest.raises(ValueError):
            variants.encode(mode, b"0" * 17)
        with pytest.raises(ValueError):
            variants.encode(mode, b"", b"0" * 17)
    monkeypatch.setattr(variants, "MAX_FRAME", 8)
    with pytest.raises(ValueError):
        variants.decode("token", b"UT1" + bytes(6), 0)


def test_wide_straddles_unicode_and_checks_mode():
    raw = b" " * ((4 << 20) - 1) + "🏸".encode() + MANY
    wide = _roundtrip("wide", raw)
    with pytest.raises(ValueError):
        variants.decode("columns", wide, len(raw))
    with pytest.raises(ValueError):
        variants.decode("wide", wide[:-1], len(raw))
