"""Profile real Saves in one private FAX window. Run in a fresh interpreter."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from unittest.mock import patch

from tools.gen2_perf_lab import fax_window, pairs
from tools.gen2_perf_lab.replay_phases import _add
from tools.gen2_portable_cold_probe import sample

_CURRENT = ContextVar("save_probe", default=None)
_CLOCKS = ("wall_ns", "cpu_ns")


class _Command:
    """Keep only integer counters, identities and the pending digest → kind map."""

    def __init__(self, rt):
        self.rt_id, self.sink_id = id(rt), id(rt.sink)
        self.store_id, self.db_id = id(rt.store), id(rt.store.db)
        self.saving = False
        self.sql = None
        self.phases = {}
        self.stack = []
        self.nested = defaultdict(Counter)
        self.volume = Counter()
        self.kinds = {}

    def add(self, name, start, end):
        _add(self.phases.setdefault(name, {}), start, end)
        if self.stack:
            direct = self.nested[self.stack[-1]]
            direct["wall_ns"] += end[0] - start[0]
            direct["cpu_ns"] += end[1] - start[1]

    def queued(self, sink, text, before, digest):
        """Classify the existing decision, without querying SQLite or hashing again."""
        stage = "save" if self.saving else "pre_save"
        if len(sink.pending) > before:
            category = "new"
        elif digest in sink.pending:
            category = "duplicate_pending"
        else:
            category = "duplicate_stored"
        key = f"stage.{stage}.{category}"
        self.volume[key + ".count"] += 1
        unit = ".bytes" if type(text) is bytes else ".str_chars"
        self.volume[key + unit] += len(text)

    def snapshot(self, sink):
        """Inspect the actual pending dictionary just before flush. No re-encoding."""
        for digest, text in sink.pending.items():
            kind = type(text).__name__
            self.kinds[digest] = kind
            prefix = "pending." + kind
            self.volume[prefix + ".count"] += 1
            self.volume[prefix + ".object_bytes"] += sys.getsizeof(text)
            if kind == "str":
                self.volume["pending.str.chars"] += len(text)

    def written(self, store, raw, digest, before):
        """The engine increments its counters only for a successful SQLite insert."""
        count, size, changes = before
        count = store.counters.blobs_written - count
        size = store.counters.bytes_written - size
        if (count not in (0, 1) or count != store.db.total_changes - changes
                or (size > 0) != bool(count)):
            self.volume["unexpected_write"] += 1
        kind = self.kinds.pop(digest, "unknown")
        self.volume[f"pending.{kind}.utf8_bytes"] += len(raw)
        status = "inserted" if count else "ignored"
        self.volume[status + ".count"] += 1
        self.volume[status + ".raw_bytes"] += len(raw)
        self.volume["inserted.body_bytes"] += size
        self.volume["largest_raw_bytes"] = max(self.volume["largest_raw_bytes"], len(raw))
        self.volume["largest_body_bytes"] = max(self.volume["largest_body_bytes"], size)

    def finish(self, sql):
        def calls(name):
            return self.phases.get(name, {}).get("calls", 0)

        one = ("save", "_save_parts", "flush", "index_put", "put_revision",
               "move_branch", "read_header", "_after_save")
        if self.stack or any(calls(name) != 1 for name in one):
            raise RuntimeError("Save coverage differs from one complete Save per command")
        v = self.volume
        n = v["pending.bytes.count"] + v["pending.str.count"]
        if (self.kinds or v["unexpected_write"] or calls("_put_utf8") != n
                or n != v["inserted.count"] + v["ignored.count"]
                or n != v["pending_at_save"] + v["stage.save.new.count"]
                or v["index.inserted"] > v["index.attempted"]):
            raise RuntimeError("Incomplete accounting of Save writes")
        if sql and (self.sql is not None or calls("sql_insert_blob") != n
                    or any(calls(k) != 1 for k in (
                        "sql_insert_revision", "sql_insert_index", "sql_begin", "sql_commit"))):
            raise RuntimeError("Incomplete SQLite call coverage, discard this diagnostic")
        # Exclusive remainder of the measured parent, not a pure SQLite or encoding cost.
        for name, phase in self.phases.items():
            for clock in _CLOCKS:
                rest = phase[clock] - self.nested[name][clock]
                if rest < 0:
                    raise RuntimeError("Overlapping Save timers")
                phase["other_" + clock] = rest
        return {"volume": dict(v), "phases": self.phases}


def _observe_call(original, label, owner):
    @wraps(original)
    def measured(*args, **kwargs):
        cmd = _CURRENT.get()
        if (cmd is None or (owner and id(args[0]) != getattr(cmd, owner))
                or (not cmd.saving and label not in ("save", "put_blob"))):
            return original(*args, **kwargs)

        first = args[0]
        if label == "put_blob":
            before = len(first.pending)
            digest = original(*args, **kwargs)
            cmd.queued(first, args[1] if len(args) > 1 else kwargs["text"], before, digest)
            return digest
        if label == "save":
            cmd.saving = True
            cmd.volume["pending_at_save"] += len(first.sink.pending)
        elif label == "flush":
            cmd.snapshot(first)
        elif label == "_put_utf8":
            before = (first.counters.blobs_written, first.counters.bytes_written, first.db.total_changes)
        elif label == "index_put":
            before = first.db.total_changes
            cmd.volume["index.attempted"] += len(args[1])

        cmd.stack.append(label)
        try:
            start = sample()
            result = original(*args, **kwargs)
            end = sample()
        finally:
            cmd.stack.pop()
            if label == "save":
                cmd.saving = False
        cmd.add(label, start, end)
        if label == "_put_utf8":
            cmd.written(first, args[1], result, before)
        elif label == "index_put":
            cmd.volume["index.inserted"] += first.db.total_changes - before
        elif label == "compress":
            cmd.volume["deflate.raw_bytes"] += len(first)
            cmd.volume["deflate.body_bytes"] += len(result)
        return result

    return measured


def _install(stack, rows, sql):
    """Called after the original configurator, before _commands binds execute and save."""
    from beta_engine.experiment_gen2 import (
        finals_ahead,
        threaded_deflate,
        verified_heads,
    )
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

    if sql:
        from tools.gen2_perf_lab.save_sql import sqlite_calls

        stack.enter_context(sqlite_calls(L5Runtime, L5Store, _CURRENT))
    for obj, owner, names in (
        (L5Runtime, "rt_id", ("save", "_save_parts", "_after_save")),
        (_Sink, "sink_id", ("flush", "put_blob")),
        (L5Store, "store_id", ("_put_utf8", "index_put", "put_revision", "move_branch", "read_header")),
        (threaded_deflate, None, ("compress",)),
        (verified_heads, "rt_id", ("saved",)),
        (finals_ahead, "rt_id", ("after_save",)),
    ):
        for name in names:
            label = f"{obj.__name__.split('.')[-1]}.{name}" if obj in (verified_heads, finals_ahead) else name
            wrapped = _observe_call(getattr(obj, name), label, owner)
            stack.enter_context(patch.object(obj, name, wrapped))

    fax = fax_window.fax
    original = fax._exec_and_save

    @wraps(original)
    def execute(rt, action, command_id, **kwargs):
        cmd = _Command(rt)
        token = _CURRENT.set(cmd)
        try:
            result = original(rt, action, command_id, **kwargs)
            rows.append({"revision": kwargs["save_id"], "action": action, **cmd.finish(sql)})
            return result
        finally:
            _CURRENT.reset(token)

    stack.enter_context(patch.object(fax, "_exec_and_save", execute))


@contextmanager
def observe(sqlite_calls=False):
    """Leave fax_window's timing, runtime selection, isolation and witnesses intact."""
    fax = fax_window.fax
    configure = fax.configure_benchmark_runtime
    rows = []
    initialized = False
    with ExitStack() as stack:
        @wraps(configure)
        def configured():
            nonlocal initialized
            result = configure()
            if not initialized:
                _install(stack, rows, sqlite_calls)
                initialized = True
            return result

        stack.enter_context(patch.object(fax, "configure_benchmark_runtime", configured))
        yield rows


def _summary(rows, commands, sql):
    if not rows or len(rows) != len(commands):
        raise RuntimeError("Missing Save diagnostics")
    totals, maxima, phases = Counter(), {}, {}
    for row, command in zip(rows, commands, strict=True):
        if any(row[k] != command[k] for k in ("revision", "action")):
            raise RuntimeError("Unexpected Save command order")
        for key in _CLOCKS:
            if row["phases"]["save"][key] > command["save"][key]:
                raise RuntimeError("Save timer outside fax_window timer")
        for name, value in row["volume"].items():
            if not name.startswith("largest_"):
                totals[name] += value
            maxima[name] = max(maxima.get(name, 0), value)
        for name, phase in row["phases"].items():
            out = phases.setdefault(name, {})
            for key, value in phase.items():
                if key == "max_wall_ns":
                    out[key] = max(out.get(key, 0), value)
                else:
                    out[key] = out.get(key, 0) + value
            for key in _CLOCKS:
                label = "max_command_" + key
                out[label] = max(out.get(label, 0), phase[key])
    return {"schema": "gen2.lab.save_profile.v1", "sqlite_calls": sql, "commands": rows,
            "volume": dict(totals), "max_command": maxima, "phases": phases}


def run(source, *, target, keep=None, sqlite_calls=False):
    with observe(sqlite_calls) as rows:
        result = fax_window.run(source, target=target, keep=keep)
    # Validate the real window before tagging this as an instrumented run.
    # pairs will reject the decorated report as a timing control.
    pairs._window(result)
    pairs._check_runtime(result["runtime"])
    result["profile"] = _summary(rows, result["commands"], sqlite_calls)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--target", type=int, required=True)
    parser.add_argument("--keep", type=Path, help="New private directory for the original runner")
    parser.add_argument("--sqlite-calls", action="store_true", help="Include CPython SQLite C call timings")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
