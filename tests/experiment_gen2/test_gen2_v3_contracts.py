"""Opt-in arithmetic, Saved automatic Entry and resumed match contracts."""

from contextlib import closing
import os
from pathlib import Path
import subprocess
import sys

import pytest

from beta_engine.domain.players.sport_rng_v3 import selected_stream
from tests.experiment_gen2.test_gen2_sport_rng_v3 import BIRTHS, MATH, VERSION


def test_reject_foreign_policy_and_fallback(monkeypatch):
    from beta_engine.experiment_gen2 import native_math

    with pytest.raises(ValueError):
        selected_stream("logical-week.v2", 7, MATH)
    stream = selected_stream(VERSION, 7, MATH)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "verify")
    monkeypatch.setattr(native_math, "native_module", lambda: object())
    assert native_math.accelerator(stream, replay=False) is None
    assert native_math.accelerator(stream, replay=True) is None
    with pytest.raises(ArithmeticError):
        native_math._guard(lambda x: x, lambda x: -x, True)(1.0)


def test_stepwise_contract(monkeypatch):
    from beta_engine.experiment_gen2.match_rng import active_match_rng
    from tests.domain import test_match_engine as matches

    monkeypatch.setenv("SQUASH_GEN2_NATIVE_MATCH_RNG", "1")
    stream = selected_stream(VERSION, 803, MATH)
    engine = matches.MatchEngine(matches.DeterministicRng(918273))
    context = matches._context("working", matches._player(player_id="A", base=84),
                                matches._player(player_id="B", base=85))
    with active_match_rng(stream=stream):
        matches.test_resumable_next_rally_is_byte_equivalent_to_full_match()
        matches.test_resumable_next_rally_preserves_probabilistic_set_start_retirement()
        inputs, state = engine.start_working_match(context)
        assert inputs.sport_rng == stream
    with pytest.raises(ValueError, match="recorded sporting contract"):
        engine.simulate_next_rally(inputs, state)


def _finish_with_used_parent(engine, control, inputs, state):
    for _ in range(1000):
        assert engine.rng.random() == control.random()
        saved_inputs = type(inputs).model_validate_json(inputs.model_dump_json())
        saved_state = type(state).model_validate_json(state.model_dump_json())
        step = engine.simulate_next_rally(saved_inputs, saved_state)
        if step.final_result is not None:
            return step.final_result
        assert step.state is not None
        state = step.state
    pytest.fail("Resumed fixture did not terminate")


def test_used_parent_does_not_change_frozen_v3_fixture(monkeypatch):
    from beta_engine.core.rng import match_rng
    from beta_engine.experiment_gen2.match_rng import active_match_rng
    from tests.domain import test_match_engine as matches

    native = os.getenv("TEST_RNG_V3_NATIVE") == "1"
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "1" if native else "0")
    monkeypatch.setenv("SQUASH_GEN2_NATIVE_MATCH_RNG", "verify" if native else "0")
    stream = selected_stream(VERSION, 803, MATH)
    seed = 918273
    context = matches._context("working", matches._player(player_id="A", base=84),
                               matches._player(player_id="B", base=85))
    used = matches.DeterministicRng(seed)
    control = matches.DeterministicRng(seed)
    assert used.random() == control.random()
    with active_match_rng(stream=stream, replay=True):
        fresh = matches.MatchEngine(matches.DeterministicRng(seed))
        expected = fresh.simulate(context).model_dump_json()
        inputs, state = fresh.start_working_match(context)
    with active_match_rng(stream=stream):
        resumed = matches.MatchEngine(used)
        assert match_rng(used).seed == match_rng(fresh.rng).seed
        assert resumed.simulate(context).model_dump_json() == expected
        other_inputs, other_state = resumed.start_working_match(context)
        assert other_inputs.model_dump() == inputs.model_dump()
        assert other_state.model_dump() == state.model_dump()
        # The cursor on the caller's generator is absent from both Saved records.
        final = _finish_with_used_parent(resumed, control, inputs, state)
        assert final.model_dump_json() == expected
    assert used.random() == control.random()
    assert match_rng(used) is used


def test_cohort_auto_entry_and_preseason(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_GEN2_"))}
    env.update(BETA_ENGINE_MATCH_WORKERS="0", SQUASH_GEN2_NATIVE="0")
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_gen2_v3_contracts",
                    str(tmp_path / "entry.sqlite")], check=True, env=env, timeout=160)


def _preseason():
    from beta_engine.application.fax_preseason import PreseasonSource, preseason_decisions
    from beta_engine.core.sport_arithmetic import selected
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.players.turn_pro_model import verify_turn_pro_decision_evidence
    from beta_engine.experiment_gen2.native_creation import RunCalendarInitialPoolPreviewRequest, _prepare

    clock = RunCalendar.fax_default()
    generation = RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=5267)
    opening, _ = _prepare("Preseason", clock, generation, None, weekly_rng=VERSION, numerics=MATH)
    evidence = opening.world.initial_turn_pro
    stream = selected_stream(VERSION, generation.seed, MATH)

    def simulate(run, branch):
        source = PreseasonSource(run, branch, clock, generation.seed, stream)
        decisions = preseason_decisions(source, players=opening.world.players,
                                       model=evidence.model, bootstrap=evidence.sporting_bootstrap_policy)
        assert decisions
        for row in decisions:
            assert row.effective_week.ordinal < 0 and row.sport_rng == stream
            verify_turn_pro_decision_evidence(row, policy=evidence.model, seed=generation.seed)
        return [row.model_dump(mode="json", exclude={"run_id", "branch_id"}) for row in decisions]

    with selected(stream):
        assert simulate("one", "original") == simulate("two", "alternate")


def _new_professional(rt):
    from beta_engine.domain.players.sport_rng_v3 import verify_cohort_traits
    from beta_engine.experiment_gen2.native_auto_entry import _eligible

    life = rt.lifecycle[3]
    pid = BIRTHS[52]
    assert next(p for p in life.players if p.player_id == pid).tour_entry_week == life.week
    row = next(r for r in rt.source.records if r["prospect_id"] == pid)
    with pytest.raises(ValueError, match="personality"):
        verify_cohort_traits(life.sport_rng, {**row, "trait_seed": "0" * 32})
    eligible = [identity.player_id for identity, _ in _eligible(rt, life, rt.native_qmain.source_event())]
    assert pid in eligible
    return len(eligible)


def _auto(rt):
    from beta_engine.experiment_gen2.native_auto_entry import SCHEMA, command_id
    from tests.support.gen2_legacy_rng import step

    spec = rt.native_qmain
    for stage, week in spec.stage_weeks().items():
        while rt.cp.week != week:
            name = f"advance-{rt.cp.week.week}"
            step(rt, "transition", name)
            rt.save("rev-" + name)
        count = _new_professional(rt) if stage == "main" else None
        result = step(rt, "resolve-live-entry", command_id(spec, stage),
                      data=dict(schema_version=SCHEMA, edition_id=spec.edition_id, stage=stage))
        if count is not None:
            assert result["entry"]["considered_count"] == count
        rt.save("rev-" + stage)
    assert result["entry"]["outcome"] == "drawn"
    step(rt, "transition", "play-week")
    rt.save("rev-play")
    ids = []
    for slot in range(4):
        ids.extend(step(rt, "next-slot", f"slot-{slot}")["match_ids"])
        rt.save(f"rev-slot-{slot}")
    assert len(set(ids)) == 6
    step(rt, "confirm-result", "confirm", edition_id=spec.edition_id)
    rt.save("confirmed")
    step(rt, "transition", "publish")
    rt.save("published")
    assert rt.cp.week.week == 8 and rt.state.rankings[-1].rows


def _entry(path):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_auto_entry import reviewed_package
    from beta_engine.experiment_gen2.native_creation import RunCalendarInitialPoolPreviewRequest, create
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit

    clock = RunCalendar(52, 1, 2030, 2)
    options = dict(name="Automatic", clock=clock, edition_package=reviewed_package(clock),
                   generation=RunCalendarInitialPoolPreviewRequest(
                       world_package_id="official_fax_world", target_pool_size=72, seed=3136),
                   weekly_rng=VERSION, numerics=MATH, cohort_target=14)
    preview = create(path, **options)
    created = create(path, confirmation=preview["preview_fingerprint"], **options)
    run, branch = created["run_id"], created["branch_id"]
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        _auto(rt)
    audit(path, run, branch, 16)


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    _entry(Path(sys.argv[1]))
    _preseason()
