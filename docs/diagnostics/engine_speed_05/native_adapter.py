"""Diagnostic-only, reversible exact-first-draw adapter for the real RNG class."""
from contextlib import contextmanager
import ctypes
from pathlib import Path


@contextmanager
def installed(rng_cls, library=None):
    """Use C for first random/uniform; replay it before any stateful follow-up.

    No production change. Never overlap contexts or use RNG instances beyond
    the lifetime of the context; original RNG is not thread-safe per instance.
    """
    lib = ctypes.CDLL(str(library or Path(__file__).with_name('mt_first.so')))
    lib.prepare()
    native = lib.first_random
    native.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    native.restype = ctypes.c_double
    original_property = rng_cls._random
    original_random = rng_cls.random
    original_uniform = rng_cls.uniform
    mask = (1 << 64) - 1

    def generator(self):
        g = original_property.fget(self)
        if getattr(self, '_exp05_first_pending', False):
            g.random()
            self._exp05_first_pending = False
        return g

    def random(self):
        if self._generator is None and not getattr(self, '_exp05_first_pending', False):
            s = self._seed.value
            if type(s) is int and 0 <= s <= (1 << 128)-1:
                value = native(s & mask, s >> 64)
                self._exp05_first_pending = True
                return value
        return original_random(self)

    def uniform(self, a, b):
        # Preserve Python's expression and use the exact same first draw.
        # Other numeric types use the unmodified stateful operation.
        if type(a) in (int, float) and type(b) in (int, float):
            return a + (b - a) * random(self)
        return original_uniform(self, a, b)

    rng_cls._random = property(generator)
    rng_cls.random = random
    rng_cls.uniform = uniform
    try:
        yield
    finally:
        rng_cls.uniform = original_uniform
        rng_cls.random = original_random
        rng_cls._random = original_property
