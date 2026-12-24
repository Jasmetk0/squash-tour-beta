"""Small policy/authority controls; actual sport belongs to the reviewed W1 witness."""

from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2 import fax_w1_completion as completion
from beta_engine.experiment_gen2.l5store import FAX_W1_COMPLETION_SAVE, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from tests.experiment_gen2.test_fax_w1_pilot_authority import _append, _forged_prefix


def _match(eid, match):
    return Record(edition_id=eid, match_id=match)


def _slot(number, *matches):
    return GlobalSlot.model_construct(
        number=number,
        week=Record(ordinal=0),
        scheduled=matches,
        accepted=matches,
    )


def _authority(eid):
    return Record(
        edition=Record(edition_id=eid, week=Record(ordinal=0)),
        canonical_binding=Record(
            schedule=NativeCanonicalRoundSchedule(qualification=(1, 2), main=(3, 5)),
            source_event=Record(start_season_week=1),
        ),
        result_confirmed=False,
    )


def _position():
    left, right = _authority("first"), _authority("second")
    week = Record(ordinal=0)
    checkpoint = Record(
        week=week, events=(_slot(1, _match("first", "a"), _match("second", "b")),)
    )
    tour = Record(week=week, editions=(left, right), rankings=("W1",), transitions=())
    return Record(
        _fax_draws=("first", "second"),
        signed=tour,
        saved=checkpoint,
        header={"sequence": 12},
    )


def _command(action, edition=None):
    return CalendarTourCommand(
        action=action,
        command_id="control",
        expected_saved_head="saved",
        expected_checkpoint_fingerprint="0" * 64,
        edition_id=edition,
        operator_label="control",
        audit_reason="Synthetic structural-only command",
    ).model_dump(mode="json")


def test_completion_accepts_one_exact_next_slot_and_rejects_later_number(monkeypatch):
    runtime = _position()
    due = ((runtime.signed.editions[0], 0, ("p1", "p2")),)
    monkeypatch.setattr(completion, "next_schedule", lambda *_: (2, due, None))
    runtime.state = runtime.signed
    runtime.cp = Record(
        week=runtime.saved.week,
        events=runtime.saved.events + (_slot(2, _match("first", "c")),),
    )
    command = _command("next-slot")
    completion.require_completion_successor(runtime, command)
    runtime.cp.events = runtime.saved.events + (_slot(3, _match("first", "c")),)
    with pytest.raises(G2IntegrityError, match="exact scheduled slot"):
        completion.require_completion_successor(runtime, command)


@pytest.mark.parametrize(
    ("action", "edition", "message"),
    [
        ("confirm-result", "foreign", "only the next slot"),
        ("confirm-result", "first", "Play all reviewed"),
        ("transition", None, "only the next slot"),
    ],
)
def test_completion_refuses_foreign_early_or_next_week(
    monkeypatch, action, edition, message
):
    runtime = _position()
    due = ((runtime.signed.editions[0], 0, ("p1", "p2")),)
    monkeypatch.setattr(completion, "next_schedule", lambda *_: (2, due, None))
    command = CalendarTourCommand.model_validate(_command(action, edition))
    with pytest.raises(G2Unsupported, match=message):
        completion.require_completion_command(runtime, command)


def test_completion_cannot_skip_original_three_saves(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        head = _forged_prefix(store)
        _append(store, head, 10, FAX_W1_COMPLETION_SAVE, steps=("forged",))
        with pytest.raises(G2IntegrityError, match="one bounded Saved step"):
            store.authenticated_lineage("run", "branch")


def test_terminal_contributions_match_stock_and_do_not_publish(monkeypatch):
    runtime = _position()
    left, right = runtime.signed.editions
    left.tournament_fingerprint = "terminal"
    left.model_copy = lambda *, update: Record(**(vars(left) | update))
    runtime.saved.tournaments = (Record(tournament_id="first"),)
    runtime.cp = runtime.saved
    rows = [
        {"player_id": "p1", "main_points": 3, "first_publication_week": {"week": 2}}
    ]
    monkeypatch.setattr(completion, "next_schedule", lambda *_: (None, (), None))
    monkeypatch.setattr(
        completion,
        "edition_results",
        lambda *_: [Record(model_dump=lambda **_: rows[0])],
    )
    receipt = Record(command_id="control", result={"results": rows})
    runtime.state = Record(
        **(
            vars(runtime.signed)
            | {
                "editions": (left.model_copy(update={"result_confirmed": True}), right),
                "receipts": (receipt,),
            }
        )
    )
    command = _command("confirm-result", "first")
    completion.require_completion_successor(runtime, command)
    receipt.result = {"results": []}
    with pytest.raises(G2IntegrityError, match="terminal contributions"):
        completion.require_completion_successor(runtime, command)
    receipt.result = {"results": rows}
    runtime.state.rankings = ("W1", "W2")
    with pytest.raises(G2IntegrityError, match="cannot advance or publish"):
        completion.require_completion_successor(runtime, command)
