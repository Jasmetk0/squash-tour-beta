"""EXPERIMENT — DO NOT MERGE. Two actual rollovers on a fresh diagnostic store only."""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from experiment_gen2_fax_entry import advance, enter
from experiment_gen2_fax_history import rejected
from experiment_gen2_season import _Driver, _deterministic_ids, season_plan_edition

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource, _History, _Sequence
from beta_engine.experiment_gen2.season_archive import KEY, read_closing


def seed(path, width, *, horizon=3, population=32):
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
    from tests.api.test_saved_revision_history_api import ApiServer

    if path.exists():
        raise FileExistsError(path)
    _deterministic_ids(f"experiment-gen2-closing-{width}")
    clock = RunCalendar(width, 37 if width == 61 else 7, 2000, horizon)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        setup(server, clock, population)
        # Existing prospective Admin policy command, before switching to slots.
        for season, best in ((1, 1), (2, 2)):
            view = inspect(server)
            week = {**view["state"]["week"], "season_index": season, "week": 1}
            data = {"effective_week": week, "ranking": {"policy_id": f"test-best-{best}", "best_n": best}}
            execute(server, command(view, "policy", name=f"policy-{season}", data=data))
            save_tour(server)
        view = inspect(server)
        data = season_plan_edition({**view["state"]["week"], "week": 4}, 0, seed=891)
        execute(server, command(view, "create-edition", name="first-edition", data=data))
        save_tour(server)


def to_final(driver):
    rt = driver.rt
    w = rt.clock.weeks_per_year
    season = rt.cp.week.season_index
    assert (season, rt.cp.week.week) in ((0, 2), (1, 1))
    if season == 1:
        advance(driver)
        driver.create_editions(rt.cp.week.model_dump(mode="json"))
    while rt.cp.week.week < 4:
        advance(driver)
    if season == 0:
        life = rt.lifecycle[rt.cp.week.ordinal]
        ids = sorted(p.player_id for p in life.players if p.status == "active" and p.age < 40)[:4]
    else:
        ids = sorted(s.player_id for s in rt.history_edition("s0w4-0").submissions)
    assert len(ids) == 4
    enter(driver, f"s{season}w4-0", ids)
    while rt.cp.week.week < w - 2:
        advance(driver)
    driver.create_editions(rt.cp.week.model_dump(mode="json"))
    advance(driver)
    advance(driver)
    enter(driver, f"s{season}w{w}-0", ids)
    driver.play_slots(rt.cp.week.model_dump(mode="json"))
    driver.confirm_results()
    assert rt.cp.week.week == w and rt.history_edition(f"s{season}w{w}-0").result_confirmed


def stage(driver):
    rt = driver.rt
    season = rt.cp.week.season_index
    pin = SavedRankingSource.capture(rt)
    before = rt.store.db.total_changes
    command = CalendarTourCommand.model_validate({
        "action": "season-transition", "command_id": f"close-{season}", "seed": 231,
        "expected_saved_head": rt.head_id, "expected_checkpoint_fingerprint": rt.cp_fp,
        "expected_tour_fingerprint": rt.tour_fingerprint, "operator_label": "Admin",
        "audit_reason": "Verify two archived season rankings with different policies", "data": {},
    })
    preview = rt.preview(command)[0]
    assert preview == rt.preview(command)[0]
    marker = preview["impact"]["season_closure"]
    assert marker["base_revision_id"] == pin.revision_id and marker["base_root"] == pin.root
    assert marker["last_week_awards"] == 4 and marker["awards"] == 8
    assert marker["awarded_points"] == 440 and marker["ranked_editions"] == 2
    request = {"command": command.model_dump(mode="json"), "explicit_confirmation": True,
               "expected_preview_fingerprint": preview["preview_fingerprint"]}
    rejected(ValueError, rt.execute, {**request, "expected_preview_fingerprint": "0" * 64})
    assert rt.store.db.total_changes == before and not rt.pending
    assert len(rt.summary[KEY]["entries"]) == season
    result = rt.execute(request)
    # Execute can return tuples, while a decoded receipt has JSON arrays.
    # Require identical canonical bytes and no second journal entry.
    writes = rt.store.db.total_changes
    assert u_text(rt.execute(request)) == u_text(result)
    assert len(rt.pending) == 1 and rt.store.db.total_changes == writes
    assert marker == result["impact"]["season_closure"] == rt.summary[KEY]["entries"][season]["marker"]
    assert SavedRankingSource.capture(rt) == pin
    rejected(ValueError, read_closing, rt.store, pin, season)
    return marker


def first(driver):
    to_final(driver)
    rt = driver.rt
    marker = stage(driver)
    return {"marker": marker["fingerprint"], "last": marker["last_official"], "source": rt.head_id}


def verify(driver, season):
    rt = driver.rt
    source = SavedRankingSource.capture(rt)
    data = read_closing(rt.store, source, season)
    closing, marker = data["closing_ranking"], data["marker"]
    w = rt.clock.weeks_per_year
    last, nxt = source.read(rt.store, rt.clock.ordinal(season, w), rt.clock.ordinal(season + 1, 1))
    assert marker["last_official"] == last.fingerprint and data["next_official"] == nxt.fingerprint
    assert last.fingerprint != closing["fingerprint"] != nxt.fingerprint
    assert closing["policy"]["best_n"] == last.policy.best_n == (15, 1)[season]
    assert nxt.policy.best_n == (1, 2)[season]
    assert closing["predecessor_official_fingerprint"] == nxt.previous_fingerprint == last.fingerprint
    eid = f"s{season}w{w}-0"
    assert not any(r.edition_id == eid for row in last.rows for r in row.counted_results)
    # Independent Best N using the two signed confirmations of this season.
    # Older results have expired by the boundary of the following season.
    scores = {}
    for number in (4, w):
        event_id = f"s{season}w{number}-0"
        receipt = rt.history_receipt(event_id + ":confirm")
        assert receipt is not None
        for award in receipt.result["results"]:
            assert award["edition_id"] == event_id
            scores.setdefault(award["player_id"], []).append((award["main_points"], number, event_id))
    assert len(scores) == len(closing["rows"]) == len(nxt.rows) == 4
    for rows, best in ((closing["rows"], last.policy.best_n),
                       ([row.model_dump(mode="json") for row in nxt.rows], nxt.policy.best_n)):
        assert {r["player_id"] for r in rows} == set(scores)
        for row in rows:
            expected = sorted(scores[row["player_id"]], reverse=True)[:best]
            assert row["points"] == sum(x[0] for x in expected)
            assert [r["edition_id"] for r in row["counted_results"]] == [x[2] for x in expected]
    closed_points = sum(r["points"] for r in closing["rows"])
    official_points = sum(r.points for r in nxt.rows)
    assert (closed_points > official_points if season == 0 else closed_points < official_points)
    return {"marker": marker["fingerprint"], "archive": canonical_hash(data),
            "best": [last.policy.best_n, nxt.policy.best_n], "closing_points": closed_points,
            "official_points": official_points, "last": last.fingerprint, "w1": nxt.fingerprint}


def recover(driver):
    rt = driver.rt
    assert rt.recovery["status"] == "recovered" and len(rt.pending) == 1
    old = SavedRankingSource.capture(rt)
    staged = rt.summary[KEY]["entries"][0]
    digest = staged["ranking"]
    assert not rt.store.has_blob(digest)
    # Force SQLite to reject the revision after flush. Neither marker, ranking
    # nor pointer may escape, and the same draft must still be saveable.
    db = rt.store.db
    db.execute("""CREATE TEMP TRIGGER fail_archive BEFORE INSERT ON l5_revisions
                  BEGIN SELECT RAISE(ABORT, 'planned archive rollback'); END""")
    try:
        try:
            rt.save("failed-season-archive")
        except sqlite3.IntegrityError as exc:
            assert "planned archive rollback" in str(exc)
        else:
            raise AssertionError("Expected rollback")
    finally:
        db.execute("DROP TRIGGER fail_archive")
    assert not db.in_transaction and not rt.store.has_blob(digest)
    assert rt.store.branch_head(rt.run_id, rt.pointer_id) == (old.revision_id, old.root)
    rejected(ValueError, read_closing, rt.store, old, 0)
    driver.save({"action": "season-transition"})
    assert rt.store.has_blob(digest)
    rejected(G2ConflictError, read_closing, rt.store, old, 0)
    return verify(driver, 0)


def second(driver):
    before = verify(driver, 0)
    to_final(driver)
    marker = stage(driver)
    driver.save({"action": "season-transition"})
    assert before == verify(driver, 0)
    current = verify(driver, 1)
    assert marker["fingerprint"] == current["marker"]
    return {"first": before, "second": current}


def audit(driver):
    rt = driver.rt
    before = rt.store.db.total_changes
    results = [verify(driver, index) for index in (0, 1)]
    rejected(ValueError, read_closing, rt.store, SavedRankingSource.capture(rt), 2)
    assert rt.store.db.total_changes == before
    assert audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id)
    assert replay["head"] == rt.head_id and replay["steps"] > 0
    assert rt.store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    return {"archive": results, "replay": replay}


def fork_restore(driver):
    rt = driver.rt
    source = SavedRankingSource.capture(rt)
    store = rt.store
    rt.fork("archive-fork", "archive-fork-root")
    fork = L5Runtime.open(store, rt.run_id, rt.branch_id, pointer="archive-fork")
    try:
        prior = SavedRankingSource.capture(fork)
        assert read_closing(store, source, 1) == read_closing(store, prior, 1)
        fork.restore(driver.args.target, "rewind")
        restored = SavedRankingSource.capture(fork)
        rejected(ValueError, read_closing, store, restored, 1)
        assert read_closing(store, restored, 0) == read_closing(store, source, 0)
        rejected(G2ConflictError, read_closing, store, prior, 1)
        archive = rt.summary[KEY]["entries"][0]
        history = _History(store, rt.header)
        receipts = _Sequence(store, "tour.receipts", rt.summary, history.tour)
        receipt_digest = receipts.digest(archive["marker"]["receipt_index"])
        original, = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (receipt_digest,)).fetchone()
        try:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (original[:-1], receipt_digest))
            rejected(G2IntegrityError, read_closing, store, source, 0)
        finally:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (original, receipt_digest))
        digest = archive["ranking"]
        body, = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
        try:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body[:-1], digest))
            rejected(G2IntegrityError, read_closing, store, source, 0)
            rejected(G2IntegrityError, fork.restore, driver.args.target, "bad-rewind")
            assert SavedRankingSource.capture(fork) == restored
            assert store.branch_head(rt.run_id, restored.pointer_id) == (restored.revision_id, restored.root)
        finally:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest))
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        return {"parent": verify(driver, 1), "fork": canonical_hash(read_closing(store, restored, 0))}
    finally:
        fork.close()


def legacy(driver):
    rt = driver.rt
    to_final(driver)
    advance(driver)
    assert rt.cp.week.season_index == 1 and rt.cp.week.week == 1
    assert KEY not in rt.summary
    rejected(ValueError, read_closing, rt.store, SavedRankingSource.capture(rt), 0)
    return {"archived": False, "replay": replay_audit(rt.store, rt.run_id, rt.branch_id)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    phases = {"first": first, "recover": recover, "second": second, "audit": audit,
              "fork": fork_restore, "legacy": legacy}
    parser.add_argument("phase", choices=("seed", *phases))
    parser.add_argument("store", type=Path)
    parser.add_argument("--width", type=int, choices=(30, 61), default=61)
    parser.add_argument("--target")
    args = parser.parse_args()
    if args.phase == "seed":
        seed(args.store, args.width)
        return
    if args.phase == "fork" and not args.target:
        parser.error("fork requires a backup and the first transition's revision")
    driver = _Driver(SimpleNamespace(store=args.store, size=4, editions=1, target=args.target), io.StringIO())
    try:
        start = driver.rt.head_root
        result = phases[args.phase](driver)
        result.update(phase=args.phase, start=start, end=driver.rt.head_root, head=driver.rt.head_id)
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        driver.rt.close()
        driver.store.close()


if __name__ == "__main__":
    main()
