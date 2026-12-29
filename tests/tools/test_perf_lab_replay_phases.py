"""Contract checks for the optional observers attached to the v3 acceptance."""

from types import SimpleNamespace

import pytest

from tools.gen2_perf_lab import fax_window, replay_phases


def test_replay_diagnostics_cannot_replace_the_paired_input(tmp_path):
    with pytest.raises(ValueError, match="paired reports"):
        fax_window.run(tmp_path / "source", target=66, replay_phases=True)


def test_timers_observe_only_replay_and_preserve_arguments():
    calls = []
    actions = {}

    def execute(rt, request_json, *, journal=True):
        calls.append((rt, request_json, journal))
        rt.timers["apply"] += 1.5
        return request_json

    observed = replay_phases._execute(execute, actions)
    rt = SimpleNamespace(_replay=True, timers={"open": 4.0, "apply": 2.0})
    request = {"command": {"action": "next-slot"}}
    assert observed(rt, request) is request
    assert not actions
    for _ in range(2):
        assert observed(rt, request, journal=False) is request
    assert actions.keys() == {"next-slot"}
    assert actions["next-slot"]["engine_wall_s"] == {"apply": 3.0}
    assert actions["next-slot"]["calls"] == 2
    assert calls == [(rt, request, journal) for journal in (True, False, False)]


@pytest.mark.parametrize("outcome", ["raise", "missing", "complete"])
def test_observers_end_on_success_and_failure(monkeypatch, outcome):
    from beta_engine.experiment_gen2 import k27
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    def execute(rt, request_json, *, journal):
        return request_json

    def check(rt, header, root):
        if outcome == "raise":
            raise ValueError("integrity check refused")

    def history(rt):
        return "ran"

    monkeypatch.setattr(k27, "audit_history", history)
    monkeypatch.setattr(L5Runtime, "execute", execute)
    monkeypatch.setattr(L5Runtime, "replay_check", check)
    costs = {}
    audit = {"steps": 2, "revisions": 2}
    state = SimpleNamespace(week=SimpleNamespace(ordinal=4))
    rt = SimpleNamespace(_replay=True, timers={}, state=state)

    def replay(*args):
        assert args == ("run", "branch")
        for _ in range(2):
            request = {"command": {"action": "transition"}}
            assert L5Runtime.execute(rt, request, journal=False) is request
            if outcome != "missing":
                L5Runtime.replay_check(rt, {}, "root")
        assert k27.audit_history(rt) == "ran"
        return audit

    wrapped = replay_phases.observe("_replay", replay, costs)
    if outcome == "complete":
        assert wrapped("run", "branch") is audit
        assert costs["end_of_ordinal"][4]["checked"] == 2
        assert costs["audit_history"]["calls"] == 1
        assert costs["replay_check"]["calls"] == costs["execute"]["transition"]["calls"] == 2
    else:
        expected = "integrity check refused" if outcome == "raise" else "timing coverage"
        with pytest.raises(ValueError, match=expected):
            wrapped("run", "branch")
    assert L5Runtime.replay_check is check
    assert L5Runtime.execute is execute
    assert k27.audit_history is history


def test_nested_checkpoint_and_logs_are_distinct(monkeypatch):
    from beta_engine.experiment_gen2 import l5audit
    from tools.rng_v3 import accept_fax, fax_logs

    calls = []

    def checkpoint(store, run, head, root):
        calls.append((run, head, root))
        return 42

    def logs(store, run, report):
        assert report["checkpoint"] == 42
        calls.append(run)
        return {"rallies": 57}

    monkeypatch.setattr(l5audit, "audit_checkpoint", checkpoint)
    monkeypatch.setattr(fax_logs, "inspect_logs", logs)
    report = {"head": "head", "root": "root"}
    costs = {}
    wrapped = replay_phases.observe("_audit_checkpoint", accept_fax._audit_checkpoint, costs)
    wrapped(None, "run", report, True)
    assert report["logs"]["rallies"] == 57
    assert calls == [("run", "head", "root"), "run"]
    assert costs["audit_checkpoint"]["calls"] == costs["inspect_logs"]["calls"] == 1
    assert l5audit.audit_checkpoint is checkpoint and fax_logs.inspect_logs is logs


def test_record_only_active_compaction_counters_and_keep_last_point():
    rows = {}
    check = replay_phases._checks(lambda *a: None, {}, rows)
    rt = SimpleNamespace(state=SimpleNamespace(week=SimpleNamespace(ordinal=4)))
    check(rt, {}, "a")
    assert "field_sets_replaced" not in rows[4]
    names = SimpleNamespace(replaced=100)
    rt._field_sets = names
    check(rt, {}, "b")
    assert rows[4]["field_sets_replaced"] == 100
    assert "values_merged" not in rows[4]
    rt._field_sets = SimpleNamespace(_field_sets=names, merged=40, compacted=80)
    check(rt, {}, "c")
    assert list(rows) == [4] and rows[4]["checked"] == 3
    assert rows[4]["values_merged"] == 40
    assert rows[4]["dicts_compacted"] == 80
