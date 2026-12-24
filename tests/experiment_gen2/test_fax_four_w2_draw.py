"""Focused exact W2 source/transition controls without playing games."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.experiment_gen2 import fax_four_w2_draw as selector
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import FAX_SETUP_SCHEMA
from beta_engine.experiment_gen2.ledger import G2IntegrityError

_CLOCK = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")
_W1 = entry_position(_CLOCK, 0)
_W2 = entry_position(_CLOCK, 1)
_003 = selector.FOUR_W2_PLAY_ID
_004 = selector.FOUR_W2_DRAW_ID
_W1_SOURCE = ("w1-original-003", "a" * 64)
_W2_SOURCE = ("w2-publication", "b" * 64)
_W2_NEXT = ("w2-saved-004", "c" * 64)


def _authority(eid, source, ordinal):
    return SimpleNamespace(
        edition=SimpleNamespace(edition_id=eid, week=entry_position(_CLOCK, ordinal)),
        canonical_binding=SimpleNamespace(
            saved_revision_id=source[0], saved_content_hash=source[1]
        ),
        result_confirmed=False,
        tournament_fingerprint=None,
        draw=object(),
    )


@pytest.fixture
def case(monkeypatch):
    ranks = SimpleNamespace(fingerprint="r" * 64)
    transition = SimpleNamespace(
        completed_week=_W1, target_week=_W2, ranking_fingerprint=ranks.fingerprint
    )
    sport = CalendarNativeSportingWeek.model_construct(advance=transition)
    retained = _authority(_003, _W1_SOURCE, 1)
    followup = _authority(_004, _W2_SOURCE, 2)
    state = SimpleNamespace(
        week=_W2,
        slot_cursor=0,
        transitions=(transition,),
        rankings=(object(), ranks),
        editions=(retained,),
    )
    checkpoint = SimpleNamespace(week=_W2, events=(sport,))
    proof = SimpleNamespace(
        head=_W2_SOURCE,
        allowed_review_heads=(_W1_SOURCE, _W2_SOURCE, _W2_NEXT),
        competition_root=SimpleNamespace(week=_W1),
        checkpoint_fingerprint="w2-checkpoint",
    )
    runtime = SimpleNamespace(
        signed=state,
        state=state,
        saved=checkpoint,
        pending=[],
        header={
            "payload_schema_version": FAX_SETUP_SCHEMA,
            "components": {CP_KEY: "cp"},
        },
        store=Mock(),
        _authenticated_fax_four_w2_draw=selector.AuthenticatedFaxFourW2Draw(
            proof,
            _W1_SOURCE,
            "older-w1-checkpoint",
            _W2_SOURCE,
        ),
    )
    runtime.store.get_json.return_value = {"seqs": {"cp.events": {"count": 9}}}
    lineage = {
        _W1_SOURCE: {"sequence": 11},
        _W2_SOURCE: {
            "sequence": 22,
            "checkpoint_fingerprint": proof.checkpoint_fingerprint,
        },
        _W2_NEXT: {"sequence": 23},
    }
    source003 = SimpleNamespace(draw=retained.draw)
    source004 = SimpleNamespace(
        draw=followup.draw, source_event=SimpleNamespace(season="2000/2001")
    )
    p003 = SimpleNamespace(source=source003)
    p004 = SimpleNamespace(source=source004, fingerprint="approved-004")
    freeze = Mock(side_effect=lambda *_a, **kw: p003 if kw["play_week"] == 2 else p004)
    monkeypatch.setattr(selector, "_w1_owner", lambda _: proof)
    monkeypatch.setattr(selector, "_review_season", lambda *_: "2000/2001")
    monkeypatch.setattr(selector, "pending_entry", lambda _: {})
    monkeypatch.setattr(selector, "_review_ancestry", lambda *_a, **_kw: lineage)
    monkeypatch.setattr(selector, "_frozen_source_plan", freeze)
    schedule = Mock()
    schedule.model_dump.return_value = {"qualification": [1], "main": [4]}
    monkeypatch.setattr(selector, "opening_schedule", lambda _: schedule)
    bind = Mock(
        side_effect=lambda plan, _: (
            retained.canonical_binding if plan is p003 else followup.canonical_binding
        )
    )
    monkeypatch.setattr(
        selector, "NativeCanonicalDrawBinding", SimpleNamespace(from_plan=bind)
    )
    return SimpleNamespace(
        runtime=runtime, proof=proof, followup=followup, freeze=freeze
    )


def test_only_004_is_due_and_both_physical_source_weeks_are_pinned(case):
    runtime, freeze = case.runtime, case.freeze
    assert selector.four_w2_adoption_inputs(runtime) == [
        {
            "season": "2000/2001",
            "event_id": _004,
            "source_plan_fingerprint": "approved-004",
            "schedule": {"qualification": [1], "main": [4]},
        }
    ]
    older, current = freeze.call_args_list
    assert older.args[-2:] == (_W1_SOURCE, _003)
    assert older.kwargs == {
        "source_week": _W1,
        "checkpoint_fingerprint": "older-w1-checkpoint",
        "checkpoint_events": 0,
        "play_week": 2,
    }
    assert current.args[-2:] == (_W2_SOURCE, _004)
    assert current.kwargs == {
        "source_week": _W2,
        "checkpoint_fingerprint": "w2-checkpoint",
        "checkpoint_events": 9,
        "play_week": 3,
    }
    with pytest.raises(ValueError, match="Only WT-004"):
        selector.four_w2_plan(runtime, _003)


def test_pending_live_entry_is_a_blocker_not_a_synthetic_receipt(case, monkeypatch):
    pending = Mock(
        return_value={"pending_opening_entry": {"requires_live_decisions": True}}
    )
    monkeypatch.setattr(selector, "pending_entry", pending)
    with pytest.raises(ValueError, match="Resolve and Save the actual live W2 Entry"):
        selector.four_w2_required_draws(case.runtime)
    pending.assert_called_once_with(case.runtime)
    case.freeze.assert_not_called()


@pytest.mark.parametrize(
    "mutated", ["later-cursor", "missing-003", "future-003-source", "no-transition"]
)
def test_w2_refuses_false_temporal_or_ownership_context(case, mutated):
    r = case.runtime
    if mutated == "later-cursor":
        r.signed.slot_cursor = 1
    elif mutated == "missing-003":
        r.signed.editions = ()
    elif mutated == "future-003-source":
        binding = r.signed.editions[0].canonical_binding
        binding.saved_revision_id, binding.saved_content_hash = _W2_SOURCE
    else:
        r.signed.transitions = ()
    with pytest.raises(G2IntegrityError):
        selector.four_w2_required_draws(r)
    case.freeze.assert_not_called()


def test_consumed_004_stays_bound_to_publication_and_cannot_readopt(case):
    r = case.runtime
    case.proof.head = _W2_NEXT
    r.signed.editions = (*r.signed.editions, case.followup)
    assert selector.four_w2_required_draws(r) == ()
    assert case.freeze.call_args.args[-2:] == (_W2_SOURCE, _004)
    with pytest.raises(ValueError, match="not due"):
        selector.four_w2_plan(r, _004)
