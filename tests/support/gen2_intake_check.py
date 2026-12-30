"""Private-process MA-09-0009 SQLite fixture and strict opening/transition checks.

Run with 'python -m tests.support.gen2_intake_check create DIRECTORY WIDTH'
then '... exercise DIRECTORY WIDTH'. Both operations require disposable paths.
Legacy mode verifies only the exact frozen pre-fix omission and its descendants.
"""

import json
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2.internal import configure_internal_runtime

if __name__ == "__main__":
    configure_internal_runtime()

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_native_birth_replay import (
    verify_calendar_native_birth_history,
)
from beta_engine.domain.players.sport_rng_v3 import VERSION, world_stream
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.saved_run_prospect_source import (
    _effective_birth_ordinal,
    load_saved_run_prospect_source,
)
from beta_engine.experiment_gen2 import native_cohorts, native_creation
from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, digest, step

# Width, offset, annual input and seed exercise empty, sparse, dense and rollover cases.
CASES = {1: (1, 10, 802), 2: (2, 10, 802), 4: (3, 10, 802),
         52: (1, 200, 3136), 61: (37, 200, 5267), 80: (80, 1, 3136)}
# Produced by buuk ecdf78ffa25f32352c27218dd91f1fd3f3369db0 with the fixture below.
BASE_ROOTS = {
    52: "2eabd55f2a0fede956e312a8f57d565cc84c55c39f4467009c58da074020ba60",
    61: "f1c0821c41ac1d27c98d6615acf650263197201203b133a34f4a656bed3f62c8",
    1: "3a33d8872dddb6bb1eb66ec993b95367efd633622c2b1e8f66a0bd33f02a1ead",
    2: "390234783e39364d739498f3529f6d7bd8b55e553d0867b8aa5695c1d1150116",
    4: "a73610ab20330d59591a9d7f3a4646eed3c341d07aeae7123a592ab6af9b6156",
}
CHILD = "alternate"


def freeze(directory, width, *, pool_size=24, target=None):
    offset, standard_target, seed = CASES[width]
    if target is None:
        target = standard_target
    path = directory / "study.sqlite"
    generation = native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=pool_size, seed=seed,
        **({"min_age": 40, "max_age": 45} if width <= 4 else {}),
    )
    inputs = {"name": "control", "clock": RunCalendar(width, offset, 2030, 2), "generation": generation,
              "weekly_rng": VERSION, "cohort_target": target, "numerics": MATH}
    preview = native_creation.create(path, **inputs)
    assert not path.exists()
    created = native_creation.create(path, confirmation=preview["preview_fingerprint"], **inputs)
    with (directory / "owners.json").open("x") as out:
        json.dump({k: created[k] for k in ("run_id", "branch_id", "revision_id", "root")}, out)
    return created["root"]


def _check_plan(rt, legacy, *, pool_size=24, target=None):
    clock = rt.clock
    world = rt.world
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    with selected(world_stream(world)):
        if target is None:
            target = CASES[clock.weeks_per_year][1]
        full = native_cohorts._builder(world, packages, target)
        years = [full(clock=clock, season_index=i) for i in range(clock.season_count)]
    plan = {}
    for year in years:
        for record in year.records:
            assert record.prospect_id not in plan
            plan[record.prospect_id] = clock.ordinal(year.season_index, record.season_week)
        assert Counter(p.season_week for p in year.records) == Counter(dict(enumerate(year.week_counts, 1)))
    assert len(plan) == sum(y.annual_target for y in years)
    initial = [p.player_id for p in world.players]
    assert len(initial) == len(set(initial)) == pool_size and not set(initial).intersection(plan)
    assert all((p.birth_year + 15, p.birth_year_week) < (clock.start_year, clock.season_start_year_week)
               for p in world.players)
    skipped = {pid for pid, when in plan.items() if not when and legacy}
    assert bool(years[0].week_counts[0]) == (clock.weeks_per_year != 80)
    expected = {pid: when for pid, when in plan.items() if pid not in skipped}
    signed = Counter((p["prospect_id"], _effective_birth_ordinal(p, clock)) for p in rt.source.records)
    assert signed == Counter(expected.items()), (Counter(expected.items()) - signed, signed - Counter(expected.items()))
    return expected, sorted(skipped)


def _check_week(rt, plan):
    ordinal = rt.cp.week.ordinal
    assert ordinal == rt.signed.week.ordinal
    current = rt.lifecycle[ordinal]
    live = {pid for pid, when in plan.items() if when <= ordinal}
    due = {pid for pid, when in plan.items() if when == ordinal}
    pool = {p.player_id for p in rt.world.players}
    for owner in (current, rt.health, rt.cp):
        assert Counter(p.player_id for p in owner.players) == Counter(pool | live)
    event = getattr(current, "birth_event", None)
    if due:
        assert event is not None
    if event is not None:
        assert event.target_week == current.week
        assert event.source_run_prospect_fingerprint == rt.source.for_week(ordinal).fingerprint
        assert Counter(p.player_id for p in event.births) == Counter(due)
        sporting = {p.player_id: p for p in rt.cp.players}
        people = {p.player_id: p for p in current.players}
        for birth in event.births:
            player = people[birth.player_id]
            assert player.age == 15 and player.status == "active"
            assert getattr(player, "tour_entry_week", None) is None
            assert getattr(player, "tie_break_token", None) is None
            assert player.source_generation_fingerprint == birth.source_generation_fingerprint
            assert len(sporting[birth.player_id].attributes) == 57
            assert sporting[birth.player_id].attributes == birth.sporting_profile.attributes
        assert due.isdisjoint(p.player_id for p in rt.state.rankings[-1].rows)
    assert not rt.pending and not rt.sink.pending
    return current.fingerprint, rt.health.fingerprint, digest([p.model_dump(mode="json") for p in rt.cp.players])


def _walk(rt, plan, stop, label):
    results = [_check_week(rt, plan)]
    for ordinal in range(1, stop + 1):
        name = f"{label}-{ordinal}"
        action = "transition" if ordinal % rt.clock.weeks_per_year else "season-transition"
        step(rt, action, name)
        rt.save("rev-" + name)
        results.append(_check_week(rt, plan))
    return results


def _history(rt, plan, expected):
    pairs = [rt.history_at(n) for n in range(len(expected))]
    assert [(life.fingerprint, health.fingerprint) for life, health in pairs] == [e[:2] for e in expected]
    with selected(world_stream(rt.world)):
        proof = verify_calendar_native_birth_history(
            states=tuple(life for life, _ in pairs), source=rt.source, world_package_id=rt.world.world_package_id,
        )
    assert proof.admitted_player_ids == tuple(sorted(pid for pid, when in plan.items() if when < len(pairs)))
    before = rt.store.db.total_changes
    payload = native_cohorts.review_extension(rt, rt.clock.season_count + 1)
    parsed = load_saved_run_prospect_source(payload, run_id=rt.run_id)
    boundary = rt.clock.weeks_per_year * rt.clock.season_count
    assert parsed.for_week(boundary - 1) == rt.source
    assert len(parsed.for_week(boundary).records) > len(rt.source.records)
    assert before == rt.store.db.total_changes


def exercise(directory, width, legacy=False):
    # Test commands, Fork and Restore run only in a private copy of a closed test database.
    with TemporaryDirectory() as tmp:
        for name in ("owners.json", "study.sqlite"):
            copyfile(directory / name, Path(tmp) / name)
        return _exercise(Path(tmp), width, legacy)


def _exercise(directory, width, legacy):
    path = directory / "study.sqlite"
    owner = json.loads((directory / "owners.json").read_text())
    run, branch = owner["run_id"], owner["branch_id"]
    if legacy:
        assert owner["root"] == BASE_ROOTS[width]
    stop = width if width <= 4 else 1
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as rt:
            assert (rt.head_id, rt.head_root) == (owner["revision_id"], owner["root"])
            assert rt.clock.weeks_per_year == width
            plan, omitted = _check_plan(rt, legacy)
            rt.fork(CHILD, "fork-head")
            expected = _walk(rt, plan, stop, "reference")
            _history(rt, plan, expected)
        head = store.branch_head(run, branch)
        with closing(L5Runtime.open(store, run, branch, pointer=CHILD)) as rt:
            assert _walk(rt, plan, stop, "child") == expected
            rt.restore("fork-head", "restore")
        with closing(L5Runtime.open(store, run, branch, pointer=CHILD)) as rt:
            assert _walk(rt, plan, stop, "retry") == expected
            _history(rt, plan, expected)
        assert store.branch_head(run, branch) == head
    audit(path, run, branch, stop)
    audit(path, run, CHILD, 2 * stop)
    return {"opening": owner["root"], "signed": len(plan), "omitted": omitted,
            "verified_births": [sum(n == i for n in plan.values()) for i in range(stop + 1)]}


def rollover(directory, width):
    """Real weekly Saves through next S/W1, with nonempty plans on all four boundaries."""
    target = {52: 44, 61: 42}[width]
    freeze(directory, width, pool_size=12, target=target)
    path = directory / "study.sqlite"
    owner = json.loads((directory / "owners.json").read_text())
    run, branch = owner["run_id"], owner["branch_id"]
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        plan, omitted = _check_plan(rt, False, pool_size=12, target=target)
        counts = Counter(plan.values())
        assert not omitted and all(counts[i] == 1 for i in (0, 1, width - 1, width))
        expected = _walk(rt, plan, width, "season")
        head = (rt.head_id, rt.head_root)
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        assert (rt.head_id, rt.head_root) == head
        assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)
        assert _check_week(rt, plan) == expected[-1]
        _history(rt, plan, expected)
        total = len(rt.cp.players)
    audit(path, run, branch, width)
    return total


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    operation, folder, w = sys.argv[1:]
    if operation == "create":
        print(freeze(Path(folder), int(w)))
    elif operation == "rollover":
        print(rollover(Path(folder), int(w)))
    elif operation in ("exercise", "legacy"):
        print(json.dumps(exercise(Path(folder), int(w), operation == "legacy")))
    else:
        raise SystemExit("Expected create, exercise, rollover or legacy")
