"""Round 9: retained four-stage sporting history versus copy/JSON boundaries.

Synthetic history envelope with production player models, not a Signed checkpoint.
Run outside A/B worktrees with round 8 benchmark script in the same directory.
"""
import argparse
import copy
import gc
import hashlib
import json
import resource
import time
from types import SimpleNamespace
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.players.calendar_sporting_week import develop_and_recover
from beta_engine.domain.rankings.official import FrozenInput
from benchmark_sporting_attribute_sharing_experiment import fixture, Week


class Stage(FrozenInput):
    completed: tuple[PlayerSportingRecord, ...]
    developed: tuple[PlayerSportingRecord, ...]
    recovered: tuple[PlayerSportingRecord, ...]
    target: tuple[PlayerSportingRecord, ...]


class History(FrozenInput):
    weeks: tuple[Stage, ...]


def rss():
    with open("/proc/self/status") as f:
        return int(next(l for l in f if l.startswith("VmRSS:")).split()[1]) / 1024


def census(history):
    pairs, tuples = set(), set()
    for w in history.weeks:
        for stage in (w.completed, w.developed, w.recovered, w.target):
            for p in stage:
                tuples.add(id(p.attributes))
                pairs.update(map(id, p.attributes))
    return len(pairs), len(tuples)


def run(mode, n, weeks, seed):
    cal, players, world, policy, counts = fixture(n, 61, seed, 1098)
    history = History(weeks=())
    start, cpu = time.perf_counter(), time.process_time()
    for i in range(weeks):
        w = Week(cal, i)
        cp = SimpleNamespace(players=players, week=w, fingerprint=f"{i:064x}")
        d, r = develop_and_recover(cp, world, completed_week=w, seed=seed,
                                  policy=policy, counts=counts, official=True)
        history = History(weeks=(*history.weeks, Stage(
            completed=players, developed=d, recovered=r, target=r)))
        if mode == "deepcopy":
            history = copy.deepcopy(history)
        if mode == "weekly_json":
            history = History.model_validate_json(history.model_dump_json())
        players = history.weeks[-1].target
        del cp, d, r
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    gc.collect()
    before_rss = rss()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    pairs, tuples = census(history)
    start, c = time.perf_counter(), time.process_time()
    payload = history.model_dump_json()
    digest = hashlib.sha256(payload.encode()).hexdigest()
    del history, players
    gc.collect()
    restored = History.model_validate_json(payload)
    del payload
    gc.collect()
    reload_wall, reload_cpu = time.perf_counter()-start, time.process_time()-c
    reload_rss = rss()
    reload_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    rp, rt = census(restored)
    assert hashlib.sha256(restored.model_dump_json().encode()).hexdigest() == digest
    return dict(mode=mode, n=n, weeks=weeks, seed=seed, wall=wall, cpu=cpu,
                rss=before_rss, peak=peak, pairs=pairs, tuples=tuples,
                reload_wall=reload_wall, reload_cpu=reload_cpu,
                reload_rss=reload_rss, reload_peak=reload_peak,
                reload_pairs=rp, reload_tuples=rt, digest=digest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["retain", "deepcopy", "weekly_json"])
    p.add_argument("--n", type=int, default=256)
    p.add_argument("--weeks", type=int, default=6)
    p.add_argument("--seed", type=int, default=1986)
    a = p.parse_args()
    print(json.dumps(run(a.mode, a.n, a.weeks, a.seed)))
