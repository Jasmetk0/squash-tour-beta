"""Round 3 stronger differential: real sporting/effect models, synthetic match envelopes."""
import argparse
import hashlib
import json
import random
import resource
import time
from types import SimpleNamespace

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.calendar_match_state import CalendarMatchEffect
from beta_engine.domain.players.calendar_native_competition import terminal_players, terminal_players_scan
from beta_engine.domain.players.sporting import PlayerSportingRecord


def fixture(n, m, seed):
    rng = random.Random(seed)
    players = tuple(PlayerSportingRecord(
        player_id=f"p{i:05}", attributes=tuple((a, rng.randrange(201)) for a in CANONICAL_PLAYER_ATTRIBUTES),
        potential_ovr=150, potential_identity=f"id{i}", potential_provenance="fixture",
        development_timing="Standard", current_form=100, long_term_form_norm=100,
        match_sharpness=100, long_term_fatigue=0,
    ) for i in range(n))
    state = {p.player_id: (100, 100, 0) for p in players}
    matches = []
    for k in range(m):
        effects = []
        for i in rng.sample(range(n), 2):
            pid = players[i].player_id
            a, b, c = state[pid]
            x, y, z = rng.randrange(201), rng.randrange(101), rng.randrange(101)
            effects.append(CalendarMatchEffect(
                match_id=f"m{k}", player_id=pid, input_fingerprint="1"*64,
                result_fingerprint="2"*64, source_checkpoint_fingerprint="3"*64,
                form_before=a, form_delta=x-a, form_after=x,
                sharpness_before=b, sharpness_delta=y-b, sharpness_after=y,
                fatigue_before=c, fatigue_delta=z-c, fatigue_after=z,
            ))
            state[pid] = (x, y, z)
        matches.append(SimpleNamespace(effects=tuple(effects)))
    return players, tuple(matches), state


def dump(players):
    return json.dumps([p.model_dump(mode="json") for p in players],
                      sort_keys=True, separators=(",", ":")).encode()


def verify():
    digest = hashlib.sha256()
    cases = row_checks = 0
    for n in (4, 17, 1040):
        for m in (0, 1, 2, 3, 7, 31):
            for seed in (1986, 1987, 1988):
                p, ms, expected = fixture(n, m, seed)
                original = dump(p)
                for roster, batch in (
                    (p, ms), (p[::-1], ms), (p+(p[0],), ms),
                    (p, tuple(SimpleNamespace(effects=x.effects+x.effects[:1]) for x in ms)),
                    (p, tuple(SimpleNamespace(effects=x.effects+(x.effects[0].model_copy(update={"player_id": "unknown"}),)) for x in ms)),
                    (p, tuple(SimpleNamespace(effects=()) for x in ms)),
                ):
                    a, b = terminal_players_scan(roster, batch), terminal_players(roster, batch)
                    da, db = dump(a), dump(b)
                    assert da == db
                    assert all((x is old) == (y is old) for old, x, y in zip(roster, a, b))
                    assert dump(p) == original
                    assert all(PlayerSportingRecord.model_validate_json(x.model_dump_json()) == x for x in b)
                    digest.update(hashlib.sha256(db).digest())
                    cases += 1
                    row_checks += len(b)
                b = terminal_players(p, ms)
                assert all((x.current_form, x.match_sharpness, x.long_term_fatigue) == expected[x.player_id] for x in b)
    print(json.dumps(dict(cases=cases, row_checks=row_checks, digest=digest.hexdigest())))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=["A", "B"])
    parser.add_argument("--m", type=int, default=7)
    parser.add_argument("--reps", type=int, default=1000)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    start, cpu = time.perf_counter(), time.process_time()
    p, ms, _ = fixture(1040, args.m, 1986)
    prep, pcpu = time.perf_counter()-start, time.process_time()-cpu
    fn = terminal_players_scan if args.variant == "A" else terminal_players
    start, cpu = time.perf_counter(), time.process_time()
    for _ in range(args.reps):
        result = fn(p, ms)
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    print(json.dumps(dict(v=args.variant, m=args.m, reps=args.reps, wall=wall, cpu=cpu,
                          prep=prep, pcpu=pcpu, total=prep+wall,
                          rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                          digest=hashlib.sha256(dump(result)).hexdigest())))


if __name__ == "__main__":
    main()
