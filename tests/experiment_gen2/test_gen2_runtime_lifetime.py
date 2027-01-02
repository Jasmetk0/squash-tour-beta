"""Runtime timing must not keep an abandoned career alive after a step."""

import gc
import weakref
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import runtime_l2

pytestmark = pytest.mark.pr_critical


class TimingProbe:
    def __init__(self):
        self.timers = {}


def test_timing_context_does_not_keep_runtime_alive():
    """A refcount witness without collection; production can freeze a cycle for many steps."""
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        runtime = TimingProbe()
        gone = weakref.ref(runtime)
        with runtime_l2.L2Runtime._timed(runtime, "step"):
            pass
        assert runtime.timers["step"] >= 0
        del runtime
        assert gone() is None
    finally:
        if was_enabled:
            gc.enable()


def test_timing_accumulates_and_records_failed_steps(monkeypatch):
    # Replace only this module's clock, not the process-wide perf_counter.
    ticks = iter((1.0, 1.25, 2.0, 2.5, 3.0, 3.125))
    monkeypatch.setattr(runtime_l2, "time", SimpleNamespace(perf_counter=lambda: next(ticks)))
    runtime = TimingProbe()
    with runtime_l2.L2Runtime._timed(runtime, "step"):
        pass
    with pytest.raises(RuntimeError, match="failed command"):
        with runtime_l2.L2Runtime._timed(runtime, "step"):
            raise RuntimeError("failed command")
    with runtime_l2.L2Runtime._timed(runtime, "journal"):
        pass
    assert runtime.timers == {"step": 0.75, "journal": 0.125}
