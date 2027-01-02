"""One Admin page read derives the Draw plan of an open Edition once, with the same page as before."""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from tests.api.test_gen2_native_qmain_season_campaign import GROUPS, _advance_to, _approve_pair, _campaign_root

# Runs the production route itself. The scope of every page read before inspection_scope() is the reference.
_READ = """
import asyncio, contextlib, json, sys
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding as Binding
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

builds, build, current = [], Binding._build_plan, L5Runtime.inspection_scope
Binding._build_plan = lambda self, draw: builds.append(1) or build(self, draw)

import beta_engine.domain.tournaments.calendar_global_slots as slots
import beta_engine.application.calendar_global_slot_service as slot_service
asked, schedule, kept_schedule = [], slots.next_schedule, L5Runtime._kept_schedule
slots.next_schedule = slot_service.next_schedule = lambda *args: asked.append(1) or schedule(*args)

@contextlib.contextmanager
def reference(runtime):
    L5Runtime._kept_schedule = lambda self: None
    try:
        with runtime._step_scope(), runtime._patches({}):
            yield
    finally:
        L5Runtime._kept_schedule = kept_schedule

path, run, branch, confirmed, reads = sys.argv[1:]
app = create_gen2_admin_app(path, run, branch)
inspect = next(r.endpoint for r in app.routes if r.path.endswith("/calendar-tour") and "GET" in r.methods)

async def page(scope):
    L5Runtime.inspection_scope, before = scope, len(builds)
    response = await inspect()
    return response.body, len(builds) - before

async def main():
    async with app.router.lifespan_context(app):
        out, runtime = {}, app.state.gen2
        if reads == "all":
            pages, schedules = [], []
            for scope in (reference, current, current, reference):
                before = len(asked)
                pages.append(await page(scope))
                schedules.append(len(asked) - before)
            (old, a), (new, b), (again, c), (last, d) = pages
            assert old == new == again == last
            view = json.loads(old)
            out = {"old": a, "new": b, "again": c, "last": d, "schedules": schedules, "due": len((view["next_slot"] or {}).get("matches", ())),
                   "blockers": view["transition_blockers"]}
        if confirmed != "-":
            command = CalendarTourCommand(
                action="confirm-result", command_id="confirm-after-page", edition_id=confirmed,
                expected_saved_head=runtime.head_id, expected_checkpoint_fingerprint=runtime.cp_fp,
                expected_tour_fingerprint=runtime.tour_fingerprint, operator_label="test", audit_reason="test")
            preview = runtime.preview_payload(command)
            result = runtime.execute({"command": command.model_dump(mode="json"), "explicit_confirmation": True,
                                      "expected_preview_fingerprint": preview["preview_fingerprint"]})
            # Nothing is held about the state that this command has replaced.
            held = runtime._schedule_reuse
            assert held is None or held.schedule is None and held.history in (None, runtime.cp.events)
            out["command"] = [preview, result, runtime.cp_fp, runtime.tour_fingerprint]
        print(json.dumps(out, default=lambda value: value.model_dump(mode="json")))

asyncio.run(main())
"""


def _read(career, tmp_path, *, confirmed="-", reads="all", **switches):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SQUASH_GEN2_")} | switches
    database = tmp_path / "read.sqlite"
    for old in tmp_path.glob("read.sqlite*"):
        old.unlink()
    # On Windows the server of the test ends at once and leaves its last Saves in the write-ahead log.
    with closing(sqlite3.connect(career.database)) as played, closing(sqlite3.connect(database)) as copy:
        played.backup(copy)
    done = subprocess.run([sys.executable, "-c", _READ, str(database), career.run, career.source, confirmed, reads],
                          env=env, text=True, capture_output=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@pytest.mark.smoke
def test_a_page_builds_each_open_draw_once_and_stays_equal(tmp_path):
    career = _campaign_root(tmp_path)
    with career.serve() as tour:
        _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        tour.step("next-slot", "page-first-slot")
        tour.save()
    plain = _read(career, tmp_path)
    assert plain["due"] and plain["blockers"]
    # Without switches nothing outlives one read, and one read needs one plan for each Draw.
    assert plain["new"] == plain["again"] == len(GROUPS[0]) < plain["old"] == plain["last"]
    # The opt-in memo of the commands also serves the next page.
    kept = _read(career, tmp_path, SQUASH_GEN2_DRAW_PLAN_REUSE="1")
    assert kept["new"] <= plain["new"] and kept["again"] == 0 and kept["last"] == plain["old"]
    # So does the schedule of the next slot. The page after the first one asks for nothing.
    assert plain["schedules"] == [1, 1, 1, 1] and kept["schedules"] == [1, 1, 0, 1]
    # The verifying mode builds again, compares, and agrees.
    assert _read(career, tmp_path, SQUASH_GEN2_DRAW_PLAN_REUSE="verify")["again"] > 0

    # A finished Edition is hashed and awarded by the page. Reading it changes nothing for the next command.
    with career.serve() as tour:
        for slot in (2, 3, 4):
            tour.step("next-slot", f"page-slot-{slot}")
        tour.save()
    edition = GROUPS[0][0]
    expected = _read(career, tmp_path, confirmed=edition, reads="none")["command"]
    for switches in ({}, {"SQUASH_GEN2_PROFILE": "fast"}):
        finished = _read(career, tmp_path, confirmed=edition, **switches)
        assert not finished["due"] and finished["new"] <= len(GROUPS[0]) < finished["old"]
        assert finished["command"] == expected
