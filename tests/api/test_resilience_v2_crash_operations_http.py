"""V2: process kill during Week Transition, Season Transition, Restore and Fork.

Each operation was measured to write in exactly one SQLite transaction (Week
and Season Transition 3 writes, Fork 6, Restore 24, one COMMIT each). A real
server process (``tests.support.crash_server``) ends with ``os._exit`` just
before or just after that COMMIT (before any reply); a fresh server reopens
the file. The database must be intact, untouched before COMMIT, and the
identical retry must converge on an uninterrupted control run: a replayed
receipt or a stale conflict, never a second transition, branch or restore.

The Save part shows the read-only ``save-status`` answer that recognises a
Save whose reply was lost, so the Admin never has to guess.
"""

from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup, tour_url
from tests.api.test_crash_phase_recovery_http import EngineProcess, _comparable
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_branch_review_api import confirmed, preview
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_storage_fault_resilience_http import (
    Ids,
    _execute_request,
    _restore_request,
    _save_request,
    call,
    deterministic_ids,
    history,
    prepared,  # noqa: F401 - module-scoped prepared database fixture
    without_wall_clock,
)
from tests.support.crash_server import CRASH_EXIT_CODE
from tests.support.storage_faults import compact_copy, engine_of, integrity, logical_dump

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]


@pytest.fixture(scope="module")
def season_bases(tmp_path_factory):
    """W2 of a 4-week season, and the saved terminal W4 after two real transitions."""
    directory = tmp_path_factory.mktemp("v2-crash-operations")
    source = directory / "source.db"
    bases = {"week": directory / "week.db", "terminal": directory / "terminal.db"}
    with pytest.MonkeyPatch.context() as patch:
        import beta_engine.api.deps as deps

        patch.setattr(deps, "uuid4", Ids())
        with ApiServer(database_url=f"sqlite:///{source}") as server:
            setup(server, RunCalendar(4, 2, 2030, 3))
            compact_copy(source, bases["week"])
            for week in (2, 3):
                execute(server, command(inspect(server), "transition", name=f"v2-finish-{week}"))
                save_tour(server)
            compact_copy(source, bases["terminal"])
        engine_of(server).dispose()
    return bases


def _reviewed_execute(server, action, name):
    cmd = command(inspect(server), action, name=name)
    status, review, _ = call("POST", tour_url(server) + "/preview", cmd)
    assert status == 200, review
    return tour_url(server) + "/execute", {
        "command": cmd, "expected_preview_fingerprint": review["preview_fingerprint"], "explicit_confirmation": True,
    }


def _fork_request(server):
    source, review = preview(server, "run", "branch", inspect(server)["saved_head_revision_id"])
    return server.base_url + "/run-containers/run/branches", confirmed(source, review, "v2-crash-fork")


# operation -> (base, armed path suffix, request builder)
OPERATIONS = {
    "week-transition": ("week", "/execute", lambda s: _reviewed_execute(s, "transition", "v2-crash-week")),
    "season-transition": ("terminal", "/execute", lambda s: _reviewed_execute(s, "season-transition", "v2-season")),
    "restore": ("terminal", "/restore", _restore_request),
    "fork": ("terminal", "/branches", _fork_request),
}
CASES = [(operation, phase) for operation in OPERATIONS for phase in ("before_commit", "after_commit")]


def _branches(server):
    """Every branch of the Run (no listing endpoint exists): name and status."""
    from sqlalchemy import text

    with engine_of(server).connect() as connection:
        rows = connection.execute(text(
            "SELECT display_name, status FROM run_branches WHERE run_id = 'run' ORDER BY display_name"
        )).all()
    return [tuple(row) for row in rows]


def _state(server):
    return _comparable(inspect(server), history(server)), _branches(server)


def _control(base, tmp_path, monkeypatch, operation):
    database = tmp_path / "control.db"
    compact_copy(base, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        url, body = OPERATIONS[operation][2](server)
        status, receipt, _ = call("POST", url, body)
        assert status == 201, receipt
        return _state(server)


def _crash(database, tmp_path, operation, phase):
    suffix = OPERATIONS[operation][1]
    with EngineProcess(database, phase=phase, suffix=suffix, directory=tmp_path) as engine:
        url, body = OPERATIONS[operation][2](engine)
        with pytest.raises(OSError):  # no reply at all
            call("POST", url, body)
        assert engine.process.wait(timeout=60) == CRASH_EXIT_CODE
    return url.replace(engine.base_url, ""), body


@pytest.mark.parametrize("case", CASES, ids=["-".join(case) for case in CASES])
def test_kill_around_commit_of_transition_restore_and_fork_converges_without_duplicates(
    season_bases, tmp_path, monkeypatch, case,
):
    operation, phase = case
    base = season_bases[OPERATIONS[operation][0]]
    expected = _control(base, tmp_path, monkeypatch, operation)

    database = tmp_path / "crash.db"
    compact_copy(base, database)
    before = logical_dump(database)
    path, body = _crash(database, tmp_path, operation, phase)
    assert integrity(database) == [("ok",)]
    assert (logical_dump(database) != before) is (phase == "after_commit")

    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        status, result, _ = call("POST", server.base_url + path, body)
        # Before COMMIT: the retry applies it. After COMMIT: an exact replay
        # (transitions, reviewed fork) or a stale conflict (restore), never twice.
        assert status in ((201,) if phase == "before_commit" else (201, 409)), result
        assert _state(server) == expected
    assert integrity(database) == [("ok",)]


def _unsaved(prepared, tmp_path, monkeypatch):  # noqa: F811
    database = tmp_path / "unsaved.db"
    compact_copy(prepared, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        assert call("POST", tour_url(server) + "/execute", _execute_request(server, "v2-save-match"))[0] == 201
    return database


def _status(url, body):
    query = (f"?expected_draft_version={body['expected_draft_version']}"
             f"&expected_calendar_tour_fingerprint={body['expected_calendar_tour_fingerprint']}")
    status, result, _ = call("GET", url + "/save-status" + query)
    assert status == 200, result
    return result


@pytest.mark.parametrize("phase", ["before_commit", "after_commit"])
def test_save_status_recognises_a_save_whose_reply_was_lost(prepared, tmp_path, monkeypatch, phase):  # noqa: F811
    database = _unsaved(prepared, tmp_path, monkeypatch)
    with EngineProcess(database, phase=phase, suffix="/save", directory=tmp_path) as engine:
        body = _save_request(engine)
        with pytest.raises(OSError):
            call("POST", tour_url(engine) + "/save", body)
        assert engine.process.wait(timeout=60) == CRASH_EXIT_CODE

    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        revisions = len(history(server)["saved_revisions"])
        answer = _status(tour_url(server), body)
        if phase == "before_commit":
            assert answer["status"] == "not_saved" and answer["saved_head_revision_id"] is None
            assert call("POST", tour_url(server) + "/save", body)[0] == 201
            assert len(history(server)["saved_revisions"]) == revisions + 1
        else:
            assert answer["status"] == "saved", answer
            assert answer["saved_head_revision_id"] == inspect(server)["saved_head_revision_id"]
            assert call("POST", tour_url(server) + "/save", body)[0] == 409  # never a duplicate
            assert len(history(server)["saved_revisions"]) == revisions
            earlier = {**body, "expected_draft_version": body["expected_draft_version"] - 1}
            assert _status(tour_url(server), earlier)["status"] == "superseded"
            assert _status(tour_url(server), body) == answer
        # Any further sporting change makes the old request superseded.
        assert call("POST", tour_url(server) + "/execute", _execute_request(server, "v2-after-save"))[0] == 201
        assert _status(tour_url(server), body)["status"] == "superseded"
        assert call("GET", tour_url(server) + "/save-status?expected_draft_version=1"
                    "&expected_calendar_tour_fingerprint=bad")[0] == 422


def test_native_fork_save_status_matches_the_input_fingerprint(tmp_path):
    clock = RunCalendar(7, 1, 2030, 3)
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'fork-save-status.db'}") as server:
        repo, _ = setup(server, clock, 4)
        source = sign_prospects(server, repo, clock)
        branch = fork(server, source["revision_id"])
        tour = Tour(server, branch["branch_id"])
        tour.execute("transition", "fork-save-status-week")
        pending = tour.view()
        body = {
            "expected_draft_version": pending["draft_version"],
            "expected_calendar_tour_fingerprint": pending["tour_fingerprint"],
        }
        assert _status(tour.url, body)["status"] == "not_saved"

        saved = tour.save()
        answer = _status(tour.url, body)
        assert answer["status"] == "saved", answer
        assert answer["saved_head_revision_id"] == saved["revision_id"]
        assert answer["tour_fingerprint"] != body["expected_calendar_tour_fingerprint"]

        different = {**body, "expected_calendar_tour_fingerprint": answer["tour_fingerprint"]}
        assert _status(tour.url, different)["status"] == "superseded"
