"""Play a long FAX career and record how every season costs.

    python tools/measure_gen2_long_career.py play    CAREER.sqlite --seasons 25 --planned 25 --output OUT
    python tools/measure_gen2_long_career.py check   CAREER.sqlite --season OUT/season-20.json --output OUT/check-20.json
    python tools/measure_gen2_long_career.py compare RESULTS --plan PLAN.json --baseline HEADS.json

``play`` creates the career, or continues an existing one, with the
``fax_v03_full_season`` benchmark in one child process. It writes one JSON file
for each finished season: wall and CPU time by kind of command, main process and
process tree memory, database and WAL size, rows and bytes of every table, free
disk, Saved head, a digest of every weekly ranking and the player population.
``--play-minutes`` ends the career after the last season that fits, and a
season that would not fit on the disk (with ``--copies`` further copies of the
database) is not started. Either way everything recorded so far stays valid, but
the career is incomplete and the exit code is 3.

A complete tie in a Finals group is never decided here. The career stops, and
``stopped.json`` says that the Admin has to decide. ``--snapshots 3,5,10`` keeps
a copy of the database at the end of those seasons.

``check`` works on a copy. One new process opens the career, audits its
checkpoint, restores the revision before the Finals of the given season and
opens it again. A further process opens the restored career and plays it to the
end of that season, where every weekly ranking must equal the original one.

``compare`` reads the folders ``gen2-long-NAME-*`` of every career in the plan, so
the uploads during a career are enough when the last one is missing. It requires
equal heads and rankings of all common seasons, and equal heads with an earlier
measurement. Its result is COMPLETE (exit code 0) only when every career reached
its planned season and every planned check passed, DIFFERENT (1) after any
difference, otherwise INCOMPLETE (3) with the seasons that are verified.

Switches are the ``PROFILE`` of ``measure_gen2_integration``; ``--plain`` leaves
every switch off. New careers use the v2 Entry result unless ``--entry-result v1``
is given. A tree over 8 GiB is stopped. Only aggregates are written, never career
contents. Linux only.
"""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import measure_gen2_integration as integration  # noqa: E402

WEEKS = 61
INCOMPLETE = 3
GROUP_TIE = "group_tie_resolution_required:"
CHECK_STEPS = ("cold_open", "audit", "restore", "open_after_restore_same_process")


def status_mib(key):
    text = Path("/proc/self/status").read_text()
    return next(int(line.split()[1]) >> 10 for line in text.splitlines() if line.startswith(key + ":"))


def engine_helpers():
    """CPU seconds of every Python child that calculates, without the resource tracker of multiprocessing."""
    own, tick, rows = os.getpid(), os.sysconf("SC_CLK_TCK"), {}
    for path in Path("/proc").glob("[0-9]*"):
        try:
            fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[1]) == own and b"spawn_main" in (path / "cmdline").read_bytes():
                rows[int(path.name)] = (int(fields[11]) + int(fields[12])) / tick
        except (OSError, ValueError):  # ended meanwhile
            continue
    return rows


def ranking_digest(snapshot):
    """The sporting content of one weekly ranking, without fingerprints of the Saved lineage."""
    rows = [[row.player_id, row.points, [[result.edition_id, result.points] for result in row.counted_results]]
            for row in snapshot.rows]
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def latest_ranking(rt):
    snapshot = rt.state.rankings[-1]
    return str(rt.clock.ordinal(snapshot.week.season_index, snapshot.week.week)), ranking_digest(snapshot)


def population(rt):
    """Who plays at the end of a season. Diagnostic only, nothing in the engine reads it."""
    ordinal = rt.cp.week.ordinal
    players = rt.lifecycle[ordinal].players
    active = [player for player in players if player.status == "active"]
    turned = [player for player in players if getattr(player, "tour_entry_week", None) is not None]
    ranking = rt.state.rankings[-1].rows
    ages = {player.player_id: player.age for player in players}

    def mean(values):
        values = list(values)
        return round(sum(values) / len(values), 2) if values else None

    return {
        "known": len(players), "active": len(active), "retired": len(players) - len(active),
        "professionals": sum(player.status == "active" for player in turned),
        "turned_pro_this_season": sum(player.tour_entry_week.ordinal > ordinal - WEEKS for player in turned),
        "ages": {f"{low}-{low + 4}": count for low, count in
                 sorted(Counter(player.age // 5 * 5 for player in active).items())},
        "mean_age": mean(player.age for player in active),
        "mean_age_professionals": mean(player.age for player in turned if player.status == "active"),
        "mean_age_top_100": mean(ages[row.player_id] for row in ranking[:100]),
        "ranked": len(ranking), "ranked_with_points": sum(row.points > 0 for row in ranking),
    }


def new_activity():
    """What was really played in a season. The players are only counted in the results."""
    return {"draws": 0, "not_drawn_for_few_entries": 0, "draws_with_byes": 0, "places": 0, "byes": 0,
            "matches": 0, "players": []}


def count_draw(activity, result):
    activity["not_drawn_for_few_entries"] += (result.get("entry") or {}).get("outcome") == "insufficient_applications"
    draw = result.get("draw") or {}
    if draw.get("main"):
        slots = [slot for part in (draw["qualification"], *draw["qualification_sections"], draw["main"]) if part
                 for slot in part["slots"]]
        byes = sum(slot["entrant_kind"] == "bye" for slot in slots)
        activity["draws"] += 1
        activity["places"] += len(slots)
        activity["byes"] += byes
        activity["draws_with_byes"] += byes > 0


def count_matches(activity, due, result):
    """Matches of one slot that were really played, without walkovers."""
    played = set(result["match_ids"]) - set(result["impact"].get("walkover_match_ids", ()))
    rows = [row for row in due["matches"] if not row["completed"] and row["match_id"] in played]
    activity["matches"] += len(rows)
    activity["players"] = sorted({*activity["players"], *(row[key] for row in rows for key in ("player_a_id", "player_b_id"))})


def open_group_ties(rt):
    """Complete ties that only the Admin may decide, as Edition, group and number of tied players."""
    from beta_engine.domain.tournaments.calendar_global_slots import is_group_edition
    from beta_engine.domain.tournaments.calendar_groups import group_progress

    history = getattr(rt.cp, "history_global_slots", getattr(rt.cp, "events", ()))
    cases = [(authority.edition.edition_id, group_progress(authority, history)["tie_case"])
             for authority in rt.state.editions if is_group_edition(authority) and authority.draw]
    return [{"edition_id": edition, "group": case["group_index"], "reason": case["reason"],
             "tied_players": len(case["player_ids"])}
            for edition, case in cases if case]


class Stopped(Exception):
    """The career ends here on purpose, on a Saved revision."""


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

    kept = ("wall_s", "cpu_s", "phases", "commands", "tree_peak", "helpers", "helpers_cpu_s", "wal_peak",
            "before_finals", "processes", "rankings", "activity")

    def __init__(self, db, path):
        self.path, self.complete = path, True
        self.wal, self.start, self.phases, self.commands = db.with_name(db.name + "-wal"), None, {}, 0
        self.tree_peak = self.wal_peak = self.helpers = 0
        self.helpers_cpu_s, self.seen, self.rankings, self.activity = 0.0, {}, {}, new_activity()
        self.before_finals, self.wall_s, self.cpu_s, self.processes = None, 0.0, 0.0, 1

    def begin(self, complete=True):
        self.start, self.complete = (time.perf_counter(), time.process_time()), complete
        self.phases, self.commands, self.tree_peak, self.wal_peak, self.helpers = {}, 0, 0, 0, 0
        self.helpers_cpu_s, self.rankings, self.activity = 0.0, {}, new_activity()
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
            running = engine_helpers()
            self.helpers = max(self.helpers, len(running))
            self.helpers_cpu_s += sum(spent - self.seen.get(pid, 0.0) for pid, spent in running.items())
            self.seen = running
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


def play_child(db, output, target, planned, options):
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    db, output, step, started = Path(db), Path(output), bench._exec_and_save, time.monotonic()
    season = Season(db, output / "running.json")
    wanted = {int(value) for value in options["snapshots"].split(",") if value}
    if db.exists():
        save_draft(db)
    threading.Thread(target=season.sample, daemon=True).start()
    season.begin()
    sizes = []

    def measured(rt, action, command_id, **kwargs):
        ordinal, timers, source = rt.cp.week.ordinal, kwargs["timers"], rt.head_id
        due = slot_inspection(rt.state, rt.cp) if action == "next-slot" else None
        if due and any(blocker.startswith(GROUP_TIE) for blocker in due["blockers"]):
            stop(rt, "admin_decision_required", group_ties=open_group_ties(rt))  # any other failure stays a failure
        if not sizes:  # the first command of this process
            sizes.append(db.stat().st_size)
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
        count_draw(season.activity, result)
        if due:
            count_matches(season.activity, due, result)
        if stage == "finals-admission":
            season.before_finals = source
        if action in ("transition", "season-transition"):
            season.rankings.update([latest_ranking(rt)])
            print("WEEK", rt.cp.week.ordinal, "rss", status_mib("VmRSS"), "cpu", round(time.process_time(), 1),
                  flush=True)
        season.keep(rt.head_id)
        index = ordinal // WEEKS
        if rt.cp.week.ordinal // WEEKS != index:
            finish(rt, index)
        return result

    def stop(rt, reason, **details):
        integration._write(output / "stopped.json", {
            "reason": reason, "head": [rt.head_id, rt.head_root], "season": rt.cp.week.ordinal // WEEKS,
            "week": rt.cp.week.ordinal % WEEKS + 1, **details})
        raise Stopped(reason)

    def finish(rt, index):
        wall, cpu, size = season.wall_s, season.cpu_s, db.stat().st_size
        writer = rt.store.serial_encoding_stats
        if not writer.get("calls") or writer.get("fallback", 0):
            raise RuntimeError("The compiled writer was not used for every value")
        integration._write(output / f"season-{index:02d}.json", {
            "season": index, "complete": season.complete, "processes": season.processes, "wall_s": wall, "cpu_s": cpu,
            "commands": season.commands, "phases": season.phases, "head": [rt.head_id, rt.head_root],
            "before_finals": season.before_finals, "main_rss_mib": status_mib("VmRSS"),
            "main_peak_mib_since_start": status_mib("VmHWM"), "tree_peak_mib": season.tree_peak,
            "helpers_peak": season.helpers,
            "helpers_cpu_s": season.helpers_cpu_s, "wal_peak_bytes": season.wal_peak, "db_bytes": size,
            "tables": table_sizes(db), "free_disk_bytes": shutil.disk_usage(db.parent).free,
            "saved_counts": dict(zip(("editions_drawn", "editions_confirmed", "matches"), bench._saved_counts(rt))),
            "activity": {**season.activity, "players": len(season.activity["players"])}, "rankings": season.rankings, "population": population(rt),
            "sha": os.environ["LONG_CAREER_SHA"], "pid": os.getpid(),
        })
        print("SEASON", index, "wall", round(wall, 1), "cpu", round(cpu, 1), "tree", season.tree_peak,
              "db", size >> 20, flush=True)
        if index in wanted:
            backup(db, output / f"s{index:02d}.sqlite")
        growth, sizes[0] = size - sizes[0], size
        season.begin()
        if rt.cp.week.ordinal >= target:
            return
        if options["play_minutes"] and time.monotonic() - started + 1.1 * wall > 60 * options["play_minutes"]:
            stop(rt, "time_budget_reached", play_minutes=options["play_minutes"])
        free = shutil.disk_usage(db.parent).free
        needed = 2 * growth + options["copies"] * (size + growth) + (2 << 30)
        if free < needed:
            stop(rt, "disk_budget_reached", free_bytes=free, needed_bytes=needed)

    bench._exec_and_save = measured
    extra = {"entry_result_format": options["entry_format"]} if options["entry_format"] else {}
    try:
        report = bench.run_benchmark(players=integration.PLAYERS, seed=integration.SEED, planned_seasons=planned,
                                     target_ordinal=target, db_path=db, verbose=False, verify_reopen_restore=False,
                                     **extra)
    except Stopped as reason:
        print("STOPPED", reason, flush=True)
        sys.exit(INCOMPLETE)
    integration._write(output / f"report-{target}.json", {
        "sporting_counts": report["sporting_counts"], "totals": report["totals"], "sqlite": report["sqlite"],
        "integrity": report["integrity"], "saved_state_digest": report["saved_state_digest"],
        "finals": len(report["finals_reservations"]) if "finals_reservations" in report else 1,
    })


def recover_child(out, db, target):
    """Cold open, audit and Restore in one process, the peak memory of each step on its own."""
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    store, run_id, branch_id = integration._open(db, False)
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rows = {}

    def step(name, call):
        Path("/proc/self/clear_refs").write_text("5")  # the peak starts again from the memory held now
        wall, cpu = time.perf_counter(), time.process_time()
        result = call()
        rows[name] = {"wall_s": time.perf_counter() - wall, "cpu_s": time.process_time() - cpu,
                      "main_peak_mib": status_mib("VmHWM"), "main_rss_mib": status_mib("VmRSS")}
        print("CHECK", name, rows[name], flush=True)
        integration._write(out, rows)
        return result

    with closing(store), closing(step("cold_open", lambda: L5Runtime.open(store, run_id, branch_id))) as rt:
        rows["head"] = [rt.head_id, rt.head_root]
        step("audit", lambda: audit_checkpoint(store, run_id, rt.head_id, rt.head_root))
        wanted = store.read_header(run_id, target, dict(rt.ancestors())[target])["components"]
        step("restore", lambda: rt.restore(target, "rev-measured-restore", previous_viewer_branch_id=branch_id,
                                           restored_viewer_branch_id=branch_id))
        if rt.header["components"] != wanted:
            raise RuntimeError("Restored components differ from their target")
        rows["restored"] = {"source": target, "root": rt.head_root}
    del rt
    with closing(integration._open(db, False)[0]) as store:
        step("open_after_restore_same_process", lambda: L5Runtime.open(store, run_id, branch_id)).close()


def continue_child(out, db, season_file):
    """Open the restored career in a new process and play it to the end of its season."""
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.experiment_gen2 import native_entry_portfolio

    store, run_id, branch_id = integration._open(db, False)
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    season = json.loads(Path(season_file).read_text())
    target, original = WEEKS * (season["season"] + 1), season["rankings"]
    with closing(store):
        start = time.perf_counter()
        with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
            opened, opened_peak = time.perf_counter() - start, status_mib("VmHWM")
            first, commands, timers, rankings, begin, source = None, 0, {}, {}, time.perf_counter(), rt.cp.week.ordinal
            while rt.cp.week.ordinal < target:
                commands += 1
                if commands > 400:
                    raise RuntimeError("The restored career does not reach the end of its season")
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
                    last = rt.state.week.week == rt.clock.weeks_per_year
                    call = ("season-transition" if last else "transition", f"measured-transition-{commands}", {})
                bench._exec_and_save(rt, call[0], call[1], save_id=f"rev-measured-{commands}", timers=timers, **call[2])
                first = first or time.perf_counter() - begin
                if "transition" in call[0]:
                    rankings.update([latest_ranking(rt)])
            differing = sorted((week for week in rankings if rankings[week] != original.get(week)), key=int)
            integration._write(out, {
                "cold_open": {"wall_s": opened, "main_peak_mib": opened_peak}, "first_command_s": first,
                "commands": commands, "play_s": time.perf_counter() - begin, "weeks": [source, rt.cp.week.ordinal],
                "rankings": len(rankings), "rankings_differing_from_original": differing,
                "population_equal": population(rt) == season["population"], "main_peak_mib": status_mib("VmHWM")})


def _child(name, *args, options, wal=None):
    return integration.run_child(ROOT, switches(options), (Path(__file__).resolve(), "child", name, *args), wal=wal)


def switches(options):
    extra = ("SQUASH_GEN2_DENSE_ARCHIVE",) if options.dense else ()
    extra += ("SQUASH_GEN2_COLUMN_BODIES",) if options.columns else ()
    return extra if options.plain else (*integration.PROFILE, *extra)


def check(options):
    source, season = options.career.resolve(), json.loads(options.season.read_text())
    rows = {"season": season["season"], "switches": switches(options)}
    with tempfile.TemporaryDirectory(prefix="gen2-long-", dir=source.parent) as folder:
        partial, copy = Path(folder) / "phase.json", Path(folder) / "copy.sqlite"
        backup(source, copy)
        rows["db_bytes"] = copy.stat().st_size

        def phase(name, *args):
            print("START", name, flush=True)
            try:
                sampled = _child(name, partial, *args, options=options)
                rows[name] = {f"process_{key}": value for key, value in sampled.items()}
            finally:  # a finished step stays recorded when a later one fails
                if partial.exists():
                    rows[name] = {**json.loads(partial.read_text()), **rows.get(name, {})}
                    partial.unlink()
                integration._write(options.output, rows)

        phase("recover", copy, season["before_finals"])
        phase("continue", copy, options.season.resolve())
    played = rows["continue"]
    if played["rankings_differing_from_original"] or not played["population_equal"]:
        sys.exit("The restored career differs from the original one")


def load(results, name):
    """Everything any upload of a career holds. The last upload is read last."""
    folders = sorted(results.glob(f"gen2-long-{name}-*"), key=lambda path: (path.name.endswith("-final"), path.name))
    rows = {path.stem: json.loads(path.read_text()) for folder in folders for path in sorted(folder.glob("*.json"))}
    seasons = {row["season"]: row for key, row in rows.items() if key.startswith("season-")}
    return dict(sorted(seasons.items())), rows, any(folder.name.endswith("-final") for folder in folders)


def check_state(rows, target):
    """Whether the check of the planned last season is there and passed."""
    row = rows.get(f"check-season-{target:02d}")
    if row is None:
        return "INCOMPLETE", f"no check after season {target}"
    recover, played = row.get("recover", {}), row.get("continue", {})
    if played.get("rankings_differing_from_original") or played.get("population_equal") is False:
        return "DIFFERENT", "the restored career differs from the original one"
    missing = [step for step in (*CHECK_STEPS, "restored") if step not in recover]
    if missing or not played.get("rankings"):
        return "INCOMPLETE", f"unfinished check, missing {missing or 'the continuation'}"
    return "COMPLETE", "check passed"


def table(name, seasons):
    print(f"\n### {name}\n\n| Season | Wall s | CPU s | Helpers CPU s | s / 1000 matches | s / 100 commands "
          "| Main RSS / tree peak MiB | WAL MiB | DB MiB | DB KiB / match | Matches | Draws | Not drawn | Byes / places "
          "| Players who played | Active | Professionals | Mean age | Top 100 age | Head |\n|" + "---:|" * 19 + "---|")
    size = None
    for index, row in seasons.items():
        people, done = row["population"], row["activity"]
        grown, size = None if size is None else row["db_bytes"] - size, row["db_bytes"]

        def each(value, count, scale=1.0, digits=1):
            return f"{value / count * scale:.{digits}f}" if count and value is not None else "–"

        print(f"| {index} | {row['wall_s']:.0f} | {row['cpu_s']:.0f} | {row['helpers_cpu_s']:.0f} "
              f"| {each(row['wall_s'], done['matches'], 1000)} | {each(row['wall_s'], row['commands'], 100)} "
              f"| {row['main_rss_mib']} / {row['tree_peak_mib']} | {row['wal_peak_bytes'] / 2**20:.1f} "
              f"| {row['db_bytes'] >> 20} | {each(grown, done['matches'], 1 / 1024)} | {done['matches']} | {done['draws']} "
              f"| {done['not_drawn_for_few_entries']} | {done['byes']} / {done['places']} | {done['players']} "
              f"| {people['active']} | {people['professionals']} | {people['mean_age']} | {people['mean_age_top_100']} "
              f"| `{row['head'][1][:8]}` |")


def compare(options):
    """Print the tables and return the exit code."""
    plan = {name: row for name, row in json.loads(options.plan.read_text()).items() if name != "sha"}
    baseline = {int(key): root for key, root in json.loads(options.baseline.read_text())["heads"].items()}
    different, missing, careers = [], [], {}
    for name, wanted in plan.items():
        seasons, rows, final = load(options.career, name)
        careers[name], target = seasons, wanted["seasons"]
        table(name, seasons)
        for key, value in rows.items():
            if key == "stopped" or key.startswith("check-"):
                print(f"\n`{key}`: `{json.dumps(value)}`")
        if "stopped" in rows:
            missing.append(f"{name} stopped before its end: {rows['stopped']['reason']}")
        if not final:
            missing.append(f"{name}: the last upload is missing, earlier uploads are used")
        absent = [index for index in range(1, target + 1) if index not in seasons]
        if absent:
            missing.append(f"{name}: {target} seasons planned, not recorded: {absent}")
        for index, row in seasons.items():
            if index in baseline and row["head"][1] != baseline[index]:
                different.append(f"season {index}: {name} differs from the earlier measurement")
        if wanted.get("check"):
            state, text = check_state(rows, target)
            if state != "COMPLETE":
                (different if state == "DIFFERENT" else missing).append(f"{name}: {text}")
    reference, *others = careers
    planned = range(1, min(row["seasons"] for row in plan.values()) + 1)
    equal = [index for index in planned if all(index in rows for rows in careers.values())
             and all(careers[name][index][key] == careers[reference][index][key]
                     for name in others for key in ("head", "rankings"))]
    different += [f"season {index}: {name} differs from {reference}" for name in others for index in careers[name]
                  if index in careers[reference] and any(careers[name][index][key] != careers[reference][index][key]
                                                         for key in ("head", "rankings"))]
    prefix = next((index - 1 for index in planned if index not in equal), planned[-1])
    known = [index for index in range(1, prefix + 1) if index in baseline]
    print(f"\nVerified equal in all careers: seasons 1 to {prefix} of {planned[-1]} common ones, "
          f"{len(known)} of them also against the earlier measurement.")
    if prefix < planned[-1] and not different:
        missing.append(f"only {prefix} of {planned[-1]} common seasons are compared")
    result = "DIFFERENT" if different else "INCOMPLETE" if missing else "COMPLETE"
    print(f"\n## Result: {result}\n\n" + "\n".join(f"- {line}" for line in (*different, *missing)))
    return {"COMPLETE": 0, "DIFFERENT": 1, "INCOMPLETE": INCOMPLETE}[result]


def main():
    if sys.argv[1:2] == ["child"]:
        name, *args = sys.argv[2:]
        if name == "play":
            db, output, target, planned, options = args
            play_child(db, output, int(target), int(planned), json.loads(options))
        else:
            {"recover": recover_child, "continue": continue_child}[name](*args)
        return
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("play", "check", "compare"))
    parser.add_argument("career", type=Path, help="Database, or the folder with all uploads for compare.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seasons", type=int, default=10, help="Finish this many complete sporting seasons.")
    parser.add_argument("--planned", type=int, default=25, help="Seasons owned by the calendar of a new career.")
    parser.add_argument("--snapshots", default="", help="Comma-separated seasons whose end is copied to --output.")
    parser.add_argument("--play-minutes", type=float, default=0, help="Start no season that would end later than this.")
    parser.add_argument("--copies", type=int, default=0, help="Copies of the database that must still fit on the disk.")
    parser.add_argument("--entry-result", choices=("v1", "v2"), default="v2")
    parser.add_argument("--dense", action="store_true", help="Add SQUASH_GEN2_DENSE_ARCHIVE to the switches.")
    parser.add_argument("--columns", action="store_true", help="Add SQUASH_GEN2_COLUMN_BODIES to the switches.")
    parser.add_argument("--plain", action="store_true", help="Leave every switch off.")
    parser.add_argument("--season", type=Path, help="The season-NN.json whose Finals check restores.")
    parser.add_argument("--baseline", type=Path, help="Heads of an earlier measurement for compare.")
    parser.add_argument("--plan", type=Path, help="Planned seasons and checks of every career for compare.")
    options = parser.parse_args()
    if options.mode == "compare":
        if not options.plan or not options.baseline:
            parser.error("compare needs --plan and --baseline")
        sys.exit(compare(options))
    if not options.output:
        parser.error("play and check need --output")
    options.output = options.output.resolve()
    if options.mode == "check":
        if not options.season:
            parser.error("check needs --season")
        check(options)
        return
    if not 1 <= options.seasons <= options.planned:
        parser.error("--seasons must be within --planned")
    options.output.mkdir(exist_ok=True)
    stopped = options.output / "stopped.json"
    stopped.unlink(missing_ok=True)
    os.environ["LONG_CAREER_SHA"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    db = options.career.resolve()
    # Season N ends with the transition into the first week of season N + 1.
    target = WEEKS * (options.seasons + 1)
    try:
        sampled = _child("play", db, options.output, target, options.planned, json.dumps({
            "snapshots": options.snapshots, "play_minutes": options.play_minutes, "copies": options.copies,
            "entry_format": integration.V2 if options.entry_result == "v2" else "",
        }), options=options, wal=db.with_name(db.name + "-wal"))
    except RuntimeError:
        if not stopped.exists():
            raise
        print("INCOMPLETE:", json.loads(stopped.read_text())["reason"], flush=True)
        sys.exit(INCOMPLETE)
    integration._write(options.output / f"process-{target}.json", {**sampled, "switches": switches(options)})


if __name__ == "__main__":
    main()
