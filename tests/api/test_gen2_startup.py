"""Check both app factories in isolated interpreters with no production database."""

import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("history_on_demand", ["0", "1"])
def test_gen2_does_not_install_the_stock_router_graph(history_on_demand):
    # The store is checked on app creation. Avoid opening a database here.
    # Migration, lifespan, HTTP and real Save are covered by test_gen2_internal.
    script = """
import sys
from unittest.mock import patch
with patch('beta_engine.experiment_gen2.internal.check_store') as check:
    from beta_engine.main import app
check.assert_called_once()
assert 'beta_engine.api.routes' not in sys.modules
# The non-experimental pilot has an exact scoped route/method allowlist.
# History and Restore were added to this pilot, not to the stock router graph.
# Read-only POST accepts only a prospective impact request. No active Run edits.
# The two entry-lists reads carry what the career view leaves out for past Editions.
routes = {path: set(operations) for path, operations in app.openapi()['paths'].items()}
root = '/admin/runs/run/branches/branch'
tour = root + '/calendar-tour'
history = tour + '/saved-revisions'
target = history + '/{target_id}'
expected = {
    '/health': {'get'},
    root + '/packages/fax-opening/adoptions': {'get'},
    tour: {'get'},
    tour + '/preview': {'post'},
    tour + '/ranking-policy/impact': {'post'},
    tour + '/execute': {'post'},
    tour + '/save': {'post'},
    tour + '/entry-lists': {'get'},
    tour + '/entry-lists/{edition_id}': {'get'},
    history: {'get'},
    target: {'get'},
    target + '/restore-preflight': {'get'},
    target + '/restore': {'post'},
}
# On-demand mode adds exactly one read-only route, not a stock router.
if sys.argv[1] == "1":
    expected[tour + '/closed-history'] = {'get'}
assert routes == expected, (routes, expected)
"""
    env = dict(os.environ, SQUASH_ENGINE_MODE="gen2", SQUASH_GEN2_DATABASE=__file__,
               SQUASH_GEN2_BRANCH_ID="branch", SQUASH_GEN2_RUN_ID="run", SQUASH_GEN2_READ_V2="0",
               SQUASH_GEN2_HISTORY_ON_DEMAND=history_on_demand)
    env.pop("SQUASH_GEN1_DATABASE_URL", None)
    # The two explicitly selected modes must win even if an earlier profile
    # resolution supplied an equal value in the parent environment.
    supplied = "SQUASH_GEN2_PROFILE_SUPPLIED"
    env[supplied] = ",".join(
        item for item in env.get(supplied, "").split(",")
        if item and item.partition("=")[0] != "SQUASH_GEN2_HISTORY_ON_DEMAND"
    )
    subprocess.run([sys.executable, "-c", script, history_on_demand], env=env, check=True, timeout=60)


def test_stock_and_dedicated_tour_save_contract_are_identical():
    from beta_engine.api import gen2_admin
    from beta_engine.api.routers import admin_calendar_tour as stock

    assert stock.TourSaveRequest is gen2_admin.TourSaveRequest
    assert stock.conflict is gen2_admin.conflict
    conflict = stock.conflict(ValueError("stale"))
    assert conflict.status_code == 409
    assert conflict.detail == {"code": "calendar_tour_conflict", "message": "stale"}
    with pytest.raises(ValueError):
        stock.TourSaveRequest(expected_draft_version=0, expected_calendar_tour_fingerprint="f" * 64)
