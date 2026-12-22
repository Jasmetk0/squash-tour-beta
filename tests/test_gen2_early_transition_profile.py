"""Regression tests for the transition diagnostic's scope and accounting."""
from types import SimpleNamespace

import pytest

from tools.profile_gen2_early_transitions_20261222 import observe_transitions


def test_profile_counts_only_transition_commands_and_restores_wrapper():
    def original(rt, action, command_id, *, timers):
        timers[f"action:{action}_n"] = timers.get(f"action:{action}_n", 0) + 1
        timers["preview_s"] = timers.get("preview_s", 0) + 1.0
        timers["execute_s"] = timers.get("execute_s", 0) + 2.0
        timers["save_s"] = timers.get("save_s", 0) + 3.0
        return command_id

    bench = SimpleNamespace(_exec_and_save=original)
    rt = SimpleNamespace(cp=SimpleNamespace(
        week=SimpleNamespace(season_index=0, week=60, ordinal=59)))
    timers = {}
    with observe_transitions(bench) as profile:
        assert bench._exec_and_save(rt, "next-slot", "slot", timers=timers) == "slot"
        assert bench._exec_and_save(rt, "transition", "week", timers=timers) == "week"
        rt.cp.week = SimpleNamespace(season_index=0, week=61, ordinal=60)
        bench._exec_and_save(rt, "season-transition", "boundary", timers=timers)
        rt.cp.week = SimpleNamespace(season_index=1, week=1, ordinal=61)
        bench._exec_and_save(rt, "transition", "next", timers=timers)
    assert bench._exec_and_save is original
    groups = profile.report(timers)
    assert {(g["completed_season"], g["action"], g["count"]) for g in groups} == {
        (0, "transition", 1), (0, "season-transition", 1), (1, "transition", 1),
    }
    assert sum(g["preview_s"] for g in groups) == 3.0
    assert sum(g["execute_s"] for g in groups) == 6.0
    assert sum(g["save_s"] for g in groups) == 9.0
    assert all(g["total_calls"] > 0 and g["top_self"] for g in groups)
    with pytest.raises(RuntimeError, match="Missed transition"):
        profile.report({**timers, "action:transition_n": 3})


def test_profile_exception_is_not_recorded_as_success():
    def original(rt, action, command_id, *, timers):
        raise ValueError("failed command")

    bench = SimpleNamespace(_exec_and_save=original)
    rt = SimpleNamespace(cp=SimpleNamespace(
        week=SimpleNamespace(season_index=1, week=1, ordinal=61)))
    with pytest.raises(ValueError, match="failed command"):
        with observe_transitions(bench) as profile:
            bench._exec_and_save(rt, "transition", "failed", timers={})
    assert bench._exec_and_save is original
    assert not profile.active
    assert not profile.samples
    with pytest.raises(RuntimeError, match="No transition commands"):
        profile.report({})
