"""A reviewed W1 keeps exactly the stock Entry component bytes without SQL."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.application_submission_authority import (
    TournamentApplicationSubmissionAuthority,
)
from beta_engine.experiment_gen2 import fax_w1_mirrorless as subject
from beta_engine.experiment_gen2.l5store import digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import FaxW1PilotRuntime


def _runtime():
    scope = {"run_id": "run", "branch_id": "branch"}
    row = TournamentApplicationSubmissionAuthority(
        **scope,
        schema_version="tournament_application_submission_authority.v3",
        application_id="application",
        event_id="event-1",
        player_id="player",
        entry_window="main",
        submission_week=entry_position(RunCalendar.fax_default(), -7),
        decision_slot_ordinal=1,
        nr_tie_break_token="tie-break",
        validation_authority_id="validation",
        validation_authority_fingerprint="e" * 64,
        provenance="Verified historical application",
    )
    rows = [row.model_dump(mode="json")]
    submissions = {"fingerprint": digest_text(u_text(rows)), "submissions": rows}
    return SimpleNamespace(
        **scope,
        source=None,
        _fax_draws=("event-1", "event-2"),
        state=SimpleNamespace(week=SimpleNamespace(ordinal=0)),
        header={
            "sequence": 9,
            "components": {subject.SUBMISSIONS: digest_text(u_text(submissions))},
        },
        payload={"content": {subject.SUBMISSIONS: submissions}},
    )


def test_first_non_slot_repeats_stock_empty_capture_and_later_keeps_it():
    runtime = _runtime()
    before = deepcopy(runtime.payload)
    projection = subject.ReviewedW1Projection(runtime)
    captured = projection.capture(runtime)
    assert captured == {
        subject.TRIGGERS: {"fingerprint": digest_text("[]"), "triggers": []}
    }
    assert runtime.payload == before
    runtime.payload["content"].update(captured)
    runtime.header["components"][subject.TRIGGERS] = digest_text(
        u_text(captured[subject.TRIGGERS])
    )
    runtime.header["sequence"] = 10
    assert projection.capture(runtime) == {}


@pytest.mark.parametrize(
    "change", ["source", "present-empty-source", "submissions", "triggers", "week"]
)
def test_w1_projection_refuses_unsupported_signed_inputs(change):
    runtime = _runtime()
    projection = subject.ReviewedW1Projection(runtime)
    if change == "source":
        runtime.source = object()
    elif change == "present-empty-source":
        runtime.payload["content"]["run_prospect_source"] = None
    elif change == "submissions":
        runtime.payload["content"][subject.SUBMISSIONS]["submissions"].clear()
    elif change == "triggers":
        runtime.payload["content"][subject.TRIGGERS] = None
    else:
        runtime.state.week.ordinal = 1
    with pytest.raises(G2IntegrityError):
        projection.capture(runtime)


def test_transition_only_uses_the_existing_session_fallback():
    projection = Mock()
    mirror = Mock()
    proxy = SimpleNamespace(
        _without_stock_mirror=True,
        _reviewed_w1_projection=projection,
        _ensure_transition_mirror=Mock(return_value=mirror),
    )
    for action in ("adopt-saved-draw", "next-slot", "confirm-result"):
        assert (
            FaxW1PilotRuntime._command_session(proxy, SimpleNamespace(action=action))
            is None
        )
    proxy._ensure_transition_mirror.assert_not_called()
    assert (
        FaxW1PilotRuntime._command_session(proxy, SimpleNamespace(action="transition"))
        is mirror.session
    )
    proxy._ensure_transition_mirror.assert_called_once_with()


def test_stock_mirror_remains_the_default():
    runtime = object.__new__(FaxW1PilotRuntime)
    runtime.mirror = Mock()
    assert not runtime._without_stock_mirror
    assert (
        runtime._command_session(SimpleNamespace(action="adopt-saved-draw"))
        is runtime.mirror.session
    )


def test_a_signed_empty_component_is_not_the_original_absent_stage_nine():
    runtime = _runtime()
    empty = {"fingerprint": digest_text("[]"), "triggers": []}
    runtime.payload["content"][subject.TRIGGERS] = empty
    runtime.header["components"][subject.TRIGGERS] = digest_text(u_text(empty))
    with pytest.raises(G2IntegrityError, match="already has Tour entry triggers"):
        subject.ReviewedW1Projection(runtime)
