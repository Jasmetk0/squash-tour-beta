"""Shared helpers for the probes of the independent engine audit of 22 December 2026.

Run a probe from the root of a checkout of 84ddcd2d7 (head of PR #2371):

    PYTHONPATH=src:. python docs/diagnostics/independent_engine_audit_20261222/<probe>.py

Careers and changed engines live in temporary folders. The checkout is only read.
"""

import shutil
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store


def new_career(folder, *, population, seasons=3, width=52):
    """Create one generated native career and return its database path."""
    from tests.support.gen2_native import NativeScenario

    scenario = NativeScenario(population=population, seasons=seasons, width=width, offset=1)
    return Path(scenario.create(Path(folder) / "career.sqlite").database)


@contextmanager
def opened(database):
    """Open the only Branch of a career the same way the application does."""
    with closing(sqlite3.connect(database)) as db:
        (run,) = db.execute("SELECT value FROM l5_meta WHERE key = 'run_id'").fetchone()
        (branch,) = db.execute("SELECT branch_id FROM l5_branches").fetchone()
    with closing(L5Store(database, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as runtime:
        yield store, runtime


def week_request(runtime, label):
    """Reviewed request for the next week or season transition."""
    last_week = runtime.state.week.week == runtime.clock.weeks_per_year
    command = CalendarTourCommand.model_validate({
        "action": "season-transition" if last_week else "transition",
        "command_id": label,
        "edition_id": None,
        "expected_saved_head": runtime.head_id,
        "expected_checkpoint_fingerprint": runtime.cp_fp,
        "expected_tour_fingerprint": runtime.tour_fingerprint,
        "seed": 231,
        "operator_label": "Admin",
        "audit_reason": "audit probe",
        "data": {},
    })
    return {
        "command": command.model_dump(mode="json"),
        "expected_preview_fingerprint": runtime.preview_payload(command)["preview_fingerprint"],
        "explicit_confirmation": True,
    }


def changed_engine(folder, changes):
    """Copy src and apply exact replacements; stop if a line is not there exactly once."""
    target = Path(folder) / "src"
    shutil.copytree(Path.cwd() / "src", target, ignore=shutil.ignore_patterns("__pycache__"))
    for name, replacements in changes.items():
        path = target / name
        text = path.read_text(encoding="utf-8")
        for old, new in replacements:
            if text.count(old) != 1:
                raise SystemExit(f"{name} no longer contains exactly one: {old}")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")
    return target
