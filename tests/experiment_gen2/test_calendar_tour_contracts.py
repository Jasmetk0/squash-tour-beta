"""The native command DTOs must not depend on ORM or the legacy writer."""

import hashlib
import subprocess
import sys

import pytest
from pydantic import ValidationError

from beta_engine.application.calendar_tour_contracts import (
    CalendarTourCommand,
    CalendarTourCommit,
)
from beta_engine.experiment_gen2.ledger import u_text

pytestmark = pytest.mark.pr_critical

_RAW = {
    "action": "next-slot",
    "command_id": "same-command",
    "expected_saved_head": "saved-v1",
    "expected_checkpoint_fingerprint": "a" * 64,
    "operator_label": "Operator",
    "audit_reason": "Reviewed operation",
}


def test_canonical_reviewed_commit_and_existing_import_identity():
    from beta_engine.application import calendar_tour_service as legacy

    assert legacy.CalendarTourCommand is CalendarTourCommand
    assert legacy.CalendarTourCommit is CalendarTourCommit
    cmd = CalendarTourCommand.model_validate(_RAW)
    request = CalendarTourCommit(
        command=cmd, expected_preview_fingerprint="b" * 64, explicit_confirmation=True
    )
    text = u_text(request.model_dump(mode="json"))
    assert hashlib.sha256(text.encode()).hexdigest() == (
        "dd9386824e864d21b708632811c9188d75191f4c0fc84e73e7b37e359a956884"
    )
    assert CalendarTourCommit.model_validate_json(text) == request
    assert request.command.seed == 1
    assert request.command.data == {}


@pytest.mark.parametrize(
    "change",
    [
        {"expected_saved_head": ""},
        {"expected_checkpoint_fingerprint": "nope"},
        {"action": "other"},
        {"operator_label": ""},
        {"unexpected_field": True},
    ],
)
def test_invalid_command_still_fails(change):
    with pytest.raises(ValidationError):
        CalendarTourCommand.model_validate({**_RAW, **change})


def test_confirmation_false_is_rejected():
    with pytest.raises(ValidationError):
        CalendarTourCommit.model_validate(
            {
                "command": _RAW,
                "expected_preview_fingerprint": "b" * 64,
                "explicit_confirmation": False,
            }
        )


def test_native_command_contracts_import_in_a_process_without_the_writer():
    snippet = """
import sys

class NoWriter:
    def find_spec(self, name, *args):
        if name == 'beta_engine.application.calendar_tour_service' or (
            name.split('.')[0] == 'sqlalchemy'
            or name.startswith('beta_engine.infrastructure.db.')
        ):
            raise AssertionError('unexpected persistence import: ' + name)
sys.meta_path.insert(0, NoWriter())
from beta_engine.application.calendar_tour_contracts import (
    CalendarTourCommand, CalendarTourCommit,
)
assert CalendarTourCommit.model_fields['command'].annotation is CalendarTourCommand
assert 'next-slot' in CalendarTourCommand.model_json_schema()['properties']['action']['enum']
"""
    result = subprocess.run(
        [sys.executable, "-c", snippet], check=False, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
