"""One fresh worker per offline generated snapshot. No production saves."""

import argparse
import asyncio
import cProfile
import gc
import hashlib
import json
import os
import platform
import pstats
import re
import shutil
import sqlite3
import tempfile
import time
import tracemalloc
import weakref
from array import array
from collections import Counter, OrderedDict
from contextlib import ExitStack, asynccontextmanager, closing, contextmanager
from pathlib import Path
from threading import Lock
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rss():
    return current_rss_kib()


def _stats(profile):
    rows = pstats.Stats(profile).stats
    selected = sorted(rows, key=lambda key: -rows[key][2])[:10]
    names = {
        "_decode_cp",
        "_decode_tour",
        "_canonical_text",
        "_accepted",
        "_inflate",
        "_inflate_bytes",
        "verify_live_sources",
        "audit_history",
        "replay_check",
        "authenticated_lineage",
        "decode_checkpoint_event",
        "grouped_matches",
        "_read_pair",
        "_read_states",
        "_load_head",
        "model_validate_json",
        "_validate_tour",
        "model_dump",
        "model_sha256",
        "canonical_sha256",
        "validate_rally_log_result",
        "validate_event",
        "validate_event_hash",
        "validate_transition",
        "_event_hash",
        "_transition_hash",
        "verify_saved",
        "_closed_week",
        "_decode_event",
        "inspect",
        "ranking_input",
        "closed_result_texts",
        "_suffix",
        "verify_summary",
        "_decode_components",
        "_decoded_event_bytes",
        "iter_utf8_bytes",
        "get_blobs",
        "_verify_ancestor",
        "fork",
        "validate_origin",
        "check_head",
        "audit_checkpoint",
        "replay_audit",
    }

    def label(path, line, name):
        name = re.sub(r" at 0x[0-9a-fA-F]+>", ">", name)
        return f"{Path(path).name}:{line}:{name}"

    return {
        label(path, line, name): [calls, round(own, 6), round(total, 6)]
        for (path, line, name), (_, calls, own, total, _) in rows.items()
        if name in names or (path, line, name) in selected
    }


class _EncodingProbe:
    """Diagnostic only. Store recent digest strings, never events or payloads."""

    def __init__(self, limit=4096):
        self.limit = limit
        self.recent = {key: OrderedDict() for key in ("rally", "timeline", "stamina")}
        self.lock = Lock()

    def observe(self, phase, kind, value, counts):
        with self.lock:
            recent = self.recent[kind]
            previous = recent.pop(value, None)
            counts["calls"] += 1
            if previous is not None:
                counts["same_phase" if previous == phase else "earlier_phase"] += 1
            recent[value] = phase
            if len(recent) > self.limit:
                recent.popitem(last=False)
                counts["evictions"] += 1

    def _hash(self, cls, method, kind, phase, counts):
        original = vars(cls)[method].__func__

        def measured(owner, *args, **kwargs):
            result = original(owner, *args, **kwargs)
            self.observe(phase, kind, result, counts)
            return result

        return classmethod(measured)

    def _writer(self, original, counts):
        def measured(writer, *args, **kwargs):
            raw = original(writer, *args, **kwargs)
            with self.lock:
                counts["attempts"] += 1
                if raw is None:
                    counts["misses"] += 1
                else:
                    counts["bytes"] += len(raw)
            return raw

        return measured

    @contextmanager
    def phase(self, name, sample):
        from beta_engine.domain.matches.rallies import RallyEvent
        from beta_engine.domain.matches.stamina import StaminaTransition
        from beta_engine.domain.matches.timeline import MatchTimelineEventBase
        from beta_engine.experiment_gen2.native_encoding import LocalWriter

        events = {key: Counter(calls=0, same_phase=0, earlier_phase=0, evictions=0)
                  for key in self.recent}
        writers = {key: Counter(attempts=0, misses=0, bytes=0) for key in ("model", "generic")}
        with ExitStack() as stack:
            for cls, method, kind in (
                (RallyEvent, "_event_hash", "rally"),
                (MatchTimelineEventBase, "_event_hash", "timeline"),
                (StaminaTransition, "_transition_hash", "stamina"),
            ):
                stack.enter_context(patch.object(cls, method, self._hash(cls, method, kind, name, events[kind])))
            for method, kind in (("model", "model"), ("__call__", "generic")):
                replacement = self._writer(getattr(LocalWriter, method), writers[kind])
                stack.enter_context(patch.object(LocalWriter, method, replacement))
            yield
        sample["encoding"] = {"capacity_per_kind": self.limit, "hashes": events, "writers": writers}


@contextmanager
def _diagnostics(mode, sample, counts):
    if mode == "alloc":
        tracemalloc.start()
        try:
            yield
            sample["live_peak_bytes"] = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        return
    if mode != "profile":
        yield
        return
    counts.clear()
    started = {}

    def on_gc(phase, info):
        generation = info["generation"]
        if phase == "start":
            started[generation] = time.perf_counter()
        elif generation in started:
            counts[f"gc{generation}"] += 1
            counts["gc_s"] += time.perf_counter() - started.pop(generation)

    def trace(sql):
        counts["sql"] += 1
        counts["selects"] += sql.startswith("SELECT")

    def row(cursor, values):
        counts["rows"] += 1
        for column, value in zip(cursor.description, values):
            if column[0] == "body" and type(value) is bytes:
                counts["packed_bytes"] += len(value)
        return values

    connect = sqlite3.connect

    def counted(*args, **kwargs):
        conn = connect(*args, **kwargs)
        conn.set_trace_callback(trace)
        conn.row_factory = row
        return conn

    profile = cProfile.Profile()
    gc.callbacks.append(on_gc)
    try:
        with patch.object(sqlite3, "connect", counted), profile:
            yield
    finally:
        gc.callbacks.remove(on_gc)
    sample.update(profile=_stats(profile), **counts)


def _identity(rt):
    return {
        "head": [rt.head_id, rt.head_root],
        "components": rt.header["components"],
        "summary": rt.header["summary"],
        "facts": bench.canonical_hash(rt.summary["facts"]),
        "checkpoint": rt.cp_fp,
        "tour": rt.tour_fingerprint,
        "ordinal": rt.state.week.ordinal,
        "ranking": rt.ranking_at(rt.state.week.ordinal).fingerprint,
        "lineage": bench.canonical_hash(rt.ancestors()),
    }


def _io():
    """Linux process I/O. Physical transfers and logical traffic are different."""
    try:
        lines = Path("/proc/self/io").read_text().splitlines()
    except OSError:
        return {}
    fields = {"read_bytes", "write_bytes", "rchar", "wchar"}
    counters = {}
    for line in lines:
        key, _, value = line.partition(":")
        if key in fields:
            counters[key] = int(value)
    return counters


_WATCH = ("runtime", "store", "checkpoint", "tour", "last_event", "match_result",
          "rally_log", "timeline_log", "stamina_log")


def _watch(reader, store):
    """No detail requests. Observe only objects already inside the current window."""
    events = reader.cp.events
    result = next((
        item.result for event in reversed(events)
        for item in (getattr(event, "accepted", ()) or getattr(event, "matches", ()) or ())
        if getattr(item, "result", None) is not None
    ), None)
    if result is None:
        root = getattr(reader.cp, "competition_root", None)
        result = next((item.result for item in reversed(getattr(root, "played_continuations", ()))
                       if getattr(item, "result", None) is not None), None)
    targets = (reader, store, reader.cp, reader.state, events[-1] if events else None,
               result, getattr(result, "rally_log", None), getattr(result, "timeline_log", None),
               getattr(result, "stamina_log", None))
    refs = []
    for index, obj in enumerate(targets):
        try:
            refs.append(None if obj is None else weakref.ref(obj))
        except TypeError:
            if index < 4:
                raise
            refs.append(False)  # Distinguish unsupported weakrefs from absent objects.
    return tuple(refs)


def _live_mask(refs):
    return sum(1 << i for i, ref in enumerate(refs) if callable(ref) and ref() is not None)


def _retention(db, run_id, branch, expected, *, trace=True, release=False):
    """Three identical opens. Never retain readers, stores, events or log payloads."""
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    if tracemalloc.is_tracing() or not gc.isenabled() or gc.get_freeze_count():
        raise ValueError("Use a fresh worker with ordinary GC and no existing trace or frozen heap")
    fields = ("window", "closed", "digests", "rss_open_kib", "rss_closed_kib", "rss_after_gc_kib",
              "frozen_open", "frozen_objects", "collected", "closed_mask", "gc_mask")
    traced = ("traced_start_bytes", "traced_open_bytes", "traced_closed_bytes",
              "traced_after_gc_bytes", "traced_peak_bytes", "tracer_bytes")
    columns = fields + (traced if trace else ())
    buffers = [array("q", [0]) * len(columns) for _ in range(3)]
    row = dict.fromkeys(columns, 0)
    refs = [None] * 3
    identity = {}

    def cycle(row):
        with closing(L5Store(db, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch)) as reader:
                if reader._native_writer is None:
                    raise ValueError("Expected native writer during retention probe")
                if reader.pending or reader.recovery or (reader.head_id, reader.head_root) != expected:
                    raise ValueError("Repeated open drift or recovered draft")
                if (reader.borrows_heap or reader.receipt_ids.rt is not reader
                        or reader.cp_hash.text_of.__self__ is not reader):
                    raise ValueError("Unexpected reader ownership")
                state = {"head": expected, "checkpoint": reader.cp_fp, "tour": reader.tour_fingerprint,
                         "ordinal": reader.state.week.ordinal, "players": len(reader.world.players),
                         "windows": {k: len(v.objs) for k, v in reader.windows.items()},
                         "models": reader._native_writer.models is not None,
                         "verify": reader._native_writer.verify}
                if identity and identity != state:
                    raise ValueError("Repeated open changed the active window or identity")
                identity.update(state)
                row["window"] = len(reader.cp.events)
                row["closed"] = reader.closed["cp.events"].base
                row["digests"] = len(reader._digests)
                row["frozen_open"] = gc.get_freeze_count()
                watched = _watch(reader, store)
                row["rss_open_kib"] = _rss()
                if trace:
                    row["traced_open_bytes"] = tracemalloc.get_traced_memory()[0]
                # Prevent a collection between close and the first weakref test.
                gc.disable()
            if release:
                # Match the existing disposable historical_reader teardown only here.
                reader.cp_hash = reader.receipt_ids = None
        return watched

    gc.collect()
    baseline = _rss()
    if trace:
        tracemalloc.start(1)
    try:
        for i, buf in enumerate(buffers):
            if trace:
                tracemalloc.reset_peak()
                row["traced_start_bytes"] = tracemalloc.get_traced_memory()[0]
            try:
                refs[i] = cycle(row)
                row["closed_mask"] = _live_mask(refs[i])
                if trace:
                    row["traced_closed_bytes"] = tracemalloc.get_traced_memory()[0]
                row["rss_closed_kib"] = _rss()
            finally:
                gc.enable()
            row["collected"] = gc.collect()
            row["gc_mask"] = _live_mask(refs[i])
            row["frozen_objects"] = gc.get_freeze_count()
            if row["frozen_objects"]:
                raise RuntimeError("Owned reader left frozen objects after close")
            if trace:
                row["traced_after_gc_bytes"], row["traced_peak_bytes"] = tracemalloc.get_traced_memory()
                row["tracer_bytes"] = tracemalloc.get_tracemalloc_memory()
            row["rss_after_gc_kib"] = _rss()
            for idx, field in enumerate(columns):
                buf[idx] = row[field]
                row[field] = 0
    finally:
        if trace:
            tracemalloc.stop()
    cycles = [dict(zip(columns, buf, strict=True)) for buf in buffers]
    for row, watched in zip(cycles, refs, strict=True):
        masks = (row.pop("closed_mask"), row.pop("gc_mask"), _live_mask(watched))
        row["lifetime"] = {
            key: ("absent" if ref is None else "unsupported" if ref is False else
                  [bool(mask & (1 << i)) for mask in masks])
            for i, (key, ref) in enumerate(zip(_WATCH, watched, strict=True))
        }
    return {"schema": "lab.retention.v2", "start_kib": baseline, "cycles": cycles,
            "release_links": release, "traced": trace, "state": identity}


def _handoff_point(refs):
    return {"rss_kib": _rss(), "frozen": gc.get_freeze_count(), "alive": {
        key: ("absent" if ref is None else "unsupported" if ref is False else ref() is not None)
        for key, ref in zip(_WATCH, refs, strict=True)
    }}


def _body(value):
    return json.loads(value.body) if hasattr(value, "body") else value


def _fingerprint(value):
    data = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def _add_projection(view, part, season, evidence, contributions):
    position = ("run_id", "branch_id", "saved_head_revision_id", "draft_version",
                "checkpoint_fingerprint", "tour_fingerprint")
    if (part["schema_version"] != "gen2_closed_history.v1" or part["editions"] != season["editions"]
            or any(view[k] != part[k] for k in position)):
        raise ValueError("Mixed Saved position or catalogue drift")
    ids = [row["edition_id"] for row in season["editions"]]
    if (len(set(ids)) != len(ids) or set(ids) != part["edition_evidence"].keys()
            or evidence.keys() & part["edition_evidence"].keys()):
        raise ValueError("Overlapping or missing Edition evidence")
    evidence.update(part["edition_evidence"])
    for player, results in part["contributions"].items():
        contributions.setdefault(player, []).extend(results)


async def _overview(app, view, measure):
    """Compare visible evidence, never export raw responses. Use the same Saved source."""
    details = next((r.endpoint for r in app.routes if r.name == "closed_history"), None)
    deferred = view.get("deferred_history")
    if details is not None and not deferred:
        raise ValueError("Need a Saved input with closed Editions for this experiment")
    if deferred and (details is None or deferred["schema_version"] != "gen2_deferred_history.v2"
                     or deferred["complete"] or not deferred["seasons"]):
        raise ValueError("Invalid deferred catalogue")
    evidence = dict(view["edition_evidence"])
    contributions = {key: list(rows) for key, rows in view["contributions"].items()}
    state = dict(view["state"])
    if deferred:
        omitted = [deferred["receipts"], deferred["earlier_rankings"]]
        first_digest = None
        for index, season in enumerate(deferred["seasons"]):
            with measure(f"season_{index}"):
                data = await details(edition_id=None, season_index=season["season_index"])
            part = _body(data)
            _add_projection(view, part, season, evidence, contributions)
            if index == 0:
                first_digest = _fingerprint(part)
            del data, part
        first = deferred["seasons"][0]
        with measure("repeat_detail"):
            again = await details(edition_id=None, season_index=first["season_index"])
        repeat = _body(again)
        if _fingerprint(repeat) != first_digest:
            raise ValueError("Repeated detail drift")
    else:
        omitted = [len(state.pop("receipts")), max(0, len(state["rankings"]) - 1)]
        state["rankings"] = state["rankings"][-1:]
    for rows in contributions.values():
        rows.sort(key=lambda row: row["source_fingerprint"])
    merged = {**view, "state": state, "edition_evidence": evidence, "contributions": contributions}
    merged.pop("deferred_history", None)
    return {"projection": _fingerprint(merged), "omitted_counts": omitted, "editions": len(evidence),
            "contribution_rows": sum(map(len, contributions.values()))}


async def run(args, db):
    bench.configure_benchmark_runtime()
    from beta_engine.api.gen2_admin import _restore_review, create_gen2_admin_app
    from beta_engine.experiment_gen2 import k27, l5audit
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    source = args.source.resolve(strict=True)
    if any(
        Path(str(source) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError("Close and checkpoint the generated input first")
    digest = _digest(source)
    shutil.copyfile(source, db)
    if _digest(db) != digest:
        raise ValueError("Copy differs")
    with closing(sqlite3.connect(db)) as conn:
        run_id = conn.execute(
            "SELECT value FROM l5_meta WHERE key='run_id'"
        ).fetchone()[0]
        [(branch, head, root)] = conn.execute(
            "SELECT branch_id,head_revision_id,head_root FROM l5_branches"
        )
    samples, identity = (
        {},
        {
            "input": digest,
            "size": source.stat().st_size,
            "run": run_id,
            "branch": branch,
        },
    )
    report = {"mode": args.mode, "samples": samples, "identity": identity}
    handoff = args.mode == "handoff"
    if args.mode in ("overview", "handoff") and (args.replay or getattr(args, "fork", False)):
        raise ValueError(f"{args.mode.capitalize()} requires a separate worker")
    if handoff and (gc.get_freeze_count() or tracemalloc.is_tracing() or not gc.isenabled()):
        raise ValueError("Use a fresh handoff worker")
    release = getattr(args, "release_links", False)
    retention = args.mode in ("retention", "retention-rss")
    if release and not retention:
        raise ValueError("Link release is only available in a disposable retention worker")
    if retention:
        if args.replay or getattr(args, "fork", False):
            raise ValueError("Retention requires a separate worker")
        from beta_engine.experiment_gen2.native_module import native_module

        report["retention"] = _retention(db, run_id, branch, (head, root),
                                         trace=args.mode == "retention", release=release)
        identity["python"] = platform.python_version()
        identity["system"] = platform.platform()
        identity["binary"] = _digest(Path(native_module().__file__))
        identity["freeze"] = os.environ.get("G2_GC_FREEZE", "1") != "0"
        identity["settings"] = {key: os.getenv(key) for key in (
            "SQUASH_GEN2_PROFILE", "SQUASH_GEN2_MAX_READERS", "SQUASH_GEN2_ARCHIVE_READERS",
            "SQUASH_GEN2_MATCH_WORKERS", "PYTHONHASHSEED", "PYTHONMALLOC", "G2_CPP_CANONICAL",
        )}
        if _digest(source) != digest:
            raise ValueError("Source changed")
        return report
    active = None
    counts = Counter()
    encoding = _EncodingProbe() if args.mode == "encoding" else None

    def counters():
        if active is None:
            return Counter()
        return Counter(active.store.counters.as_dict()) + Counter(
            active.store.serial_encoding_stats
        )

    @contextmanager
    def measure(name):
        sample = samples[name] = {"start_kib": _rss()}
        before = counters()
        io_before = _io()
        diagnostics = encoding.phase(name, sample) if encoding else _diagnostics(args.mode, sample, counts)
        with diagnostics:
            cpu, wall = time.process_time(), time.perf_counter()
            yield
            sample.update(
                wall=time.perf_counter() - wall, cpu=time.process_time() - cpu
            )
        io_after = _io()
        sample["process_io"] = {k: io_after[k] - io_before[k] for k in io_before.keys() & io_after.keys()}
        sample.update(
            rss_kib=_rss(),
            peak_kib=peak_rss_kib(),
            counters=counters() - before,
        )

    @asynccontextmanager
    async def opened(name, *, pointer=None):
        nonlocal active
        with measure(name):
            store = L5Store(db, run_id=run_id)
            active = L5Runtime.open(store, run_id, branch, pointer=pointer)
        with closing(store), closing(active):
            if active.pending or active._native_writer is None:
                raise ValueError("Expected clean native runtime")
            yield active
        active = None

    # Start with the actual Admin startup path, including check_store and lifespan.
    with measure("fresh"):
        app = create_gen2_admin_app(db, run_id, branch)
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        active = app.state.gen2
    try:
        if (
            active.pending
            or (active.head_id, active.head_root) != (head, root)
            or active._native_writer is None
        ):
            raise ValueError("Invalid Admin startup")
        inspect = next(
            route.endpoint for route in app.routes if route.name == "inspect"
        )
        with measure("inspect"):
            view = await inspect()
        if hasattr(view, "body"):
            view = json.loads(view.body)
        if not view["saved"] or view["saved_head_revision_id"] != head:
            raise ValueError("Admin projection is not usable")
        if args.mode == "overview":
            identity["visible"] = await _overview(app, view, measure)
            report["deferred"] = "deferred_history" in view
            if report["deferred"]:
                catalog = view["deferred_history"]["seasons"]
                report["season_indices"] = [row["season_index"] for row in catalog]
                report["catalogue_digest"] = _fingerprint(catalog)
            active._check_head()
        else:
            identity["history_on_demand"] = any(r.name == "closed_history" for r in app.routes)
        if args.mode in ("time", "profile", "encoding"):
            writer = active._native_writer
            report["writer_context"] = {
                "models": writer.models is not None, "verify": writer.verify,
                "deferred": "deferred_history" in view, "python": platform.python_version(),
            }
            del writer
        identity["source"] = _identity(active)
        identity["players"] = len(active.world.players)
        identity["events"] = [active.closed["cp.events"].base, len(active.cp.events)]
        if handoff:
            refs = _watch(active, active.store)
            report["admin"] = {"open": _handoff_point(refs)}
    finally:
        await lifespan.__aexit__(None, None, None)
        active = None
    del app, lifespan, inspect, view
    if handoff:
        report["admin"]["closed"] = _handoff_point(refs)
    gc.collect()
    if handoff:
        report["admin"]["after_gc"] = _handoff_point(refs)
        if report["admin"]["after_gc"]["frozen"]:
            raise ValueError("Admin left frozen objects")

    if args.mode == "overview":
        if _digest(source) != digest:
            raise ValueError("Source changed")
        return report
    async with opened("same") as rt:
        if _identity(rt) != identity["source"]:
            raise ValueError("Restart drift")
        if handoff:
            report["admin"]["same_head_open"] = _handoff_point(refs)
            if _digest(source) != digest:
                raise ValueError("Source changed")
            return report
        with measure("checkpoint"):
            identity["audit"] = l5audit.audit_checkpoint(rt.store, run_id, head, root)
        with measure("history"):
            identity["history"] = k27.audit_history(rt)
        if args.replay:
            with measure("replay"):
                replay = l5audit.replay_audit(
                    rt.store, run_id, branch, from_anchor=False
                )
            if replay["head"] != head or replay["revisions"] != len(rt.ancestors()) - 1:
                raise ValueError("Incomplete replay")
            identity["replay"] = replay
        original = rt.ancestors()
        target, bound = original[args.age]
        header = rt.store.read_header(run_id, target, bound)
        identity["target"] = [target, bound]
        with measure("preview"):
            review, version = _restore_review(rt, target)
        with measure("confirm"):
            current, checked = _restore_review(rt, target)
            if (
                current != review
                or version != checked
                or current["review"]["expected_target_root"] != bound
            ):
                raise ValueError("Restore review drift")
        write = rt._clean_branch_write

        @contextmanager
        def timed_write(write=write, **kwargs):
            cpu, wall = time.process_time(), time.perf_counter()
            with write(**kwargs):
                yield
            samples["persistence"] = {
                "wall": time.perf_counter() - wall,
                "cpu": time.process_time() - cpu,
            }

        with patch.object(rt, "_clean_branch_write", timed_write), measure("restore"):
            result = rt.restore(
                target, "recovery-benchmark", expected_data_version=checked
            )
        if (
            rt.ancestors()[1:] != original
            or rt.head_root != result["root"]
            or rt.header["change_summary"]["target_saved_revision_id"] != target
            or any(
                rt.header[key] != header[key]
                for key in (
                    "components",
                    "summary",
                    "checkpoint_fingerprint",
                    "tour_fingerprint",
                )
            )
        ):
            raise ValueError("Restore changed ancestry or target")
        identity["restored"] = _identity(rt)
    del rt, write, timed_write
    gc.collect()
    async with opened("reopen") as rt:
        if _identity(rt) != identity["restored"]:
            raise ValueError("Restore restart drift")
        if getattr(args, "fork", False):
            with measure("fork"):
                fork = rt.fork("perf-child", "perf-fork-head")
            if _identity(rt) != identity["restored"]:
                raise ValueError("Fork changed the source")
    del rt
    if getattr(args, "fork", False):
        gc.collect()
        async with opened("fork_open", pointer="perf-child") as child:
            state = _identity(child)
            parent = identity["restored"]
            if (state["head"] != [fork["revision_id"], fork["root"]]
                    or child.header["steps"] != []
                    or list(child.ancestors()[1]) != parent["head"]
                    or any(state[k] != parent[k] for k in ("checkpoint", "tour", "ranking", "components"))):
                raise ValueError("Fork restart drift")
            identity["fork"] = state
    if _digest(source) != digest:
        raise ValueError("Source changed")
    if "writer_context" in report:
        from beta_engine.experiment_gen2.native_module import native_module

        report["writer_context"]["binary"] = _digest(Path(native_module().__file__))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--age", type=int, default=9)
    modes = ("profile", "encoding", "alloc", "time", "retention", "retention-rss", "overview", "handoff")
    parser.add_argument("--mode", choices=modes, default="time")
    parser.add_argument("--release-links", action="store_true", help="Disposable post-close control")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--fork", action="store_true", help="Fork the restored HEAD and verify the child")
    with tempfile.TemporaryDirectory() as tmp:
        print(
            json.dumps(
                asyncio.run(run(parser.parse_args(), Path(tmp) / "copy.sqlite")),
                sort_keys=True,
            )
        )
