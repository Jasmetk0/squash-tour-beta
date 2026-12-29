"""Optional timers inside the real, single-process v3 FAX acceptance.

Install after the inspection profile is configured. Do not select any engine
options, skip steps, reimplement Replay or retain a runtime, command or result.
Child measurements are inclusive and overlap their enclosing operations.
"""

from collections import Counter
from contextlib import ExitStack
from functools import wraps
from unittest.mock import patch

from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib
from tools.gen2_portable_cold_probe import elapsed, sample


def _add(row, start, end):
    cost = elapsed(start, end)
    for name, value in cost.items():
        row[name] = row.get(name, 0) + value
    row["calls"] = row.get("calls", 0) + 1
    row["max_wall_ns"] = max(row.get("max_wall_ns", 0), cost["wall_ns"])


def _track(call, totals):
    @wraps(call)
    def measured(*args, **kwargs):
        start = sample()
        result = call(*args, **kwargs)
        _add(totals, start, sample())
        return result

    return measured


def _execute(call, actions):
    @wraps(call)
    def measured(rt, request_json, *, journal=True):
        if journal or not rt._replay:
            return call(rt, request_json, journal=journal)
        action = request_json["command"]["action"]
        before = Counter(rt.timers)
        start = sample()
        result = call(rt, request_json, journal=journal)
        end = sample()
        row = actions.setdefault(action, {})
        _add(row, start, end)
        timers = row.setdefault("engine_wall_s", Counter())
        timers.update(Counter(rt.timers) - before)
        return result

    return measured


def _checks(call, row, memory):
    @wraps(call)
    def measured(rt, header, root):
        start = sample()
        result = call(rt, header, root)
        _add(row, start, sample())
        # One point per resulting week, at its last successful revision.
        point = {
            "checked": row["calls"],
            "rss_kib": current_rss_kib(),
            "peak_kib": peak_rss_kib(),
        }
        sharing = getattr(rt, "_field_sets", None)
        if sharing is not None:
            names = getattr(sharing, "_field_sets", sharing)
            point["field_sets_replaced"] = names.replaced
            if names is not sharing:
                point["values_merged"] = sharing.merged
                point["dicts_compacted"] = sharing.compacted
        memory[rt.state.week.ordinal] = point
        return result

    return measured


def observe(name, call, costs):
    """Wrap one existing acceptance phase without changing the audit arguments."""
    if name not in ("_audit_checkpoint", "_replay"):
        return call

    @wraps(call)
    def measured(*args, **kwargs):
        from beta_engine.experiment_gen2 import k27, l5audit, native_finals_admission
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
        from tools.rng_v3 import fax_logs

        def watch(owner, attr):
            wrapped = _track(getattr(owner, attr), costs.setdefault(attr, {}))
            stack.enter_context(patch.object(owner, attr, wrapped))

        with ExitStack() as stack:
            if name == "_audit_checkpoint":
                watch(l5audit, "audit_checkpoint")
                watch(fax_logs, "inspect_logs")
                return call(*args, **kwargs)
            watch(k27, "audit_history")
            for attr in ("_load_head", "_save_parts", "_after_save"):
                watch(L5Runtime, attr)
            for attr in ("replayed", "_build", "checked_champions"):
                watch(native_finals_admission, attr)
            actions = costs["execute"] = {}
            checks = costs["replay_check"] = {}
            memory = costs["end_of_ordinal"] = {}
            stack.enter_context(patch.object(
                L5Runtime, "execute", _execute(L5Runtime.execute, actions)
            ))
            stack.enter_context(patch.object(
                L5Runtime, "replay_check", _checks(L5Runtime.replay_check, checks, memory)
            ))
            audit = call(*args, **kwargs)
        # This benchmark is for generated FAX sessions with no manual Restores.
        if (audit["steps"] != sum(row["calls"] for row in actions.values())
                or audit["revisions"] != checks.get("calls", 0)):
            raise ValueError("Incomplete Replay timing coverage")
        return audit

    return measured
