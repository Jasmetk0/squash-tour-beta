"""A successful retry must not fill gaps in a partially damaged prestart commit."""

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import select

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.models import TournamentApplicationSubmissionAuthorityModel
from beta_engine.infrastructure.db.tournament_application_submissions import _insert, _load
from tests.api.test_automatic_prestart_validation import URL, _damage_audit, _history_records
from tests.api.test_prestart_eligibility import prepare, save_packages
from tests.api.test_prestart_entry import apply_history, dump
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical


def _preview(url, request):
    code, view = _request("POST", url + "preview", request)
    assert code == 200, view
    commit = request.copy()
    for key in ("entry_slot_fingerprint", "position_fingerprint", "validation_fingerprint"):
        commit["expected_" + key] = view[key]
    return view, commit


def _prepare(path, *, invalid_only=False):
    clock = RunCalendar(61, 37, 2000, 3)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        life, root, _, notice, _ = prepare(server, clock)
        at = entry_position(clock, -7)
        _, _, records = _history_records(life, at, notice, None)
        apply_history(root, records[1:] if invalid_only else records, "actions")
        request = {
            "expected_week": at.model_dump(mode="json"),
            "expected_revision_id": save_packages(server)["revision_id"],
            "decision_slot_ordinal": 1,
        }
        url = server.base_url + URL
        view, commit = _preview(url, request)
        assert not view["already_applied"]
        code, reply = _request("POST", url + "commit", commit)
        assert code == 200 and not reply["already_applied"], reply
        assert reply["valid_submission_count"] == (0 if invalid_only else 1)
        return path, request, commit, reply


@pytest.fixture(scope="module")
def applied(tmp_path_factory):
    return _prepare(tmp_path_factory.mktemp("automatic") / "source.db")


@pytest.fixture
def isolated(tmp_path, applied):
    original, request, commit, reply = applied
    path = tmp_path / "entry.db"
    with closing(sqlite3.connect(original.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(path)) as dst:
            src.backup(dst)
    return path, request, commit, reply


def _damage(server, path, case):
    if case == "audit":
        _damage_audit(server)
    elif case == "extra":
        with server.app.state.runtime.repository._session_factory.begin() as session:
            row = session.scalar(select(TournamentApplicationSubmissionAuthorityModel))
            _insert(session, _load(row).model_copy(update={"application_id": "unexpected"}))
    else:
        with sqlite3.connect(path) as db:
            if case == "slot":
                removed = db.execute("DELETE FROM run_entry_decision_slot_authorities")
            else:
                removed = db.execute("DELETE FROM tournament_application_submission_authorities")
            assert removed.rowcount == 1


@pytest.mark.parametrize("case", ["slot", "submission", "extra", "audit"])
def test_missing_or_unexpected_authority_is_never_repaired_by_retry(isolated, case):
    path, request, commit, _ = isolated
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        url = server.base_url + URL
        assert _preview(url, request)[0]["already_applied"]
        _damage(server, path, case)
        before = dump(path)
        preview = _request("POST", url + "preview", request)
        retry = _request("POST", url + "commit", commit)
        assert (preview[0], retry[0], dump(path) == before) == (409, 409, True)


def test_confirmed_retry_before_and_after_save_checks_the_head(isolated):
    path, request, commit, reply = isolated
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        url = server.base_url + URL
        before = dump(path)
        assert _request("POST", url + "commit", commit) == (200, reply | {"already_applied": True})
        stale = commit | {"expected_position_fingerprint": "0" * 64}
        assert _request("POST", url + "commit", stale)[0] == 409
        assert dump(path) == before
        head = save_packages(server)["revision_id"]
        before = dump(path)
        assert _request("POST", url + "commit", commit)[0] == 409
        fresh, retry = _preview(url, request | {"expected_revision_id": head})
        assert fresh["already_applied"] and fresh["validations"] == reply["validations"]
        code, second = _request("POST", url + "commit", retry)
        assert code == 200 and second["already_applied"], second
        assert second["valid_submission_count"] == 1
        assert dump(path) == before


def test_rejected_application_has_no_missing_submission(tmp_path):
    path, _, commit, reply = _prepare(tmp_path / "invalid.db", invalid_only=True)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        before = dump(path)
        assert _request("POST", server.base_url + URL + "commit", commit) == (
            200, reply | {"already_applied": True}
        )
        assert dump(path) == before
