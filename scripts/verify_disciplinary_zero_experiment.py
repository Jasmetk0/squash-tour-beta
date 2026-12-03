"""Reproduce round 7 validation on one isolated calendar-ranking variant."""
import argparse
import hashlib
import importlib
import json

from benchmark_full_calendar_ranking_experiment import fixture


def verify(co):
    out = []
    for W in (52, 61, 80):
        for seed in (1986, 1987, 1988):
            kw, w1, w2 = fixture(co, 257, 17, W, seed, 100)
            zs = kw["disciplinary_zeros"]
            retired = next(p for p in kw["players"] if p.retired)
            future = co.CalendarRankingWeek(season_index=2, week=1)
            invalid = co.CalendarRankingWeek(season_index=1, week=W+1)
            def updated(z, **changes):
                return z.model_copy(update=changes)
            for name, changes in [
                ("future", {"disciplinary_zeros": (updated(zs[0], effective_week=future),)}),
                ("retired_future", {"disciplinary_zeros": (updated(zs[0], effective_week=future, player_id=retired.player_id),)}),
                ("invalid", {"disciplinary_zeros": (updated(zs[0], effective_week=invalid),)}),
                ("future_first", {"disciplinary_zeros": (updated(zs[0], effective_week=future), updated(zs[1], effective_week=invalid))}),
                ("invalid_first", {"disciplinary_zeros": (updated(zs[0], effective_week=invalid), updated(zs[1], effective_week=future))}),
                ("duplicate", {"disciplinary_zeros": (zs[0], zs[0])}),
                ("foreign", {"disciplinary_zeros": (updated(zs[0], branch_id="foreign"),)}),
                ("unknown", {"disciplinary_zeros": (updated(zs[0], player_id="unknown"),)}),
                ("empty_roster_with_zero", {"players": (), "results": (), "disciplinary_zeros": (zs[0],)}),
            ]:
                try:
                    co.calculate_calendar_official_ranking(week=w1, **(kw | changes))
                except ValueError as exc:
                    out.append((name, type(exc).__name__, str(exc)))
                else:
                    raise AssertionError(name)
            for name, changes in [
                ("valid", {}),
                ("reversed", {"disciplinary_zeros": zs[::-1]}),
                ("empty", {"players": (), "results": (), "disciplinary_zeros": ()}),
                ("expired", {"disciplinary_zeros": tuple(updated(z, effective_week=co.CalendarRankingWeek(season_index=0, week=1), duration_weeks=1) for z in zs)}),
                ("retired", {"disciplinary_zeros": tuple(updated(z, player_id=retired.player_id) for z in zs)}),
            ]:
                a = co.calculate_calendar_official_ranking(week=w1, **(kw | changes))
                b = co.calculate_calendar_official_ranking(week=w2, previous=a, **(kw | changes))
                assert b.previous_fingerprint == a.fingerprint
                out.append((name, a.fingerprint, b.fingerprint, hashlib.sha256((a.model_dump_json()+b.model_dump_json()).encode()).hexdigest()))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--module", default="beta_engine.domain.rankings.calendar_official")
    a = p.parse_args()
    out = verify(importlib.import_module(a.module))
    print(json.dumps(dict(cases=len(out), errors=sum(len(x)==3 for x in out), digest=hashlib.sha256(json.dumps(out).encode()).hexdigest())))
