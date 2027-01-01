"""Trusted opt-in C++17 UC1 lexical filter. No zlib or domain work in this binding."""

import ctypes
import os
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _load(path):
    if not Path(path).is_absolute():
        raise ValueError("U_ENCODER requires an absolute path")
    try:
        lib = ctypes.CDLL(path)
        abi = lib.u_separate_abi
        abi.argtypes = []
        abi.restype = ctypes.c_uint32
        if abi() != 0x55530002:
            raise ValueError("Incompatible U_ENCODER ABI")
        encode = lib.u_separate_v1
    except (OSError, AttributeError) as exc:
        raise ValueError("U_ENCODER load failed") from exc
    encode.argtypes = [
        ctypes.c_char_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_ubyte),
        ctypes.c_uint32,
    ]
    encode.restype = ctypes.c_int
    return encode


def separate(block: bytes) -> bytes:
    if type(block) is not bytes or len(block) > 4 << 20:
        raise ValueError("Invalid U_ENCODER input")
    encode = _load(os.environ.get("U_ENCODER", ""))
    capacity = len(block) + 1 + 255 * 67 + 4 + 255 * 4
    output = (ctypes.c_ubyte * capacity)()
    used = encode(block, len(block), output, capacity)
    if not 0 <= used <= capacity:
        raise ValueError("U_ENCODER separation failed")
    return bytes(memoryview(output)[:used])
