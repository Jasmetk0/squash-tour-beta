"""One fresh worker per offline generated snapshot. No production saves."""

import argparse
import asyncio
import cProfile
import gc
import hashlib
import json
import platform
import pstats
import re
import shutil
import sqlite3
import tempfile
import time
import tracemalloc
from collections import Counter
from contextlib import (
    ExitStack,
    asynccontextmanager,
    closing,
    contextmanager,
    nullcontext,
)
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rss():
    return current_rss_kib()


def _stats(profile, *, extra_names=()):
    rows = pstats.Stats(profile).stats
    selected = sorted(rows, key=lambda key: -rows[key][2])[:15]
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
        "_simulate_hidden_control_rally",
        "_simulate_slot_match",
        "_exec_and_save",
        "_apply_slot",
        "_build",
        "_awards",
        "checked_champions",
        "championship_reference",
        "decode_event",
        "read_all",
        "_fact_texts",
        "_group_texts",
        "_own_memos",
        "compress",
        "put_blob",
        "put_blob_bytes",
        "flush",
        "save",
    }

    names.update(extra_names)

    def label(path, line, name):
        name = re.sub(r" at 0x[0-9a-fA-F]+>", ">", name)
        return f"{Path(path).name}:{line}:{name}"

    return {
        label(path, line, name): [calls, round(own, 6), round(total, 6)]
        for (path, line, name), (_, calls, own, total, _) in rows.items()
        if name in names or (path, line, name) in selected
    }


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


def _check_fork(child, fork, parent):
    state = _identity(child)
    lineage = child.ancestors()
    if (state["head"] != [fork["revision_id"], fork["root"]]
            or child.header["steps"] != []
            or child.pointer_id != fork["pointer"]
            or len(lineage) < 2 or tuple(lineage[1]) != tuple(parent["head"])
            or bench.canonical_hash(lineage[1:]) != parent["lineage"]
            or any(state[k] != parent[k] for k in ("checkpoint", "tour", "ranking", "components"))):
        raise ValueError("Fork restart drift")
    return state


def _cold_branches(db, identity, pointer):
    """Cold semantic reads and checkpoint audits, one fresh process per pointer."""
    from tools.bench_gen2_portable_archive import _cold_open_subprocess

    results = {}
    for key, branch in (("restored", identity["branch"]), ("fork", pointer)):
        probe = _cold_open_subprocess(db, identity["run"], branch)
        if [probe["head"], probe["head_root"]] != identity[key]["head"]:
            raise ValueError(f"Cold {key} read differs from its verified Saved head")
        results[key] = probe
    return results


@contextmanager
def _restore_phases(rt, measure):
    """Time the disposable reader and adoption separately, leaving child runtimes untouched."""
    order = ("verify_ancestor", "adopt", "adopt_checkpoint")
    seen = []

    def timed(name, call):
        def invoke(*args, **kwargs):
            seen.append(name)
            with measure(name):
                return call(*args, **kwargs)

        return invoke

    with ExitStack() as stack:
        methods = ("_verify_ancestor", "_load_head", "_decode_cp")
        for name, method in zip(order, methods, strict=True):
            wrapper = timed(name, getattr(rt, method))
            stack.enter_context(patch.object(rt, method, wrapper))
        yield
    if tuple(seen) != order:
        raise RuntimeError(f"Unexpected Restore phases {seen}")


async def run(args, db):
    bench.configure_benchmark_runtime()
    from beta_engine.api.gen2_admin import _restore_review, create_gen2_admin_app
    from beta_engine.experiment_gen2 import k27, l5audit
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    fork_requested = getattr(args, "fork", False)
    cold_branches = getattr(args, "cold_branches", False)
    if cold_branches and not fork_requested:
        raise ValueError("Cold branch comparison requires --fork")
    open_only = getattr(args, "open_only", False)
    phases = getattr(args, "restore_phases", False)
    if phases and (open_only or args.mode != "time"):
        raise ValueError("Restore phases require a time-only run including Restore")
    if open_only and (args.replay or fork_requested):
        raise ValueError("Open-only measurements cannot include Replay or Fork")
    managed = getattr(args, "managed_fork", False)
    if managed:
        if open_only or args.replay or fork_requested or phases or args.mode != "time":
            raise ValueError("Managed Fork requires a separate time-only run")
        if args.age < 0:
            raise ValueError("Managed Fork requires a nonnegative distance")
    elif args.age < 1:
        raise ValueError("Restore requires a positive ancestor distance")
    source = args.source.resolve(strict=True)
    if any(
        sidecar.exists() or sidecar.is_symlink()
        for sidecar in (Path(str(source) + suffix) for suffix in ("-wal", "-shm", "-journal"))
    ):
        raise ValueError("Close and checkpoint the generated input first")
    digest = _digest(source)
    with source.open("rb") as src, db.open("xb") as dst:
        shutil.copyfileobj(src, dst)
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
    active = None
    counts = Counter()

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
        with _diagnostics(args.mode, sample, counts):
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
        with ExitStack() as stack:
            with measure(name):
                store = stack.enter_context(closing(L5Store(db, run_id=run_id)))
                reader = L5Runtime.open(store, run_id, branch, pointer=pointer)
                active = stack.enter_context(closing(reader))
            if active.pending or active.recovery or active._native_writer is None:
                raise ValueError("Expected clean native runtime")
            yield active
        active = None

    # Start with the actual Admin startup path, including check_store and lifespan.
    if getattr(args, "cold_file_cache", False):
        from tools.gen2_perf_lab.file_cache import cold_copy

        report["file_cache"] = cold_copy(db)
    with measure("fresh"):
        app = create_gen2_admin_app(db, run_id, branch)
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        active = app.state.gen2
    try:
        if (
            active.pending or active.recovery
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
        from beta_engine.experiment_gen2.native_module import native_module

        report["writer_context"] = {
            "models": active._native_writer.models is not None, "verify": active._native_writer.verify,
            "python": platform.python_version(), "binary": _digest(Path(native_module().__file__)),
        }
        identity["source"] = _identity(active)
        identity["players"] = len(active.world.players)
        identity["events"] = [active.closed["cp.events"].base, len(active.cp.events)]
        if managed:
            from tools.gen2_perf_lab import fork_review

            identity["managed"] = fork_review.execute(active, args.age, measure)
            if _identity(active) != identity["source"]:
                raise ValueError("Managed Fork changed the source")
    finally:
        await lifespan.__aexit__(None, None, None)
        active = None
    del app, lifespan, inspect, view
    gc.collect()

    if managed:
        evidence = identity["managed"]
        async with opened("fork_open", pointer=evidence["receipt"]["branch_id"]) as child:
            fork_review.check_child(child, evidence)
            identity["fork"] = _identity(child)
    if open_only or managed:
        if _digest(source) != digest:
            raise ValueError("Source changed")
        return report
    async with opened("same") as rt:
        if _identity(rt) != identity["source"]:
            raise ValueError("Restart drift")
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
        if args.age >= len(original):
            raise ValueError("Requested Restore predates the root")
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

        with (
            patch.object(rt, "_clean_branch_write", timed_write),
            _restore_phases(rt, measure) if phases else nullcontext(),
            measure("restore"),
        ):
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
        if fork_requested:
            with measure("fork"):
                fork = rt.fork("perf-child", "perf-fork-head")
            if _identity(rt) != identity["restored"]:
                raise ValueError("Fork changed the source")
    del rt
    if fork_requested:
        gc.collect()
        async with opened("fork_open", pointer="perf-child") as child:
            identity["fork"] = _check_fork(child, fork, identity["restored"])
        if cold_branches:
            del child
            gc.collect()
            report["cold_branches"] = _cold_branches(db, identity, fork["pointer"])
    if _digest(source) != digest:
        raise ValueError("Source changed")
    return report


def _worker(args):
    """Keep only a new private copy when another offline benchmark needs it."""
    if args.keep is not None:
        args.keep.mkdir(mode=0o700, exist_ok=False)
    with nullcontext(args.keep) if args.keep is not None else tempfile.TemporaryDirectory() as directory:
        return asyncio.run(run(args, Path(directory).resolve() / "copy.sqlite"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--age", type=int, default=9)
    parser.add_argument("--mode", choices=("profile", "alloc", "time"), default="time")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument(
        "--restore-phases", action="store_true",
        help="Time ancestor verification and post-commit adoption inside Restore, including its checkpoint",
    )
    parser.add_argument("--keep", type=Path, help="Keep copy.sqlite under this NEW private directory")
    parser.add_argument("--fork", action="store_true", help="Fork the restored HEAD and verify the child")
    parser.add_argument(
        "--managed-fork", action="store_true",
        help="Direct reviewed Tour Fork without Restore. Use --age 0 for HEAD",
    )
    parser.add_argument(
        "--cold-branches", action="store_true",
        help="After --fork, reopen and audit both pointers in separate interpreters",
    )
    parser.add_argument("--open-only", action="store_true", help="Only fresh Admin startup and initial inspection")
    parser.add_argument(
        "--cold-file-cache", action="store_true",
        help="Linux only. Require zero resident pages on the private copy before Admin opens it",
    )
    print(json.dumps(_worker(parser.parse_args()), sort_keys=True))
