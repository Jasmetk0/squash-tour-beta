"""Play a long FAX career and record how every season costs.

    python tools/measure_gen2_long_career.py play  CAREER.sqlite --seasons 10 --planned 25 --output OUT
    python tools/measure_gen2_long_career.py check OUT/s05.sqlite --restore REVISION --output OUT/check-s05.json

``play`` creates the career, or continues an existing one, with the
``fax_v03_full_season`` benchmark in one child process. It writes one JSON file
for each finished season: wall and CPU time by kind of command, main process and
process tree memory, database size, highest WAL size, rows and bytes of every
table, and Saved revisions. ``--snapshots 3,5,10`` keeps a copy of the database
at the end of those seasons.

``check`` opens such a copy in new processes: cold reopen with the checkpoint
audit, Restore of the revision before the last Finals on a further copy, and a
continuation of the restored career by one week. It never writes to the copy
it was given.

Switches are the ``COMBINATION`` of ``measure_gen2_integration``, new careers use
the v2 Entry result unless ``--entry-result v1`` is given. ``--plain`` leaves
every switch off, ``--setting NAME=VALUE`` sets any further environment variable
of the measured process and is recorded with the results. A tree over 8 GiB is
stopped. Only aggregates are written, never career contents. Linux only.
"""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import measure_gen2_integration as integration  # noqa: E402

WEEKS = 61


def status_mib(key):
    text = Path("/proc/self/status").read_text()
    return next(int(line.split()[1]) >> 10 for line in text.splitlines() if line.startswith(key + ":"))


def engine_helpers():
    """Python children of this process that calculate, without the resource tracker of multiprocessing."""
    own, count = os.getpid(), 0
    for path in Path("/proc").glob("[0-9]*"):
        try:
            if int((path / "stat").read_text().rsplit(")", 1)[1].split()[1]) == own:
                count += b"spawn_main" in (path / "cmdline").read_bytes()
        except (OSError, ValueError):  # ended meanwhile
            continue
    return count


def table_sizes(db):
    """Rows and stored bytes of every table, indexes included, from the page map."""
    with closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True)) as con:
        owner = dict(con.execute("SELECT name, tbl_name FROM sqlite_master"))
        sizes = {}
        try:
            pages = con.execute("SELECT name, SUM(pgsize) FROM dbstat WHERE aggregate = TRUE GROUP BY name").fetchall()
        except sqlite3.OperationalError:  # SQLite without the dbstat table
            pages = []
        for name, size in pages:
            table = owner.get(name, name)
            sizes[table] = sizes.get(table, 0) + size
        tables = [name for name, table in owner.items() if name == table and not name.startswith("sqlite_")]
        return {name: {"rows": con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0],
                       "bytes": sizes.get(name)} for name in sorted(tables)}


def backup(source, target):
    """An independent, checkpointed copy taken while the owner is between two commands."""
    with closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
    shutil.copyfile(source.with_suffix(".meta.json"), target.with_suffix(".meta.json"))


class Season:
    """Costs of the running season, kept on disk so that a stopped measurement can go on."""

    kept = ("wall_s", "cpu_s", "phases", "commands", "tree_peak", "helpers", "wal_peak", "before_finals", "processes")

    def __init__(self, db, path):
        self.path, self.complete = path, True
        self.wal, self.start, self.phases, self.commands = db.with_name(db.name + "-wal"), None, {}, 0
        self.tree_peak = self.wal_peak = self.helpers = 0
        self.before_finals, self.wall_s, self.cpu_s, self.processes = None, 0.0, 0.0, 1

    def begin(self, complete=True):
        self.start, self.complete = (time.perf_counter(), time.process_time()), complete
        self.phases, self.commands, self.tree_peak, self.wal_peak, self.helpers = {}, 0, 0, 0, 0
        self.wall_s, self.cpu_s, self.processes = 0.0, 0.0, 1

    def resume(self, head):
        """Take over what an earlier process recorded up to exactly this Saved revision."""
        row = json.loads(self.path.read_text()) if self.path.exists() else {}
        if row.get("head") != head:
            self.complete = False
            return
        for name in self.kept:
            setattr(self, name, row[name])
        self.complete, self.processes = row["complete"], self.processes + 1

    def keep(self, head):
        now = (time.perf_counter(), time.process_time())
        self.wall_s, self.cpu_s = self.wall_s + now[0] - self.start[0], self.cpu_s + now[1] - self.start[1]
        self.start = now
        partial = self.path.with_suffix(".partial")
        integration._write(partial, {"head": head, "complete": self.complete,
                                     **{name: getattr(self, name) for name in self.kept}})
        partial.replace(self.path)

    def sample(self):
        while True:
            self.tree_peak = max(self.tree_peak, integration.tree_rss_mib(os.getpid()))
            self.helpers = max(self.helpers, engine_helpers())
            if self.wal.exists():
                self.wal_peak = max(self.wal_peak, self.wal.stat().st_size)
            time.sleep(0.5)


def save_draft(db):
    """Save the command that an interrupted measurement had executed, under the revision it was meant for."""
    store, run_id, branch_id = integration._open(db, False)
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(store), closing(L5Runtime.open(store, run_id, branch_id)) as rt:
        if rt.pending:
            rt.save(f"rev-{int(rt.head_id.split('-')[-1]) + 1:06d}")
            print("RESUMED with the command after the last Saved revision", rt.head_id, flush=True)


def play_child(db, output, target, planned, snapshots, entry_format):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    db, output, step = Path(db), Path(output), bench._exec_and_save
    season = Season(db, output / "running.json")
    wanted = {int(value) for value in snapshots.split(",") if value}
    if db.exists():
        save_draft(db)
    threading.Thread(target=season.sample, daemon=True).start()
    season.begin()
    known = []

    def measured(rt, action, command_id, **kwargs):
        ordinal, timers, source = rt.cp.week.ordinal, kwargs["timers"], rt.head_id
        if not known:  # the first command of this process
            known.append(source)
            if rt.header["sequence"]:
                season.resume(source)
        before = {key: timers.get(key, 0.0) for key in ("preview_s", "execute_s", "save_s")}
        wall, cpu = time.perf_counter(), time.process_time()
        result = step(rt, action, command_id, **kwargs)
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        stage = (result.get("entry") or {}).get("stage") if action == "resolve-live-entry" else None
        row = season.phases.setdefault(action + (f"/{stage}" if stage else ""), {"n": 0})
        row["n"] += 1
        for key, spent in (("wall_s", wall), ("cpu_s", cpu), ("longest_s", None),
                           *((key, timers.get(key, 0.0) - start) for key, start in before.items())):
            row[key] = max(row.get(key, 0.0), wall) if spent is None else row.get(key, 0.0) + spent
        season.commands += 1
        if stage == "finals-admission":
            season.before_finals = source
        if action in ("transition", "season-transition"):
            print("WEEK", rt.cp.week.ordinal, "rss", status_mib("VmRSS"), "cpu", round(time.process_time(), 1),
                  flush=True)
        season.keep(rt.head_id)
        index = ordinal // WEEKS
        if rt.cp.week.ordinal // WEEKS != index:
            finish(rt, index)
        return result

    def finish(rt, index):
        wall, cpu = season.wall_s, season.cpu_s
        integration._write(output / f"season-{index:02d}.json", {
            "season": index, "complete": season.complete, "processes": season.processes, "wall_s": wall, "cpu_s": cpu,
            "commands": season.commands, "phases": season.phases, "head": [rt.head_id, rt.head_root],
            "before_finals": season.before_finals, "main_rss_mib": status_mib("VmRSS"),
            "main_peak_mib_since_start": status_mib("VmHWM"), "tree_peak_mib": season.tree_peak,
            "helpers_peak": season.helpers,
            "wal_peak_bytes": season.wal_peak, "db_bytes": db.stat().st_size, "tables": table_sizes(db),
            "sha": os.environ["LONG_CAREER_SHA"], "pid": os.getpid(),
        })
        print("SEASON", index, "wall", round(wall, 1), "cpu", round(cpu, 1), "tree", season.tree_peak,
              "db", db.stat().st_size >> 20, flush=True)
        if index in wanted:
            backup(db, output / f"s{index:02d}.sqlite")
        season.begin()

    bench._exec_and_save = measured
    options = {"entry_result_format": entry_format} if entry_format else {}
    report = bench.run_benchmark(players=integration.PLAYERS, seed=integration.SEED, planned_seasons=planned,
                                 target_ordinal=target, db_path=db, verbose=False, verify_reopen_restore=False, **options)
    writer = report["serialization"]
    if not writer.get("calls") or writer.get("fallback", 0):
        raise RuntimeError("The compiled writer was not used for every value")
    integration._write(output / f"report-{target}.json", {
        "sporting_counts": report["sporting_counts"], "totals": report["totals"], "sqlite": report["sqlite"],
        "integrity": report["integrity"], "saved_state_digest": report["saved_state_digest"],
        "finals": len(report["finals_reservations"]) if "finals_reservations" in report else 1,
    })


def continue_child(out, db):
    """Play the restored career on until its next week, after a new open."""
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.experiment_gen2 import native_entry_portfolio

    store, run_id, branch_id = integration._open(db, False)
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(store):
        start = time.perf_counter()
        with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
            opened, first, commands, timers = time.perf_counter() - start, None, 0, {}
            week = rt.cp.week.ordinal
            while rt.cp.week.ordinal == week and commands < 40:
                commands, begin = commands + 1, time.perf_counter()
                due, slot = native_entry_portfolio.pending(rt), slot_inspection(rt.state, rt.cp)
                done = [row for row in rt.state.editions if row.draw is not None
                        and row.edition.week == rt.state.week and not row.result_confirmed]
                if due:
                    call = ("resolve-live-entry", due["command_id"], {"data": due["data"]})
                elif slot and slot.get("remaining"):
                    call = ("next-slot", f"measured-slot-{commands}", {})
                elif done:
                    call = ("confirm-result", f"measured-confirm-{commands}", {"edition_id": done[0].edition.edition_id})
                else:
                    call = ("transition", f"measured-transition-{commands}", {})
                bench._exec_and_save(rt, call[0], call[1], save_id=f"rev-measured-{commands}", timers=timers, **call[2])
                first = first or time.perf_counter() - begin
            if rt.cp.week.ordinal == week:
                raise RuntimeError("The restored career did not reach its next week")
            integration._write(out, {"reopen_after_restore_s": opened, "first_command_s": first, "commands": commands,
                                     "week": [week, rt.cp.week.ordinal], "main_peak_mib": integration._own_peak_mib()})


def _child(name, *args, options, wal=None):
    return integration.run_child(ROOT, switches(options), (Path(__file__).resolve(), "child", name, *args), wal=wal,
                                 settings=dict(options.setting))


def switches(options):
    extra = ("SQUASH_GEN2_DENSE_ARCHIVE",) if options.dense else ()
    return extra if options.plain else (*integration.COMBINATION, *extra)


def setting(text):
    name, separator, value = text.partition("=")
    if not separator or not name.startswith(("SQUASH_GEN2_", "BETA_ENGINE_", "G2_")):
        raise argparse.ArgumentTypeError("expected NAME=VALUE of an engine setting")
    return name, value


def check(options):
    source = options.career.resolve()
    rows = {"switches": switches(options), "settings": dict(options.setting)}
    with tempfile.TemporaryDirectory(prefix="gen2-long-", dir=source.parent) as folder:
        partial, copy = Path(folder) / "phase.json", Path(folder) / "copy.sqlite"
        shutil.copyfile(source, copy)
        shutil.copyfile(source.with_suffix(".meta.json"), copy.with_suffix(".meta.json"))

        def phase(name, *args):
            print("START", name, flush=True)
            sampled = _child(name, partial, *args, options=options)
            rows[name] = {**json.loads(partial.read_text()), **{f"process_{k}": v for k, v in sampled.items()}}
            integration._write(options.output, rows)

        phase("reopen", copy)
        if options.restore is None:
            return
        phase("restore", copy, options.restore)
        phase("continue", copy)


def main():
    if sys.argv[1:2] == ["child"]:
        name, *args = sys.argv[2:]
        if name == "play":
            db, output, target, planned, snapshots, entry_format = args
            play_child(db, output, int(target), int(planned), snapshots, entry_format or None)
        elif name == "reopen":
            integration.reopen(args[0], args[1], False)
        elif name == "restore":
            integration.restore(args[0], args[1], False, args[2])
        else:
            continue_child(*args)
        return
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("play", "check"))
    parser.add_argument("career", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seasons", type=int, default=10, help="Finish this many complete sporting seasons.")
    parser.add_argument("--planned", type=int, default=25, help="Seasons owned by the calendar of a new career.")
    parser.add_argument("--snapshots", default="", help="Comma-separated seasons whose end is copied to --output.")
    parser.add_argument("--entry-result", choices=("v1", "v2"), default="v2")
    parser.add_argument("--dense", action="store_true", help="Add SQUASH_GEN2_DENSE_ARCHIVE to the switches.")
    parser.add_argument("--plain", action="store_true", help="Leave every switch of the combination off.")
    parser.add_argument("--setting", action="append", type=setting, default=[], metavar="NAME=VALUE")
    parser.add_argument("--restore", help="Revision to restore in check mode, see before_finals. "
                                          "Without it only the first open and the audit are measured.")
    options = parser.parse_args()
    options.output = options.output.resolve()
    if options.mode == "check":
        check(options)
        return
    if not 1 <= options.seasons <= options.planned:
        parser.error("--seasons must be within --planned")
    options.output.mkdir(exist_ok=True)
    os.environ["LONG_CAREER_SHA"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    db = options.career.resolve()
    # Season N ends with the transition into the first week of season N + 1.
    target = WEEKS * (options.seasons + 1)
    sampled = _child("play", db, options.output, target, options.planned, options.snapshots,
                     integration.V2 if options.entry_result == "v2" else "", options=options,
                     wal=db.with_name(db.name + "-wal"))
    integration._write(options.output / f"process-{target}.json", {
        **sampled, "switches": switches(options), "settings": dict(options.setting)})


if __name__ == "__main__":
    main()
