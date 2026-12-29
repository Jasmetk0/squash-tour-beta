"""MA-09-0009: compare planned intake with actual native L5 opening identities.

From the repo root, with the locked Python environment, run
PYTHONPATH=src:. BETA_ENGINE_MATCH_WORKERS=0 SQUASH_GEN2_NATIVE=0 python experiments/master_2479/probe_opening_intake.py

Only private temporary Runs are advanced, saved at W2 and reopened. The
original W1 is read back as an authenticated ancestor. A discrepancy exits with status 1
after both calendars. Invalid controls or runtime errors exit 2. The small
initial pool isolates the timing contract and is not FAX acceptance evidence.
"""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _check_calendar(plans, records, clock):
    from beta_engine.domain.saved_run_prospect_source import _effective_birth_ordinal

    expected = {}
    for plan in plans:
        counts = Counter(p.season_week for p in plan.records)
        require(tuple(counts[w] for w in range(1, clock.weeks_per_year + 1)) == plan.week_counts,
                "Annual plan differs from weekly counts")
        for prospect in plan.records:
            expected[prospect.prospect_id] = clock.ordinal(plan.season_index, prospect.season_week)
    for row in records:
        # Membership alone misses a birthday shifted across a season boundary.
        pid = row["prospect_id"]
        require(_effective_birth_ordinal(row, clock) == expected.get(pid),
                f"Signed intake week differs from plan for {pid}")
    return expected


def _opening_counts(expected, lifecycle, checkpoint):
    future = {pid for pid, ordinal in expected.items() if ordinal > 0}
    require(not future.intersection(lifecycle) and not future.intersection(checkpoint),
            "Future identity leaked")
    return [
        {"id": pid, "lifecycle": lifecycle[pid], "checkpoint": checkpoint[pid]}
        for pid, ordinal in sorted(expected.items())
        if ordinal == 0 and (lifecycle[pid], checkpoint[pid]) != (1, 1)
    ]


def test_opening_counts_cannot_cancel_missing_and_duplicate_players():
    import pytest

    expected = {"a": 0, "b": 0, "later": 13}
    correct = Counter(["a", "b"])
    assert _opening_counts(expected, correct, correct) == []
    assert _opening_counts(expected, Counter(["b", "b"]), correct) == [
        {"id": "a", "lifecycle": 0, "checkpoint": 1},
        {"id": "b", "lifecycle": 2, "checkpoint": 1},
    ]
    with pytest.raises(ValueError, match="Future identity leaked"):
        _opening_counts(expected, correct, correct + Counter(["later"]))


def test_calendar_rejects_shifted_identity_with_unchanged_week_totals():
    from types import SimpleNamespace

    import pytest

    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar(61, 37, 2030, 2)
    plans, rows = [], []
    for season, week, pid in ((0, 61, "last"), (1, 1, "next")):
        pos = clock.season_to_calendar(season, week)
        plans.append(SimpleNamespace(
            season_index=season, week_counts=tuple(int(i == week) for i in range(1, 62)),
            records=[SimpleNamespace(prospect_id=pid, season_week=week)],
        ))
        rows.append(dict(prospect_id=pid, birth_year=pos.calendar_year - 15, birth_year_week=pos.year_week,
                         season_start_year=2030 + season, season_week=week, calendar_year=pos.calendar_year,
                         year_week=pos.year_week, age=15))
    assert _check_calendar(plans, rows, clock) == {"last": 60, "next": 61}
    rows[0]["prospect_id"], rows[1]["prospect_id"] = "next", "last"
    with pytest.raises(ValueError, match="Signed intake week differs"):
        _check_calendar(plans, rows, clock)


def observe(runtime, target):
    from beta_engine.core.sport_arithmetic import selected
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.players.calendar_prospect_birth import build_calendar_prospect_birth_event
    from beta_engine.domain.players.sport_rng_v3 import world_stream
    from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
    from beta_engine.experiment_gen2 import native_cohorts

    clock = runtime.clock
    world = runtime.world
    require(runtime.cp.week.ordinal == 0 and not runtime.pending, "Expected clean opening W1")
    packages = load_saved_run_package_state(
        runtime.payload, run_id=runtime.run_id, branch_id=runtime.branch_id,
    )
    source = runtime.source
    require(source is not None, "Missing signed source")
    require(native_cohorts.proof(source) == runtime.summary["facts"]["native_creation"]["future_cohort"],
            "Signed source differs from creation proof")

    # Rebuild the annual plan directly, before native_cohorts._generate_rows
    # applies its first-week filter. No change to calendar, RNG or population.
    with selected(world_stream(world)):
        build = native_cohorts._builder(world, packages, target)
        plans = tuple(build(clock=clock, season_index=i) for i in (0, 1))
        first = {p.prospect_id for p in plans[0].records if p.season_week == 1}
        second = {p.prospect_id for p in plans[0].records if p.season_week == 2}
        next_year = {p.prospect_id for p in plans[1].records if p.season_week == 1}
        require(first and second and next_year, "Fixture must exercise all three boundaries")
        require(len(first) == plans[0].week_counts[0], "W1 target is inconsistent")
        target_week = RunWeekPosition(calendar=clock, season_index=0, week=2)
        event = build_calendar_prospect_birth_event(
            predecessor=runtime.lifecycle[0], target=target_week, source=source.for_week(1),
            world_package_id=world.world_package_id,
        )
    planned = [p.prospect_id for plan in plans for p in plan.records]
    require(len(planned) == len(set(planned)) == sum(p.annual_target for p in plans),
            "Repeated or missing planned identity")
    signed = Counter(p["prospect_id"] for p in source.records)
    require(set(signed) - first == set(planned) - first and all(n == 1 for n in signed.values()),
            "Unexpected discrepancy outside opening W1 or duplicate in source")
    require(next_year <= signed.keys(), "Second-season W1 lost from source")
    require(Counter(b.player_id for b in event.births) == Counter(second), "Incorrect W2 birth evidence")
    lifecycle = Counter(p.player_id for p in runtime.lifecycle[0].players)
    checkpoint = Counter(p.player_id for p in runtime.cp.players)
    expected = _check_calendar(plans, source.records, clock)
    discrepancies = _opening_counts(expected, lifecycle, checkpoint)
    require(not (first & {p.player_id for p in world.players}), "W1 arrivals counted in the initial pool")
    report = {
        "weeks": clock.weeks_per_year, "offset": clock.season_start_year_week,
        "planned_opening_w1": len(first), "signed_opening_w1": sum(signed[x] for x in first),
        "lifecycle_opening_w1": sum(lifecycle[x] for x in first),
        "checkpoint_opening_w1": sum(checkpoint[x] for x in first),
        "opening_discrepancies": discrepancies, "checked_signed_dates": len(source.records),
        "missing_or_repeated_w1": len(discrepancies), "matched_w2_births": len(second),
        "matched_second_season_w1_in_source": len(next_year),
        "source_fingerprint": source.fingerprint, "saved_root": runtime.head_root,
    }
    return report, event, lifecycle, checkpoint


def _check_successor(before, after, ids, label):
    # Compare complete multisets. A late W1 arrival cannot replace a W2 birth.
    require(not set(before).intersection(ids), f"W2 identity already in W1 {label}")
    require(after == before + Counter(ids), f"W2 {label} differs from opening plus planned births")


def test_w2_controls_reject_late_opening_and_replaced_or_repeated_birth():
    import pytest

    initial = Counter(["initial"])
    ids = ("w2-a", "w2-b")
    _check_successor(initial, Counter(["initial", *ids]), ids, "fixture")
    for observed in (["initial", "w2-a", "late-w1"], ["initial", "w2-a", "w2-a"], [*ids]):
        with pytest.raises(ValueError, match="opening plus planned births"):
            _check_successor(initial, Counter(observed), ids, "fixture")
    with pytest.raises(ValueError, match="already in W1"):
        _check_successor(Counter(["w2-b"]), Counter(ids), ids, "fixture")


def _check_w2(runtime, evidence):
    report, event, life, players = evidence
    require(runtime.cp.week.ordinal == runtime.signed.week.ordinal == 1, "Expected W2 after Save")
    current = runtime.lifecycle[1]
    require(runtime.source.fingerprint == report["source_fingerprint"], "Annual source changed at W2")
    require(getattr(current, "birth_event", None) == event, "Saved W2 differs from predicted birth event")
    ids = tuple(b.player_id for b in event.births)
    _check_successor(life, Counter(p.player_id for p in current.players), ids, "lifecycle")
    _check_successor(players, Counter(p.player_id for p in runtime.cp.players), ids, "checkpoint")
    require(not runtime.pending and not runtime.sink.pending, "Unexpected W2 draft")


def _check_opening_history(runtime, opening, evidence):
    from beta_engine.experiment_gen2.runtime_l5 import historical_reader

    report, _, life, players = evidence
    head = (runtime.head_id, runtime.head_root)
    chain = runtime.store.authenticated_lineage(runtime.run_id, runtime.pointer_id, expected_head=head)
    require(len(chain) == 2 and chain[1][:2] == opening, "W1 not the authenticated W2 parent")
    changes = runtime.store.db.total_changes
    with historical_reader(runtime, runtime.branch_id, runtime.pointer_id, opening, semantic=True) as prior:
        require(prior.head_root == report["saved_root"] and prior.cp.week.ordinal == 0, "Incorrect W1 readback")
        require(Counter(p.player_id for p in prior.lifecycle[0].players) == life, "W1 lifecycle changed")
        require(Counter(p.player_id for p in prior.cp.players) == players, "W1 sporting roster changed")
    require(runtime.store.db.total_changes == changes, "Historical read changed SQLite rows")
    require(tuple(runtime.store.branch_head(runtime.run_id, runtime.pointer_id)) == head, "W2 HEAD moved")


def run_case(path, width, offset, seed):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_creation import RunCalendarInitialPoolPreviewRequest, create
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_sport_rng_v3 import MATH, VERSION

    from tests.support.gen2_legacy_rng import step

    target = 200
    options = dict(
        name=f"Opening W{width}", clock=RunCalendar(width, offset, 2030, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=24, seed=seed,
        ),
        weekly_rng=VERSION, numerics=MATH, cohort_target=target,
    )
    preview = create(path, **options)
    require(not path.exists(), "Preview unexpectedly created a database")
    created = create(path, confirmation=preview["preview_fingerprint"], **options)
    run, branch = created["run_id"], created["branch_id"]
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as runtime:
            require(runtime.head_root == created["root"], "Cold reopen changed the Saved root")
            opening = (runtime.head_id, runtime.head_root)
            evidence = observe(runtime, target)
            step(runtime, "transition", "probe-open-w2")
            runtime.save("probe-w2")
            _check_w2(runtime, evidence)
            saved = (runtime.head_id, runtime.head_root)

    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as runtime:
            require((runtime.head_id, runtime.head_root) == saved, "Cold reopen changed W2")
            _check_w2(runtime, evidence)
            _check_opening_history(runtime, opening, evidence)
            report, event, _, _ = evidence
            return {**report, "w2_saved_root": runtime.head_root,
                    "w2_birth_fingerprint": event.fingerprint,
                    "verified_w2_after_reopen": len(event.births), "verified_w1_parent": True}


def main():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    with TemporaryDirectory(prefix="squash-opening-intake-") as directory:
        reports = [
            run_case(Path(directory) / f"w{width}.sqlite", width, offset, seed)
            for width, offset, seed in ((52, 1, 3136), (61, 37, 5267))
        ]
    print(json.dumps(reports, indent=2, sort_keys=True))
    return int(any(row["missing_or_repeated_w1"] for row in reports))


if __name__ == "__main__":
    try:
        status = main()
    except Exception:
        import traceback

        traceback.print_exc()
        raise SystemExit(2) from None
    raise SystemExit(status)
