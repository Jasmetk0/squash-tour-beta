"""Round 11 isolated health profile-copy kernel, not complete native replay."""
import argparse
import cProfile
import hashlib
import json
import random
import resource
import time
import warnings

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.players.calendar_health import CalendarHealthProfile, CalendarHealthRecord


def baseline(p):
    return CalendarHealthProfile.model_validate_json(p.model_dump_json())


def fixture(n, pct):
    rng = random.Random(1986)
    w = RunWeekPosition(calendar=RunCalendar.fax_default(), season_index=0, week=1)
    ps = []
    for i in range(n):
        pid = f'p{i:05}' if i % 10 else f'p{i:05}č"🎾'
        if rng.randrange(100) < pct:
            rec = CalendarHealthRecord(record_id="a", kind="Injury", condition_key="knee",
                                       lifecycle="Active", severity=5, affected_domains=("Physical",),
                                       onset_week=w, provenance="fixture")
            ps.append(CalendarHealthProfile(player_id=pid, records=(rec,)))
        else:
            cls = CalendarHealthProfile if i % 2 else PlayerHealthProfile
            ps.append(cls(player_id=pid))
    return tuple(ps)


def run(fn, n, pct, reps, profile):
    ps = fixture(n, pct)
    def loop():
        for _ in range(reps):
            result = {p.player_id: fn(p) for p in ps}
        return result
    st, c = time.perf_counter(), time.process_time()
    if profile:
        pr = cProfile.Profile()
        result = pr.runcall(loop)
        pr.print_stats(sort="cumulative")
    else:
        result = loop()
    wall, cpu = time.perf_counter()-st, time.process_time()-c
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    h = hashlib.sha256()
    for p in result.values():
        h.update(p.model_dump_json().encode()+b"\n")
    return dict(n=n, pct=pct, reps=reps, wall=wall, cpu=cpu, rss=rss, digest=h.hexdigest())


def verify(candidate):
    count = 0
    for pct in (0, 10, 100):
        for p in fixture(1040, pct):
            a, b = baseline(p), candidate(p)
            assert a == b and a.model_dump_json() == b.model_dump_json()
            assert a.model_fields_set == b.model_fields_set
            assert a is not p and b is not p
            count += 1
    p = CalendarHealthProfile(player_id="a")
    class Sub(CalendarHealthProfile):
        pass
    cases = [p.model_copy(update={"records": []}), p.model_copy(update={"permanent_consequences": []}),
             p.model_copy(update={"player_id": ""}), p.model_copy(update={"player_id": 42}),
             p.model_copy(update={"player_id": "x"*161}), p.model_copy(update={"player_id": "\ud800"}),
             p.model_copy(update={"records": None}), p.model_copy(update={"unknown": 1}),
             Sub(player_id="sub"), CalendarHealthProfile.model_construct(player_id="x")]
    def outcome(fn, p):
        try:
            x = fn(p)
            return ("ok", x.model_dump_json(), x.model_fields_set)
        except Exception as e:
            return (type(e).__name__, str(e))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for p in cases:
            assert outcome(baseline, p) == outcome(candidate, p)
            count += 1
    print("parity", count)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("variant", choices=["A", "B"])
    p.add_argument("--n", type=int, default=1040)
    p.add_argument("--pct", type=int, default=0)
    p.add_argument("--reps", type=int, default=50)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--profile", action="store_true")
    a = p.parse_args()
    fn = baseline
    if a.variant == "B" or a.verify:
        from beta_engine.domain.players.calendar_native_health_transition import _copy_health_profile
        if a.verify:
            verify(_copy_health_profile)
            raise SystemExit(0)
        fn = _copy_health_profile
    print(json.dumps(dict(v=a.variant, **run(fn, a.n, a.pct, a.reps, a.profile))))
