"""EXPERIMENT — DO NOT MERGE. Ordinary rollovers at reduced sporting load.

S0W2 (HTTP seed) through S25W1. No forced extension or final-horizon bypass.
Only for use on the isolated SQLite files of test_g2_archive_history.py.
"""

from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
from statistics import median
import time
from types import SimpleNamespace

from experiment_gen2_fax_closing import seed
from experiment_gen2_fax_entry import advance, enter
from experiment_gen2_fax_history import compare, rejected
from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
from beta_engine.experiment_gen2.season_archive import KEY, read_closing

WIDTH, YEARS, POPULATION = 61, 25, 64


def best(season):
    return 15 if season == 0 else 1 if season == 1 else 2


def play(driver, people, scores):
    rt = driver.rt
    pos = rt.cp.week
    eid = f"s{pos.season_index}w{pos.week}-0"
    enter(driver, eid, people)
    driver.play_slots(pos.model_dump(mode="json"))
    driver.confirm_results()
    cid = eid + ":confirm"
    receipt = next((r for r in rt.state.receipts if r.command_id == cid), None) or rt.history_receipt(cid)
    assert receipt is not None
    awards = receipt.result["results"]
    assert sorted(a["main_points"] for a in awards) == [30, 30, 60, 100]
    assert {a["player_id"] for a in awards} == set(people)
    for award in awards:
        assert award["edition_id"] == eid
        scores[award["player_id"]].append((award["main_points"], pos.week, eid))


def check_points(rows, n, scores, expected_players):
    # Both Editions are valid at this boundary. The preceding season's
    # last Edition is exactly 61 publications old and cannot count again.
    assert len(rows) == len(expected_players)
    assert {r["player_id"] for r in rows} == expected_players
    assert [r["rank"] for r in rows] == list(range(1, len(rows) + 1))
    for row in rows:
        wanted = sorted(scores.get(row["player_id"], ()), reverse=True)[:n]
        assert row["points"] == sum(x[0] for x in wanted)
        assert [r["edition_id"] for r in row["counted_results"]] == [x[2] for x in wanted]


def retirements(rt):
    return {p.player_id for p in rt.lifecycle[rt.cp.week.ordinal].players if p.status == "retired"}


def one_season(driver):
    rt = driver.rt
    season = rt.cp.week.season_index
    assert rt.cp.week.week == (1 if season else 2)
    if season:
        advance(driver)
        driver.create_editions(rt.cp.week.model_dump(mode="json"))
    while rt.cp.week.week < 4:
        advance(driver)
    life = rt.lifecycle[rt.cp.week.ordinal]
    # Prefer older entrants to exercise retirement and zero-point rows.
    # Leave a full year before automatic retirement for both tournaments.
    active = sorted((p for p in life.players if p.status == "active"
                     and p.age + 1 < life.policy.automatic_retirement_age),
                    key=lambda p: (-p.age, p.player_id))
    people = [p.player_id for p in active[:4]]
    assert len(people) == 4, (season, len(active))
    scores = {pid: [] for pid in people}
    play(driver, people, scores)
    while rt.cp.week.week < WIDTH - 2:
        advance(driver)
    driver.create_editions(rt.cp.week.model_dump(mode="json"))
    advance(driver)
    advance(driver)
    play(driver, people, scores)
    prior = SavedRankingSource.capture(rt)
    last, = prior.read(rt.store, rt.cp.week.ordinal)
    assert last.policy.best_n == best(season)
    assert not any(r.edition_id == f"s{season}w{WIDTH}-0" for row in last.rows for r in row.counted_results)
    current = tuple(s for a in rt.state.editions for s in a.submissions)
    entrants = {s.player_id for s in rt.all_submissions(current)}
    outgoing = entrants - retirements(rt)
    assert set(people) <= outgoing
    advance(driver)
    assert (rt.cp.week.season_index, rt.cp.week.week) == (season + 1, 1)
    source = SavedRankingSource.capture(rt)
    result = read_closing(rt.store, source, season)
    marker, closing = result["marker"], result["closing_ranking"]
    assert marker["base_root"] == prior.root and marker["base_revision_id"] == prior.revision_id
    assert (marker["ranked_editions"], marker["awards"], marker["last_week_awards"]) == (2, 8, 4)
    assert marker["awarded_points"] == 440 and marker["last_official"] == last.fingerprint
    nxt, = source.read(rt.store, rt.cp.week.ordinal)
    assert nxt.previous_fingerprint == last.fingerprint and result["next_official"] == nxt.fingerprint
    assert closing["policy"]["best_n"] == best(season) and nxt.policy.best_n == best(season + 1)
    check_points(closing["rows"], best(season), scores, outgoing)
    incoming = entrants - retirements(rt)
    check_points([r.model_dump(mode="json") for r in nxt.rows], best(season + 1), scores, incoming)
    return {"season": season, "archive": canonical_hash(result), "last": last.fingerprint,
            "next": nxt.fingerprint, "entered": len(entrants), "retired": len(entrants - incoming),
            "closing": sum(r["points"] for r in closing["rows"]), "official": sum(r.points for r in nxt.rows)}


def read_all(rt):
    before = rt.store.db.total_changes
    saved = SavedRankingSource.capture(rt)
    count = rt.cp.week.season_index
    assert len(rt.summary[KEY]["entries"]) == count
    values = [canonical_hash(read_closing(rt.store, saved, i)) for i in range(count)]
    rejected(ValueError, read_closing, rt.store, saved, count)
    assert len(set(values)) == count and rt.store.db.total_changes == before
    return values


def batch(driver):
    rt = driver.rt
    prior = read_all(rt)
    assert len(prior) in range(0, YEARS, 5)
    begin = time.perf_counter()
    reports = [one_season(driver) for _ in range(5)]
    seconds = time.perf_counter() - begin
    after = read_all(rt)
    assert after == prior + [r["archive"] for r in reports]
    logs = [json.loads(s) for s in driver.out.getvalue().splitlines()]
    saved = [r for r in logs if "save" in r]
    assert sum(r["action"] == "season-transition" for r in saved) == 5
    return {"before": prior, "seasons": reports, "seconds": round(seconds, 3),
            "open_s": logs[0]["wall"], "saves": len(saved),
            "transitions": sum(r["action"] in ("transition", "season-transition") for r in saved),
            "median_save_ms": round(1000 * median(r["save"] for r in saved), 3)}


def audit(driver):
    rt = driver.rt
    assert (rt.cp.week.season_index, rt.cp.week.week) == (YEARS, 1)
    pin = SavedRankingSource.capture(rt)
    db = rt.store.db
    before = db.total_changes
    archives = read_all(rt)
    timings = compare(rt, pin, rt.clock.ordinal(0, WIDTH))
    # Re-read every publication in batches in a process which did not author
    # any of them. Verify one chain, including links across batch boundaries.
    chain = []
    for pos in range(1, rt.cp.week.ordinal + 1, WIDTH):
        pubs = pin.read(rt.store, *range(pos, min(pos + WIDTH, rt.cp.week.ordinal + 1)))
        for pub in pubs:
            assert pub.previous_fingerprint == (chain[-1] if chain else None)
            assert rt.clock.ordinal(pub.week.season_index, pub.week.week) == 1 + len(chain)
            chain.append(pub.fingerprint)
    assert len(set(chain)) == len(chain) == YEARS * WIDTH
    accepted = [item["match_id"] for digest in rt.closed["cp.events"].element_digests(rt.store)
                for item in rt.store.get_json(digest).get("accepted", ())]
    assert len(accepted) == len(set(accepted)) == rt.summary["closed_played"] == YEARS * 6
    checkpoint = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert checkpoint["fingerprint"] == rt.cp_fp
    start = time.perf_counter()
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    elapsed = time.perf_counter() - start
    assert replay["head"] == rt.head_id and replay["anchor"] == "not-used"
    assert db.total_changes == before and pin == SavedRankingSource.capture(rt)
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    return {"archives": archives, "matches": len(accepted), "publications": len(chain),
            "edges": [[chain[k - 2], chain[k - 1]] for k in range(WIDTH, len(chain) + 1, WIDTH)],
            "sqlite": "ok", "replay": replay, "replay_seconds": round(elapsed, 3),
            "w61": timings, "checkpoint": checkpoint, "pages": len(rt.closed["tour.rankings"].pages)}


def probe(driver):
    """Same Saved HEAD, warmed paths, A/B/B/A. Trace SQL outside the timings."""
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2 import k27

    rt = driver.rt
    db = rt.store.db
    start = db.total_changes
    pin = SavedRankingSource.capture(rt)
    assert rt.cp.week.week == 1 and not rt.pending
    command = CalendarTourCommand.model_validate({
        "action": "transition", "command_id": f"probe-{rt.cp.week.ordinal}",
        "expected_saved_head": rt.head_id, "expected_checkpoint_fingerprint": rt.cp_fp,
        "expected_tour_fingerprint": rt.tour_fingerprint, "operator_label": "Admin", "seed": 231,
        "audit_reason": "Compare directory reads for the same ordinary weekly preview", "data": {},
    })
    previous = os.environ.get("G2_K27_BATCH")
    rows = {k: {"directory_ms": [], "preview_ms": [], "proof_ms": []} for k in ("A", "B")}
    reference, expected = None, None
    try:
        # Count actual statements in a separate untimed pass. No trace
        # callback or logging inside the timed interval.
        for mode in ("A", "B"):
            os.environ["G2_K27_BATCH"] = "1" if mode == "B" else "0"
            queries = []

            def trace(statement):
                if "FROM l5_blobs" in statement:
                    queries.append(1)

            db.set_trace_callback(trace)
            try:
                values = k27._ids(rt, k27.LIFE)
            finally:
                db.set_trace_callback(None)
            rows[mode]["selects"] = len(queries)
            value = rt.preview(command)[0]
            if reference is None:
                reference, expected = values, value
            assert values == reference and value == expected

        for mode in ("A", "B", "B", "A") * 3:
            os.environ["G2_K27_BATCH"] = "1" if mode == "B" else "0"
            before = time.perf_counter_ns()
            values = k27._ids(rt, k27.LIFE)
            elapsed = time.perf_counter_ns() - before
            assert values == reference
            rows[mode]["directory_ms"].append(round(elapsed / 1e6, 4))
            rt.timers.clear()
            before = time.perf_counter_ns()
            value = rt.preview(command)[0]
            elapsed = time.perf_counter_ns() - before
            assert value == expected
            rows[mode]["preview_ms"].append(round(elapsed / 1e6, 4))
            rows[mode]["proof_ms"].append(round(rt.timers.get("life_history", 0.0) * 1000, 4))
    finally:
        if previous is None:
            os.environ.pop("G2_K27_BATCH", None)
        else:
            os.environ["G2_K27_BATCH"] = previous

    assert start == db.total_changes and not rt.pending and SavedRankingSource.capture(rt) == pin
    assert 0 < rows["B"]["selects"] < rows["A"]["selects"]
    return {"season": rt.cp.week.season_index, "length": len(reference), "samples": rows,
            "medians": {m: {k: median(v) if isinstance(v, list) else v for k, v in data.items()}
                        for m, data in rows.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("seed", "batch", "audit"))
    parser.add_argument("store", type=Path)
    parser.add_argument("--batch-directories", action="store_true")
    args = parser.parse_args()
    if args.batch_directories:
        if args.phase != "batch":
            parser.error("Use --batch-directories only for a five-season batch")
        os.environ["G2_K27_BATCH"] = "1"
    if args.phase == "seed":
        seed(args.store, WIDTH, horizon=YEARS + 1, population=POPULATION)
        return
    driver = _Driver(SimpleNamespace(store=args.store, size=4, editions=1), io.StringIO())
    try:
        rt = driver.rt
        assert rt.clock.weeks_per_year == WIDTH and rt.clock.season_count == YEARS + 1
        root = rt.head_root
        report = batch(driver) if args.phase == "batch" else audit(driver)
        if args.batch_directories:
            report["probe"] = probe(driver)
        report["directory_mode"] = os.environ.get("G2_K27_BATCH", "0")
        report.update(start=root, end=rt.head_root, phase=args.phase)
    finally:
        driver.rt.close()
        driver.store.close()
    report["sqlite_bytes"] = args.store.stat().st_size
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
