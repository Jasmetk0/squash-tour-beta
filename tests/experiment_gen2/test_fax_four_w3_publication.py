"""Small W3 publication guard controls using real closed directory encoding."""

import json
from dataclasses import replace
from types import SimpleNamespace as Record

import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.calendar_native_sporting_checkpoint import (
    CalendarNativeSportingWeek,
)
from beta_engine.experiment_gen2 import fax_four_w2_completion as w2
from beta_engine.experiment_gen2 import fax_four_w3_publication as guard
from beta_engine.experiment_gen2.fax_w2_publication import _PREFIXES
from beta_engine.experiment_gen2.l5store import ClosedSeq, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from beta_engine.experiment_gen2.runtime_l5 import GENESIS, L5Runtime
from tests.experiment_gen2.test_fax_four_w1_completion import _command
from tests.experiment_gen2.test_fax_four_w2_completion import Serialized, _setup

pytestmark = pytest.mark.pr_critical


class MemoryDirectory:
    def __init__(self):
        self.rows = {}

    def put_blob(self, body):
        digest = digest_text(body)
        self.rows[digest] = body
        return digest

    def get_json(self, digest):
        return json.loads(self.rows[digest])


def _before(monkeypatch, *, played=7, confirmed=True):
    rt, frozen = _setup(played=played, confirmed=confirmed)
    rt.signed.editions[0].submissions = (Serialized(player_id="existing-player"),)
    rt.store = rt.sink = MemoryDirectory()
    rt.closed = {}
    rt.windows = {}
    rt.header["components"] = {}
    for component, names in _PREFIXES.items():
        sequences = {}
        for name in names:
            closed = rt.closed[name] = ClosedSeq(name)
            old_part = [digest_text(name + ":W1 closed")]
            open_part = [digest_text(name + ":W2 open")]
            closed.append(rt.store, old_part, [], start=0)
            win = rt.windows[name] = Record(
                digests=open_part, acc=guard.acc_fold(GENESIS, old_part)
            )
            sequences[name] = {
                "count": 2,
                "base": 1,
                "window": open_part,
                "acc": guard.acc_fold(win.acc, open_part),
                "closed_acc": win.acc,
                "closed_root": closed.root,
            }
        rt.header["components"][component] = rt.store.put_blob(
            u_text({"seqs": sequences})
        )
    for name in ("tour.results", "tour.submissions"):
        rt.closed[name] = closed = ClosedSeq(name)
        closed.append(rt.store, [digest_text(name + ":W1 closed")], [], start=0)
    rt.header["summary"] = rt.store.put_blob(
        u_text(
            {
                "closed": {name: seq.to_json() for name, seq in rt.closed.items()},
                "ranking_results": rt.summary["ranking_results"],
            }
        )
    )
    frozen = replace(frozen, physical_prefix=w2._physical_prefix(rt))
    w3 = RunWeekPosition(calendar=rt.signed.week.calendar, season_index=0, week=3)

    def stock_schedule(state, _):
        if state.week == w3:
            return 1, ((state.editions[0], 0, ("p1", "p2")),), None
        return None, (), None

    monkeypatch.setattr(guard, "next_schedule", stock_schedule)
    return rt, frozen, w3


def _stage(monkeypatch, rt, target):
    source = rt.signed.week
    current, future = rt.signed.editions
    command = _command(rt, "transition")
    request = {"command": command.model_dump(mode="json")}
    rt.lifecycle = {
        2: Record(
            week=target, fingerprint="life", run_id=rt.run_id, branch_id=rt.branch_id
        )
    }
    rt.health = Record(
        week=target,
        fingerprint="health",
        source_lifecycle_fingerprint="life",
        run_id=rt.run_id,
        branch_id=rt.branch_id,
    )
    rank = Record(
        week=target, run_id=rt.run_id, branch_id=rt.branch_id, fingerprint="rank"
    )
    transition = Record(
        completed_week=source,
        target_week=target,
        command_id=command.command_id,
        ranking_fingerprint="rank",
        sporting_advance_fingerprint="advance",
        health_fingerprint="health",
        public_event={
            "kind": "week_transition_completed",
            "source_command_id": command.command_id,
            "ranking_fingerprint": "rank",
            "week": target.model_dump(mode="json"),
            "announced_edition_ids": [],
        },
    )
    advance = CalendarNativeSportingWeek.model_construct(
        advance=Record(
            completed_week=source, target_week=target, fingerprint="advance"
        ),
        lifecycle_fingerprint="life",
        health_fingerprint="health",
    )
    rt.state = Record(
        week=target,
        slot_cursor=0,
        editions=(future,),
        rankings=(rt.signed.rankings[-1], rank),
        lifecycle_fingerprint="life",
        transitions=(transition,),
        receipts=(Record(command_id=command.command_id, request=request),),
    )
    rt.cp = Record(week=target, events=(advance,), tournaments=())
    rt.pending = [(request, {})]
    for name, win in rt.windows.items():
        closed = rt.closed[name]
        if name != "tour.editions":
            closed.append(rt.sink, win.digests, [], start=closed.base)
            win.acc = guard.acc_fold(win.acc, win.digests)
            win.digests = [digest_text(name + ":W3 open")]
    rt.clock = source.calendar
    rt._expiry = lambda value: L5Runtime._expiry(rt, value)
    results = [{"points": 31}]
    published = Record(
        first_publication_week=target,
        validity_weeks=rt.clock.weeks_per_year,
        model_dump=lambda **_: results[0],
    )
    monkeypatch.setattr(guard, "published_edition_results", lambda *_: [published])
    meta = rt.clock.to_metadata()
    appended = {
        "edition_id": guard.FOUR_W2_PLAY_ID,
        "calendar": meta,
        "results": results,
    }
    rt.summary["ranking_results"].append(
        {
            **appended,
            "week": 1,
            "digest": digest_text(u_text(results)),
            "expires": target.ordinal + rt.clock.weeks_per_year + 1,
        }
    )
    rt.summary["k27"] = {}
    for name, values in (
        ("tour.results", [digest_text(u_text(appended))]),
        (
            "tour.submissions",
            [
                digest_text(u_text(s.model_dump(mode="json")))
                for s in current.submissions
            ],
        ),
    ):
        closed = rt.closed[name]
        closed.append(rt.sink, values, [], start=closed.base)


def test_stock_publication_archives_w2_without_enabling_w3_play(monkeypatch):
    rt, frozen, target = _before(monkeypatch)
    guard.require_four_w3_publication_command(
        rt, _command(rt, "transition"), frozen=frozen
    )
    _stage(monkeypatch, rt, target)
    guard.require_four_w3_publication_successor(rt, frozen=frozen)
    rt.signed, rt.saved, rt.pending = rt.state, rt.cp, []
    rt.header["sequence"] = 33
    guard.require_published_four_w3(rt, frozen=frozen)
    with pytest.raises(G2Unsupported, match="sequence 32"):
        guard.require_four_w3_publication_command(
            rt, _command(rt, "next-slot"), frozen=frozen
        )


@pytest.mark.parametrize("change", ["early", "dirty", "late", "wrong-action", "stale"])
def test_source_fence(monkeypatch, change):
    rt, frozen, _ = _before(monkeypatch, confirmed=change != "early")
    if change == "dirty":
        rt.pending = [object()]
    if change == "late":
        rt.header["sequence"] += 1
    command = _command(
        rt,
        "next-slot" if change == "wrong-action" else "transition",
        expected="foreign" if change == "stale" else None,
    )
    with pytest.raises((G2Unsupported, G2ConflictError, G2IntegrityError)):
        guard.require_four_w3_publication_command(rt, command, frozen=frozen)


@pytest.mark.parametrize(
    "change",
    [
        "future",
        "w3-sport",
        "w3-rank",
        "health",
        "w1-closed",
        "w2-live",
        "old-points",
        "new-points",
        "new-result-directory",
    ],
)
def test_successor_rejects_bad_authority_or_history(monkeypatch, change):
    rt, frozen, target = _before(monkeypatch)
    _stage(monkeypatch, rt, target)
    if change == "future":
        rt.state.editions[0].draw["original"].append("changed")
    elif change == "w3-sport":
        rt.cp.events += ("fake sport",)
    elif change == "w3-rank":
        rt.state.rankings[-1].run_id = "foreign"
    elif change == "health":
        rt.health.source_lifecycle_fingerprint = "foreign"
    elif change in {"w1-closed", "w2-live"}:
        # Keep a structurally valid closed directory and accumulator while
        # changing either historical input digest; only exact prefix detects it.
        old = rt.closed["cp.events"].element_digests(rt.sink)
        old[int(change == "w2-live")] = digest_text("changed")
        rt.closed["cp.events"] = closed = ClosedSeq("cp.events")
        closed.append(rt.sink, old, [], start=0)
        rt.windows["cp.events"].acc = guard.acc_fold(GENESIS, old)
    elif change == "old-points":
        rt.summary["ranking_results"][0]["results"][0]["points"] += 10
    elif change == "new-points":
        rt.summary["ranking_results"][1]["results"] = []
    elif change == "new-result-directory":
        closed = rt.closed["tour.results"]
        closed.append(rt.sink, [digest_text("wrong")], [], start=closed.base)
    with pytest.raises(G2IntegrityError):
        guard.require_four_w3_publication_successor(rt, frozen=frozen)
