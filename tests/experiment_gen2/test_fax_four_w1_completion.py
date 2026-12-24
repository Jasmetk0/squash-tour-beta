"""Small policy controls. No generated population or matches."""

from dataclasses import dataclass, replace
from types import SimpleNamespace as Record

import pytest

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2 import fax_four_w1_completion as guard
from beta_engine.experiment_gen2 import fax_w1_completion as pair
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
    W1_DRAW_IDS,
    W1_PLAY_IDS,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


@dataclass(frozen=True)
class Authority:
    edition: Record
    canonical_binding: Record
    draw: dict
    played_saved_head: str | None = None
    tournament_fingerprint: str | None = None
    result_confirmed: bool = False

    def model_dump(self, **_):
        return {
            "edition": {
                "edition_id": self.edition.edition_id,
                "week": self.edition.week.model_dump(mode="json"),
            },
            "schedule": self.canonical_binding.schedule.model_dump(mode="json"),
            "source": vars(self.canonical_binding.source_event),
            "draw": self.draw,
            "played_saved_head": self.played_saved_head,
            "tournament_fingerprint": self.tournament_fingerprint,
            "result_confirmed": self.result_confirmed,
        }

    def model_copy(self, *, update):
        return replace(self, **update)


def _clock():
    calendar = RunCalendar.fax_default()
    return tuple(
        RunWeekPosition(calendar=calendar, season_index=0, week=week) for week in (1, 2)
    )


def _authority(eid, week, *, materialized=False, confirmed=False):
    schedule = NativeCanonicalRoundSchedule(
        qualification=(1, 2) if eid == W1_PLAY_IDS[0] else (1, 2, 3),
        main=(4, 5, 6, 7, 8),
    )
    return Authority(
        edition=Record(edition_id=eid, week=week),
        canonical_binding=Record(
            schedule=schedule,
            saved_revision_id="bound-source",
            source_event=Record(
                event_id=eid, start_season_week=week.week, end_season_week=week.week
            ),
        ),
        draw={"original": [eid]},
        played_saved_head="bound-source" if eid == W1_DRAW_IDS[-1] else ("played" if materialized else None),
        tournament_fingerprint="terminal-" + eid if materialized else None,
        result_confirmed=confirmed,
    )


def _slot(number, week, *, eid=None, incomplete=False):
    if eid is None:
        eid = W1_PLAY_IDS[1] if number == 3 else W1_PLAY_IDS[0]
    matches = (
        Record(edition_id=eid, match_id=f"slot-{number}-a"),
        Record(edition_id=eid, match_id=f"slot-{number}-b"),
    )
    return GlobalSlot.model_construct(
        number=number,
        week=week,
        scheduled=matches,
        accepted=matches[:1] if incomplete else matches,
    )


def _setup(*, played=1, confirmed=0):
    w1, w2 = _clock()
    first, second, future = W1_DRAW_IDS
    rows = (_authority(first, w1), _authority(second, w1), _authority(future, w2))
    review_head = ("third-draw", "a" * 64)
    signed = Record(
        week=w1,
        slot_cursor=0,
        editions=rows,
        rankings=("W1",),
        transitions=(),
        receipts=(),
    )
    saved = Record(week=w1, events=())
    rt = Record(
        run_id="run",
        branch_id="branch",
        head_id=review_head[0],
        head_root=review_head[1],
        header={"sequence": 12},
        _fax_review_heads=(review_head,),
        signed=signed,
        state=signed,
        saved=saved,
        cp=saved,
        pending=[],
    )
    frozen = guard.freeze_w2_edition_before_first_slot(rt)
    events = tuple(_slot(number, w1) for number in range(1, played + 1))
    terminal = tuple(Record(tournament_id=eid) for eid in W1_PLAY_IDS if played == 8)
    rows = tuple(
        replace(
            a,
            tournament_fingerprint="terminal-" + a.edition.edition_id,
            played_saved_head="played",
            result_confirmed=i < confirmed,
        )
        if i < 2 and played == 8
        else a
        for i, a in enumerate(rows)
    )
    rt.head_id, rt.head_root = "after-slots", "b" * 64
    rt._fax_review_heads += ((rt.head_id, rt.head_root),)
    rt.header = {"sequence": 12 + played + confirmed}
    rt.signed = rt.state = Record(
        **(vars(signed) | {"slot_cursor": played, "editions": rows})
    )
    rt.saved = rt.cp = Record(week=w1, events=events, tournaments=terminal)
    return rt, frozen


def _command(rt, action="next-slot", edition=None, expected=None):
    return CalendarTourCommand(
        action=action,
        command_id="control",
        expected_saved_head=expected or rt.head_id,
        expected_checkpoint_fingerprint="0" * 64,
        edition_id=edition,
        operator_label="control",
        audit_reason="Synthetic structural-only command",
    )


def _stage(
    rt,
    command,
    *,
    events=None,
    editions=None,
    ranking=None,
    transitions=None,
    results=(),
):
    request = {"command": command.model_dump(mode="json")}
    rt.pending = [(request, {})]
    rt.cp = (
        rt.saved if events is None else Record(**(vars(rt.saved) | {"events": events}))
    )
    cursor = rt.signed.slot_cursor if events is None else events[-1].number
    rt.state = Record(
        **(
            vars(rt.signed)
            | {
                "slot_cursor": cursor,
                "editions": rt.signed.editions if editions is None else editions,
                "rankings": rt.signed.rankings if ranking is None else ranking,
                "transitions": rt.signed.transitions
                if transitions is None
                else transitions,
                "receipts": (
                    *rt.signed.receipts,
                    Record(
                        command_id=command.command_id,
                        request=request,
                        result={"results": results},
                    ),
                ),
            }
        )
    )


def _offer(monkeypatch, rt, number=2, *, which=0):
    due = (rt.signed.editions[which], 0, ("p1", "p2"))
    monkeypatch.setattr(guard, "next_schedule", lambda *_: (number, (due,), None))


def test_exact_next_slot_keeps_future_draw_byte_identical(monkeypatch):
    rt, frozen = _setup()
    _offer(monkeypatch, rt)
    command = _command(rt)
    assert guard.require_four_w1_completion_command(rt, command, frozen=frozen) == (
        2,
        None,
    )
    slot = _slot(2, rt.signed.week)
    _stage(rt, command, events=(*rt.saved.events, slot))
    guard.require_four_w1_completion_successor(rt, frozen=frozen)
    # Mutate a nested value shared by signed/candidate. Equal object identity
    # cannot conceal a difference from the frozen pre-slot canonical text.
    rt.signed.editions[-1].draw["original"].append("changed")
    with pytest.raises(G2IntegrityError, match="exact Saved bytes.*003"):
        guard.require_four_w1_completion_successor(rt, frozen=frozen)


@pytest.mark.parametrize(
    "change", ["incomplete", "003", "004", "ranking", "transition"]
)
def test_w1_successor_refuses_partial_future_or_publication(monkeypatch, change):
    rt, frozen = _setup()
    _offer(monkeypatch, rt)
    command = _command(rt)
    eid = f"FAX-ACCEPT-WT-{change}" if change in {"003", "004"} else None
    slot = _slot(2, rt.signed.week, eid=eid, incomplete=change == "incomplete")
    _stage(
        rt,
        command,
        events=(*rt.saved.events, slot),
        ranking=("W1", "W2") if change == "ranking" else None,
        transitions=("advance",) if change == "transition" else None,
    )
    with pytest.raises(G2IntegrityError, match="partial, foreign|advance or publish"):
        guard.require_four_w1_completion_successor(rt, frozen=frozen)


def test_confirm_requires_exact_played_pair_and_unchanged_contributions(monkeypatch):
    rt, frozen = _setup()
    _offer(monkeypatch, rt)
    with pytest.raises(G2Unsupported, match="Play every reviewed"):
        guard.require_four_w1_completion_command(
            rt, _command(rt, "confirm-result", W1_PLAY_IDS[0]), frozen=frozen
        )
    with pytest.raises(G2Unsupported, match="001/002 results"):
        guard.require_four_w1_completion_command(
            rt, _command(rt, "confirm-result", W1_DRAW_IDS[-1]), frozen=frozen
        )
    with pytest.raises(G2ConflictError, match="stale Saved"):
        guard.require_four_w1_completion_command(
            rt, _command(rt, expected="stale"), frozen=frozen
        )

    rt, frozen = _setup(played=8)
    monkeypatch.setattr(guard, "next_schedule", lambda *_: (None, (), None))
    contributions = [
        {"player_id": "p1", "main_points": 3, "first_publication_week": {"week": 2}}
    ]
    monkeypatch.setattr(
        pair,
        "edition_results",
        lambda *_: [Record(model_dump=lambda **_: contributions[0])],
    )
    first, second, future = rt.signed.editions
    command = _command(rt, "confirm-result", W1_PLAY_IDS[0])
    assert guard.require_four_w1_completion_command(rt, command, frozen=frozen) == (
        None,
        contributions,
    )
    _stage(
        rt,
        command,
        editions=(replace(first, result_confirmed=True), second, future),
        results=contributions,
    )
    guard.require_four_w1_completion_successor(rt, frozen=frozen)
    rt.state.receipts[-1].result = {"results": []}
    with pytest.raises(G2IntegrityError, match="exact terminal contributions"):
        guard.require_four_w1_completion_successor(rt, frozen=frozen)


def test_no_slot_jump_or_w2_and_final_sequence_exact(monkeypatch):
    rt, frozen = _setup()
    _offer(monkeypatch, rt, 3)
    with pytest.raises(G2Unsupported, match="exact next reviewed"):
        guard.require_four_w1_completion_command(rt, _command(rt), frozen=frozen)
    _offer(monkeypatch, rt, 2, which=2)
    with pytest.raises(G2Unsupported, match="exact next reviewed"):
        guard.require_four_w1_completion_command(rt, _command(rt), frozen=frozen)
    rt, frozen = _setup(played=8, confirmed=2)
    assert rt.header["sequence"] == guard.FINAL_SEQUENCE == 22
    guard.require_complete_four_w1(rt, frozen=frozen)
    with pytest.raises(G2Unsupported, match="no W2 operation"):
        guard.require_four_w1_completion_command(
            rt, _command(rt, "transition"), frozen=frozen
        )


def test_play_slot_cannot_confirm_a_result(monkeypatch):
    rt, frozen = _setup()
    _offer(monkeypatch, rt)
    first, second, future = rt.signed.editions
    command = _command(rt)
    _stage(
        rt,
        command,
        events=(*rt.saved.events, _slot(2, rt.signed.week)),
        editions=(replace(first, result_confirmed=True), second, future),
    )
    with pytest.raises(G2IntegrityError, match="confirmed a result"):
        guard.require_four_w1_completion_successor(rt, frozen=frozen)
