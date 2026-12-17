"""Operational deadlines stop only new actions in the actual native auto runner."""

import argparse
from datetime import UTC, datetime

import pytest

from tests.support.gen2_managed import call, create, route, serve_managed
from tools.gen2_managed_auto_runner import (
    Control,
    ManagedTour,
    Policy,
    parse_deadline,
    run,
)


def test_deadline_is_an_explicit_instant():
    assert parse_deadline("2026-12-18T08:30:00+01:00") == datetime(2026, 12, 18, 7, 30, tzinfo=UTC)
    with pytest.raises(argparse.ArgumentTypeError):
        parse_deadline("2026-12-18T08:30:00")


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
