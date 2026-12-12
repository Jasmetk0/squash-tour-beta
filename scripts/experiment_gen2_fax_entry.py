"""EXPERIMENT — DO NOT MERGE. Isolated W61 ranking-to-entry probe for #2096.

The companion test owns the fresh HTTP seed and each process boundary. Never
pass a user Run. Only the small v2 Editions go through the L5 command ledger.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_season import _Driver, season_plan_edition

from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported


def publication(rt, week):
    snapshot = rt.ranking_at(rt.clock.ordinal(0, week))
    assert snapshot is not None and (snapshot.week.season_index, snapshot.week.week) == (0, week)
    assert (snapshot.run_id, snapshot.branch_id) == (rt.run_id, rt.branch_id)
    assert snapshot.run_calendar == rt.clock.to_metadata()
    return snapshot


def ordered(snapshot, players):
    # Independent of the resolver. Every member must have a published rank.
    ranks = {row.player_id: row.rank for row in snapshot.rows}
    return sorted(players, key=ranks.__getitem__)


def enter(driver, event, players):
    for action in ("submit", "approve", "draw"):
        data = {"player_ids": players} if action == "submit" else None
        record = driver.step(action, f"{event}:{action}", edition_id=event, data=data)
    driver.save(record)
    return driver.rt.history_edition(event)


def advance(driver):
    week = driver.rt.cp.week.model_dump(mode="json")
    driver.play_slots(week)
    driver.confirm_results()
    if not driver.transition(week):
        raise AssertionError(driver.out.getvalue().splitlines()[-1])


def prepare(driver):
    rt = driver.rt
    assert (rt.clock.weeks_per_year, rt.clock.season_start_year_week) == (61, 37)
    assert rt.cp.week.week == 4
    first = {s.player_id for a in rt.state.editions for s in a.submissions}
    assert len(first) == 8
    for week, count, size in ((4, 8, 8), (5, 1, 4), (6, 1, 8)):
        assert rt.cp.week.week == week
        driver.args.editions, driver.args.size = count, size
        driver.create_editions(rt.cp.week.model_dump(mode="json"))
        if week == 6:
            # Give 64 different players one real ranked result each. Do not mix
            # in earlier results from the eight opening players.
            life = rt.lifecycle[rt.cp.week.ordinal]
            ids = sorted(p.player_id for p in life.players if p.status == "active"
                         and p.age < 45 and p.player_id not in first)[:64]
            assert len(ids) == 64
            for index in range(8):
                enter(driver, f"s0w6-{index}", ids[8 * index:8 * (index + 1)])
        advance(driver)
    return {"population": len(rt.health.players), "w7": publication(rt, 7).fingerprint}


def cohort(rt):
    return [s.player_id for i in range(8) for s in rt.history_edition(f"s0w6-{i}").submissions]


def assert_field(edition, snapshot, candidates, seats):
    ranked = ordered(snapshot, candidates)
    assert {s.player_id for s in edition.submissions} == set(ranked)
    assert edition.ranking_authority.ranking_snapshot == snapshot
    assert edition.field.ranking_snapshot_fingerprint == snapshot.fingerprint
    assert list(edition.field.direct_main_player_ids) == ranked[:seats]
    assert list(edition.field.below_qualification_cut_player_ids) == ranked[seats:]
    assert {s.player_id for s in edition.draw.main.slots} == set(ranked[:seats])


def check_limits(driver):
    rt = driver.rt
    before = rt.tour_view()
    target = {**rt.cp.week.model_dump(mode="json"), "week": rt.cp.week.week + 2}
    denied = {}
    for action, data, message in (
        ("create-edition", season_plan_edition(target, 99, seed=231, size=16), "full Ranked main-only 4/8"),
        ("adopt-saved-draw", {}, "does not implement adopt-saved-draw"),
    ):
        try:
            driver.step(action, "probe-" + action, data=data)
        except ValueError as exc:
            assert message in str(exc)
            assert isinstance(exc, G2Unsupported) == (action == "adopt-saved-draw")
            denied[action] = str(exc)
        else:
            raise AssertionError(f"Revisit the {action} boundary")
        assert rt.tour_view() == before
    return denied


def play(driver):
    rt = driver.rt
    assert rt.cp.week.week == 7
    denied = check_limits(driver)
    w7 = publication(rt, 7)
    assert rt.ranking_at(rt.clock.ordinal(0, 8)) is None
    ids = cohort(rt)
    assert len(ids) == len(set(ids)) == 64
    order = ordered(w7, ids)
    # A small open event for the bottom eight. Reverse order is deliberately
    # hostile to first-come selection. Nobody has access to W8 results here.
    contenders = order[-8:]
    small = enter(driver, "s0w7-0", contenders[::-1])
    assert_field(small, w7, contenders, 4)
    advance(driver)
    w8 = publication(rt, 8)
    assert w8.previous_fingerprint == w7.fingerprint
    assert {r.player_id for r in w8.rows for result in r.counted_results
            if result.edition_id == "s0w7-0"} == set(contenders[:4])
    assert rt.history_edition("s0w7-0").execution_fingerprint == small.execution_fingerprint
    # Same 64 applicants under two publications. Only W8 is authoritative here.
    later = enter(driver, "s0w8-0", list(reversed(ordered(w8, ids))))
    assert_field(later, w8, ids, 8)
    promoted = set(later.field.direct_main_player_ids) - set(order[:8])
    assert promoted and promoted <= set(contenders[:4])
    advance(driver)
    advance(driver)  # close W7 ranking out of the hot window
    return {"w7": w7.fingerprint, "w8": w8.fingerprint,
            "small": small.execution_fingerprint, "later": later.execution_fingerprint,
            "promoted": sorted(promoted), "limits": denied}


def audit(driver):
    rt = driver.rt
    assert rt.cp.week.week == 10 and not rt.state.editions
    assert all(r.week.week > 7 for r in rt.state.rankings)
    ids = cohort(rt)
    w7, w8 = publication(rt, 7), publication(rt, 8)
    early = rt.history_edition("s0w7-0")
    late = rt.history_edition("s0w8-0")
    assert early.result_confirmed and late.result_confirmed
    assert_field(early, w7, ordered(w7, ids)[-8:], 4)
    assert_field(late, w8, ids, 8)
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id)
    assert replay["head"] == rt.head_id and replay["steps"] > 0
    assert rt.store.db.execute("PRAGMA integrity_check").fetchall()[0][0] == "ok"
    return {"w7": w7.fingerprint, "w8": w8.fingerprint, "small": early.execution_fingerprint,
            "later": late.execution_fingerprint, "replay": replay, "checkpoint": proof}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "play", "audit"))
    parser.add_argument("store", type=Path)
    args = parser.parse_args()
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    try:
        start = driver.rt.head_root
        result = {"prepare": prepare, "play": play, "audit": audit}[args.phase](driver)
        result.update(phase=args.phase, start=start, end=driver.rt.head_root)
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"] > 0
            result["parallel_checked"] = stats["checked"]
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        driver.rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()


if __name__ == "__main__":
    main()
