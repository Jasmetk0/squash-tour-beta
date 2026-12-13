"""Measure one isolated, deterministic L5 segment using the frozen #2096 schedule."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
from shutil import copyfileobj
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

from experiment_gen2_season import _Driver


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def emit(operation, **fields):
    print(json.dumps({"op": operation, **fields}, separators=(",", ":")), flush=True)


def state(runtime):
    from beta_engine.experiment_gen2.runtime_l5 import acc_fold

    history = {}
    for key in ("lifecycle.states", "health.states"):
        window = runtime.windows[key]
        history[key] = [window.count, acc_fold(window.acc, window.digests)]
    return dict(head=runtime.head_id, cp=runtime.cp_fp, tour=runtime.tour_fingerprint,
                week=[runtime.cp.week.season_index, runtime.cp.week.week],
                events=runtime.events_total(), receipts=runtime.receipts_total(), history=history)


def ranking_proof(slot):
    """Report actual object sharing without emitting process-specific addresses."""
    bindings = [entry.ranking_authority.ranking_snapshot for entry in slot.authorities]
    return dict(authorities=len(bindings), matches=len(slot.accepted),
                rows=len(bindings[0].rows), row_groups=len({id(item.rows) for item in bindings}),
                calendars=len({id(item.run_calendar) for item in bindings}))


def build_source(args, directory):
    from beta_engine.experiment_gen2.internal import migrate
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_saved_revision_history_api import ApiServer

    # Both database names are internal. No caller path enters a connection URL.
    source = directory / "native.sqlite"
    staged = directory / "migrated.sqlite"
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        ready(server, width=args.width, population=args.population, seasons=3)
        view = inspect(server)
        if not view["saved"] or len(view["players"]) != args.population:
            raise RuntimeError("Unexpected initial native Saved head")
    evidence = migrate(source, staged, run_id="run", branch_id="branch",
                       expected_head=view["saved_head_revision_id"])
    with closing(sqlite3.connect(staged)) as db:
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise RuntimeError("Input checkpoint busy")
    return staged, evidence, view["checkpoint_fingerprint"]


def prepare(args):
    with TemporaryDirectory(prefix="gen2-controlled-") as directory:
        staged, evidence, checkpoint = build_source(args, Path(directory))
        with staged.open("rb") as source, args.database.open("xb") as target:
            copyfileobj(source, target)
    emit("source", migration=evidence, cp=checkpoint)


def pending_sizes(pending):
    return dict(pending_count=len(pending),
                pending_utf8=sum(len(text) if text.isascii() else len(text.encode("utf-8"))
                                 for text in pending.values()),
                pending_text_memory=sum(map(sys.getsizeof, pending.values())))


class Driver(_Driver):
    """Reuse the original entry, draw, match, confirmation and transition logic."""

    def __init__(self, args):
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
        from tests.api.test_calendar_tour_flow import command

        self.command = command
        self.args = args
        cpu = process_time()
        started = perf_counter()
        self.store = L5Store(args.database)
        self.rt = L5Runtime.open(self.store, "run", "branch", semantic=True)
        self.counter = self.store.revision_numbering()
        if self.rt.recovery is not None or len(self.rt.health.players) != args.population:
            raise RuntimeError("Dirty or incompatible benchmark input")
        self.pool = getattr(self.store, "slot_pool", None)
        self.check_mode()
        emit("open", wall=perf_counter() - started, cpu=process_time() - cpu, logical=state(self.rt), root=self.rt.head_root)

    def check_mode(self):
        if bool(self.pool) != bool(int(os.environ["G2_PARALLEL"])):
            raise RuntimeError("Requested worker configuration was not installed")
        if self.pool and self.pool.compact_input != (os.environ["G2_PARALLEL_INPUT"] == "compact"):
            raise RuntimeError("Requested transport mode was not installed")
        if bool(getattr(self.rt, "slot_ranking", False)) != (os.environ["G2_SLOT_RANKING"] == "1"):
            raise RuntimeError("Requested ranking mode was not installed")

    def write(self, record):
        if record.get("op") == "stop":
            raise RuntimeError(record["reason"])

    def inspection(self):
        from beta_engine.application.calendar_tour_service import CalendarTourService

        rt = self.rt
        rt._check_head()
        with rt._step_scope(), rt._patches({}):
            view = CalendarTourService(None)._inspection_from_context(
                rt.mirror.session, "run", "branch", rt._ctx(), rt.state,
                rt.signed, {id(rt.cp): (rt.cp, rt.cp_fp)},
            )
        if view["checkpoint_fingerprint"] != rt.cp_fp or not view["saved"]:
            raise RuntimeError("Inspection did not reproduce the Saved checkpoint")
        return view

    def step(self, action, name, *, edition_id=None, data=None):
        from beta_engine.application.calendar_tour_service import CalendarTourCommand

        rt = self.rt
        request = self.command(rt.tour_view(), action, name=name, edition_id=edition_id, data=data)
        reviewed = CalendarTourCommand.model_validate(request)
        rt.timers.clear()
        started = perf_counter()
        preview = rt.preview(reviewed)[0]
        preview_seconds = perf_counter() - started
        payload = {"command": reviewed.model_dump(mode="json"),
                   "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        started = perf_counter()
        result = rt.execute(payload)
        execute_seconds = perf_counter() - started
        self.timing["preview"] += preview_seconds
        self.timing["execute"] += execute_seconds
        self.timing[action] += preview_seconds + execute_seconds
        self.phases.update(rt.timers)
        self.commands.append([action, name, digest(payload), digest(preview), digest(result),
                              rt.cp_fp, rt.tour_fingerprint])
        if action == "next-slot":
            self.record_slot(rt.cp.events[-1])
        return {"action": action, "name": name, "execute": preview_seconds + execute_seconds}

    def record_slot(self, slot):
        self.rankings.append(ranking_proof(slot))
        if self.args.mode == "profile":
            self.profile_matches.extend(slot.accepted)
        for match in slot.accepted:
            self.matches.append([match.match_id, hashlib.sha256(match.model_dump_json().encode()).hexdigest()])

    def save(self, record):
        self.counter += 1
        # No persistence source changes. Time a bound observer on this one instance only.
        # Count before timing. Retain neither the pending dict nor any of its strings.
        rt = self.rt
        size = pending_sizes(rt.sink.pending)
        written = rt.store.counters.bytes_written
        hook = rt._after_save
        entered = exited = 0.0

        def observe(*args, **kwargs):
            nonlocal entered, exited
            entered = perf_counter()
            result = hook(*args, **kwargs)
            exited = perf_counter()
            return result

        rt._after_save = observe
        try:
            cpu = process_time()
            started = perf_counter()
            rt.save(f"g2-drive-{self.counter:06d}")
            end = perf_counter()
            cpu = process_time() - cpu
        finally:
            del rt._after_save
        wall = end - started
        self.timing["save"] += wall
        through = rt.timers["save"]
        if not started <= entered <= exited <= end or rt.sink.pending:
            raise RuntimeError("Missing Save observation or unflushed pending blobs")
        self.latencies.append(dict(action=record["action"], revision=rt.head_id, wall=wall, cpu=cpu,
                                   through_commit=through, entry_and_gap=entered - started - through,
                                   after_save=exited - entered, tail=end - exited, **size,
                                   stored_bytes=rt.store.counters.bytes_written - written))
        self.saved.append([self.rt.head_id, self.rt.head_root])

    def measure(self, index):
        self.latencies = []
        self.timing, self.phases = Counter(), Counter()
        self.commands, self.matches, self.saved, self.rankings = [], [], [], []
        started, cpu = perf_counter(), process_time()
        inspected = self.inspection()
        self.timing["inspect"] = perf_counter() - started
        if not self.play_week():
            raise RuntimeError("Incomplete simulation week")
        wall, cpu = perf_counter() - started, process_time() - cpu
        if len(self.rt.health.players) != self.args.population:
            raise RuntimeError("Unexpected population change")
        if len({match[0] for match in self.matches}) != len(self.matches):
            raise RuntimeError("Duplicate accepted match")
        path = self.args.database
        disk = sum(file.stat().st_size for file in (path, Path(str(path) + "-wal")) if file.exists())
        emit("week", n=index, logical=state(self.rt), root=self.rt.head_root,
             inspected=inspected["checkpoint_fingerprint"], wall=wall, cpu=cpu,
             times=self.timing, runtime_phases=self.phases, commands=self.commands, matches=self.matches,
             saved=self.saved, rankings=self.rankings, db_wal_bytes=disk, parent_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             save_latencies=self.latencies, pool=store_stats(self.store, self.pool))

    def close(self):
        self.rt.close()
        if self.pool:
            self.pool.close()
        if self.store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise RuntimeError("SQLite checkpoint busy")
        self.store.close()


def profile_week(driver, index):
    """Report parent CPU hotspots separately, outside the timed trial."""
    import cProfile
    import pstats

    driver.profile_matches = []
    profiler = cProfile.Profile(timer=process_time)
    profiler.runcall(driver.measure, index)
    results = []
    for (filename, line, function), values in pstats.Stats(profiler).stats.items():
        _, calls, own, cumulative, _ = values
        module = filename.split("/src/")[-1]
        if module == filename:
            module = Path(filename).name
        results.append(dict(location=f"{module}:{line}:{function}", calls=calls,
                            own=own, cumulative=cumulative))
    results.sort(key=lambda row: row["own"], reverse=True)
    exclusive = results[:20]
    results.sort(key=lambda row: row["cumulative"], reverse=True)
    emit("profile", exclusive=exclusive, cumulative=results[:30], **reply_sizes(driver))


def reply_sizes(driver):
    replies = sum(len(match.model_dump_json().encode()) for match in driver.profile_matches)
    result_bytes = sum(len(match.result.model_dump_json().encode()) for match in driver.profile_matches)
    stats = driver.pool.stats
    wire_bytes = stats["transfer_bytes"] - stats["input_transfer_bytes"]
    return dict(accepted_bytes=replies, result_bytes=result_bytes, worker_reply_bytes=wire_bytes)


def store_stats(store, pool):
    if pool is not None:
        return dict(pool.stats)
    return dict(getattr(store, "serial_encoding_stats", {}))


def replay_history(database):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Store

    started = perf_counter()
    store = L5Store(database)
    try:
        replay = replay_audit(store, "run", "branch", from_anchor=False)
        pool = getattr(store, "slot_pool", None)
        if pool:
            pool.close()
        emit("replay", wall=perf_counter() - started, report=replay, pool=store_stats(store, pool))
    finally:
        store.close()


def segment(args):
    from beta_engine.experiment_gen2 import runtime_l5

    if Path(runtime_l5.__file__).resolve() != Path.cwd() / "src/beta_engine/experiment_gen2/runtime_l5.py":
        raise RuntimeError("Imported the wrong runtime")
    driver = Driver(args)
    try:
        for index in range(args.offset, args.offset + args.weeks):
            if args.mode == "profile":
                profile_week(driver, index)
            else:
                driver.measure(index)
        if not args.weeks:
            started = perf_counter()
            driver.inspection()
            emit("restart_inspect", wall=perf_counter() - started)
    finally:
        driver.close()

    if not args.weeks:
        replay_history(args.database)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    emit("closed", parent_cpu=process_time(), child_cpu=children.ru_utime + children.ru_stime,
         parent_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, db_bytes=args.database.stat().st_size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "segment", "profile"))
    parser.add_argument("database", type=Path)
    for name in ("population", "width", "editions", "size", "offset", "weeks"):
        parser.add_argument("--" + name, type=int, required=True)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args)
    else:
        segment(args)


if __name__ == "__main__":
    main()
