"""Round 15: exact Tour fingerprint kernels, synthetic model shapes."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
import resource
import subprocess
import time
import typing
from pydantic import BaseModel, ConfigDict

BASE = "be945627247998984b065050d9f473dd9bd172cd"
STREAM = "adc48671bde0e11f758d62c7863a7ad083193a73"
PATH = "src/beta_engine/domain/tournaments/calendar_global_slots.py"
ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("receipts", "rankings", "transitions")


class FrozenInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class Entry(FrozenInput):
    key: str
    scores: tuple[int, ...]
    payload: str


class GlobalTourState(FrozenInput):
    run_id: str = "rč"
    branch_id: str = "b😀"
    receipts: tuple[Entry, ...]
    rankings: tuple[Entry, ...]
    transitions: tuple[Entry, ...]
    metadata: dict[str, str] = {"x": '\n"č'}


def load(variant):
    source = (subprocess.check_output(["git", "show", f"{BASE if variant == 'A' else STREAM}:{PATH}"], cwd=ROOT).decode()
              if variant in ("A", "B") else (ROOT / PATH).read_text())
    tree = ast.parse(source)
    namespace = dict(typing=typing, json=json, hashlib=hashlib,
                     GlobalTourState=GlobalTourState,
                     _TOUR_ELEMENT_FIELDS=FIELDS, MAX_TOUR_ELEMENT_ENCODINGS=65536)
    for name in ("_tour_element_type", "_incremental_tour_fingerprint"):
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(compile(ast.Module(body=[node], type_ignores=[]), f"<{variant}:{name}>", "exec"), namespace)
    return namespace["_incremental_tour_fingerprint"], namespace


def make(n, size, seed):
    rng = random.Random(seed)
    def entries(label):
        return tuple(Entry(key=f"{label}{i}", scores=tuple(rng.randrange(200) for _ in range(20)),
                           payload="x"*size+"č😀\n") for i in range(n))
    return GlobalTourState(receipts=entries("r"), rankings=entries("q"), transitions=entries("t"))


def full(v):
    return hashlib.sha256(json.dumps(v.model_dump(mode="json"), sort_keys=True,
                                    separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def verify():
    a, ga = load("A")
    b, gb = load("B")
    c, gc = load("C")
    count = 0
    for cap in (0, 1, 7, 65536):
        ga["MAX_TOUR_ELEMENT_ENCODINGS"] = gb["MAX_TOUR_ELEMENT_ENCODINGS"] = gc["MAX_TOUR_ELEMENT_ENCODINGS"] = cap
        for n in (0, 1, 7, 31):
            for size in (0, 17, 1000, 12000, 50000):
                sa, sb, sc = {}, {}, {}
                v = make(n, size, 1986)
                for x in (v, v.model_copy(update={"rankings": v.rankings[::-1]}),
                          v.model_copy(update={"receipts": v.receipts[:1]}), v):
                    assert a(x, sa) == b(x, sb) == c(x, sc) == full(x)
                    assert list(sa["tour_element_json"].items()) == list(sb["tour_element_json"].items()) == list(sc["tour_element_json"].items())
                    count += 1
    class Sub(GlobalTourState):
        pass
    v = Sub(receipts=(), rankings=(), transitions=())
    assert a(v, {}) is b(v, {}) is c(v, {}) is None
    print("parity", count, "plus subclass fallback")


def run(n, size, reps, variant):
    v = make(n, size, 1986)
    fn, _ = load(variant)
    scope = {}
    start, cpu = time.perf_counter(), time.process_time()
    h = fn(v, scope)
    cold, coldcpu = time.perf_counter()-start, time.process_time()-cpu
    peakcold = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    start, cpu = time.perf_counter(), time.process_time()
    for _ in range(reps):
        assert fn(v, scope) == h
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    assert full(v) == h
    print(json.dumps(dict(v=variant, n=n, size=size, reps=reps, cold=cold, coldcpu=coldcpu,
                          wall=wall, cpu=cpu, peakcold=peakcold, peak=peak, digest=h,
                          encoded=sum(len(item[1]) for item in scope["tour_element_json"].values()))))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("v", choices=["A", "B", "C"])
    p.add_argument("--n", type=int, default=256)
    p.add_argument("--size", type=int, default=16384)
    p.add_argument("--reps", type=int, default=5)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if a.verify:
        verify()
    else:
        run(a.n, a.size, a.reps, a.v)
