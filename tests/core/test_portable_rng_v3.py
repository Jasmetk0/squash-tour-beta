"""Literal pre-routing vectors. No random.Random oracle at test time."""

import hashlib
import math
import os
import struct
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import pytest

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.rng import match_rng_source
from beta_engine.core.types import Seed, SeedScope

MATCH = SeedScope.MATCH
MAX = (1 << 128) - 1
LIMITS = (
    1,
    2,
    3,
    7,
    8,
    2**31,
    2**31 + 1,
    2**32 - 1,
    2**32,
    2**32 + 1,
    2**53 + 1,
    2**63 - 1,
    2**63,
    2**64 - 1,
    2**64,
)


class WordReference(PortableRngV3):
    _factory = None


def _factory(name):
    if name == "native":
        # Explicit test build only. A requested native run cannot silently fall back.
        from _rng_v3 import make

        return make
    return {"reference": WordReference, "python": PortableRngV3}[name]


BACKENDS = ["reference", "python"]
if os.environ.get("TEST_RNG_V3_NATIVE") == "1":
    BACKENDS.append("native")


@pytest.fixture(params=BACKENDS)
def make(request):
    return _factory(request.param)


@pytest.mark.parametrize(
    "vector",
    [
        (0, 3626764237, "0x1.8a7dbee104a64p-2", 3823568514),
        (1, 577090037, "0x1.236eb0b63c5abp-1", 3445702192),
        (2**32, 485306839, "0x1.67be2eb57b6a8p-2", 4014597330),
        (2**64 + 1, 437050517, "0x1.b6cf9f2e634a3p-1", 1867347033),
        (2**96 - 1, 1676656859, "0x1.687248bcda405p-1", 3234672973),
        (MAX, 1009630920, "0x1.9091cf35fd75ap-1", 2125669722),
    ],
)
def test_words_and_binary64(make, vector):
    seed, first, unit, last = vector
    rng = make(Seed(seed))
    assert rng.seed == Seed(seed)
    assert (rng.word(), rng.random().hex(), rng.word()) == (first, unit, last)


def test_ranges_and_rejection_cursor(make):
    rng = make(Seed(0))
    # Top four bits are 13 (reject), 6 (accept). Next draw must be word three.
    assert rng.randbelow(8) == 6 and rng.word() == 3255389356
    rng = make(Seed(803))
    assert [rng.randbelow(n) for n in LIMITS] == [
        0,
        0,
        1,
        4,
        6,
        473423217,
        1056799001,
        3220416549,
        4215834076,
        1031855699,
        6226633746718922,
        4387816006864621,
        7203310799350331548,
        10689609888441186345,
        7053184312115552422,
    ]
    assert rng.randint(-(2**63), 2**63 - 1) == -1034735632444167683
    assert rng.randint(-(2**63), -(2**63)) == -(2**63)
    assert rng.randint(2**63 - 2, 2**63 - 1) == 2**63 - 1
    assert rng.choice(range(94, -88, -3)) == 7
    values = list(range(13))
    assert rng.shuffle(values) is None
    assert values == [11, 8, 1, 12, 3, 7, 6, 9, 5, 0, 4, 2, 10]
    rng.shuffle([])
    rng.shuffle(["single"])
    assert rng.word() == 1259940225


def test_separate_rounding_and_threshold_neighbours(make):
    # The fused multiply-add would end in ...09d (one ULP lower).
    assert make(Seed(2)).uniform(-0.38, 0.38).hex() == "0x1.62e773de3409ep-2"
    rng = make(Seed(77))
    spans = [(0.0, -0.0), (-0.0, -0.0), (-0.38, 0.38), (10, -1), (0.0, 5e-324), (-1e100, 1e100)]
    assert [rng.uniform(a, b).hex() for a, b in spans] == [
        "0x0.0p+0",
        "0x0.0p+0",
        "-0x1.93eaa9d02f41ap-3",
        "0x1.e75d872a7a560p-1",
        "0x0.0p+0",
        "-0x1.bd01c4ef4d260p+327",
    ]
    value = make(Seed(0)).random()
    threshold = float.fromhex("0x1.b0580f98a7dbep-1")
    assert [value < p for p in (math.nextafter(threshold, 0), threshold, math.nextafter(threshold, 1))] == [
        False,
        False,
        True,
    ]


def test_typed_coordinates_and_batched_first_draws(make):
    rng = make(Seed(42))
    children = ((), ("a|b",), ("a", "b"), ("1",), (1,), ("č\0😀", -7), (-(2**63), 2**63 - 1), ("x" * 250,))
    expected = [
        261510856318510111662454011495225669170,
        5657052872379028830541546397620863985,
        144104181957668301469404733145999064647,
        165870236600406740847783344802496231178,
        59103992230743550919888602319591011950,
        35149443693895327361589349460734894154,
        4318880651425871017795369493219354382,
        103020626513883221622530130567106691669,
    ]
    for parts, seed in zip(children, expected, strict=True):
        assert rng.derive(MATCH, *parts) == rng.branch(MATCH, *parts).seed == Seed(seed)
    assert [rng.derive(scope).value for scope in SeedScope] == [
        146588168949999004252906964331037384662,
        18351587540545143014145301359395183438,
        274053519651724211244865423483292141739,
        expected[0],
    ]
    units = [
        float.fromhex(s)
        for s in (
            "0x1.b8217cc90f100p-4",
            "0x1.855ea7d052994p-1",
            "0x1.460b7c26df390p-5",
            "0x1.d95e1ff7abd7ap-2",
            "0x1.df0716c6ea854p-2",
            "0x1.2ef622b456650p-2",
            "0x1.9425680f04fc2p-2",
            "0x1.6dc7cd3c95776p-1",
        )
    ]
    for count in (*range(10), 15, 17, 32):
        assert rng.first_randoms(MATCH, *(children * 4)[:count]) == tuple((units * 4)[:count])
    assert rng.word() == 2746317213
    assert rng.branch(MATCH, "a|b").random() == units[1]


def test_child_key_block_boundaries(make):
    rng = make(Seed(MAX))
    h = hashlib.sha256()
    for i in range(270):
        h.update(rng.derive(SeedScope.WEEK, "w" * i).value.to_bytes(16, "big"))
    assert h.hexdigest() == "e515a49cc3c2a19a4cc9f4937e23eb8f9bd7de100e0c36d8d9a59486fc15a72e"


def test_reject_incompatible_word_source(monkeypatch):
    import _random
    from beta_engine.core.portable_rng_v3 import _accelerator

    class Different(_random.Random):
        def getrandbits(self, n):
            return 0

    monkeypatch.setattr(_random, "Random", Different)
    assert _accelerator() is None


def test_invalid_requests_do_not_consume_words(make):
    for seed, error in ((-1, ValueError), (MAX + 1, ValueError), (True, TypeError), (0.0, TypeError)):
        with pytest.raises(error):
            make(Seed(seed))
    rng = make(Seed(0))
    for method, args, error in [
        (rng.choice, ((),), IndexError),
        (rng.choice, ({1: "not a sequence"},), TypeError),
        (rng.shuffle, ((),), TypeError),
        (rng.randbelow, (0,), ValueError),
        (rng.randbelow, (-1,), ValueError),
        (rng.randbelow, (2**64 + 1,), ValueError),
        (rng.randbelow, (True,), TypeError),
        (rng.randint, (2, 1), ValueError),
        (rng.randint, (-(2**63) - 1, 0), ValueError),
        (rng.randint, (0, 2**63), ValueError),
        (rng.randint, (1.0, 2), TypeError),
        (rng.randint, (2**64, False), TypeError),
        (rng.uniform, (0, math.nan), ValueError),
        (rng.uniform, (0, math.inf), ValueError),
        (rng.uniform, (-1e308, 1e308), ValueError),
        (rng.uniform, (True, 1), TypeError),
        (rng.branch, ("match",), TypeError),
        (rng.derive, (MATCH, True), TypeError),
        (rng.branch, (MATCH, "\ud800"), UnicodeEncodeError),
        (rng.derive, (MATCH, 2**63), OverflowError),
        (rng.first_randoms, (MATCH, ["a"]), TypeError),
        (rng.first_randoms, (MATCH, *[()] * 33), ValueError),
    ]:
        with pytest.raises(error):
            method(*args)
    assert rng.word() == 3626764237


@pytest.mark.parametrize(
    "seed, expected",
    [
        (1, "7a25d254b991270fd9ce63dc16a4a1d4166cb976a655e9c31e68667c13ee545e"),
        (MAX, "9a5c575df7d4243b20b89718ca62bc40e6b54c74f704138150e2d31783fc91e3"),
    ],
)
def test_long_mixed_stream(make, seed, expected):
    rng = make(Seed(seed))
    h = hashlib.sha256()
    for i in range(4096):
        h.update(struct.pack(">dIQ", rng.random(), rng.word(), rng.randbelow(LIMITS[i % len(LIMITS)])))
    assert h.hexdigest() == expected


def _match(case):
    from scripts import benchmark_match_engine as bench

    backend, index = case
    used = []

    def source(seed):
        used.append(seed)
        return _factory(backend)(seed)

    token = match_rng_source.set(source)
    try:
        result = bench.production_match(*bench.match_set()[index])
        assert used
        return bench.digest([result])
    finally:
        match_rng_source.reset(token)


@pytest.mark.smoke
def test_complete_matches_serial_and_spawned():
    expected = (
        "1143bf9abe0770a4f2a8edbc05d6338b8d1c486f414053822023352932d13857",
        "dbd050a800c13c6d426f0496215cab62212ae692d1224673faed514a70f18131",
    )
    cases = [(backend, i) for backend in BACKENDS for i in (0, 1)]
    assert [_match(case) for case in cases] == list(expected) * len(BACKENDS)
    with ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as pool:
        assert list(pool.map(_match, reversed(cases))) == list(reversed(expected)) * len(BACKENDS)
