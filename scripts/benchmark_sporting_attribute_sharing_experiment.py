"""Round 8: retained development/recovery stages, synthetic checkpoint envelopes."""
import argparse
import hashlib
import json
import random
import resource
import time
from types import SimpleNamespace
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from beta_engine.domain.players.calendar_sporting_week import develop_and_recover


class Week:
    def __init__(self, cal, ordinal):
        self.calendar = cal
        self.ordinal = ordinal

    @property
    def calendar_position(self):
        return self.calendar.season_to_calendar(
            self.ordinal // self.calendar.weeks_per_year,
            self.ordinal % self.calendar.weeks_per_year + 1,
        )


def fixture(n, W, seed, rate):
    rng = random.Random(seed)
    cal = RunCalendar(W, 1 if W == 52 else 37, 2000, 5)
    players, profiles = [], []
    for i in range(n):
        pid = f"p{i:05}"
        age = rng.randrange(16, 44)
        attrs = tuple((a, rng.randrange(201)) for a in CANONICAL_PLAYER_ATTRIBUTES)
        players.append(PlayerSportingRecord(
            player_id=pid, attributes=attrs, potential_ovr=150,
            potential_identity=pid, potential_provenance="fixture",
            development_timing=rng.choice(["Early Bloomer", "Standard", "Late Bloomer"]),
            current_form=rng.randrange(80, 121), long_term_form_norm=100,
            match_sharpness=rng.randrange(101), long_term_fatigue=rng.randrange(101),
        ))
        profiles.append(SimpleNamespace(player_id=pid, birth_year=2000-age,
                                        birth_year_week=rng.randrange(1, W+1)))
    old = SimpleNamespace(
        timing_shift=lambda t: {"Early Bloomer": -3, "Standard": 0, "Late Bloomer": 3}[t],
        growth_end_age=27, physical_decline_age=30, other_decline_age=34,
        form_regression_divisor=8, inactive_sharpness_decay=2, fatigue_recovery=8,
    )
    policy = SimpleNamespace(weekly_state_policy=old, annual_change_basis_points=rate,
                             annual_form_influence_basis_points=244,
                             policy_id="calendar-annual-development.provisional.v1")
    world = SimpleNamespace(players=tuple(profiles),
                            lifecycle_policy=SimpleNamespace(automatic_retirement_age=40))
    return cal, tuple(players), world, policy, tuple((p.player_id, rng.randrange(3)) for p in players)


def run(n, W, weeks, seed, rate, official=True):
    cal, players, world, policy, counts = fixture(n, W, seed, rate)
    original, history = players, []
    start, cpu = time.perf_counter(), time.process_time()
    for i in range(weeks):
        week = Week(cal, i)
        checkpoint = SimpleNamespace(players=players, week=week, fingerprint=f"{i:064x}")
        developed, recovered = develop_and_recover(
            checkpoint, world, completed_week=week, seed=seed, policy=policy,
            counts=counts, official=official,
        )
        history.append((developed, recovered))
        players = recovered
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    stages = [original] + [stage for pair in history for stage in pair]
    pairs = {id(pair) for stage in stages for p in stage for pair in p.attributes}
    tuples = {id(p.attributes) for stage in stages for p in stage}
    digest = hashlib.sha256()
    for pair in history:
        for stage in pair:
            for p in stage:
                digest.update(p.model_dump_json().encode() + b"\n")
    return dict(wall=wall, cpu=cpu, rss=rss, pairs=len(pairs), tuples=len(tuples),
                digest=digest.hexdigest(), n=n, W=W, weeks=weeks, rate=rate)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=1040)
    p.add_argument("--weeks", type=int, default=12)
    p.add_argument("--W", type=int, default=61)
    p.add_argument("--seed", type=int, default=1986)
    p.add_argument("--rate", type=int, default=1098)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if a.verify:
        for W in (52, 61, 80):
            for seed in range(1986, 1989):
                for rate in (0, 1098, 10000):
                    for official in (False, True):
                        result = run(17, W, 4, seed, rate, official)
                        print(json.dumps(dict(seed=seed, official=official, **result)))
    else:
        print(json.dumps(run(a.n, a.W, a.weeks, a.seed, a.rate)))
