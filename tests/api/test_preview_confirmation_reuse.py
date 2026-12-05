"""A confirmed Preview hands its exact result to its writer only on an identical database.

Real HTTP server, production SQLite and services. Each case starts from an
SQLite backup of one genuinely produced native Tour. The original complete
path is the oracle: it is forced by making ``take`` return nothing.
"""

import gc
import json
import os
import sqlite3
from collections import Counter

import pytest

from beta_engine.application import native_full_simulation as native
from beta_engine.application import preview_confirmation_reuse as reuse
from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db import sqlite_commit_observer as observer
from tests.api.test_calendar_tour_flow import command, inspect, save_tour, tour_url
from tests.api.test_native_full_simulation_prepared_step import _copy, _parent, _rows
from tests.api.test_native_full_simulation_tasks import reviewed, start
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke

_TARGET = {"season_index": 0, "week": 3}


@pytest.fixture(scope="module")
def tour_source(tmp_path_factory):
    """One real, explicitly Saved native Tour (four players, Week 2)."""
    from tests.api.test_calendar_tour_flow import setup

    path = tmp_path_factory.mktemp("confirmation-reuse") / "source.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        setup(server, RunCalendar(4, 4, 2030, 3), count=4)
    return path


def _counted(monkeypatch):
    counts = Counter()
    for owner, name, label in (
        (CalendarTourService, "_context", "context"),
        (CalendarTourService, "_prepare_from_context", "prepare"),
        (native, "native_context", "native_context"),
    ):
        original = getattr(owner, name)

        def wrapper(*args, _original=original, _label=label, **kwargs):
            counts[_label] += 1
            return _original(*args, **kwargs)

        monkeypatch.setattr(owner, name, wrapper)
    return counts


def _force_full_path(monkeypatch):
    monkeypatch.setattr(reuse, "take", lambda repository, key: None)


def _commit_elsewhere(path):
    """An unrelated commit by another connection: no sporting input changes."""
    with sqlite3.connect(path) as connection:
        connection.execute("create table if not exists reuse_probe (x)")
        connection.execute("insert into reuse_probe values (1)")


def _edition(view, name):
    week = view["state"]["week"]
    return command(view, "create-edition", name=name + ":create", data={
        "edition_id": name, "name": "Configured Tour " + name,
        "week": {**week, "week": week["week"] + 2},
        "announcement_week": {**week, "week": week["week"] + 1},
        "start_slot": 1, "main_entrant_count": 4, "ranked": True,
        "validity_weeks": week["calendar"]["weeks_per_year"],
        "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
    })


def _preview(server, cmd):
    code, preview = _request("POST", tour_url(server) + "/preview", cmd)
    assert code == 200, preview
    return {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True}, preview


def _execute(server, request, *, inspection=False):
    url = tour_url(server) + "/execute" + ("?include_inspection=true" if inspection else "")
    return _request("POST", url, request)


@pytest.mark.parametrize("action", ["transition", "create-edition"])
@pytest.mark.parametrize("inspection", [False, True])
def test_confirmed_tour_preview_equals_the_full_path_with_one_context_less(
    tmp_path, tour_source, monkeypatch, action, inspection,
):
    outcomes = {}
    for mode in ("reuse", "full"):
        path = tmp_path / f"{mode}.db"
        _copy(tour_source, path)
        with monkeypatch.context() as patch:
            if mode == "full":
                _force_full_path(patch)
            with ApiServer(database_url=f"sqlite:///{path}") as server:
                view = inspect(server)
                cmd = command(view, "transition") if action == "transition" else _edition(view, "reuse-cup")
                request, preview = _preview(server, cmd)
                counts = _counted(patch)
                code, body = _execute(server, request, inspection=inspection)
                assert code == 201, body
                executed = Counter(counts)
                # An exact retry is still answered from the actual receipt.
                assert _execute(server, request, inspection=inspection) == (code, body)
                after = inspect(server)
        outcomes[mode] = (preview, body, executed, after, _rows(path))
    reused, full = outcomes["reuse"], outcomes["full"]
    assert reused[0] == full[0] and reused[1] == full[1] and reused[3] == full[3]
    assert reused[4] == full[4]  # byte-identical sporting, Saved and draft rows
    # The reused Execute skips exactly its pre-write context and preparation.
    assert full[2]["context"] - reused[2]["context"] == 1
    assert (reused[2]["prepare"], full[2]["prepare"]) == (0, 1)


def test_any_commit_between_preview_and_execute_takes_the_full_path(tmp_path, tour_source, monkeypatch):
    path = tmp_path / "commit.db"
    _copy(tour_source, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        request, _ = _preview(server, command(inspect(server), "transition"))
        _commit_elsewhere(path)
        counts = _counted(monkeypatch)
        code, body = _execute(server, request)
        assert code == 201, body
        assert counts["prepare"] == 1  # prepared again from its own snapshot


def test_changed_input_after_preview_is_still_rejected_as_stale(tmp_path, tour_source):
    path = tmp_path / "stale.db"
    _copy(tour_source, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        view = inspect(server)
        first, _ = _preview(server, _edition(view, "first-cup"))
        second, _ = _preview(server, _edition(view, "second-cup"))
        code, body = _execute(server, second)
        assert code == 201, body
        # The first review is of a Tour that no longer exists.
        code, body = _execute(server, first)
        assert code == 409, body
        assert "first-cup" not in json.dumps(inspect(server)["state"])


def test_preview_is_used_once_and_only_for_its_exact_command(tmp_path, tour_source, monkeypatch):
    path = tmp_path / "exact.db"
    _copy(tour_source, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        view = inspect(server)
        request, _ = _preview(server, command(view, "transition"))
        # Same action, another identity: never the reviewed value.
        other = {**request, "command": {**request["command"], "command_id": "transition-other"}}
        counts = _counted(monkeypatch)
        code, body = _execute(server, other)
        assert code == 409 and "stale" in json.dumps(body), body
        assert counts["prepare"] == 1
        # The offer was consumed by that attempt: the original also prepares again.
        code, body = _execute(server, request)
        assert code == 201, body
        assert counts["prepare"] == 2


def test_failed_reused_execute_rolls_back_and_its_retry_is_identical(tmp_path, tour_source, monkeypatch):
    from beta_engine.application import calendar_tour_service as service

    outcomes = {}
    for mode in ("failed-then-retried", "control"):
        path = tmp_path / f"{mode}.db"
        _copy(tour_source, path)
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            request, _ = _preview(server, command(inspect(server), "transition"))
            if mode == "failed-then-retried":
                before = _rows(path)

                def fail(name):
                    if name == "after_tour_write":
                        raise ValueError("injected failure after the reused write")

                with monkeypatch.context() as patch:
                    patch.setattr(service, "_fault_injection_point", fail)
                    code, body = _execute(server, request)
                assert code == 409 and "injected" in json.dumps(body), body
                assert _rows(path) == before  # nothing committed
            code, body = _execute(server, request)
            assert code == 201, body
        outcomes[mode] = (body, _rows(path))
    assert outcomes["failed-then-retried"] == outcomes["control"]


def test_native_start_takes_its_exact_preview_and_writes_the_identical_parent(tmp_path, tour_source, monkeypatch):
    outcomes = {}
    for mode in ("reuse", "full", "commit"):
        path = tmp_path / f"start-{mode}.db"
        _copy(tour_source, path)
        with monkeypatch.context() as patch:
            if mode == "full":
                _force_full_path(patch)
            with ApiServer(database_url=f"sqlite:///{path}") as server:
                cmd = reviewed(server, _TARGET, name="confirmation-reuse")
                if mode == "commit":
                    _commit_elsewhere(path)
                counts = _counted(patch)
                planned = []
                original = native.NativeFullSimulationDriver.prepare_full_simulation

                def prepare(*args, _original=original, _counts=counts, _planned=planned, **kwargs):
                    # Only the start transaction; the worker's step runs later.
                    before = _counts["native_context"]
                    try:
                        return _original(*args, **kwargs)
                    finally:
                        _planned.append(_counts["native_context"] - before)

                patch.setattr(native.NativeFullSimulationDriver, "prepare_full_simulation", prepare)
                task = start(server, cmd)
                assert task["checkpoint"] == "native_manual_save_required", task
        outcomes[mode] = (planned, _parent(path, cmd["command_id"]))
    assert outcomes["reuse"][1] == outcomes["full"][1] == outcomes["commit"][1]
    # One start transaction each; the identical idempotent retry plans nothing.
    assert (outcomes["reuse"][0], outcomes["full"][0], outcomes["commit"][0]) == ([0], [1], [1])


def test_native_start_after_a_changed_source_is_still_stale(tmp_path, tour_source):
    path = tmp_path / "start-stale.db"
    _copy(tour_source, path)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        cmd = reviewed(server, _TARGET, name="confirmation-stale")
        code, body = _execute(server, _preview(server, _edition(inspect(server), "late-cup"))[0])
        assert code == 201, body
        save_tour(server)
        code, ack = _request(
            "POST", server.base_url + "/admin/runs/run/branches/branch/authoritative-simulation/full-simulation/tasks",
            {"request_id": "start-confirmation-stale", "command": cmd},
        )
        assert code == 409, ack
        assert "stale" in str(ack)


def test_reviews_run_with_the_cyclic_collector_paused(tmp_path, tour_source, monkeypatch):
    seen = []
    for owner, name in ((native, "native_context"), (CalendarTourService, "_prepare")):
        original = getattr(owner, name)

        def wrapper(*args, _original=original, **kwargs):
            seen.append(gc.isenabled())
            return _original(*args, **kwargs)

        monkeypatch.setattr(owner, name, wrapper)
    path = tmp_path / "gc.db"
    _copy(tour_source, path)
    assert gc.isenabled()
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        reviewed(server, _TARGET, name="gc-review")
        _preview(server, command(inspect(server), "transition"))
    assert seen and not any(seen)
    assert gc.isenabled()


def test_commit_token_changes_for_every_other_writer_and_never_for_readers(tmp_path):
    from sqlalchemy import text

    from beta_engine.infrastructure.db.engine import (
        DatabaseSettings,
        create_sqlite_engine,
    )

    path = tmp_path / "observer.db"
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    with engine.begin() as connection:
        connection.execute(text("create table t (x)"))
    first = observer.commit_token(engine)
    assert first is not None and observer.commit_token(engine) == first
    with engine.connect() as connection:
        connection.execute(text("select * from t")).all()
        connection.execute(text("BEGIN IMMEDIATE"))
        connection.execute(text("insert into t values (1)"))
        assert observer.commit_token(engine) == first  # uncommitted
        connection.rollback()
    assert observer.commit_token(engine) == first
    with sqlite3.connect(path) as other:  # another connection, as another process would
        other.execute("insert into t values (2)")
    second = observer.commit_token(engine)
    assert second != first
    if os.name != "nt":  # Windows cannot replace a file with open handles
        # A replaced database file is never the same database.
        replacement = tmp_path / "replacement.db"
        _copy(path, replacement)
        replacement.replace(path)
        assert observer.commit_token(engine) not in {first, second, None}
    third = observer.commit_token(engine)
    engine.dispose()  # closes the observer; a later use gets a new identity
    assert observer.commit_token(engine) not in {third, None}
    engine.dispose()
    memory = create_sqlite_engine(DatabaseSettings(url="sqlite://"))
    assert observer.commit_token(memory) is None
    assert observer.commit_token(object()) is None


def test_offer_requires_the_same_key_and_an_unchanged_token(tmp_path):
    from beta_engine.infrastructure.db.engine import (
        DatabaseSettings,
        create_session_factory,
        create_sqlite_engine,
    )

    path = tmp_path / "offer.db"
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    with engine.begin() as connection:
        connection.exec_driver_sql("create table t (x)")

    class Repository:
        _session_factory = create_session_factory(engine)

    repository = Repository()
    key = reuse.operation_key("kind", "run", "branch", {"command_id": "a"})
    other_branch = reuse.operation_key("kind", "run", "fork", {"command_id": "a"})
    reuse.remember(repository, key, reuse.observe(repository), "value")
    assert reuse.take(repository, other_branch) is None
    assert reuse.take(repository, key) == "value"
    assert reuse.take(repository, key) is None  # once
    reuse.remember(repository, key, reuse.observe(repository), "value")
    with sqlite3.connect(path) as other:
        other.execute("insert into t values (1)")
    assert reuse.take(repository, key) is None
    reuse.remember(repository, key, None, "value")  # no proof, no offer
    assert reuse.take(repository, key) is None
    engine.dispose()
