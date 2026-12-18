"""Small W2 guard controls; no MatchEngine, storage or population."""

from dataclasses import replace
from types import SimpleNamespace as Record

import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)
from beta_engine.experiment_gen2 import fax_four_w2_completion as guard
from beta_engine.experiment_gen2 import fax_w1_completion as shared
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from tests.experiment_gen2.test_fax_four_w1_completion import (
    _authority,
    _clock,
    _command,
    _slot,
    _stage,
)


class Serialized(Record):
    def model_dump(self, **_):
        return vars(self)


class Authority:
    def __init__(self, base):
        self.base = base

    def __getattr__(self, name):
        return getattr(self.base, name)

    def model_dump(self, *, exclude=(), **kw):
        return {
            key: value
            for key, value in self.base.model_dump(**kw).items()
            if key not in exclude
        }

    def model_copy(self, *, update):
        return Authority(replace(self.base, **update))

    def __eq__(self, other):
        return type(other) is Authority and self.base == other.base


def _setup(*, played=1, confirmed=False):
    _, w2 = _clock()
    w3 = RunWeekPosition(calendar=w2.calendar, season_index=0, week=3)
    publication, retained, draw = (
        ("public", "a" * 64),
        ("retained", "b" * 64),
        ("draw", "c" * 64),
    )
    rows = []
    for eid, week, binding_head in (
        (guard.FOUR_W2_PLAY_ID, w2, retained),
        (guard.FOUR_W2_DRAW_ID, w3, publication),
    ):
        a = _authority(eid, week)
        if eid == guard.FOUR_W2_PLAY_ID:
            a.canonical_binding.schedule = NativeCanonicalRoundSchedule(
                qualification=(1, 2), main=(4, 5, 6, 7, 8)
            )
        (
            a.canonical_binding.saved_revision_id,
            a.canonical_binding.saved_content_hash,
        ) = binding_head
        rows.append(Authority(replace(a, played_saved_head=binding_head[0])))
    advance = CalendarNativeSportingWeek.model_construct(advance=Record(target_week=w2))
    state = Record(
        week=w2,
        slot_cursor=0,
        editions=tuple(rows),
        rankings=(Serialized(id="w1"), Serialized(id="w2")),
        transitions=(Serialized(kind="publication"),),
        lifecycle_fingerprint="lifecycle",
        receipts=(),
    )
    cp = Record(week=w2, events=(advance,), tournaments=())
    rt = Record(
        head_id=draw[0],
        head_root=draw[1],
        header={
            "sequence": 24,
            "parent_revision_id": publication[0],
            "parent_root": publication[1],
        },
        run_id="run",
        branch_id="branch",
        _fax_review_heads=(retained, publication, draw),
        _w2_publication=publication,
        _w2_earlier_wt003=retained,
        signed=state,
        state=state,
        saved=cp,
        cp=cp,
        pending=[],
        closed={"cp.events": Record(root="w1 physical")},
        windows={
            key: Record(digests=[key])
            for key in (
                "cp.events",
                "tour.rankings",
                "tour.transitions",
                "lifecycle.states",
                "health.states",
            )
        },
        summary={"ranking_results": [{"edition_id": "W1", "results": [{"points": 4}]}]},
    )
    frozen = guard.freeze_four_w2_before_first_slot(rt)
    if played:
        end = played == len(guard.W2_SLOT_NUMBERS)
        current, future = rt.signed.editions
        if end:
            current = current.model_copy(
                update={
                    "tournament_fingerprint": "terminal",
                    "result_confirmed": confirmed,
                }
            )
        rt.signed = rt.state = Record(
            **(
                vars(state)
                | {
                    "slot_cursor": guard.W2_SLOT_NUMBERS[played - 1],
                    "editions": (current, future),
                }
            )
        )
        rt.saved = rt.cp = Record(
            week=w2,
            events=(
                advance,
                *(
                    _slot(n, w2, eid=guard.FOUR_W2_PLAY_ID)
                    for n in guard.W2_SLOT_NUMBERS[:played]
                ),
            ),
            tournaments=(Record(tournament_id=guard.FOUR_W2_PLAY_ID),) if end else (),
        )
        rt.head_id, rt.head_root = "after-slots", "d" * 64
        rt.header = {"sequence": 24 + played + int(confirmed)}
    return rt, frozen


def _offer(monkeypatch, rt, number, *, foreign=False):
    target = rt.signed.editions[int(foreign)]
    monkeypatch.setattr(
        guard, "next_schedule", lambda *_: (number, ((target, 0, ("p1", "p2")),), None)
    )


def test_w2_first_slot_invariant_and_skips_gold_gap(monkeypatch):
    start, pin = _setup(played=0)
    _stage(
        start,
        _command(start),
        events=(
            *start.saved.events,
            _slot(1, start.signed.week, eid=guard.FOUR_W2_PLAY_ID),
        ),
    )
    guard.require_four_w2_first_slot_preserved(start, frozen=pin)

    rt, frozen = _setup(played=2)
    command = _command(rt)
    _offer(monkeypatch, rt, 3)
    with pytest.raises(G2Unsupported, match="next Gold slot"):
        guard.require_four_w2_completion_command(rt, command, frozen=frozen)
    _offer(monkeypatch, rt, 4)
    assert guard.require_four_w2_completion_command(rt, command, frozen=frozen) == (
        4,
        None,
    )
    slot = _slot(4, rt.signed.week, eid=guard.FOUR_W2_PLAY_ID)
    _stage(rt, command, events=(*rt.saved.events, slot))
    guard.require_four_w2_completion_successor(rt, frozen=frozen)


@pytest.mark.parametrize(
    "change",
    [
        "future",
        "w1-physical",
        "w1-awards",
        "w2-rank",
        "health",
        "bad-match",
        "partial",
        "early-confirm",
    ],
)
def test_w2_successor_refuses_altered_authority(monkeypatch, change):
    rt, frozen = _setup()
    _offer(monkeypatch, rt, 2)
    target = guard.FOUR_W2_DRAW_ID if change == "bad-match" else guard.FOUR_W2_PLAY_ID
    slot = _slot(2, rt.signed.week, eid=target, incomplete=change == "partial")
    _stage(rt, _command(rt), events=(*rt.saved.events, slot))
    if change == "future":
        rt.signed.editions[-1].draw["original"].append("forged")
    elif change == "w1-physical":
        rt.closed["cp.events"].root = "forged"
    elif change == "w1-awards":
        rt.summary["ranking_results"][0]["results"][0]["points"] = 7
    elif change == "w2-rank":
        rt.state.rankings = (Serialized(id="w1"), Serialized(id="forged"))
    elif change == "health":
        rt.windows["health.states"].digests = ["forged"]
    elif change == "early-confirm":
        current, future = rt.state.editions
        rt.state.editions = (
            current.model_copy(update={"result_confirmed": True}),
            future,
        )
    with pytest.raises(G2IntegrityError):
        guard.require_four_w2_completion_successor(rt, frozen=frozen)


def test_only_exact_wt003_confirmation_and_final_sequence(monkeypatch):
    rt, frozen = _setup(played=6)
    with pytest.raises(G2Unsupported, match="every actual WT003 slot"):
        guard.require_four_w2_completion_command(
            rt, _command(rt, "confirm-result", guard.FOUR_W2_PLAY_ID), frozen=frozen
        )
    with pytest.raises(G2Unsupported, match="WT003 confirmation"):
        guard.require_four_w2_completion_command(
            rt, _command(rt, "confirm-result", guard.FOUR_W2_DRAW_ID), frozen=frozen
        )
    with pytest.raises(G2ConflictError, match="stale"):
        guard.require_four_w2_completion_command(
            rt, _command(rt, expected="stale"), frozen=frozen
        )
    rt, frozen = _setup(played=7)
    monkeypatch.setattr(guard, "next_schedule", lambda *_: (None, (), None))
    result = Serialized(points=11)
    monkeypatch.setattr(shared, "edition_results", lambda *_: (result,))
    current, future = rt.signed.editions
    command = _command(rt, "confirm-result", guard.FOUR_W2_PLAY_ID)
    _stage(
        rt,
        command,
        editions=(current.model_copy(update={"result_confirmed": True}), future),
        results=[vars(result)],
    )
    guard.require_four_w2_completion_successor(rt, frozen=frozen)
    rt.state.receipts[-1].result = {"results": []}
    with pytest.raises(G2IntegrityError, match="exact WT003 contributions"):
        guard.require_four_w2_completion_successor(rt, frozen=frozen)

    rt, frozen = _setup(played=7, confirmed=True)
    assert rt.header["sequence"] == guard.FINAL_SEQUENCE == 32
    guard.require_complete_four_w2(rt, frozen=frozen)
    with pytest.raises(G2Unsupported, match="no W3 operation"):
        guard.require_four_w2_completion_command(
            rt, _command(rt, "transition"), frozen=frozen
        )
