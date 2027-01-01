"""U2 optional instrumentation regressions on a trusted, explicitly selected build."""

import ctypes as C
import os
from pathlib import Path
import unittest
import zlib


class Profile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.environ.get("U2_LIBRARY")
        if not path:
            raise unittest.SkipTest("U2_LIBRARY is unset")
        if not Path(path).is_absolute():
            raise ValueError("U2_LIBRARY requires a trusted absolute path")
        lib = C.CDLL(path)
        abi = lib.u2_encoder_abi
        abi.argtypes = []
        abi.restype = C.c_uint32
        if abi() != 0x55324501:
            raise ValueError("U2 encoder ABI mismatch")
        args = [C.c_char_p, C.c_size_t, C.POINTER(C.c_ubyte),
                C.c_size_t, C.POINTER(C.c_size_t), C.c_uint]
        cls.lib = lib
        lib.u2_encode.argtypes = args
        lib.u2_encode.restype = C.c_int
        lib.u2_encode_profile.argtypes = args + [C.POINTER(C.c_uint64), C.c_size_t]
        lib.u2_encode_profile.restype = C.c_int

    def test_trials(self):
        # Both UC4 and pruned are possible. The two w occurrences pay
        # insufficient overhead. The two hash fields share a single stream.
        rich = (b'{"w":0,"w":1,' + b'"first_hash":"AA","second_hash":-0.00e+1,' * 48
                + b'"p":"\\u0078"}')
        for raw, fields, distinct in [
            (b"", 0, 0), (b'{"a":1,"a":2}', 2, 1),
            (rich, 98, 3), (rich + b"\xff", 0, 0),
        ]:
            cap = len(raw) + len(raw) // 1024 + 32
            for strategy in range(3):
                with self.subTest(size=len(raw), strategy=strategy):
                    buf = (C.c_ubyte * cap)()
                    used = C.c_size_t(0)
                    args = raw, len(raw), buf, cap, C.byref(used), strategy
                    self.assertEqual(self.lib.u2_encode(*args), 0)
                    expected = bytes(buf[:used.value])
                    C.memset(buf, 0, cap)
                    missing = 2**64 - 1
                    slots = (C.c_uint64 * 9)(*([missing] * 9))
                    self.assertEqual(self.lib.u2_encode_profile(*args, slots, 8), 0)
                    self.assertEqual(bytes(buf[:used.value]), expected)
                    self.assertNotIn(missing, slots[:8])
                    self.assertEqual(slots[8], missing)
                    self.assertEqual(slots[4:6], [fields, distinct])
                    if raw == rich:
                        self.assertEqual(slots[6], strategy + 1)
                        self.assertIn(slots[7], ((1,), (0, 1), (0, 1, 2))[strategy])
                    else:
                        self.assertEqual(slots[6:8], [1, 0])
                    literal = len(zlib.decompress(expected)) == len(raw)
                    self.assertEqual(literal, slots[7] == 0)

    def test_counter_contract(self):
        out = (C.c_ubyte * 32)()
        slots = (C.c_uint64 * 9)(*range(9))
        used = C.c_size_t()
        for pointer, size in [(None, 8), (slots, 7), (slots, 9)]:
            used.value = 42
            status = self.lib.u2_encode_profile(b"", 0, out, 32, C.byref(used), 0, pointer, size)
            self.assertEqual(status, 1)
            self.assertEqual(used.value, 0)
            self.assertEqual(slots[:], list(range(9)))


if __name__ == "__main__":
    unittest.main()
