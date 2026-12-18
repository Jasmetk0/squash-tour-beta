"""Finite four-Edition pilot controls, distinct from the original pair."""

from types import SimpleNamespace as Record

import pytest

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2.fax_four_w1_pilot_policy import (
    W1_DRAW_IDS,
    require_first_w1_command,
    require_first_w1_successor,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


def _runtime(sequence, *, events=(), editions=(), cursor=0):
    week = Record(ordinal=0)
    return Record(
        header={"sequence": sequence},
        head_id="owned",
        pending=[],
        signed=Record(week=week, slot_cursor=0, rankings=("same",), transitions=()),
        saved=Record(week=week),
        cp=Record(week=week, events=events),
        state=Record(week=week, slot_cursor=cursor, editions=tuple(
            Record(edition=Record(edition_id=eid)) for eid in editions
        ), rankings=("same",), transitions=()),
    )


def _command(action, edition=None, *, head="owned"):
    return Record(action=action, expected_saved_head=head, edition_id=edition,
                  data={"event_id": edition} if edition else {})


@pytest.mark.parametrize(("seq", "eid"), list(enumerate(W1_DRAW_IDS, 9)))
def test_four_pilot_requires_each_draw_in_order(seq, eid):
    rt = _runtime(seq)
    assert require_first_w1_command(rt, _command("adopt-saved-draw", eid)) == seq - 9
    for cmd in (_command("next-slot"),
                _command("adopt-saved-draw", "FAX-ACCEPT-WT-004")):
        with pytest.raises(G2Unsupported, match="001/002/003"):
            require_first_w1_command(rt, cmd)


def test_draft_does_not_unblock_slot_and_a_later_slot_is_forbidden():
    rt = _runtime(11)
    rt.pending = [object()]
    with pytest.raises(G2Unsupported, match="clean"):
        require_first_w1_command(rt, _command("next-slot"))
    assert require_first_w1_command(_runtime(12), _command("next-slot")) == 3
    with pytest.raises(G2Unsupported, match="clean"):
        require_first_w1_command(_runtime(13), _command("next-slot"))
    with pytest.raises(G2ConflictError, match="stale"):
        require_first_w1_command(_runtime(12), _command("next-slot", head="other"))


def _slot(editions, *, partial=False):
    games = tuple(Record(edition_id=eid, match_id=f"game-{i}") for i, eid in enumerate(editions))
    return GlobalSlot.model_construct(number=1, scheduled=games, accepted=games[:-1] if partial else games)


def test_slot_can_carry_future_edition_but_never_play_it():
    rt = _runtime(12, editions=W1_DRAW_IDS, events=(_slot(W1_DRAW_IDS[:2]),), cursor=1)
    rt.pending = [object()]
    require_first_w1_successor(rt)
    rt.cp.events = (_slot(W1_DRAW_IDS),)
    with pytest.raises(G2IntegrityError, match="only the two W1 Editions"):
        require_first_w1_successor(rt)
    rt.cp.events = (_slot(W1_DRAW_IDS[:2], partial=True),)
    with pytest.raises(G2IntegrityError, match="exact matches"):
        require_first_w1_successor(rt)


def test_first_slot_does_not_publish_a_new_ranking():
    rt = _runtime(12, editions=W1_DRAW_IDS, events=(_slot(W1_DRAW_IDS[:2]),), cursor=1)
    rt.pending = [object()]
    rt.state.rankings = ("other",)
    with pytest.raises(G2IntegrityError, match="weekly authority"):
        require_first_w1_successor(rt)
