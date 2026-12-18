"""Small W3 completion policy checks; no full match or replay."""

from dataclasses import replace
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2 import fax_four_w3_completion as guard
from beta_engine.experiment_gen2 import fax_w1_completion as shared
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from tests.experiment_gen2.test_fax_four_w1_completion import _command, _slot, _stage
from tests.experiment_gen2.test_fax_four_w2_completion import Serialized
from tests.experiment_gen2.test_fax_four_w3_publication import _before
from tests.experiment_gen2.test_fax_four_w3_publication import _stage as _publish

pytestmark = pytest.mark.pr_critical


def _setup(monkeypatch, *, played=0, confirmed=False):
    rt, frozen_w2, target = _before(monkeypatch)
    future = rt.signed.editions[-1]
    future.canonical_binding.source_event.category = "PLATINUM"
    frozen_w2 = replace(frozen_w2, future_text=u_text(future.model_dump(mode="json")))
    _publish(monkeypatch, rt, target)
    rt.state.rankings = tuple(Serialized(id=i) for i in ("w2", "w3"))
    rt.state.transitions = (Serialized(id="w3 publication"),)
    rt.signed, rt.saved, rt.pending = rt.state, rt.cp, []
    rt.head_id, rt.head_root = "w3", "7" * 64
    rt._fax_review_heads += ((rt.head_id, rt.head_root),)
    rt.header["sequence"] = 33
    frozen = guard.freeze_four_w3_at_publication(rt, frozen_w2=frozen_w2)
    if played:
        end = played == len(guard.W3_SLOT_NUMBERS)
        if end:
            future = future.model_copy(
                update={
                    "tournament_fingerprint": "terminal",
                    "result_confirmed": confirmed,
                }
            )
        rt.signed = rt.state = Record(
            **(
                vars(rt.signed)
                | {
                    "slot_cursor": played,
                    "editions": (future,),
                }
            )
        )
        rt.saved = rt.cp = Record(
            week=target,
            events=(
                *rt.saved.events,
                *(
                    _slot(n, target, eid=guard.W3_EDITION_ID)
                    for n in range(1, played + 1)
                ),
            ),
            tournaments=(Record(tournament_id=guard.W3_EDITION_ID),) if end else (),
        )
        rt.head_id, rt.head_root = "after-slots", "8" * 64
        rt.header = {"sequence": 33 + played + int(confirmed)}
    return rt, frozen


def _offer(monkeypatch, rt, number):
    monkeypatch.setattr(
        guard,
        "next_schedule",
        lambda *_: (
            number,
            ((rt.signed.editions[0], 0, ("p1", "p2")),),
            None,
        ),
    )


@pytest.mark.parametrize("played", [0, 2, 7])
def test_exact_stock_slot_including_slot3(monkeypatch, played):
    rt, frozen = _setup(monkeypatch, played=played)
    number = played + 1
    command = _command(rt)
    _offer(monkeypatch, rt, number + 1)
    with pytest.raises(G2Unsupported, match="next Platinum slot"):
        guard.require_four_w3_completion_command(rt, command, frozen=frozen)
    _offer(monkeypatch, rt, number)
    assert guard.require_four_w3_completion_command(rt, command, frozen=frozen) == (
        number,
        None,
    )
    slot = _slot(number, rt.signed.week, eid=guard.W3_EDITION_ID)
    _stage(rt, command, events=(*rt.saved.events, slot))
    guard.require_four_w3_completion_successor(rt, frozen=frozen)


@pytest.mark.parametrize(
    "change",
    [
        "foreign",
        "partial",
        "platinum",
        "history",
        "points",
        "rank",
        "life",
        "transition",
    ],
)
def test_w3_successor_preserves_authority(monkeypatch, change):
    rt, frozen = _setup(monkeypatch)
    _offer(monkeypatch, rt, 1)
    slot = _slot(
        1,
        rt.signed.week,
        eid=guard.W3_EDITION_ID if change != "foreign" else "FAX-ACCEPT-WT-003",
        incomplete=change == "partial",
    )
    _stage(rt, _command(rt), events=(*rt.saved.events, slot))
    if change == "platinum":
        rt.signed.editions[0].canonical_binding.source_event.category = "GOLD"
    elif change == "history":
        rt.closed.pop("tour.results")
    elif change == "points":
        rt.summary["ranking_results"].pop()
    elif change == "rank":
        rt.state.rankings = (Serialized(id="replaced"), rt.state.rankings[-1])
    elif change == "life":
        rt.windows["lifecycle.states"].digests = ["changed"]
    elif change == "transition":
        rt.state.transitions = (Serialized(id="changed"),)
    with pytest.raises(G2IntegrityError):
        guard.require_four_w3_completion_successor(rt, frozen=frozen)


def test_confirm_exact_wt004_once_and_never_advance(monkeypatch):
    rt, frozen = _setup(monkeypatch, played=7)
    with pytest.raises(G2Unsupported, match="every actual WT004 slot"):
        guard.require_four_w3_completion_command(
            rt, _command(rt, "confirm-result", guard.W3_EDITION_ID), frozen=frozen
        )
    with pytest.raises(G2Unsupported, match="WT004 confirmation"):
        guard.require_four_w3_completion_command(
            rt, _command(rt, "transition"), frozen=frozen
        )
    with pytest.raises(G2ConflictError, match="stale"):
        guard.require_four_w3_completion_command(
            rt, _command(rt, expected="stale"), frozen=frozen
        )
    rt, frozen = _setup(monkeypatch, played=8)
    monkeypatch.setattr(guard, "next_schedule", lambda *_: (None, (), None))
    result = Serialized(points=11)
    monkeypatch.setattr(shared, "edition_results", lambda *_: (result,))
    (authority,) = rt.signed.editions
    command = _command(rt, "confirm-result", guard.W3_EDITION_ID)
    _stage(
        rt,
        command,
        editions=(authority.model_copy(update={"result_confirmed": True}),),
        results=[vars(result)],
    )
    guard.require_four_w3_completion_successor(rt, frozen=frozen)
    rt.state.receipts[-1].result = {"results": []}
    with pytest.raises(G2IntegrityError, match="exact WT004 contributions"):
        guard.require_four_w3_completion_successor(rt, frozen=frozen)
    rt, frozen = _setup(monkeypatch, played=8, confirmed=True)
    assert rt.header["sequence"] == guard.FINAL_SEQUENCE == 42
    guard.require_complete_four_w3(rt, frozen=frozen)
    with pytest.raises(G2Unsupported, match="no W4 operation"):
        guard.require_four_w3_completion_command(
            rt, _command(rt, "transition"), frozen=frozen
        )
