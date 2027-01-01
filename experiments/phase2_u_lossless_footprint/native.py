"""Private, explicitly requested U block expansion. Load only a trusted local build."""

import ctypes
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def load(path):
    if not Path(path).is_absolute():
        raise ValueError("U_NATIVE requires an absolute path")
    try:
        lib = ctypes.CDLL(path)
        abi = lib.u_restore_abi
        abi.argtypes = []
        abi.restype = ctypes.c_uint32
        if abi() != 0x55520001:
            raise ValueError("Incompatible U_NATIVE ABI")
        expand = lib.u_restore_v1
    except (OSError, AttributeError) as exc:
        raise ValueError("U_NATIVE load failed") from exc
    expand.argtypes = [
        ctypes.c_char_p,
        ctypes.c_uint32,
        ctypes.c_char_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_ubyte),
        ctypes.c_uint32,
    ]
    expand.restype = ctypes.c_int

    def restore(data, size, ids):
        if not (
            type(data) is bytes
            and type(size) is int
            and 0 < len(data) < size <= 1 << 20
            and type(ids) is bytes
            and len(ids) <= 255
        ):
            raise ValueError("Invalid native U block bounds")
        output = bytearray(size)
        target = (ctypes.c_ubyte * size).from_buffer(output)
        if expand(data, len(data), ids, len(ids), target, size) != 1:
            raise ValueError("Invalid native U block")
        return output

    return restore
