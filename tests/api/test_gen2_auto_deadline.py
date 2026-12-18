"""Operational deadlines stop only new actions in the actual native auto runner."""

import argparse
from datetime import UTC, datetime

import pytest

from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_managed_auto_runner import (
    Control,
    ManagedTour,
    Policy,
    Stop,
    parse_deadline,
    run,
)


def test_deadline_is_an_explicit_instant():
    assert parse_deadline("2026-12-18T08:30:00+01:00") == datetime(2026, 12, 18, 7, 30, tzinfo=UTC)
    for value in ("2026-12-18T08:30:00", "0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"):
        with pytest.raises(argparse.ArgumentTypeError):
            parse_deadline(value)


@pytest.mark.parametrize(("marker", "decision"), [
    (b"", None), (b" " * 16, None), (b" pause\n", "pause"), (b"stop\r\n", "stop"),
    (b"pause" + b" " * 11 + b"x", "invalid"),
    (b" " * 16 + b"stop", "invalid"),
    (b" " * 4096, "invalid"),
])
def test_control_checks_the_complete_bounded_marker(tmp_path, marker, decision):
    path = tmp_path / "control"
    path.write_bytes(marker)
    if decision == "invalid":
        with pytest.raises(Stop, match="control_file_invalid"):
            Control(path)()
    else:
        assert Control(path)() == decision


def test_overlong_marker_after_real_preview_preserves_clean_saved_head(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, origin, _):
        career = create(client, "Pause marker before Execute", "synthetic-w52-auto-entry-v1", "night-marker")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        path = tmp_path / "control"
        operations = []

        class MarkerAfterPreview(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                operations.append(operation)
                result = super().request(operation, payload, snapshot=snapshot)
                if operation == "/preview":
                    path.write_bytes(b" " * 16 + b"stop")
                return result

        status = run(MarkerAfterPreview(origin, career["run_id"], career["branch_id"]),
                     Policy(birth["saved_head_revision_id"], 3, 5, 231, True), control=Control(path))
        assert status["reason"] == "control_file_invalid"
        assert status["steps"] == [] and status["saved_position"]
        assert operations == ["", "/preview"]
        assert call(client, "GET", url, 200).json() == birth


def test_deadline_crossed_after_preview_stops_before_execute(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, origin, _):
        career = create(client, "Deadline before Execute", "synthetic-w52-auto-entry-v1", "night-deadline-before")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        early = datetime(2026, 12, 18, 7, 29, tzinfo=UTC)
        deadline = parse_deadline("2026-12-18T08:30:00+01:00")
        current = early

        class CrossAtPreview(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                nonlocal current
                result = super().request(operation, payload, snapshot=snapshot)
                if operation == "/preview":
                    current = deadline
                return result

        status = run(CrossAtPreview(origin, career["run_id"], career["branch_id"]),
                     Policy(birth["saved_head_revision_id"], 3, 5, 231, True),
                     control=Control(deadline=deadline, now=lambda: current))
        assert status["reason"] == "deadline_reached" and status["steps"] == [] and status["saved_position"]
        assert call(client, "GET", url, 200).json() == birth


def test_deadline_after_execute_closes_only_that_verified_save(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, origin, _):
        career = create(client, "Deadline during signed operation", "synthetic-w52-auto-entry-v1", "night-deadline-after")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        current = datetime(2026, 12, 18, 7, 29, tzinfo=UTC)
        deadline = parse_deadline("2026-12-18T08:30:00+01:00")
        observed = []

        class CrossAtExecute(ManagedTour):
            def request(self, operation="", payload=None, *, snapshot=None):
                nonlocal current
                observed.append(operation)
                result = super().request(operation, payload, snapshot=snapshot)
                if operation == "/execute":
                    current = deadline
                return result

        status = run(CrossAtExecute(origin, career["run_id"], career["branch_id"]),
                     Policy(birth["saved_head_revision_id"], 3, 5, 231, True),
                     control=Control(deadline=deadline, now=lambda: current))
        assert status["reason"] == "deadline_reached" and status["saved_position"]
        assert [step["action"] for step in status["steps"]] == ["resolve-live-entry"]
        assert [operation for operation in observed if operation] == ["/preview", "/execute", "/save"]
        saved = call(client, "GET", url, 200).json()
        assert saved["saved"] and saved["saved_head_revision_id"] == status["saved_head"]
