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

from experiment_gen2_fax_draw import (
    applications, bind, calendar_copy, events, next_entry, play_projection, project_draw, resolve, ranking_inputs,
)
from experiment_gen2_season import _Driver, _deterministic_ids, season_plan_edition

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource


def bootstrap(path, population):
    """Stop the HTTP seed at W2. Not a single tournament has a draw yet."""
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
    from tests.api.test_saved_revision_history_api import ApiServer

    if path.exists():
        raise FileExistsError(path)
    _deterministic_ids("experiment-gen2-fax-entry")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        setup(server, RunCalendar(61, 37, 2000, 2), population)
        for index in range(2):
            view = inspect(server)
            week = {**view["state"]["week"], "week": 4}
            data = season_plan_edition(week, index, seed=891)
            execute(server, command(view, "create-edition", name=f"prepare-{index}", data=data))
            save_tour(server)
        view = inspect(server)
        assert view["saved"] and view["state"]["week"]["week"] == 2
        assert all(not a.get("draw") and not a["submissions"] for a in view["state"]["editions"])


def publication(rt, week):
    (snapshot,) = SavedRankingSource.capture(rt).read(rt.store, rt.clock.ordinal(0, week))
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
    assert (rt.clock.weeks_per_year, rt.clock.season_start_year_week, rt.clock.start_year) == (61, 37, 2000)
    assert rt.cp.week.week == 2
    advance(driver)
    advance(driver)
    first = set()
    for week, count, size in ((4, 16, 8), (5, 2, 4), (6, 2, 8)):
        assert rt.cp.week.week == week
        driver.args.editions, driver.args.size = count, size
        driver.create_editions(rt.cp.week.model_dump(mode="json"))
        if week in (4, 6):
            # Two separate pools of 64 W6 entrants, with no W4 points.
            life = rt.lifecycle[rt.cp.week.ordinal]
            ids = sorted(p.player_id for p in life.players if p.status == "active"
                         and p.age < 45 and p.player_id not in first)
            entrants, capacity = (8, 4) if week == 4 else (128, 8)
            assert len(ids) >= entrants
            for index in range(entrants // capacity):
                enter(driver, f"s0w{week}-{index}", ids[capacity * index:capacity * (index + 1)])
            if week == 4:
                first.update(ids[:8])
        advance(driver)
    w7 = publication(rt, 7)
    return {"population": len(rt.health.players), "w7": w7.fingerprint, "main": main_review(rt, w7)}


def cohorts(rt, w7):
    ids = [s.player_id for i in range(16) for s in rt.history_edition(f"s0w6-{i}").submissions]
    assert len(set(ids)) == len(ids) == 128
    return [ordered(w7, ids[:64]), ordered(w7, ids[64:])]


def main_review(rt, w7):
    # Repeated before Q and in the cold process. Only the Main applicants
    # and published W7 authority are included in this early commitment.
    return [canonical_hash({"binding": bind(event, w7, rt.clock).fingerprint,
                            "main": [a.model_dump(mode="json") for a in applications(event, ranked)
                                     if a.entry_window == "main"]})
            for event, ranked in zip(events(calendar_copy()), cohorts(rt, w7), strict=True)]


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
    groups = cohorts(rt, w7)
    previous = main_review(rt, w7)
    small = []
    for i, order in enumerate(groups):
        # Deliberately submit lowest first. W8 does not exist yet.
        a = enter(driver, f"s0w7-{i}", order[-8:][::-1])
        assert_field(a, w7, order[-8:], 4)
        small.append(a.execution_fingerprint)
    advance(driver)
    w8 = publication(rt, 8)
    assert w8.previous_fingerprint == w7.fingerprint
    assert previous == main_review(rt, w7)
    fields, later, promoted = [], [], []
    for i, (event, order) in enumerate(zip(events(calendar_copy()), groups, strict=True)):
        assert {r.player_id for r in w8.rows for result in r.counted_results
                if result.edition_id == f"s0w7-{i}"} == set(order[-8:-4])
        assert rt.history_edition(f"s0w7-{i}").execution_fingerprint == small[i]
        # Q closes using W7. Independently a new small v2 event uses W8.
        fields.append(resolve(event, bind(event, w7, rt.clock), order).fingerprint)
        a = enter(driver, f"s0w8-{i}", ordered(w8, order)[::-1])
        assert_field(a, w8, order, 8)
        gain = set(a.field.direct_main_player_ids) - set(order[:8])
        assert gain and gain <= set(order[-8:-4])
        promoted.append(sorted(gain))
        later.append(a.execution_fingerprint)
    while rt.cp.week.week < 12:
        advance(driver)
    draws = draw_review(rt)["draws"]
    assert [row["field"] for row in draws] == fields
    advance(driver)
    return {"w7": w7.fingerprint, "w8": w8.fingerprint, "main": previous,
            "small": small, "later": later, "promoted": promoted, "limits": denied, "draws": draws}


def draw_review(rt, *, simulate=False, reverse=False):
    w7, w8 = publication(rt, 7), publication(rt, 8)
    copy = calendar_copy()
    groups = cohorts(rt, w7)
    out, extra = [], []
    for event, group in zip(events(copy), groups, strict=True):
        source, row = project_draw(copy, event, bind(event, w7, rt.clock), group, bind(event, w8, rt.clock))
        row.update(event=event.event_id, category=event.category)
        if simulate:
            awards, evidence = play_projection(rt, source, reverse=reverse)
            row.update(evidence)
            extra.extend(ranking_inputs(event.event_id, awards))
        out.append(row)
    if simulate:
        if reverse:
            extra.reverse()
        return {"projected": out, "w14": next_entry(rt, copy, groups, extra)}
    return {"draws": out}


def audit(driver):
    rt = driver.rt
    assert rt.cp.week.week == 13 and not rt.state.editions
    assert all(r.week.week > 8 for r in rt.state.rankings)
    w7, w8 = publication(rt, 7), publication(rt, 8)
    early, late = [], []
    published = SavedRankingSource.capture(rt)
    verified = {}
    for i, group in enumerate(cohorts(rt, w7)):
        a, b = rt.history_edition(f"s0w7-{i}"), rt.history_edition(f"s0w8-{i}")
        assert a.result_confirmed and b.result_confirmed
        assert_field(a, w7, group[-8:], 4)
        assert_field(b, w8, group, 8)
        for event, expected in ((a, w7), (b, w8)):
            publication_week = event.edition.week
            eid = event.edition.edition_id
            snapshot = published.verify_entry(rt.store, event.ranking_authority,
                                              event_id=eid, ranking_week=publication_week)
            assert snapshot == expected
            verified[eid] = snapshot.fingerprint
        early.append(a.execution_fingerprint)
        late.append(b.execution_fingerprint)
    before = rt.tour_view()
    projections = draw_review(rt, simulate=True)
    assert rt.tour_view() == before
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id)
    assert replay["head"] == rt.head_id and replay["steps"] > 0
    assert [row[0] for row in rt.store.db.execute("PRAGMA integrity_check")] == ["ok"]
    return {"w7": w7.fingerprint, "w8": w8.fingerprint, "main": main_review(rt, w7), "small": early,
            "later": late, "replay": replay, "checkpoint": proof, "saved_fields": verified, **projections}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("bootstrap", "prepare", "play", "audit", "reverse"))
    parser.add_argument("store", type=Path)
    parser.add_argument("--population", type=int, choices=(144, 1040), default=144)
    args = parser.parse_args()
    if args.phase == "bootstrap":
        bootstrap(args.store, args.population)
        return
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    try:
        start = driver.rt.head_root
        if args.phase == "reverse":
            result = draw_review(driver.rt, simulate=True, reverse=True)
        else:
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
