"""Independent sporting-age experiment using actual baseline kernel and DTOs.

The surrounding checkpoint/world are synthetic projections, not Signed data.
Candidate source is compiled in an isolated namespace from the exact baseline
function, changing only repeated calendar-position conversion. No RNG change.
"""
import inspect
import json
from pathlib import Path
import statistics
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players import calendar_sporting_week as sporting
from beta_engine.domain.run_packages import canonical_hash
from tests.domain.test_calendar_native_checkpoint_compatibility import initial
from tests.domain.test_calendar_prospect_birth_event import lifecycle


def candidate():
    text = inspect.getsource(sporting.develop_and_recover)
    old = "    for player in checkpoint.players:\n        age = age_in_run_years(profiles[player.player_id], completed_week)"
    assert text.count(old) == 1
    new = """    exact_clock = type(completed_week) is RunWeekPosition and type(completed_week.calendar) is RunCalendar
    position = None
    for player in checkpoint.players:
        if exact_clock:
            if position is None:
                position = completed_week.calendar_position
            profile = profiles[player.player_id]
            age = Fraction(
                (position.calendar_year - profile.birth_year) * width
                + position.year_week - profile.birth_year_week, width,
            )
        else:
            age = age_in_run_years(profiles[player.player_id], completed_week)"""
    namespace = dict(vars(sporting), RunCalendar=RunCalendar)
    exec(compile(text.replace(old, new), "<isolated-age-candidate>", "exec"), namespace)
    return namespace["develop_and_recover"]


def fixture(width, offset, n):
    clock = RunCalendar(width, offset, 2030, 3)
    position = RunWeekPosition(calendar=clock, season_index=1, week=width)
    date = position.calendar_position
    life = lifecycle(clock, RunWeekPosition(calendar=clock, season_index=0, week=1))
    base = initial()
    players, profiles = [], []
    for i in range(n):
        pid = f"p{i:05d}"
        # Actual validated sporting records and lifecycle identity DTOs.
        raw = base.players[i % len(base.players)].model_dump(mode="json")
        raw["player_id"] = pid
        # JSON-mode attributes are arrays; strict Python-mode validation
        # requires tuples. Use the actual strict JSON decoder instead.
        player = type(base.players[0]).model_validate_json(json.dumps(raw))
        age = 15 + i % 36
        birth_year = date.calendar_year - age
        identity = life.players[0].model_copy(update={
            "player_id": pid, "birth_year": birth_year,
            "birth_year_week": date.year_week, "age": age})
        identity = type(identity).model_validate_json(identity.model_dump_json())
        players.append(player)
        profiles.append(identity)
    checkpoint = SimpleNamespace(week=position, players=tuple(players), fingerprint="a"*64)
    world = SimpleNamespace(players=tuple(profiles), lifecycle_policy=life.policy)
    args = dict(completed_week=position, seed=231,
                policy=sporting.CalendarAnnualDevelopmentPolicy(),
                counts=tuple((p.player_id, i % 4) for i, p in enumerate(players)),
                official=True)
    return checkpoint, world, args


def digest(result):
    return canonical_hash([[p.model_dump(mode="json") for p in group] for group in result])


def count_positions(fn, checkpoint, world, args):
    original = RunWeekPosition.calendar_position
    calls = 0

    def observed(self):
        nonlocal calls
        calls += 1
        return original.fget(self)

    with patch.object(RunWeekPosition, "calendar_position", property(observed)):
        result = fn(checkpoint, world, **args)
    return calls, digest(result)


def outcome(fn, checkpoint, world, args):
    try:
        return ("ok", digest(fn(checkpoint, world, **args)))
    except Exception as exc:
        return (type(exc).__name__, str(exc))


def main():
    root = Path.cwd().resolve()
    assert Path(sporting.__file__).resolve().is_relative_to(root / "src")
    fn = {"A": sporting.develop_and_recover, "B": candidate()}
    records = []
    for width, offset in ((52, 35), (61, 37), (80, 80)):
        cp, world, args = fixture(width, offset, 1040)
        counts = {v: count_positions(f, cp, world, args) for v, f in fn.items()}
        assert counts["A"][0] == 1040 and counts["B"][0] == 1
        assert counts["A"][1] == counts["B"][1]
        rows = []
        for trial, order in enumerate(("AB", "BA", "AB")):
            for v in order:
                t, c = time.perf_counter(), time.process_time()
                result = fn[v](cp, world, **args)
                wall, cpu = time.perf_counter()-t, time.process_time()-c
                actual = digest(result)
                assert actual == counts["A"][1]
                rows.append(dict(variant=v, trial=trial, wall_s=wall, cpu_s=cpu, digest=actual))
                del result
        checks = []
        for label, kwargs in (
            ("different_seed", {**args, "seed": 232}),
            ("nonofficial", {**args, "official": False}),
            ("bad_counts", {**args, "counts": args["counts"][:-1]}),
            ("wrong_week", {**args, "completed_week": cp.week.model_copy(update={"week": width-1})}),
        ):
            a, b = (outcome(f, cp, world, kwargs) for f in fn.values())
            assert a == b, (label, a, b)
            checks.append({"case": label, "outcome": a[0]})
        # A non-exact week class must retain the original dispatch.
        class DerivedWeek(RunWeekPosition):
            pass
        derived = DerivedWeek(calendar=cp.week.calendar, season_index=cp.week.season_index, week=cp.week.week)
        alt = {**args, "completed_week": derived}
        ca, cb = (count_positions(f, cp, world, alt) for f in fn.values())
        assert ca == cb and ca[0] == 1040
        checks.append({"case": "subclass_fallback", "calls": ca[0]})
        records.append(dict(width=width, offset=offset, players=1040, counts=counts,
            rows=rows, checks=checks, medians={v: {field: statistics.median(
                r[field] for r in rows if r["variant"] == v) for field in ("wall_s", "cpu_s")}
                for v in fn}))
    print("EXPERIMENT03_SPORTING_AGE " + json.dumps(records, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
