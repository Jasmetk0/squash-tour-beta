"""Replay cache FIFO microbenchmark; load standalone source at pinned refs."""
import argparse
import cProfile
import gc
import hashlib
import json
from pathlib import Path
import random
import resource
import subprocess
import sys
import time
from types import ModuleType
import weakref

BASE = "be945627247998984b065050d9f473dd9bd172cd"
PATH = "src/beta_engine/domain/replay_scope.py"
ROOT = Path(__file__).resolve().parents[1]


def load(variant):
    if variant == "base":
        source = subprocess.check_output(["git", "show", f"{BASE}:{PATH}"], cwd=ROOT)
    else:
        source = (ROOT / PATH).read_bytes()
    mod = ModuleType(variant)
    exec(compile(source, variant, "exec"), mod.__dict__)
    return mod


class Item:
    __slots__ = ("n", "__weakref__")

    def __init__(self, n):
        self.n = n


def run(mod, n, mode):
    pool = tuple(Item(i) for i in range(n if mode == "churn" else 2048))
    shared = Item(-1)
    t = time.perf_counter()
    c = time.process_time()
    checksum = 0
    calls = [0, 0]

    def compute(i, k):
        calls[k] += 1
        return i * 3 + k

    with mod.replay_value_scope():
        for i in range(n):
            v = pool[i % len(pool)]
            checksum += mod.identity_value(v, "fp", lambda: compute(v.n, 0))
            checksum += mod.identity_values("pair", (v, shared), lambda: compute(v.n, 1))
            if not mod.already_checked("check", (v, shared)):
                mod.remember_checked("check", (v, shared))
        memo = mod.active_memo()
        keys = [len(memo[k]) for k in ("identity", "composite", "checked")]
        sizes = [sys.getsizeof(memo[k]) for k in ("identity", "composite", "checked")]
        wall = time.perf_counter() - t
        cpu = time.process_time() - c
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    assert mod.active_memo() is None
    return dict(wall=wall, cpu=cpu, rss=rss, checksum=checksum, calls=calls, keys=keys, sizes=sizes)


def verify():
    base, candidate = load("base"), load("candidate")
    rng = random.Random(1986)
    pool = [Item(i) for i in range(75)]
    count = 0
    for cap in (0, 1, 7, 32):
        base.MAX_IDENTITY_VALUES = candidate.MAX_IDENTITY_VALUES = cap
        with base.replay_value_scope(), candidate.replay_value_scope():
            for i in range(2500):
                x, y = rng.sample(pool, 2)
                op = rng.randrange(4)
                name = str(rng.randrange(3))
                if op == 0:
                    a = base.identity_value(x, name, lambda: i)
                    b = candidate.identity_value(x, name, lambda: i)
                elif op == 1:
                    a = base.identity_values(name, (x, y), lambda: i, key=(i % 2,))
                    b = candidate.identity_values(name, (x, y), lambda: i, key=(i % 2,))
                elif op == 2:
                    a = base.already_checked(name, (x, y))
                    b = candidate.already_checked(name, (x, y))
                else:
                    a = base.remember_checked(name, (x, y))
                    b = candidate.remember_checked(name, (x, y))
                assert a == b
                for k in ("identity", "composite", "checked"):
                    assert list(base.active_memo().get(k, {}).items()) == list(candidate.active_memo().get(k, {}).items())
                count += 1
            for mod in (base, candidate):
                outer = mod.active_memo()
                with mod.replay_value_scope():
                    assert mod.active_memo() is outer
                for _ in range(2):
                    def fail():
                        raise ValueError("failure")
                    try:
                        mod.identity_values("fail", (x, y), fail)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("cached error")
        assert base.active_memo() is candidate.active_memo() is None
    for mod in (base, candidate):
        mod.MAX_IDENTITY_VALUES = 1
        with mod.replay_value_scope():
            x = Item(1)
            ref = weakref.ref(x)
            mod.identity_value(x, "fp", lambda: 1)
            del x
            gc.collect()
            assert ref() is not None
            mod.identity_value(Item(2), "fp", lambda: 2)
            gc.collect()
            assert ref() is None
        assert mod.active_memo() is None
    print("parity", count, "scope, exceptions, strong references passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("variant", choices=["base", "candidate"])
    p.add_argument("--n", type=int, default=80000)
    p.add_argument("--mode", choices=["churn", "hot"], default="churn")
    p.add_argument("--profile", action="store_true")
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if a.verify:
        verify()
    elif a.profile:
        prof = cProfile.Profile()
        result = prof.runcall(run, load(a.variant), a.n, a.mode)
        prof.print_stats(sort="cumulative")
        print(json.dumps(result))
    else:
        print(json.dumps(run(load(a.variant), a.n, a.mode)))
