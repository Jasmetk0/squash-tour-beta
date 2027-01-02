"""An unsuccessful handover or the last Viewer page must not strand a frozen heap."""

import gc
import os
import weakref
from types import SimpleNamespace

import pytest

from beta_engine.api import gen2_admin, gen2_managed_viewer
from beta_engine.api.gen2_managed_admin import BASE
from beta_engine.experiment_gen2 import strict_events, verified_heads
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_managed_branch_switch import _fork
from tests.api.test_gen2_managed_fork import _advance
from tests.support.gen2_managed import call, create, route
from tests.support.gen2_portable_support import serve_app_inprocess


class _Cycle:
    """An unrelated cycle caught by the same process-wide freeze as the Saved window."""

    def __init__(self):
        self.loop = self


@pytest.fixture(scope="module")
def branches(tmp_path_factory):
    """Prepare once. The probes only read the two Saved branches."""
    root = tmp_path_factory.mktemp("handoff") / "owned"
    with serve_app_inprocess(root) as (_, client, __):
        run = create(client, "Reader lifetime", "synthetic-w52-entry-portfolio-v1", "reader-lifetime")
        parent = route(run, "calendar-tour")
        opening = call(client, "GET", parent, 200).json()["saved_head_revision_id"]
        invoke(client.base_url, run, opening, budget=1, target=9, flags=("--execute-reviewed",))
        child = _fork(client, parent, _advance(client, parent, "parent-w2"))
    page = f"/viewer/gen2/runs/{run['run_id']}/ranking"
    return SimpleNamespace(root=root, parent=parent, child=route(child, "calendar-tour"),
                           page=page, older=f"{page}?revision_id={opening}")


@pytest.fixture
def clean_heap(monkeypatch):
    gc.unfreeze()
    monkeypatch.setenv("G2_GC_FREEZE", "1")
    monkeypatch.setattr(strict_events, "_handed", 0)
    monkeypatch.setattr(strict_events, "_kept", None)
    try:
        yield
    finally:
        gc.unfreeze()
        gc.collect()


@pytest.fixture
def borrowing(clean_heap, monkeypatch):
    if os.environ.get("SQUASH_GEN2_NATIVE") == "0":
        pytest.skip("event handover needs the native module")
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "on")


def _open_and_mark(client, url):
    marker = _Cycle()
    call(client, "GET", url, 200)
    ref = weakref.ref(marker)
    del marker
    gc.collect()
    assert ref() is not None  # The load actually froze this particular cycle.
    return ref


def test_rejected_switch_before_open_returns_the_lenders_heap(borrowing, branches, monkeypatch):
    def refuse(*args):
        raise OSError("the new store cannot open")

    with serve_app_inprocess(branches.root) as (app, client, _):
        ref = _open_and_mark(client, branches.parent)
        assert strict_events.events_of(app.state.active[1].state.gen2)
        monkeypatch.setattr(gen2_admin, "check_store", refuse)
        call(client, "GET", branches.child, 409)
        assert app.state.active is None
        gc.collect()
        assert ref() is None


def test_recovery_failure_after_decode_closes_the_rejected_runtime(clean_heap, branches, monkeypatch):
    rejected = []

    def refuse(runtime):
        rejected.append(weakref.ref(runtime))
        raise OSError("the draft journal could not be read")

    with serve_app_inprocess(branches.root) as (app, client, _):
        call(client, "GET", branches.parent, 200)
        monkeypatch.setattr(L5Runtime, "_recover_draft", refuse)
        call(client, "GET", branches.child, 409)
        assert app.state.active is None and len(rejected) == 1
        gc.collect()
        assert rejected[0]() is None


def _fail_historical_read(client, url, monkeypatch):
    read = gen2_managed_viewer.load_shown
    attempts = []

    def fail_ancestor(runtime, saved, *, ancestor=False):
        attempts.append(ancestor)
        if ancestor:
            raise OSError("historical read failed")
        return read(runtime, saved)

    monkeypatch.setattr(gen2_managed_viewer, "load_shown", fail_ancestor)
    call(client, "GET", url, 409)
    assert attempts == [False, True]


@pytest.mark.parametrize("end", ["shutdown", "command", "failed-read"])
def test_standalone_viewer_releases_its_heap(borrowing, branches, monkeypatch, end):
    with serve_app_inprocess(branches.root) as (app, client, _):
        ref = _open_and_mark(client, branches.page)
        assert app.state.active is None and strict_events._kept is not None
        if end == "command":
            call(client, "POST", BASE + "/runs/preview", 422, data={})
        if end == "failed-read":
            _fail_historical_read(client, branches.older, monkeypatch)
        if end != "shutdown":
            gc.collect()
            assert strict_events._kept is None and ref() is None
    gc.collect()
    assert strict_events._kept is None and ref() is None


def test_viewer_borrowing_from_another_branch_leaves_the_active_admin_heap(borrowing, branches, monkeypatch):
    with serve_app_inprocess(branches.root) as (app, client, _):
        ref = _open_and_mark(client, branches.child)
        owner = weakref.ref(app.state.active[1].state.gen2)
        assert strict_events.events_of(owner())
        call(client, "GET", branches.page, 200)
        _fail_historical_read(client, branches.older, monkeypatch)
        call(client, "POST", BASE + "/runs/preview", 422, data={})
        gc.collect()
        assert strict_events._kept is None and owner() is app.state.active[1].state.gen2
        assert ref() is not None
    gc.collect()
    assert ref() is None and owner() is None
