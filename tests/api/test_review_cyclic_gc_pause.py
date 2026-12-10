"""Review inputs run with the cyclic collector paused; confirmations still authenticate.

Real HTTP server, production SQLite and services, from an SQLite backup of one
genuinely produced, explicitly Saved native Tour.

Two contracts:

* the native Full Simulation review, its task start (which re-plans under the
  writer lock) and the Tour Preview run inside ``with_paused_cyclic_gc``;
* a confirming writer never takes anything from its Preview: the Tour Execute
  authenticates its own pre-write context and the native start re-plans inside
  its own ``BEGIN IMMEDIATE`` transaction. (An earlier revision of this PR
  handed the Preview's result to the writer on an unchanged ``PRAGMA
  data_version``; that is not a proof of the bytes the writer reads, see
  docs/diagnostics/PREVIEW_CONFIRMATION_REUSE_WITHDRAWN_20261206.md.)
"""

import gc
from collections import Counter

import pytest

from beta_engine.application import native_full_simulation as native
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_tour_flow import command, inspect, tour_url
from tests.api.test_native_full_simulation_prepared_step import _copy
from tests.api.test_native_full_simulation_tasks import reviewed, start
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke

_TARGET = {"season_index": 0, "week": 3}


@pytest.fixture(scope="module")
def tour_source(tmp_path_factory):
    """One real, explicitly Saved native Tour (four players, Week 2)."""
    from tests.api.test_calendar_tour_flow import setup

    path = tmp_path_factory.mktemp("review-gc") / "source.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        setup(server, RunCalendar(4, 4, 2030, 3), count=4)
    return path


def _record(monkeypatch, targets, sink):
    for owner, name, label in targets:
        original = getattr(owner, name)

        def wrapper(*args, _original=original, _label=label, **kwargs):
            sink(_label)
            return _original(*args, **kwargs)

        monkeypatch.setattr(owner, name, wrapper)


def _preview(server, cmd):
    code, preview = _request("POST", tour_url(server) + "/preview", cmd)
    assert code == 200, preview
    return {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True}


def test_reviews_and_the_native_start_run_with_the_cyclic_collector_paused(tmp_path, tour_source, monkeypatch):
    seen = []
    _record(monkeypatch, (
        (native, "native_context", "native_context"),
        (CalendarTourService, "_prepare", "tour_prepare"),
    ), lambda label: seen.append((label, gc.isenabled())))
    path = tmp_path / "gc.db"
    _copy(tour_source, path)
    assert gc.isenabled()
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        _preview(server, command(inspect(server), "transition"))
        start(server, reviewed(server, _TARGET, name="gc-review"))
    labels = {label for label, _ in seen}
    assert {"native_context", "tour_prepare"} <= labels
    assert not any(enabled for _, enabled in seen), seen
    assert gc.isenabled()


@pytest.mark.parametrize("inspection", [False, True])
def test_tour_execute_after_its_identical_preview_authenticates_its_own_context(
    tmp_path, tour_source, monkeypatch, inspection,
):
    path = tmp_path / f"execute-{inspection}.db"
    _copy(tour_source, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        request = _preview(server, command(inspect(server), "transition"))
        counts = Counter()
        _record(monkeypatch, (
            (CalendarTourService, "_context", "context"),
            (CalendarTourService, "_prepare_from_context", "prepare"),
        ), lambda label: counts.update([label]))
        url = tour_url(server) + "/execute" + ("?include_inspection=true" if inspection else "")
        code, body = _request("POST", url, request)
        assert code == 201, body
    # The pre-write context and the preparation run in the writer's own
    # transaction (the post-write verification adds a context with inspection).
    assert counts["prepare"] == 1
    assert counts["context"] == (2 if inspection else 1)


def test_native_start_replans_inside_its_own_writer_transaction(tmp_path, tour_source, monkeypatch):
    path = tmp_path / "start.db"
    _copy(tour_source, path)
    planned = []
    original = native.NativeFullSimulationDriver.prepare_full_simulation
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        cmd = reviewed(server, _TARGET, name="start-replans")
        counts = Counter()
        _record(monkeypatch, ((native, "native_context", "native_context"),), lambda label: counts.update([label]))

        def prepare(*args, **kwargs):
            before = counts["native_context"]
            try:
                return original(*args, **kwargs)
            finally:
                planned.append(counts["native_context"] - before)

        monkeypatch.setattr(native.NativeFullSimulationDriver, "prepare_full_simulation", prepare)
        task = start(server, cmd)
        assert task["checkpoint"] == "native_manual_save_required", task
    assert planned == [1]
