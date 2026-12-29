"""Per-command cost of the large-field W52 career. A diagnostic, not an acceptance test.

The unchanged season runner plays the career. This wrapper times what the runner
leaves out: the open, both selection checks, the scan for due entries, each
Preview, Execute and Save, and the final view. One JSON line per step goes to
``--log`` and is flushed at once, so an interrupted run keeps its last step.

    python -m tools.gen2_phase2.w52_probe create DIR [--ordered] [--sport-rng-v3]
    python -m tools.gen2_phase2.w52_probe play DIR 1 26 --log out.jsonl [--keep 9,20] [--profile p.pstats]

``play`` continues at the current head of DIR/career.sqlite. Save IDs are derived
from the parent revision, so equal commands give equal roots in every arm. The
original test keeps its random IDs. ``--keep`` copies the closed career before
the first command of these weeks, ``--only N`` stops after N commands.
"""
import argparse
import cProfile
import hashlib
import io
import json
import os
import resource
import sqlite3
import sys
from contextlib import closing, redirect_stdout
from pathlib import Path
from time import perf_counter, process_time
from unittest.mock import patch


def create(folder, ordered, v3):
    from tests.api.test_gen2_ordinary_template_large_campaign import _campaign
    from tests.api.test_gen2_ordinary_template_package import _create

    folder.mkdir(parents=True)
    request = _campaign()
    if ordered:  # the existing archive order: completed editions leave the live window
        request = request.model_copy(update={"schema_version": "synthetic_ordinary_chronological_package.v1"})
    opening = _create_v3(folder / "career.sqlite", request) if v3 else _create(folder, request, players=592).opening
    (folder / "request.json").write_text(request.model_dump_json())
    (folder / "career.json").write_text(json.dumps(opening))


def _create_v3(database, request):
    """The same career on sport-rng.v3, whose draws do not depend on the package identity."""
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.experiment_gen2.native_creation import create as native
    from beta_engine.experiment_gen2.ordinary_template_package import (
        compile_native_template_package,
    )

    options = {"name": "Synthetic native W52", "clock": request.calendar, "weekly_rng": "sport-rng.v3",
               "edition_package": compile_native_template_package(request),
               "generation": RunCalendarInitialPoolPreviewRequest(
                   world_package_id="official_fax_world", seed=802, target_pool_size=592)}
    preview = native(database, **options)
    return native(database, confirmation=preview["preview_fingerprint"], **options)


class Log:
    def __init__(self, path):
        self.out = open(path, "a", encoding="utf-8")
        self.start = perf_counter()

    def __call__(self, step, wall, cpu, **more):
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
        row = {"t": round(perf_counter() - self.start, 3), "step": step, "wall": round(wall, 4),
               "cpu": round(cpu, 4), "peak_mib": rss, **more}
        self.out.write(json.dumps(row) + "\n")
        self.out.flush()

    def timed(self, step, call, *args, **kwargs):
        wall, cpu = perf_counter(), process_time()
        try:
            return call(*args, **kwargs)
        finally:
            self(step, perf_counter() - wall, process_time() - cpu)


class Enough(Exception):
    """The requested number of commands is saved."""


def _backup(db, target):
    with closing(sqlite3.connect(db)) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)


def play(folder, start, end, log, keep, only, profile):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    log("imports-begin", 0, 0)
    configure_internal_runtime()
    from beta_engine.experiment_gen2 import (
        native_entry_portfolio,
        ordinary_template_package,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.support import ordinary_template_season_runner as runner
    from tools.bench_fax_v03_full_season import _exec_and_save

    opening = json.loads((folder / "career.json").read_text())
    db, run, owner = folder / "career.sqlite", opening["run_id"], opening["branch_id"]
    with closing(sqlite3.connect(db)) as conn:
        (head,), = conn.execute("SELECT head_revision_id FROM l5_branches WHERE branch_id=?", (owner,))
    real_open, real_pending = L5Runtime.open, native_entry_portfolio.pending
    real_check = ordinary_template_package.verify_saved_template_selection
    real_view = L5Runtime.tour_view
    count, waiting = 0, set(keep)

    def save_step(runtime, _, action, command, **payload):
        nonlocal count
        week = runtime.state.week.ordinal + 1
        if week in waiting:
            waiting.discard(week)
            _backup(db, folder / f"w{week}.sqlite")
        parent = runtime.head_id
        revision = "probe-" + hashlib.sha256(f"{parent}|{action}|{command}".encode()).hexdigest()[:32]
        timers, wall, cpu = {}, perf_counter(), process_time()
        result = _exec_and_save(runtime, action, command, save_id=revision, timers=timers, **payload)
        wall, cpu = perf_counter() - wall, process_time() - cpu
        assert runtime.head_id == revision and runtime.header["parent_revision_id"] == parent
        data = payload.get("data") or {}
        log("command", wall, cpu, week=week, action=action, command=command, stage=data.get("stage"),
            preview=round(timers["preview_s"], 4), execute=round(timers["execute_s"], 4),
            save=round(timers["save_s"], 4), matches=len(result.get("match_ids", ())),
            revision=revision, root=runtime.head_root, db_mib=round(os.stat(db).st_size / 2**20, 1))
        count += 1
        if only and count >= only:
            raise Enough
        return result

    prof = cProfile.Profile() if profile else None
    if prof:
        prof.enable()
    try:
        with (
            patch.object(runner, "_save_step", save_step),
            patch.object(L5Runtime, "open", lambda *a, **k: log.timed("open", real_open, *a, **k)),
            patch.object(native_entry_portfolio, "pending", lambda rt: log.timed("pending", real_pending, rt)),
            patch.object(ordinary_template_package, "verify_saved_template_selection",
                         lambda *a: log.timed("check-selection", real_check, *a)),
            patch.object(sys, "stdin", io.StringIO((folder / "request.json").read_text())),
            redirect_stdout(io.StringIO()) as out,
        ):
            assert L5Runtime.tour_view is real_view
            try:
                runner.main(str(db), run, owner, owner, start, end, head)
                (folder / f"result-{start}-{end}.json").write_text(out.getvalue())
            except Enough:
                pass
    finally:
        if prof:
            prof.disable()
            prof.dump_stats(profile)
    log("done", perf_counter() - log.start, process_time())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=("create", "play"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("weeks", nargs="*", type=int)
    parser.add_argument("--log")
    parser.add_argument("--keep", default="")
    parser.add_argument("--only", type=int, default=0)
    parser.add_argument("--profile")
    parser.add_argument("--ordered", action="store_true", help="create with the chronological package version")
    parser.add_argument("--sport-rng-v3", action="store_true")
    args = parser.parse_args()
    if args.what == "create":
        create(args.folder, args.ordered, args.sport_rng_v3)
    else:
        play(args.folder, *args.weeks, Log(args.log), [int(w) for w in args.keep.split(",") if w], args.only,
             args.profile)
