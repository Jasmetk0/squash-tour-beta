"""Sudden process termination and concurrent engine instances on real SQLite.

A separate real server process (``tests.support.crash_server``) ends with
``os._exit`` at a chosen transaction phase of Execute or Save: the first write,
just before COMMIT, or just after COMMIT before any reply. A fresh server then
reopens the same file. SQLite must expose either the complete previous or the
complete new state (never a mixture), the database must pass
``integrity_check``, and repeating the identical command must converge on the
uninterrupted control result without a duplicate match or Saved Revision.

Two independent server processes on one database are the multi-instance case:
the same Execute or Save sent to both at once must take effect exactly once.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tests.api.test_storage_fault_resilience_http import (
    _execute_request,
    _save_request,
    call,
    deterministic_ids,
    history,
    prepared,  # noqa: F401 - shared module-scoped prepared database fixture
)
from tests.api.test_calendar_tour_flow import inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _free_port
from beta_engine.infrastructure.db.storage_health import inspect_storage
from tests.support.crash_server import CRASH_EXIT_CODE
from tests.support.storage_faults import compact_copy, integrity, logical_dump

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]

ROOT = Path(__file__).resolve().parents[2]
ID_START = 1_000_000


class EngineProcess:
    def __init__(self, database: Path, *, phase="none", suffix="-", directory: Path):
        self.database, self.phase, self.suffix = database, phase, suffix
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.log_path = directory / f"engine-{self.port}.log"

    def __enter__(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), str(ROOT)])
        self.log = self.log_path.open("wb")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "tests.support.crash_server", f"sqlite:///{self.database}",
             str(self.port), self.phase, self.suffix, str(ID_START)],
            cwd=ROOT, env=env, stdout=self.log, stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and self.process.poll() is None:
            try:
                if call("GET", self.base_url + "/health")[0] == 200:
                    return self
            except OSError:
                time.sleep(0.1)
        self.__exit__()
        raise AssertionError(self.log_path.read_text(errors="replace")[-3000:])

    def __exit__(self, *_):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=30)
        self.log.close()


def _control(prepared_db, tmp_path, monkeypatch, operation):
    database = tmp_path / f"control-{operation}.db"
    compact_copy(prepared_db, database)
    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            if operation == "execute":
                body = _execute_request(server, "crash-match")
                status, result, _ = call("POST", tour_url(server) + "/execute", body)
            else:
                status, result, _ = call("POST", tour_url(server) + "/save", _save_request(server))
            assert status == 201, result
            return inspect(server), history(server)


def _comparable(view, saved_history):
    """Everything except wall-clock and process-random Saved identities."""
    ignored = {"saved_head_revision_id", "saved_head_sequence"}
    kinds = [(r["sequence"], r["kind"], r["parent_revision_id"] is None) for r in saved_history["saved_revisions"]]
    return {k: v for k, v in view.items() if k not in ignored}, kinds


def _base_database(source, tmp_path, monkeypatch, operation):
    """The database the operation starts from; Save needs a committed unsaved change."""
    if operation == "execute":
        return source
    base = tmp_path / "unsaved.db"
    compact_copy(source, base)
    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{base}") as server:
            body = _execute_request(server, "crash-match")
            assert call("POST", tour_url(server) + "/execute", body)[0] == 201
    return base


def _request_body(engine, operation):
    return _execute_request(engine, "crash-match") if operation == "execute" else _save_request(engine)


def _suffix(operation):
    return "/execute" if operation == "execute" else "/save"


def _crash_once(database, operation, phase):
    """Send the command to a server process that dies at ``phase``; return the body."""
    suffix = _suffix(operation)
    with EngineProcess(database, phase=phase, suffix=suffix, directory=database.parent) as engine:
        body = _request_body(engine, operation)
        with pytest.raises(OSError):  # connection reset/closed: no reply at all
            call("POST", tour_url(engine) + suffix, body)
        assert engine.process.wait(timeout=60) == CRASH_EXIT_CODE
    return body


def _assert_intact_after_crash(database, before, phase):
    # The offline, read-only storage check is what an operator runs before restarting.
    report = inspect_storage(database, integrity="full")
    assert report["integrity"] == {"mode": "full", "ok": True, "messages": ["ok"]}
    assert integrity(database) == [("ok",)]
    committed = phase == "after_commit"
    # After COMMIT the commit itself is durable; otherwise nothing of the
    # interrupted transaction survived.
    assert (logical_dump(database) != before) is committed


# After COMMIT the command was already applied: an exact replay or a
# stale-input conflict, never a second match or a second Saved Revision.
_RETRY_STATUSES = {"first_write": (201,), "before_commit": (201,), "after_commit": (201, 409)}


_CRASH_CASES = [
    (operation, phase)
    for operation in ("execute", "save")
    for phase in ("first_write", "before_commit", "after_commit")
]


@pytest.mark.parametrize("case", _CRASH_CASES, ids=["-".join(case) for case in _CRASH_CASES])
def test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect(
    prepared, tmp_path, monkeypatch, case,  # noqa: F811
):
    operation, phase = case
    base = _base_database(prepared, tmp_path, monkeypatch, operation)
    expected_view, expected_history = _control(base, tmp_path, monkeypatch, operation)

    database = tmp_path / "crash.db"
    compact_copy(base, database)
    before = logical_dump(database)
    suffix = _suffix(operation)
    body = _crash_once(database, operation, phase)
    _assert_intact_after_crash(database, before, phase)

    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            status, result, _ = call("POST", tour_url(server) + suffix, body)
            assert status in _RETRY_STATUSES[phase], result
            assert _comparable(inspect(server), history(server)) == _comparable(expected_view, expected_history)
    assert integrity(database) == [("ok",)]


def test_two_engine_instances_on_one_database_apply_each_command_exactly_once(
    prepared, tmp_path, monkeypatch,  # noqa: F811
):
    expected_view, expected_history = _control(prepared, tmp_path, monkeypatch, "execute")
    database = tmp_path / "shared.db"
    compact_copy(prepared, database)
    with EngineProcess(database, directory=tmp_path) as first, EngineProcess(database, directory=tmp_path) as second:
        body = _execute_request(first, "crash-match")
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(
                lambda engine: call("POST", tour_url(engine) + "/execute", body)[:2], (first, second)))
        codes = sorted(code for code, _ in outcomes)
        assert codes in ([201, 201], [201, 409]), outcomes
        if codes == [201, 201]:
            assert outcomes[0][1] == outcomes[1][1]  # one result, replayed
        assert _comparable(inspect(first), history(first))[0] == _comparable(expected_view, expected_history)[0]
        assert inspect(second)["tour_fingerprint"] == expected_view["tour_fingerprint"]

        saves_before = len(history(first)["saved_revisions"])
        save_body = _save_request(first)
        with ThreadPoolExecutor(max_workers=2) as pool:
            saves = list(pool.map(
                lambda engine: call("POST", tour_url(engine) + "/save", save_body)[:2], (first, second)))
        assert sorted(code for code, _ in saves) == [201, 409], saves
        assert len(history(second)["saved_revisions"]) == saves_before + 1
        assert inspect(first)["saved"] and inspect(second)["saved"]
    assert integrity(database) == [("ok",)]

