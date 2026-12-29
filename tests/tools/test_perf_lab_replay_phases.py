"""Contract checks for the optional observers attached to the v3 acceptance."""

import gc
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

    before = tuple(gc.callbacks)
    wrapped = replay_phases.observe("_replay", replay, costs)
    if outcome == "complete":
        assert wrapped("run", "branch") is audit
        assert costs["end_of_ordinal"][4]["checked"] == 2
        assert [row[0] for row in costs["revision_samples"]] == [4, 4]
        assert costs["revision_columns"] == ["ordinal", "rss_kib", "peak_kib"]
        assert costs["audit_history"]["calls"] == 1
        reply = fax_window.fax.canonical_hash({"command": {"action": "transition"}})
        assert costs["reply_digest"] == fax_window.fax.canonical_hash([["transition", reply]] * 2)
        assert costs["replay_check"]["calls"] == costs["execute"]["transition"]["calls"] == 2
    else:
        expected = "integrity check refused" if outcome == "raise" else "timing coverage"
        with pytest.raises(ValueError, match=expected):
            wrapped("run", "branch")
        assert "reply_digest" not in costs
    assert L5Runtime.replay_check is check
    assert tuple(gc.callbacks) == before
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


@pytest.mark.parametrize("as_keyword", [True, False])
def test_replay_encoding_counts_only_the_original_replay_call(as_keyword):
    store = SimpleNamespace(serial_encoding_stats={"calls": 70, "models": 69, "bytes": 700})
    costs = {}

    def replay(store):
        store.serial_encoding_stats.update(calls=74, models=70, bytes=742, fallback=1)
        return {"steps": 0, "revisions": 0}

    wrapped = replay_phases.observe("_replay", replay, costs)
    if as_keyword:
        wrapped(store=store)
    else:
        wrapped(store)
    assert costs["replay_encoding"] == {
        "calls": 4, "models": 1, "bytes": 42, "fallback": 1, "verified": 0
    }
    assert store.serial_encoding_stats["calls"] == 74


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


def test_live_entry_stages_partition_the_parent_interval():
    actions = {}

    def echo(rt, request, *, journal):
        return request

    observe = replay_phases._execute(echo, actions)
    rt = SimpleNamespace(_replay=True, timers={})
    for stage in ("draw", "draw", "finals-admission", "finals-draw"):
        request = {"command": {"action": "resolve-live-entry", "data": {"stage": stage}}}
        assert observe(rt, request, journal=False) is request
    parent = actions["resolve-live-entry"]
    assert parent["calls"] == 4 and parent["stages"]["draw"]["calls"] == 2
    for name in ("wall_ns", "cpu_ns", "calls"):
        assert sum(part[name] for part in parent["stages"].values()) == parent[name]


def test_intervals_keep_command_order_and_each_revision_boundary(monkeypatch):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rt = SimpleNamespace(
        _replay=True, timers={}, state=SimpleNamespace(week=SimpleNamespace(ordinal=4))
    )
    monkeypatch.setattr(L5Runtime, "execute", lambda rt, request, *, journal: request)
    monkeypatch.setattr(L5Runtime, "replay_check", lambda rt, header, root: None)
    costs = {}

    def replay(store):
        req = {"command": {"action": "next-slot"}}
        L5Runtime.execute(rt, req, journal=True)
        for action in ("next-slot", "transition"):
            L5Runtime.execute(rt, {"command": {"action": action}}, journal=False)
        L5Runtime.replay_check(rt, {}, "first")
        L5Runtime.execute(rt, req, journal=False)
        L5Runtime.replay_check(rt, {}, "second")
        return {"steps": 3, "revisions": 2}

    replay_phases.observe("_replay", replay, costs)(None)
    assert costs["interval_columns"] == ["action_or_null_for_check", "wall_ns", "cpu_ns"]
    rows = costs["intervals"]
    assert [r[0] for r in rows] == ["next-slot", "transition", None, "next-slot", None]
    for action, total in {**costs["execute"], None: costs["replay_check"]}.items():
        group = [r for r in rows if r[0] == action]
        assert len(group) == total["calls"]
        assert sum(r[1] for r in group) == total["wall_ns"]
        assert sum(r[2] for r in group) == total["cpu_ns"]


def test_gc_observer_ignores_a_stop_without_start_and_keeps_generations_apart(monkeypatch):
    stamps = iter([(10, 4), (15, 7), (20, 8), (31, 16)])
    monkeypatch.setattr(replay_phases, "sample", lambda: next(stamps))
    costs = {}
    observe = replay_phases._gc_observer(costs)
    for phase, generation in (("stop", 0), ("start", 1), ("stop", 1), ("start", 2), ("stop", 2)):
        observe(phase, {"generation": generation})
    assert costs["1"]["wall_ns"] == 5 and costs["1"]["cpu_ns"] == 3
    assert costs["2"]["wall_ns"] == 11 and costs["2"]["cpu_ns"] == 8
    assert costs.keys() == {"1", "2"}
