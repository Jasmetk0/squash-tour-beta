"""Isolated experiment 05; not a full MatchEngine benchmark.
Run: cc -O3 -fPIC -shared mt_first.c -o mt_first.so
     python bench.py verify
     python bench.py {baseline,direct,native}
     python bench.py baseline --profile
Optional --repo-root points to a checkout for the real RNG wrapper.
"""
import argparse
import cProfile
import ctypes
import hashlib
import json
import random
import resource
import struct
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


# Relevant subset of baseline core/types.py and core/rng.py at be945627.
# Identical branch/derive/random/uniform implementation; no other RNG APIs.
class SeedScope(str, Enum):
    MATCH = "match"


@dataclass(frozen=True, slots=True)
class Seed:
    value: int


class DeterministicRng:
    def __init__(self, seed):
        self._seed = seed if isinstance(seed, Seed) else Seed(int(seed))
        self._generator = None
        self._seed_text = None

    @property
    def _random(self):
        generator = self._generator
        if generator is None:
            generator = self._generator = random.Random(self._seed.value)
        return generator

    def random(self):
        return self._random.random()

    def uniform(self, a, b):
        return self._random.uniform(a, b)

    def derive(self, scope, *parts):
        text = self._seed_text
        if text is None:
            text = self._seed_text = str(self._seed.value)
        material = "|".join(("v1", scope.value, text, *map(str, parts)))
        digest = hashlib.blake2b(material.encode("utf-8"), digest_size=16).digest()
        return Seed(int.from_bytes(digest, byteorder="big", signed=False))

    def branch(self, scope, *parts):
        return DeterministicRng(self.derive(scope, *parts))


def load_native():
    lib = ctypes.CDLL(str(Path(__file__).with_name("mt_first.so")))
    lib.prepare()
    f = lib.first_random
    f.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    f.restype = ctypes.c_double
    return f


MASK = (1 << 64) - 1


def verify():
    f = load_native()
    seeds = [0, 1, (1 << 128)-1]
    for bits in (32, 64, 96):
        seeds.extend([(1 << bits)-1, 1 << bits, (1 << bits)+1])
    source = random.Random(44)
    seeds.extend(source.getrandbits(128) for _ in range(100_000))
    for s in seeds:
        a = random.Random(s).random()
        b = f(s & MASK, s >> 64)
        if struct.pack('d', a) != struct.pack('d', b):
            raise AssertionError(s)
    print(json.dumps({"verified_seed_count": len(seeds)}))


def work(mode):
    scope = SeedScope.MATCH
    native = load_native() if mode == "native" else None

    def leaf(parent, name, interval=None):
        if mode == "baseline":
            rng = parent.branch(scope, name)
            return rng.random() if interval is None else rng.uniform(*interval)
        seed = parent.derive(scope, name).value
        if mode == "direct":
            value = random.Random(seed).random()
        else:
            value = native(seed & MASK, seed >> 64)
        return value if interval is None else interval[0] + (interval[1] - interval[0]) * value

    # Synthetic fixed tree follows the source's nested match / set / rally-detail /
    # segment / leaf pattern; no conditional sporting decisions are simulated.
    h = hashlib.sha256()
    count = 0
    for match in range(24):
        root = DeterministicRng(1000 + match*7919).branch(scope, f"bench-{match}")
        for set_index in range(1, 4):
            set_rng = root.branch(scope, "set", set_index)
            for rally in range(20):
                detail = set_rng.branch(scope, "rally-detail", rally)
                for segment in range(6):
                    node = detail.branch(scope, "segment", segment)
                    for name, interval in (("closure", None), ("transition", None), ("pace", (0.25, 1.75)), ("duration", (0.5, 8.0))):
                        h.update(struct.pack(">d", leaf(node, name, interval)))
                        count += 1
    return {"draws": count, "sha256": h.hexdigest()}


def main():
    global DeterministicRng, SeedScope
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("baseline", "direct", "native", "verify"))
    p.add_argument("--profile", action="store_true")
    p.add_argument("--repo-root", type=Path)
    args = p.parse_args()
    if args.repo_root:
        sys.path.insert(0, str(args.repo_root / "src"))
        from beta_engine.core.rng import DeterministicRng
        from beta_engine.core.types import SeedScope
    if args.mode == "verify":
        verify()
        return
    wall, cpu = time.perf_counter(), time.process_time()
    if args.profile:
        profiler = cProfile.Profile()
        result = profiler.runcall(work, args.mode)
        profiler.print_stats(sort="cumulative")
    else:
        result = work(args.mode)
    print(json.dumps({"mode": args.mode, **result, "wall_s": time.perf_counter()-wall,
                      "cpu_s": time.process_time()-cpu, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))


if __name__ == "__main__":
    main()
