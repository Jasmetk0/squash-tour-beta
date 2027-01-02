"""U2 independent record filters. This module has no SQLite or engine dependency."""
import ctypes as ct
import importlib.util
import io
import os
import re
import struct
import zlib
from collections import Counter
from pathlib import Path

MAX_RAW = 64 << 20
MAX_FRAME = 65 << 20
WIDTHS = (256 << 10, 1 << 20, 4 << 20)
LENGTH = struct.Struct(">I")
FIELD = re.compile(rb'("[a-zA-Z0-9_]{1,63}":)("[a-zA-Z0-9._:/-]{0,192}"|[a-z0-9.+-]{1,128})(?=[,}\]])')
U = Path(__file__).resolve().parents[1] / "phase2_u_lossless_footprint"


class _NoSaving(Exception):
    """Stop only a private candidate whose complete frame cannot beat stock."""


def require(ok, reason="invalid frame"):
    if not ok:
        raise ValueError(reason)


def _legacy():
    require("U_ENCODER" not in os.environ and "U_NATIVE" not in os.environ,
            "legacy arm requires pure Python U")
    spec = importlib.util.spec_from_file_location("u_cp005", U / "variants.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Use CP-005's unmodified Python reader as the independent decoding oracle.
legacy = _legacy()


def _inflate(data, limit):
    reader = zlib.decompressobj()
    try:
        result = reader.decompress(data, limit + 1)
    except zlib.error as exc:
        raise ValueError("invalid zlib member") from exc
    require(len(result) <= limit and reader.eof and
            not reader.unused_data and not reader.unconsumed_tail)
    return result


def _separate(block, keys):
    channels = {}
    refs = {}
    header = bytearray([len(keys)])
    for i, key in enumerate(sorted(keys, key=lambda x: x[::-1])):
        header.append(len(key))
        header.extend(key)
        group = b"" if key.endswith(b'_hash":') else key
        refs[key] = (i, channels.setdefault(group, bytearray()))
    mask = bytearray()
    last = 0
    for m in FIELD.finditer(block):
        if m[1] in refs:
            index, col = refs[m[1]]
            mask.extend(block[last:m.start()])
            mask.extend((255, index))
            last = m.end()
            col.extend(m[2])
            col.append(0)
    mask.extend(block[last:])
    for data in (mask, *channels.values()):
        header.extend(LENGTH.pack(len(data)))
        header.extend(data)
    return header


def reference(block, strategy):
    """Independent Python specification, ties in trial order."""
    require(strategy in (0, 1, 2))
    if b"\xff" in block:
        return zlib.compress(block, 6)
    counts = Counter(m[1] for m in FIELD.finditer(block))
    full = [k for k, count in counts.most_common(255) if count > 1]
    trials = [full]
    if strategy == 2:
        subset = [k for k in full if counts[k] * (len(k)-3) > len(k)+5]
        if subset != full:
            trials.append(subset)
    best = zlib.compress(block, 6) if strategy else None
    for keys in trials:
        if keys:
            candidate = _separate(block, keys)
            if len(candidate) < len(block):
                packed = zlib.compress(candidate, 6)
                if best is None or len(packed) < len(best):
                    best = packed
    return best if best is not None else zlib.compress(block, 6)


def _adaptive_width(sample, size):
    # A single bounded prefix, no training or lookups outside the object.
    if size <= WIDTHS[0] or b"\xff" in sample:
        return 0
    hits = sum(1 for _ in FIELD.finditer(sample))
    if hits < len(sample) // 256:
        return 0
    return 2 if size > WIDTHS[1] and hits * 48 >= len(sample) else 1


def _get(reader, n):
    chunk = reader.read(n)
    require(type(chunk) is bytes and len(chunk) == n, "short input")
    return chunk


def _blocks(size, width):
    for pos in range(0, max(1, size), width):
        yield min(width, size - pos)


def _bind(path):
    require(Path(path).is_absolute(), "use absolute path to trusted local build")
    lib = ct.CDLL(str(path))
    ptr, sz, code = ct.c_void_p, ct.c_size_t, ct.c_uint
    for name, magic in (("encoder", 0x55324501), ("decoder", 0x55324401)):
        abi = getattr(lib, "u2_" + name + "_abi")
        abi.argtypes, abi.restype = [], ct.c_uint32
        require(abi() == magic, "incompatible U2 ABI")
    lib.u2_encode.argtypes = [ptr, sz, ptr, sz, ct.POINTER(sz), code]
    lib.u2_encode.restype = ct.c_int
    lib.u2_decode.argtypes = [ptr, sz, ptr, sz]
    lib.u2_decode.restype = ct.c_int
    for f in (lib.u2_zlib_build, lib.u2_zlib_runtime):
        f.argtypes, f.restype = [], ct.c_char_p
    return lib


class Codec:
    """One reusable scratch area per serial caller. Input bytes borrowed only during a call."""

    def __init__(self, library=None, *, profile=False):
        self.lib = None if library is None else _bind(library)
        self.scratch = None
        self.profile = profile
        self.counters = Counter()
        if self.lib:
            self.scratch = ct.create_string_buffer(WIDTHS[-1] + 4128)
            if profile:
                fn = self.lib.u2_encode_profile
                fn.argtypes = self.lib.u2_encode.argtypes + [ct.POINTER(ct.c_uint64), ct.c_size_t]
                fn.restype = ct.c_int
                fn = self.lib.u2_decode_profile
                fn.argtypes = self.lib.u2_decode.argtypes + [ct.POINTER(ct.c_uint64), ct.c_size_t]
                fn.restype = ct.c_int

    def version(self):
        return dict(python_zlib=zlib.ZLIB_RUNTIME_VERSION,
                    native_build=self.lib.u2_zlib_build().decode() if self.lib else None,
                    native_runtime=self.lib.u2_zlib_runtime().decode() if self.lib else None)

    def _pack(self, data, strategy, remaining=None):
        if not self.lib:
            return reference(data, strategy)
        n = len(data)
        full = n + n // 1024 + 32
        cap = full if remaining is None else min(full, remaining)
        require(cap > 0, "empty encoder buffer")
        used = ct.c_size_t(cap + 1)  # Require the ABI to report zero on no_space.
        args = (data, n, self.scratch, cap, ct.byref(used), strategy)
        if self.profile:
            fields = (ct.c_uint64 * 8)()
            rc = self.lib.u2_encode_profile(*args, fields, len(fields))
            for k, v in zip(("scan_ns", "selection_ns", "separation_ns", "compress_ns",
                             "fields", "distinct_per_block", "zlib_calls"), fields):
                self.counters[k] += v
            if rc == 0:
                self.counters[f"choice_{fields[7]}"] += 1
        else:
            rc = self.lib.u2_encode(*args)
        # The existing ABI tries all eligible representations before returning
        # no_space. A full-size refusal or a dirty length is still an error.
        if rc == 6 and cap < full and used.value == 0:
            if self.profile:
                self.counters["no_saving"] += 1
            raise _NoSaving
        require(rc == 0 and 0 < used.value <= cap, f"encoder error {rc}")
        return self.scratch[:used.value]

    def _unpack(self, packed, expected):
        if not self.lib:
            data = _inflate(packed, expected)
            if len(data) == expected:
                return data
            return bytes(legacy._restore(data, expected, True))
        args = (packed, len(packed), self.scratch, expected)
        if self.profile:
            fields = (ct.c_uint64 * 4)()
            rc = self.lib.u2_decode_profile(*args, fields, len(fields))
            for k, v in zip(("reserve_ns", "inflate_ns", "dictionary_ns", "merge_ns"), fields):
                self.counters[k] += v
        else:
            rc = self.lib.u2_decode(*args)
        require(rc == 0, f"decoder error {rc}")
        return self.scratch[:expected]

    def encode_stream(self, reader, size, mode):
        """Yield header and members. Blocking exact-read source, one object through EOF."""
        yield from self._encode_parts(reader, size, mode, None)

    def _encode_parts(self, reader, size, mode, remaining):
        require(type(size) is int and 0 <= size <= MAX_RAW)
        require(mode in ("wide", "adaptive"))
        sample = b""
        if mode == "adaptive":
            sample = _get(reader, min(65536, size))
            code = _adaptive_width(sample, size)
            header = b"UA1" + LENGTH.pack(size) + bytes([code])
        else:
            code = 2
            header = b"UC4" + LENGTH.pack(size)
        width = WIDTHS[code]
        if remaining is not None:
            count = max(1, (size + width - 1) // width)
            remaining -= len(header) + count * LENGTH.size
        yield header
        for n in _blocks(size, width):
            if remaining is not None and remaining <= 0:
                raise _NoSaving
            data = sample + _get(reader, n - len(sample))
            sample = b""
            packed = self._pack(data, 2 if mode == "adaptive" else 0, remaining)
            if remaining is not None:
                remaining -= len(packed)
            yield LENGTH.pack(len(packed))
            yield packed
        require(reader.read(1) == b"", "surplus input")

    def encode_candidate(self, raw, mode, stock_size, *, on_width=None):
        """Return a whole frame without the outer marker, or None if it cannot win."""
        require(type(raw) is bytes and len(raw) <= MAX_RAW)
        require(type(stock_size) is int and stock_size > 0)
        require(mode in ("wide", "adaptive", "legacy"))
        # Reserve one byte for the outer U marker and one for strict savings.
        # Reference and legacy arms keep their independent full-frame decision.
        if self.lib and mode != "legacy":
            parts = self._encode_parts(io.BytesIO(raw), len(raw), mode, stock_size - 2)
            header = next(parts)
            if on_width is not None and mode == "adaptive":
                on_width(header[7])
            try:
                frame = b"".join((header, *parts))
            except _NoSaving:
                return None
            require(len(frame) <= MAX_FRAME and len(frame) + 1 < stock_size,
                    "encoder exceeded candidate budget")
            return frame
        frame = self.encode(raw, mode)
        if on_width is not None and mode == "adaptive":
            on_width(frame[7])
        return frame if len(frame) + 1 < stock_size else None

    def decode_stream(self, reader, size, *, mode=None):
        require(type(size) is int and 0 <= size <= MAX_RAW)
        tag = _get(reader, 3)
        require(tag in (b"UC4", b"UA1") and _get(reader, 4) == LENGTH.pack(size))
        require(mode is None or mode == ("wide" if tag == b"UC4" else "adaptive"))
        code = 2 if tag == b"UC4" else _get(reader, 1)[0]
        require(code < len(WIDTHS))
        for n in _blocks(size, WIDTHS[code]):
            length, = LENGTH.unpack(_get(reader, 4))
            require(0 < length <= n + n // 1024 + 32)
            yield self._unpack(_get(reader, length), n)
        require(reader.read(1) == b"", "surplus frame")

    def encode(self, raw, mode):
        require(type(raw) is bytes and len(raw) <= MAX_RAW)
        if mode == "stock":
            return zlib.compress(raw, 6)
        if mode == "legacy":
            return legacy.encode("wide", raw)
        frame = b"".join(self.encode_stream(io.BytesIO(raw), len(raw), mode))
        require(len(frame) <= MAX_FRAME)
        return frame

    def decode(self, frame, size):
        require(type(frame) is bytes and 0 < len(frame) <= MAX_FRAME)
        require(type(size) is int and 0 <= size <= MAX_RAW)
        if frame.startswith(b"\x78"):
            raw = _inflate(frame, size)
            require(len(raw) == size)
            return raw
        return b"".join(self.decode_stream(io.BytesIO(frame), size))
