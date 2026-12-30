"""Unit probes with the actual step helper and an inert command/runtime pair."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from experiments.phase2_y_differential import phases


class Command:
    def __init__(self, **fields):
        self.fields = fields

    def model_dump(self, *, mode):
        assert mode == "json"
        return dict(self.fields)


@pytest.fixture
def helper(monkeypatch):
    # Load the checkout's helper with only its engine imports stubbed. Neither
    # pytest nor the controller should establish any simulation profile here.
    name = "tests.support.gen2_legacy_rng"
    path = Path(__file__).resolve().parents[3] / "tests/support/gen2_legacy_rng.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    dependencies = {
        "experiment_gen2.internal": dict(configure_internal_runtime=None),
        "application.calendar_tour_service": dict(CalendarTourCommand=Command),
        "domain.players.turn_pro_model": dict(verify_turn_pro_decision_evidence=None),
        "experiment_gen2.l5audit": dict(replay_audit=None),
        "experiment_gen2.ledger": dict(G2IntegrityError=None),
        "experiment_gen2.runtime_l5": dict(L5Runtime=None, L5Store=None),
    }
    with monkeypatch.context() as imports:
        for key, fields in dependencies.items():
            imports.setitem(
                sys.modules, "beta_engine." + key, SimpleNamespace(**fields)
            )
        spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, name, module)
    return module


class Runtime:
    head_id = "saved"
    cp_fp = "checkpoint"
    tour_fingerprint = "tour"

    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail
        self.reply = {"match_ids": ["one"]}

    def preview(self, command):
        self.calls.append(("preview", command.fields))
        if self.fail == "preview":
            raise ValueError("preview")
        return {"preview_fingerprint": "preview-only"}, "unused"

    def execute(self, payload):
        self.calls.append(("execute", payload))
        if self.fail == "execute":
            raise ValueError("execute")
        return self.reply

    def save(self, rid):
        self.calls.append(("save", rid))


@pytest.fixture
def clocks(monkeypatch):
    wall = iter([1, 3, 10, 14, 20, 26, 30, 38, 40, 50])
    cpu = iter([0, 1, 1, 3, 3, 6, 6, 10, 10, 15])
    monkeypatch.setattr(phases, "perf_counter", wall.__next__)
    monkeypatch.setattr(phases, "process_time", cpu.__next__)


@pytest.mark.parametrize(
    "options", [{}, {"seed": 99, "data": {"ids": [1, 2]}, "edition_id": "cup"}]
)
def test_same_calls_and_reply_as_untimed_helper(helper, clocks, options):
    reference, measured = Runtime(), Runtime()
    timings = {}
    original = helper.step(reference, "next-slot", "final", **options)
    reply = phases.timed_step(measured, "next-slot", "final", timings, **options)
    assert original == reply
    assert reply is measured.reply
    assert measured.calls == reference.calls
    assert [action for action, _ in measured.calls] == ["preview", "execute"]
    assert measured.calls[1][1]["expected_preview_fingerprint"] == "preview-only"
    assert measured.calls[1][1]["explicit_confirmation"] is True

    with phases.measure(timings, "save"):
        measured.save("rid")
    assert measured.calls[-1] == ("save", "rid")
    assert timings == {
        "command": {"wall_s": 2, "cpu_s": 1},
        "preview": {"wall_s": 4, "cpu_s": 2},
        "payload": {"wall_s": 6, "cpu_s": 3},
        "execute": {"wall_s": 8, "cpu_s": 4},
        "save": {"wall_s": 10, "cpu_s": 5},
    }


@pytest.mark.parametrize("fail", ["command", "preview", "execute"])
def test_failed_call_propagates_without_retry(helper, clocks, fail):
    reference, measured = Runtime(fail), Runtime(fail)
    timings = {}
    options = {"unknown": True} if fail == "command" else {}
    error = TypeError if fail == "command" else ValueError
    with pytest.raises(error) as original:
        helper.step(reference, "next-slot", "final", **options)
    with pytest.raises(error) as observed:
        phases.timed_step(measured, "next-slot", "final", timings, **options)
    assert original.value.args == observed.value.args
    assert measured.calls == reference.calls
    assert list(timings)[-1] == fail
    assert "save" not in timings
