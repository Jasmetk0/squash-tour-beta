"""Optional timers inside the real, single-process v3 FAX acceptance.

Install after the inspection profile is configured. Do not select any engine
options, skip steps, reimplement Replay or retain a runtime, command or result.
Child measurements are inclusive and overlap their enclosing operations.
"""

import gc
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
    return cost


def _track(call, totals):
    @wraps(call)
    def measured(*args, **kwargs):
        start = sample()
        result = call(*args, **kwargs)
        _add(totals, start, sample())
        return result

    return measured


def _gc_observer(counts):
    """Observe cyclic collection without running, postponing or disabling it."""
    started = {}

    def on_gc(phase, info):
        generation = info["generation"]
        if phase == "start":
            started[generation] = sample()
        elif generation in started:
            _add(counts.setdefault(str(generation), {}), started.pop(generation), sample())

    return on_gc


def _execute(call, actions, replies=None, intervals=None):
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
        cost = _add(row, start, end)
        if intervals is not None:
            intervals.append((action, cost["wall_ns"], cost["cpu_ns"]))
        if action == "resolve-live-entry":
            stage = (request_json["command"].get("data") or {}).get("stage")
            stages = row.setdefault("stages", {})
            _add(stages.setdefault(stage or "unknown", {}), start, end)
        timers = row.setdefault("engine_wall_s", Counter())
        timers.update(Counter(rt.timers) - before)
        if replies is not None:
            from tools.bench_fax_v03_full_season import canonical_hash

            # The action timer excludes the observer. The full audit includes it.
            replies.append([action, canonical_hash(result)])
        return result

    return measured


def _checks(call, row, memory, trace=None, intervals=None):
    @wraps(call)
    def measured(rt, header, root):
        start = sample()
        result = call(rt, header, root)
        cost = _add(row, start, sample())
        if intervals is not None:
            intervals.append((None, cost["wall_ns"], cost["cpu_ns"]))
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
        ordinal = rt.state.week.ordinal
        memory[ordinal] = point
        if trace is not None:
            trace.append((ordinal, point["rss_kib"], point["peak_kib"]))
        return result

    return measured


def observe(name, call, costs, *, settings=None):
    """Wrap one existing acceptance phase without changing the audit arguments."""
    if name not in ("_audit_checkpoint", "_replay"):
        return call

    @wraps(call)
    def measured(*args, **kwargs):
        from beta_engine.experiment_gen2 import (
            compact_history,
            k27,
            l5audit,
            native_finals_admission,
            shared_field_sets,
        )
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
        from tools.rng_v3 import fax_logs

        def watch(owner, attr, key=None):
            wrapped = _track(getattr(owner, attr), costs.setdefault(key or attr, {}))
            stack.enter_context(patch.object(owner, attr, wrapped))

        with ExitStack() as stack:
            if name == "_audit_checkpoint":
                watch(l5audit, "audit_checkpoint")
                watch(fax_logs, "inspect_logs")
                return call(*args, **kwargs)
            if settings is not None:
                costs["replay_settings"] = settings()
            watch(k27, "audit_history")
            for attr in ("_load_head", "_save_parts", "_after_save"):
                watch(L5Runtime, attr)
            for attr in ("replayed", "_build", "checked_champions"):
                watch(native_finals_admission, attr)
            # These timers overlap. CompactHistory calls FieldSets internally.
            watch(compact_history.CompactHistory, "share", "compact_history")
            watch(shared_field_sets.FieldSets, "share", "share_field_sets")
            on_gc = _gc_observer(costs.setdefault("gc", {}))
            gc.callbacks.append(on_gc)
            stack.callback(gc.callbacks.remove, on_gc)
            actions = costs["execute"] = {}
            replies = []
            checks = costs["replay_check"] = {}
            memory = costs["end_of_ordinal"] = {}
            # Row i (starting at 1) follows the i-th successful replay_check.
            trace = costs["revision_samples"] = []
            costs["revision_columns"] = ["ordinal", "rss_kib", "peak_kib"]
            # A revision can contain multiple commands. The null row closes it.
            intervals = costs["intervals"] = []
            costs["interval_columns"] = ["action_or_null_for_check", "wall_ns", "cpu_ns"]
            stack.enter_context(patch.object(
                L5Runtime, "execute", _execute(L5Runtime.execute, actions, replies, intervals)
            ))
            stack.enter_context(patch.object(
                L5Runtime, "replay_check", _checks(
                    L5Runtime.replay_check, checks, memory, trace, intervals
                )
            ))
            # The same store may already have encoded models during inspection.
            store = args[0] if args else kwargs["store"]
            stats = getattr(store, "serial_encoding_stats", {})
            before = stats.copy()
            audit = call(*args, **kwargs)
            costs["replay_encoding"] = {
                key: stats.get(key, 0) - before.get(key, 0)
                for key in ("calls", "models", "bytes", "verified", "fallback")
            }
        # This benchmark is for generated FAX sessions with no manual Restores.
        if (audit["steps"] != len(replies)
                or audit["steps"] != sum(row["calls"] for row in actions.values())
                or audit["revisions"] != checks.get("calls", 0)):
            raise ValueError("Incomplete Replay timing coverage")
        from tools.bench_fax_v03_full_season import canonical_hash

        costs["reply_digest"] = canonical_hash(replies)
        return audit

    return measured
