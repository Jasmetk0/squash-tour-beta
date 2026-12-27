"""The native command DTOs must not depend on ORM or the legacy writer."""

import hashlib
import subprocess
import sys
from types import SimpleNamespace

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


def _confirmed_request(value):
    return CalendarTourCommit(
        command=CalendarTourCommand.model_validate({
            **_RAW, "data": {"rows": [{"value": value, "slot": 2}], "label": "Žebříček"},
        }),
        expected_preview_fingerprint="b" * 64, explicit_confirmation=True,
    ).model_dump(mode="json")


def _runtime_with_receipt(request):
    prior = SimpleNamespace(request=request, result={"action": "next-slot", "command_id": "same-command"})
    return SimpleNamespace(
        run_id="tour", receipt_ids={"same-command": prior}, _check_head=lambda: None,
    )


@pytest.mark.parametrize("stored, retry", [(1, True), (False, 0), (1, 1.0), (0.0, -0.0), (True, 1)])
def test_retry_numeric_types_must_match_before_reusing_a_receipt(stored, retry):
    from beta_engine.api.gen2_managed_career_proxy import _retry_response
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime

    original = _confirmed_request(stored)
    incoming = _confirmed_request(retry)
    assert incoming == original  # Structural Python equality alone cannot detect this mismatch.
    assert not CalendarTourCommit.model_validate(incoming).matches_request(original)
    runtime = _runtime_with_receipt(original)
    before = u_text(original)
    assert _retry_response(runtime, incoming, "local", {}) is None
    with pytest.raises(ValueError, match="different payload or confirmation"):
        L2Runtime.execute(runtime, incoming)
    assert u_text(runtime.receipt_ids["same-command"].request) == before


def test_reordered_retry_is_idempotent_for_both_managed_and_native_paths():
    import json

    from beta_engine.api.gen2_managed_career_proxy import _retry_response
    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime

    original = _confirmed_request(1)
    incoming = _confirmed_request(1)
    incoming["command"]["data"] = {"label": "Žebříček", "rows": [{"slot": 2, "value": 1}]}
    assert CalendarTourCommit.model_validate(incoming).matches_request(original)
    runtime = _runtime_with_receipt(original)
    receipt = runtime.receipt_ids["same-command"]
    assert L2Runtime.execute(runtime, incoming) is receipt.result
    response = _retry_response(runtime, incoming, "local", {"X-Position": "unchanged"})
    assert response.status_code == 201 and response.headers["X-Position"] == "unchanged"
    assert json.loads(response.body) == {**receipt.result, "sporting_run_id": "tour"}
    assert "sporting_run_id" not in receipt.result
