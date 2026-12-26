"""Long-career boundaries in bounded native simulations. No replacement services."""

from contextlib import closing
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tests.experiment_gen2.test_gen2_sport_rng_v3 import MATH, VERSION


@pytest.mark.parametrize("case", ("retirement", "finals"))
def test_native_boundaries(tmp_path, case):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(BETA_ENGINE_MATCH_WORKERS="0", SQUASH_GEN2_NATIVE="0")
    if os.environ.get("TEST_RNG_V3_INTEGRATION") == "1":
        env.update(SQUASH_GEN2_NATIVE="1", SQUASH_GEN2_CPP_CANONICAL="verify",
                   SQUASH_GEN2_NATIVE_MATCH_RNG="verify")
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_gen2_v3_closure"],
                   input=f"{case}\n{tmp_path}", text=True, env=env, check=True, timeout=300)


def _create(path, clock, generation, document=None):
    from beta_engine.experiment_gen2.native_creation import create

    options = dict(name="Boundary", clock=clock, generation=generation, edition_package=document,
                   weekly_rng=VERSION, numerics=MATH, cohort_target=8)
    preview = create(path, **options)
    return create(path, confirmation=preview["preview_fingerprint"], **options)


def _extended_birthdays(rt, parsed, calendar):
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.players.calendar_prospect_birth import (
        advance_calendar_lifecycle_with_prospects, build_calendar_prospect_birth_event,
    )

    prior = rt.lifecycle[rt.cp.week.ordinal]
    arrivals = set()
    for week in range(1, calendar.weeks_per_year + 1):
        target = RunWeekPosition(calendar=calendar, season_index=2, week=week)
        source = parsed.for_week(target.ordinal)
        event = build_calendar_prospect_birth_event(
            predecessor=prior, target=target, source=source, world_package_id=rt.world.world_package_id)
        prior = advance_calendar_lifecycle_with_prospects(prior, event)
        assert prior.sport_rng == rt.lifecycle[rt.cp.week.ordinal].sport_rng
        arrivals.update(p.player_id for p in event.births)
    return arrivals


def _horizon(rt):
    from beta_engine.domain.saved_run_prospect_source import (
        RUN_PROSPECT_SOURCE_COMPONENT_KEY, load_saved_run_prospect_source,
    )
    from beta_engine.experiment_gen2.native_cohorts import review_extension, review_run_extension

    before = deepcopy(rt.source)
    with pytest.raises(ValueError):
        review_extension(rt, rt.clock.season_count)
    proposed = review_extension(rt, rt.clock.season_count + 1)
    assert proposed == review_extension(rt, rt.clock.season_count + 1)
    review = review_run_extension(rt.store, 3)
    assert review["proposal"] == proposed
    assert {row[0] for row in review["heads"]} == {rt.branch_id, "alternate"}
    parsed = load_saved_run_prospect_source(proposed, run_id=rt.run_id)
    boundary = rt.clock.season_count * rt.clock.weeks_per_year
    assert parsed.for_week(boundary - 1) == before
    added = set(r["prospect_id"] for r in parsed.for_week(boundary).records)
    added.difference_update(r["prospect_id"] for r in before.records)
    assert added
    assert _extended_birthdays(rt, parsed, rt.clock.extend_to(3)) == added
    raw = proposed["content"][RUN_PROSPECT_SOURCE_COMPONENT_KEY]
    raw["epochs"][1]["source"]["records"][0]["profile_seed"] = "0" * 32
    with pytest.raises(ValueError):
        load_saved_run_prospect_source(proposed, run_id=rt.run_id)
    assert rt.source == before and not rt.pending
    return review["preview_fingerprint"]


def _check_seed(rt, name, seed):
    window = next((r for r in rt.signed.receipts if r.command_id == name), None)
    assert (window or rt.history_receipt(name)).request["command"]["seed"] == seed
    assert rt.cp.events[-1].advance.seed == seed


def _advance(rt, seed, prefix):
    from tests.support.gen2_legacy_rng import digest, step

    for ordinal in range(2, 8):
        name = f"{prefix}-{ordinal}"
        action = "season-transition" if ordinal == 4 else "transition"
        step(rt, action, name, seed=seed)
        rt.save("rev-" + name)
        _check_seed(rt, name, seed)
    retired = {p.player_id for p in rt.lifecycle[7].players if p.status == "retired"}
    assert retired and retired.isdisjoint(p.player_id for p in rt.state.rankings[-1].rows)
    return retired, digest([p.model_dump(mode="json") for p in rt.cp.players])


def _retirement(path):
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step

    made = _create(path, RunCalendar(4, 3, 2030, 2), RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=802, min_age=40, max_age=45))
    run, branch = made["run_id"], made["branch_id"]
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch)) as rt:
            step(rt, "transition", "start")
            rt.save("common")
            rt.fork("alternate", "fork-head")
            original = _advance(rt, 231, "original")
            initial_review = _horizon(rt)
        head = store.branch_head(run, branch)
        with closing(L5Runtime.open(store, run, branch, pointer="alternate")) as rt:
            changed = _advance(rt, 232, "alternative")
            assert original[0] == changed[0] and original[1] != changed[1]
            rt.restore("fork-head", "retry")
        with closing(L5Runtime.open(store, run, branch, pointer="alternate")) as rt:
            assert _advance(rt, 231, "restored") == original
        assert store.branch_head(run, branch) == head
    _review_reopened(path, run, branch, initial_review)
    audit(path, run, branch, 7)
    audit(path, run, "alternate", 13)


def _review_reopened(path, run, branch, initial_review):
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.native_cohorts import review_run_extension
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step

    with closing(L5Store(path, run_id=run)) as store:
        review = review_run_extension(store, 3)
        assert review["preview_fingerprint"] != initial_review
        assert review == review_run_extension(store, 3)
        with closing(L5Runtime.open(store, run, branch)) as rt:
            rt.fork("third", "third-fork")
        assert len(review_run_extension(store, 4)["heads"]) == 3
        with closing(L5Runtime.open(store, run, branch, pointer="third")) as rt:
            rt.restore("common", "before-extension")
        with closing(L5Runtime.open(store, run, branch, pointer="third")) as rt:
            step(rt, "transition", "unsaved")
            with pytest.raises(G2ConflictError, match="clean Saved"):
                review_run_extension(store, 3)
            rt.save("third-save")
    audit(path, run, "third", 8)


def _finals(directory):
    from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.api.test_gen2_finals_group_tie import FINALS, advance_to_finals, finish
    from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
    from tests.support.gen2_native import NativeCareer

    path = directory / "finals.sqlite"
    clock = RunCalendar(52, 1, 2030, 2)
    made = _create(path, clock, RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=72, seed=802), synthetic_document(clock))
    career = advance_to_finals(NativeCareer(path, made))
    with career.serve() as tour:
        admission = tour.view()["entry_portfolio"]["finals"]
        assert len({row["player_id"] for row in admission["participants"]}) == 8
        for slot in (1, 3, 5):
            result = tour.step("next-slot", f"group-{slot}")
            assert len(result["match_ids"]) == 4
            tour.save()
        _, published = finish(tour, "verified")
        assert len(published["edition_evidence"][FINALS]["matches"]) == 15
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    case, folder = sys.stdin.read().splitlines()
    if case == "retirement":
        _retirement(Path(folder) / "retirement.sqlite")
    else:
        _finals(Path(folder))
