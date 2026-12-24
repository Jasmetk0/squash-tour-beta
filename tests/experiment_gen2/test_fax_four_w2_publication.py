"""Finite four-Edition W2 policy controls; no real replay or MatchEngine."""

from dataclasses import replace
from types import SimpleNamespace as Record

import pytest

from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.experiment_gen2 import fax_four_w2_publication as guard
from beta_engine.experiment_gen2.fax_w2_publication import _PREFIXES
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from tests.experiment_gen2.test_fax_four_w1_completion import _clock, _command, _setup


def _stage(monkeypatch, rt):
    w1, w2 = _clock()
    first, second, future = rt.signed.editions
    for a in rt.signed.editions:
        a.edition.announcement_week = w1

    def stock_schedule(state, _):
        if state.week == w1:
            return (None, (), None)
        return 1, ((state.editions[0], 0, ("p1", "p2")),), None

    monkeypatch.setattr(guard, "next_schedule", stock_schedule)
    command = _command(rt, "transition")
    request = {"command": command.model_dump(mode="json")}
    rt.lifecycle = {1: Record(week=w2, fingerprint="life")}
    rt.health = Record(week=w2, fingerprint="health")
    rank = Record(run_id=rt.run_id, branch_id=rt.branch_id, week=w2, fingerprint="rank")
    public_event = {
        "kind": "week_transition_completed",
        "source_command_id": command.command_id,
        "ranking_fingerprint": rank.fingerprint,
        "week": w2.model_dump(mode="json"),
        "announced_edition_ids": [],
    }
    transition = Record(
        completed_week=w1,
        target_week=w2,
        command_id=command.command_id,
        ranking_fingerprint=rank.fingerprint,
        sporting_advance_fingerprint="advance",
        health_fingerprint="health",
        public_event=public_event,
    )
    advance = CalendarNativeSportingWeek.model_construct(
        advance=Record(completed_week=w1, target_week=w2, fingerprint="advance"),
        lifecycle_fingerprint="life",
        health_fingerprint="health",
    )
    rt.state = Record(
        week=w2,
        lifecycle_fingerprint="life",
        slot_cursor=0,
        editions=(future,),
        rankings=(*rt.signed.rankings, rank),
        transitions=(transition,),
        receipts=(Record(command_id=command.command_id, request=request),),
    )
    rt.cp = Record(week=w2, events=(advance,), tournaments=())
    rt.pending = [(request, {})]
    rt.clock = w1.calendar
    stock = {
        a.edition.edition_id: [{"edition": a.edition.edition_id, "points": 11}]
        for a in (first, second)
    }
    monkeypatch.setattr(
        guard,
        "published_edition_results",
        lambda a, event, clock: [
            Record(model_dump=lambda row=row, **_: row)
            for row in stock[a.edition.edition_id]
        ],
    )
    rt.summary = {
        "k27": {},
        "ranking_results": [
            {"edition_id": eid, "results": [dict(row) for row in rows]}
            for eid, rows in stock.items()
        ],
    }
    manifests = {
        key: {"seqs": {name: {"base": 0, "window": (name + "-w1",)} for name in names}}
        for key, names in _PREFIXES.items()
    }
    rt.header["components"] = {key: key for key in manifests}
    rt.store = Record(get_json=manifests.__getitem__)
    rt.sink = None
    rt.closed = {
        name: Record(element_digests=lambda _, name=name: (name + "-w1",))
        for names in _PREFIXES.values()
        for name in names
    }
    rt.windows = {
        name: Record(digests=() if name == "tour.editions" else (name + "-w2",))
        for name in rt.closed
    }
    return command


def test_only_exact_transition_then_published_saved_position(monkeypatch):
    rt, frozen = _setup(played=8, confirmed=2)
    assert rt.header["sequence"] == guard.SOURCE_SEQUENCE == 22
    monkeypatch.setattr(guard, "next_schedule", lambda *_: (None, (), None))
    guard.require_four_w2_publication_command(
        rt, _command(rt, "transition"), frozen=frozen
    )
    _stage(monkeypatch, rt)
    guard.require_four_w2_publication_successor(rt, frozen=frozen)
    rt.header["sequence"] = 23
    rt.signed = rt.state
    rt.saved = rt.cp
    rt.pending = []
    guard.require_published_four_w2(rt, frozen=frozen)
    with pytest.raises(G2Unsupported, match="exact Saved sequence 22"):
        guard.require_four_w2_publication_command(
            rt, _command(rt, "transition"), frozen=frozen
        )


@pytest.mark.parametrize(
    "change", ["early", "dirty", "stale", "slot", "data", "unresolved", "not-played"]
)
def test_source_command_fails_closed(monkeypatch, change):
    rt, frozen = _setup(played=8, confirmed=2 if change != "early" else 1)
    monkeypatch.setattr(
        guard,
        "next_schedule",
        lambda *_: (1, (), None) if change == "unresolved" else (None, (), None),
    )
    if change == "dirty":
        rt.pending = [object()]
    if change == "not-played":
        rt.saved.tournaments = rt.saved.tournaments[:1]
    command = _command(
        rt,
        "next-slot" if change == "slot" else "transition",
        expected="foreign" if change == "stale" else None,
    )
    if change == "data":
        command = command.model_copy(update={"data": {"skip": True}})
    with pytest.raises((G2Unsupported, G2ConflictError, G2IntegrityError)):
        guard.require_four_w2_publication_command(rt, command, frozen=frozen)


@pytest.mark.parametrize(
    "change",
    [
        "004",
        "changed-003",
        "no-due",
        "early-w2-match",
        "wrong-rank",
        "wrong-health",
        "wrong-lifecycle",
        "foreign-announcement",
        "wrong-advance",
        "changed-w1-physical",
        "changed-w1-contributions",
        "foreign-receipt",
    ],
)
def test_successor_fails_closed(monkeypatch, change):
    rt, frozen = _setup(played=8, confirmed=2)
    _stage(monkeypatch, rt)
    (future,) = rt.state.editions
    if change == "004":
        rt.state.editions += (
            replace(future, edition=Record(edition_id="FAX-ACCEPT-WT-004")),
        )
    elif change == "changed-003":
        rt.state.editions = (replace(future, draw={"altered": True}),)
    elif change == "no-due":
        monkeypatch.setattr(guard, "next_schedule", lambda *_: (None, (), None))
    elif change == "early-w2-match":
        rt.cp.tournaments = (Record(tournament_id=future.edition.edition_id),)
    elif change == "wrong-rank":
        rt.state.rankings[-1].run_id = "foreign"
    elif change == "wrong-health":
        rt.health.fingerprint = "foreign"
    elif change == "wrong-lifecycle":
        rt.lifecycle[1].fingerprint = "foreign"
    elif change == "foreign-announcement":
        rt.state.transitions[0].public_event["announced_edition_ids"] = [
            "FAX-ACCEPT-WT-004"
        ]
    elif change == "wrong-advance":
        rt.cp.events[0].advance.fingerprint = "foreign"
    elif change == "changed-w1-physical":
        rt.closed["cp.events"].element_digests = lambda _: ("altered",)
    elif change == "changed-w1-contributions":
        rt.summary["ranking_results"][0]["results"][0]["points"] += 1
    elif change == "foreign-receipt":
        rt.state.receipts[0].command_id = "foreign"
    with pytest.raises(G2IntegrityError):
        guard.require_four_w2_publication_successor(rt, frozen=frozen)
