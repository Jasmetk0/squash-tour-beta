"""One Admin page read derives the Draw plan of an open Edition once, with the same page as before."""

import json
import os
import subprocess
import sys

import pytest

from tests.api.test_gen2_native_qmain_season_campaign import GROUPS, _advance_to, _approve_pair, _campaign_root

# The scope of every page read before inspection_scope() is the reference.
_READ = """
import contextlib, json, sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.tournaments import native_canonical_knockout as knockout
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

builds = []
owner = next(c for c in vars(knockout).values() if isinstance(c, type) and "_build_plan" in vars(c))
build = owner._build_plan
owner._build_plan = lambda self, draw: builds.append(draw.draw_id if hasattr(draw, "draw_id") else 1) or build(self, draw)

@contextlib.contextmanager
def reference(runtime):
    with runtime._step_scope(), runtime._patches({}):
        yield

path, run, branch = sys.argv[1:]
with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as runtime:
    def page(scope):
        before = len(builds)
        with scope(runtime):
            view = CalendarTourService(None)._inspection_from_context(
                runtime.mirror.session, run, runtime.branch_id, runtime._ctx(), runtime.state, runtime.signed,
                {id(runtime.cp): (runtime.cp, runtime.cp_fp)})
        return json.dumps(view, default=lambda value: value.model_dump(mode="json")), len(builds) - before
    old, new = page(reference), page(L5Runtime.inspection_scope)
    again, last = page(L5Runtime.inspection_scope), page(reference)
    assert old[0] == new[0] == again[0] == last[0]
    view = json.loads(old[0])
    print(json.dumps({"old": old[1], "new": new[1], "again": again[1], "last": last[1],
                      "due": len(view["next_slot"]["matches"]), "blockers": view["transition_blockers"]}))
"""


def _read(career, **switches):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SQUASH_GEN2_")} | switches
    done = subprocess.run([sys.executable, "-c", _READ, str(career.database), career.run, career.source],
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
    editions = len(GROUPS[0])
    plain = _read(career)
    assert plain["due"] and plain["blockers"]
    # Without switches nothing outlives one read, and one read needs one plan for each Draw.
    assert plain["new"] == plain["again"] == editions < plain["old"] == plain["last"]
    # The opt-in memo of the commands also serves the next page.
    kept = _read(career, SQUASH_GEN2_DRAW_PLAN_REUSE="1")
    assert kept["new"] <= plain["new"] and kept["again"] == 0 and kept["last"] == plain["old"]
    # The verifying mode of every memo builds again, compares, and agrees.
    checked = _read(career, SQUASH_GEN2_DRAW_PLAN_REUSE="verify")
    assert checked["again"] > 0
