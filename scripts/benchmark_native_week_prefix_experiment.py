"""Round 10: isolate prefix hashing on synthetic four-roster native history bodies."""
import argparse
import cProfile
import hashlib
import json
import random
import resource
import time
from types import SimpleNamespace
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.players.calendar_sporting_week import develop_and_recover
from benchmark_sporting_attribute_sharing_experiment import fixture, Week


def baseline(body):
    for i in range(len(body["native_weeks"])):
        yield canonical_hash({**body, "native_weeks": body["native_weeks"][:i+1]})


def make_body(n, weeks, seed):
    cal, players, world, policy, counts = fixture(n, 61, seed, 1098)
    root = dict(schema_version="calendar_sporting_checkpoint.v10", players=[p.model_dump(mode="json") for p in players], run_id="r", branch_id="b", week={"ordinal": 0}, note="kořen 🎾")
    body = dict(schema_version="calendar_sporting_checkpoint.v11", run_id="r", branch_id="b", source_checkpoint=root, native_weeks=[])
    for i in range(weeks):
        w = Week(cal, i)
        cp = SimpleNamespace(players=players, week=w, fingerprint=f"{i:064x}")
        d, r = develop_and_recover(cp, world, completed_week=w, seed=seed, policy=policy, counts=counts, official=True)
        entry = dict(schema_version="calendar_native_sporting_week.v1", advance=dict(
            completed_week={"ordinal": i}, target_week={"ordinal": i+1}, seed=seed, played_counts=list(counts),
            completed_players=[p.model_dump(mode="json") for p in players],
            developed_players=[p.model_dump(mode="json") for p in d],
            recovered_players=[p.model_dump(mode="json") for p in r],
            target_players=[p.model_dump(mode="json") for p in r]),
            lifecycle_fingerprint=f"{i:064x}", health_fingerprint="1"*64, health_history_fingerprint="2"*64)
        body["native_weeks"].append(entry)
        players = r
    return body


def verify(candidate):
    rng = random.Random(1986)
    cases = prefixes = 0
    for n in (0, 1, 2, 3, 7, 12, 31):
        for seed in range(10):
            body = {"schema_version": "v11", "run_id": 'r\n"😀', "branch_id": "b",
                    "source_checkpoint": {"text": "ěšč", "values": [None, True, False, 1, -1, 1.3, -0.0, 1e100]},
                    "native_weeks": [{"z": "\u0000\\", "a": [rng.randint(-100, 100), {"č": rng.random()}]} for i in range(n)]}
            if seed % 2:
                body = {"z_extra": None, **body, "a_extra": "🔥"}
            items = list(body.items())
            rng.shuffle(items)
            body = dict(items)
            a, b = list(baseline(body)), list(candidate(body))
            assert a == b
            cases += 1
            prefixes += len(a)
    for n in (1, 17, 64):
        for weeks in (1, 3, 7):
            body = make_body(n, weeks, 1986)
            a, b = list(baseline(body)), list(candidate(body))
            assert a == b
            cases += 1
            prefixes += len(a)
    print(json.dumps(dict(cases=cases, prefixes=prefixes)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("variant", choices=["A", "B"])
    p.add_argument("--n", type=int, default=128)
    p.add_argument("--weeks", type=int, default=12)
    p.add_argument("--seed", type=int, default=1986)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--profile", action="store_true")
    a = p.parse_args()
    fn = baseline
    if a.variant == "B" or a.verify:
        from beta_engine.domain.players.native_week_prefix_hashes import native_week_prefix_hashes
        if a.verify:
            verify(native_week_prefix_hashes)
            return
        fn = native_week_prefix_hashes
    st, c = time.perf_counter(), time.process_time()
    body = make_body(a.n, a.weeks, a.seed)
    prep, prep_cpu = time.perf_counter()-st, time.process_time()-c
    prep_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    st, c = time.perf_counter(), time.process_time()
    if a.profile:
        prof = cProfile.Profile()
        hashes = prof.runcall(lambda: list(fn(body)))
    else:
        hashes = list(fn(body))
    wall, cpu = time.perf_counter()-st, time.process_time()-c
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    if a.profile:
        prof.print_stats(sort="cumulative")
    print(json.dumps(dict(variant=a.variant, n=a.n, weeks=a.weeks, seed=a.seed,
                          wall=wall, cpu=cpu, prep=prep, prep_cpu=prep_cpu, prep_peak=prep_peak,
                          peak=peak, hashes=hashes, aggregate=canonical_hash(hashes))))


if __name__ == "__main__":
    main()
