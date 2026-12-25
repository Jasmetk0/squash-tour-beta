"""Isolated sport-rng.v3 match candidate. No production routing or persistence."""

from functools import lru_cache
from struct import Struct, error as StructError
from hashlib import blake2b
from math import isfinite

from beta_engine.core.types import Seed, SeedScope

_PREFIX = b"sport-rng.v3/match\0"
_SCOPE = {scope: scope.value.encode("ascii") + b"\0" for scope in SeedScope}
_MASK = 0xFFFFFFFF


def _initial_words():
    words = [19650218]
    for i in range(1, 624):
        previous = words[-1]
        words.append((1812433253 * (previous ^ (previous >> 30)) + i) & _MASK)
    return words


_BASE = _initial_words()


class _MT:
    """Word-level Python reference for match_rng.hpp, independent of Python's random module."""

    __slots__ = ("words", "index")

    def __init__(self, value):
        key = [(value >> shift) & _MASK for shift in range(0, max(1, value.bit_length()), 32)]
        words = _BASE.copy()
        i = 1
        for k in range(624 + 623):
            prev = words[i - 1]
            if k < 624:
                j = k % len(key)
                factor, add = 1664525, key[j] + j
            else:
                factor, add = 1566083941, -i
            words[i] = ((words[i] ^ ((prev ^ (prev >> 30)) * factor)) + add) & _MASK
            i += 1
            if i == 624:
                words[0], i = words[-1], 1
        words[0] = 0x80000000
        self.words, self.index = words, 0

    def word(self):
        mt, i = self.words, self.index
        self.index = (i + 1) % 624
        y = (mt[i] & 0x80000000) | (mt[self.index] & 0x7FFFFFFF)
        x = mt[i] = mt[(i + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
        x ^= x >> 11
        x ^= (x << 7) & 0x9D2C5680
        x ^= (x << 15) & 0xEFC60000
        return x ^ (x >> 18)

    def getrandbits(self, bits):
        """Same raw word interface as the checked CPython accelerator."""
        if bits != 32:
            raise ValueError("only full MT words are supported")
        return self.word()

    def random(self):
        return (((self.word() >> 5) << 26) | (self.word() >> 6)) * (2.0**-53)


def _accelerator():
    # The optional CPython primitive only supplies MT words and exact 53-bit draws.
    # Never delegate distribution, seed framing, choice or shuffle to random.py.
    try:
        from _random import Random
    except ImportError:
        return None
    for seed in (0, 1 << 32, (1 << 95) + 1, (1 << 128) - 1):
        engine, reference = Random(seed), _MT(seed)
        for _ in range(420):  # cross two state wraps, including a mixed cursor
            if engine.getrandbits(32) != reference.word() or engine.random() != reference.random():
                return None
    return Random


_FAST = _accelerator()


_pack_int = Struct(">q").pack


def _text(value):
    data = value.encode("utf-8")
    return b"s" + len(data).to_bytes(4, "big") + data


# Cache bounded, seed-independent framing only. Never cache draws or generators.
_short_text = lru_cache(maxsize=256)(_text)


def _part(value):
    if type(value) is str:
        return _short_text(value) if len(value) <= 64 else _text(value)
    if type(value) is not int:
        raise TypeError("expected an exact str or int coordinate")
    try:
        return b"i" + _pack_int(value)
    except StructError as exc:
        raise OverflowError("expected signed 64-bit coordinate") from exc


def _batch(scope, children):
    if type(scope) is not SeedScope:
        raise TypeError("expected SeedScope")
    if len(children) > 32:
        raise ValueError("at most 32 children")
    for parts in children:
        if type(parts) is not tuple:
            raise TypeError("expected a tuple of coordinates")


def _bound(x):
    if type(x) is int and -(1 << 51) <= x <= 1 << 51:
        return float(x)
    if type(x) is not float:
        raise TypeError("expected a float or small integer")
    return x


class PortableRngV3:
    """Match-only candidate. Each branch has an independent cursor."""

    __slots__ = ("_seed", "_engine", "_prefix")
    _factory = _FAST

    def __init__(self, seed: Seed):
        if type(seed) is not Seed or type(seed.value) is not int:
            raise TypeError("expected Seed(int)")
        if not 0 <= seed.value < 1 << 128:
            raise ValueError("expected an unsigned 128-bit seed")
        self._seed = seed
        self._engine = self._prefix = None

    @property
    def seed(self):
        return self._seed

    def _child(self, scope, parts):
        if type(scope) is not SeedScope:
            raise TypeError("expected SeedScope")
        prefix = self._prefix
        if prefix is None:
            prefix = self._prefix = _PREFIX + self.seed.value.to_bytes(16, "big")
        data = prefix + _SCOPE[scope]
        if len(parts) <= 2:
            for part in parts:
                data += _part(part)
        else:
            data += b"".join(map(_part, parts))
        return int.from_bytes(blake2b(data, digest_size=16).digest(), "big")

    def derive(self, scope, *parts):
        return Seed(self._child(scope, parts))

    def branch(self, scope, *parts):
        return type(self)(Seed(self._child(scope, parts)))

    def first_randoms(self, scope, *children):
        _batch(scope, children)
        factory = self._factory or _MT
        return tuple([factory(self._child(scope, parts)).random() for parts in children])

    def _start(self):
        self._engine = (self._factory or _MT)(self.seed.value)
        return self._engine

    def word(self):
        engine = self._engine or self._start()
        return engine.getrandbits(32)

    def random(self):
        return (self._engine or self._start()).random()

    def uniform(self, a, b):
        low, high = _bound(a), _bound(b)
        width = high - low
        if not isfinite(width):
            raise ValueError("expected finite span")
        return low + width * self.random()

    def randbelow(self, n):
        if type(n) is not int:
            raise TypeError("expected an integer limit")
        if not 1 <= n <= 1 << 64:
            raise ValueError("expected limit in [1, 2**64]")
        bits = n.bit_length()
        # Same consumption as the existing small-range sampler, even for
        # powers of two. Low word first, high bits of the final partial word.
        if bits > 32:
            return self._sample_words(n, bits)
        engine = self._engine or self._start()
        shift = 32 - bits
        while (value := engine.getrandbits(32) >> shift) >= n:
            pass
        return value

    def _sample_words(self, n, bits):
        while (value := self._bits(bits)) >= n:
            pass
        return value

    def _bits(self, bits):
        value = self.word() | (self.word() >> max(0, 64 - bits)) << 32
        if bits == 65:
            value |= (self.word() >> 31) << 64
        return value

    def randint(self, a, b):
        if type(a) is not int or type(b) is not int:
            raise TypeError("expected integer endpoints")
        if not -(1 << 63) <= a <= b < 1 << 63:
            raise ValueError("expected ordered signed 64-bit bounds")
        return a + self.randbelow(b - a + 1)

    def choice(self, sequence):
        if type(sequence) not in (list, tuple, str, bytes, range):
            raise TypeError("expected a built-in sequence")
        size = len(sequence)
        if not size:
            raise IndexError("empty choice")
        return sequence[self.randbelow(size)]

    def shuffle(self, sequence):
        if type(sequence) is not list:
            raise TypeError("expected a list")
        for i in range(len(sequence) - 1, 0, -1):
            j = self.randbelow(i + 1)
            sequence[i], sequence[j] = sequence[j], sequence[i]
