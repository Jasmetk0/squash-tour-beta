"""Controller invariants, no child processes. Real execution has separate evidence."""

from types import SimpleNamespace
import pytest
from beta_engine.experiment_gen2 import match_workers as mw, runtime_l5
from experiments.phase2_r_adaptive_workers import overlay, policy, guard


class Store:
    pass


class Runtime(SimpleNamespace):
    pass


def runtime():
    return Runtime(
        store=Store(), _replay=False, world=SimpleNamespace(), _field_sets=None
    )


class Child:
    def __init__(self):
        self.ready = True
        self.closed = False
        self.queue = []

    def stop(self):
        self.closed = True


@pytest.fixture
def controller(monkeypatch):
    monkeypatch.setenv(mw.FLAG, "1")
    monkeypatch.setenv("SQUASH_GEN2_SLOT_WORKERS", "1")
    monkeypatch.setattr(mw, "_Child", Child)
    monkeypatch.setattr(mw, "_count", lambda: 4)
    monkeypatch.setattr(mw, "other_helpers", lambda: [])
    probe = SimpleNamespace(scheduler_ms=0.0)
    c = overlay.Controller(
        policy.Config("A", queue=1), policy.Costs(10, 10, 1, 1), probe
    )
    before = (
        mw.prepare,
        mw.begin,
        mw._settings,
        mw.active_match_workers,
        runtime_l5.active_match_workers,
        mw.QUEUE,
    )
    with c.installed():
        yield c
    assert before == (
        mw.prepare,
        mw.begin,
        mw._settings,
        mw.active_match_workers,
        runtime_l5.active_match_workers,
        mw.QUEUE,
    )
    assert mw._WORKERS is None and mw._OWNER is None


def slot(n):
    return SimpleNamespace(remaining=[None] * n)


def test_late_spawn_and_drain(controller):
    c = controller
    rt = runtime()
    mw.prepare(rt)
    assert not c.select(rt, slot(1)) and mw._WORKERS is None
    assert c.select(rt, slot(32))
    original = list(mw._WORKERS.children)
    with runtime_l5.active_match_workers(rt) as active:
        assert active and mw.QUEUE == 1
        c.limit = 2
        assert not c.select(rt, slot(8))
        assert len(mw._WORKERS.children) == 4
    assert c.select(rt, slot(8))
    assert mw._WORKERS.children == original[:2] and all(w.closed for w in original[2:])
    c.limit = 1
    assert not c.select(rt, slot(32))
    assert all(w.closed for w in original)
    c.limit = 4
    assert not c.select(rt, slot(32)) and c.diagnostics[-1]["reason"] == "cooldown"


def test_owner_switch_replay_and_settings(controller, monkeypatch):
    a, b = runtime(), runtime()
    assert controller.select(a, slot(16))
    old = list(mw._WORKERS.children)
    b._replay = True
    mw.prepare(b)
    with mw.active_match_workers(b) as active:
        assert not active and not any(w.closed for w in old)
    b._replay = False
    mw.prepare(b)
    assert all(w.closed for w in old)
    assert controller.select(b, slot(32))
    mw.release(a.store)
    assert mw._WORKERS
    monkeypatch.setenv(mw.RNG_FLAG, "verify")
    with mw.active_match_workers(b) as active:
        assert not active
    mw.prepare(b)
    assert mw._WORKERS is None
    assert controller.select(b, slot(32))
    assert mw._WORKERS.settings == guard.settings()
    mw.release(b.store)
    assert mw._WORKERS is None


def test_suppresses_retry_after_failure(controller, monkeypatch):
    rt = runtime()
    attempts = []

    def refused(*args):
        attempts.append(1)
        raise TypeError("no process")

    monkeypatch.setattr(overlay, "CheckedPool", refused)
    for _ in range(10):
        assert not controller.select(rt, slot(100))
    assert len(attempts) == 1
    assert controller.diagnostics[-1]["reason"] == "failure"


def test_lost_child_and_idle_close(controller):
    rt = runtime()
    assert controller.select(rt, slot(16))
    with mw.active_match_workers(rt) as active:
        assert active
        mw._WORKERS.children.pop().stop()
    assert controller.failed
    assert not controller.select(rt, slot(32))
    rt = runtime()
    assert controller.select(rt, slot(16))
    controller.last -= 2
    mw.prepare(rt)
    assert mw._WORKERS is None


def test_unknown_model_and_cap(controller, monkeypatch):
    rt = runtime()
    monkeypatch.setattr(mw, "_count", lambda: None)
    assert not controller.select(rt, slot(128))
    assert controller.diagnostics[-1]["reason"] == "budget"
    with pytest.raises(ValueError):
        overlay.Controller(policy.Config("A", queue=3), None, None)


@pytest.mark.parametrize("event", ["drop", "idle", "loss"])
def test_cached_preview_rechecked_at_execute(controller, event):
    rt = runtime()
    assert controller.select(rt, slot(32))
    pool = mw._WORKERS
    if event == "drop":
        controller.limit = 0
    elif event == "idle":
        controller.last -= 2
    else:
        pool.children.pop().stop()
    with mw.active_match_workers(rt) as active:
        assert not active and mw._WORKERS is None
    assert controller.diagnostics[-1]["execute_refusal"] in {
        "loss",
        "expired",
        "budget",
    }


def test_greeting_between_turns_is_observed(controller, monkeypatch):
    rt = runtime()
    assert controller.select(rt, slot(32))
    pool = mw._WORKERS
    for ch in pool.children:
        ch.ready = False

    def greet():
        for ch in pool.children:
            ch.ready = True

    monkeypatch.setattr(pool, "_greet", greet)
    assert controller.select(rt, slot(2))
    assert controller.diagnostics[-1]["ready"] == 4
