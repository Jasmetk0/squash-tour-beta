"""No engine or compiler required. U2_LIBRARY adds cross-reader byte tests."""
import io
import json
from pathlib import Path
import os
import unittest
import zlib

from codec import Codec, LENGTH, MAX_FRAME, MAX_RAW, WIDTHS, legacy, reference


def cases():
    yield b""
    yield b"\0\xff\xff"
    yield b'["\xc3\xa9","\\u00e9","\\ud83c\\udfc6",1,1.00,-0,-0.0,1e+07,true,false,null]'
    yield (b'{"value":-0.00,"a_hash":"abc","b_hash":"def","x":"\\u1234",'
           b'"escaped":"a\\"b","next":[true,false,null],"n":1E-05}\n') * 75
    yield b"".join(b'{"k%d":1}' % i for i in reversed(range(300))) * 12
    yield b'{"a":1,"b":2}' * 2 + b'{"longer_repeated_key":null}' * 90
    yield b"".join(b'{"' + b"x"*k + b'":"' + b"Y"*v + b'"}'
                   for k in (1, 63, 64) for v in (0, 192, 193)) * 30
    for width in WIDTHS:
        yield b"x" * (width-1) + b"\xf0\x9f\x8f\x86"
    yield b'{"score":11,"f_hash":"e3"}' * 170000


class Blocks(unittest.TestCase):
    def setUp(self):
        self.ref = Codec()
        self.c = Codec(os.getenv("U2_LIBRARY"))

    def test_independent_wire_vectors(self):
        path = Path(__file__).parent / "evidence" / "vectors.json"
        for test in json.loads(path.read_text()):
            frame = bytes.fromhex(test["frame"])
            self.assertTrue(frame.startswith(test["tag"].encode()))
            for codec in (self.ref, self.c):
                with self.subTest(case=test["name"], tag=test["tag"]):
                    if test["expected"] is None:
                        with self.assertRaises(ValueError):
                            codec.decode(frame, test["size"])
                    else:
                        self.assertEqual(codec.decode(frame, test["size"]),
                                         bytes.fromhex(test["expected"]))

    def test_exact(self):
        for raw in cases():
            with self.subTest(n=len(raw)):
                original = legacy.encode("wide", raw)
                self.assertEqual(self.ref.encode(raw, "wide"), original)
                self.assertEqual(self.c.encode(raw, "wide"), original)
                self.assertEqual(legacy.decode("wide", original, len(raw)), raw)
                for mode in ("stock", "wide", "adaptive"):
                    frame = self.c.encode(raw, mode)
                    self.assertEqual(self.ref.encode(raw, mode), frame)
                    self.assertEqual(self.ref.decode(frame, len(raw)), raw)
                    self.assertEqual(self.c.decode(frame, len(raw)), raw)

    def test_strategies(self):
        for raw in cases():
            block = raw[:WIDTHS[-1]]
            for strategy in range(3):
                self.assertEqual(self.c._pack(block, strategy), reference(block, strategy))

    def test_reject(self):
        raw = b'{"score":11}' * 30
        for mode in ("wide", "adaptive"):
            f = self.c.encode(raw, mode)
            offset = 7 + (mode == "adaptive")
            member = f[offset+4:]
            for corrupt in [f[:i] for i in range(len(f))] + [
                b"UC5"+f[3:], f+b"x", f[:7]+b"\xff"+f[8:],
                f[:offset]+LENGTH.pack(0xffffffff)+member,
                f[:offset]+LENGTH.pack(2*len(member))+member*2,
                f[:offset]+LENGTH.pack(len(member))+member[:-1]+bytes([member[-1]^1]),
            ]:
                for c in (self.ref, self.c):
                    with self.assertRaises(ValueError):
                        c.decode(corrupt, len(raw))
            for bad in (-1, True, 0, len(raw)+1, MAX_RAW+1):
                with self.assertRaises(ValueError):
                    self.c.decode(f, bad)
            for size in (len(raw)-1, len(raw)+1, MAX_RAW+1, True):
                with self.assertRaises(ValueError):
                    list(self.c.encode_stream(io.BytesIO(raw), size, mode))
        with self.assertRaises(ValueError):
            self.c.decode(b"x" * (MAX_FRAME+1), 0)

    def test_fixed_stream_reads(self):
        class Source(io.BytesIO):
            def read(self, n=-1):
                if not 0 <= n <= WIDTHS[-1]+4128:
                    raise AssertionError("unbounded read")
                return super().read(n)
        raw = b"\x00" * (WIDTHS[-1]+1)
        for mode in ("wide", "adaptive"):
            frame = b"".join(self.c.encode_stream(Source(raw), len(raw), mode))
            self.assertEqual(b"".join(self.c.decode_stream(Source(frame), len(raw))), raw)
            with self.assertRaises(ValueError):
                list(self.c.decode_stream(Source(frame), len(raw), mode="stock"))

    def test_extra_stock_member(self):
        f = zlib.compress(b"abc")
        for bad in (f+f, f[:-1], zlib.compress(b"abcd")):
            with self.assertRaises(ValueError):
                self.c.decode(bad, 3)


if __name__ == "__main__":
    unittest.main()
