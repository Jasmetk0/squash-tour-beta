"""EXPERIMENT — DO NOT MERGE. W61/S1W1 evidence on the disposable #2127 seed only."""

from __future__ import annotations

import argparse
from dataclasses import replace
import io
import json
from pathlib import Path
from statistics import median
import time
from types import SimpleNamespace

from experiment_gen2_fax_draw import bind, calendar_copy, field_for
from experiment_gen2_fax_entry import advance, cohorts, enter, prepare, publication
from experiment_gen2_season import _Driver

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_field import TournamentEntryApplication
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource


def rejected(error, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except error:
        return
    raise AssertionError(f"Expected {error.__name__}")


def through_w61(driver):
    rt = driver.rt
    # Reuse the two oversubscribed cohorts and 16 concurrent W6 tournaments.
    initial = prepare(driver)
    w7 = publication(rt, 7)
    for i, group in enumerate(cohorts(rt, w7)):
        enter(driver, f"s0w7-{i}", group[-8:][::-1])
    advance(driver)
    for i, group in enumerate(cohorts(rt, w7)):
        enter(driver, f"s0w8-{i}", group[::-1])
    while rt.cp.week.week < 59:
        advance(driver)
    driver.args.editions, driver.args.size = 1, 8
    driver.create_editions(rt.cp.week.model_dump(mode="json"))
    advance(driver)
    advance(driver)
    week = rt.cp.week.model_dump(mode="json")
    assert week["week"] == 61 and week["season_index"] == 0
    driver.enter_due_editions(week)
    driver.play_slots(week)
    driver.confirm_results()
    event = rt.history_edition("s0w61-0")
    assert event.result_confirmed
    slots = [e.accepted for e in rt.cp.events if getattr(e, "accepted", ())]
    assert [len(matches) for matches in slots] == [4, 2, 1]
    assert len({m.match_id for matches in slots for m in matches}) == 7
    w61 = publication(rt, 61)
    assert not counted(w61, "s0w61-")
    return {"w7": initial["w7"], "w61": w61.fingerprint, "population": initial["population"],
            "revision": rt.head_id}


def counted(snapshot, prefix):
    return {(r.edition_id, r.player_id): r.points for row in snapshot.rows for r in row.counted_results
            if r.edition_id.startswith(prefix)}


def rollover(driver):
    rt = driver.rt
    assert (rt.cp.week.season_index, rt.cp.week.week) == (0, 61)
    old = SavedRankingSource.capture(rt)
    w61 = publication(rt, 61)
    next_ordinal = rt.clock.ordinal(1, 1)
    rejected(ValueError, old.read, rt.store, next_ordinal)
    step = driver.step("season-transition", "s0-season-transition")
    assert rt.cp.week.ordinal == next_ordinal
    # The Working Draft now includes W1. The Saved reader must still see W61.
    candidate = rt.ranking_at(next_ordinal)
    assert candidate is not None and counted(candidate, "s0w61-")
    assert old.read(rt.store, next_ordinal - 1) == (w61,)
    rejected(ValueError, old.read, rt.store, next_ordinal)
    driver.save(step)
    rejected(G2ConflictError, old.read, rt.store, next_ordinal - 1)
    saved = SavedRankingSource.capture(rt)
    current, previous = saved.read(rt.store, next_ordinal, next_ordinal - 1)
    assert previous == w61 and current == candidate
    assert current.previous_fingerprint == previous.fingerprint
    awards = counted(current, "s0w61-")
    for row in current.rows:
        for result in row.counted_results:
            if result.edition_id == "s0w61-0":
                assert result.completed_week == previous.week
                assert result.first_publication_week == current.week
    assert len(awards) == 8
    return {"w61": previous.fingerprint, "next_w1": current.fingerprint,
            "awards": len(awards), "points": sum(awards.values())}


def expire(driver):
    rt = driver.rt
    assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)
    opened = rt.state.rankings[-1]
    while rt.cp.week.week < 7:
        advance(driver)
    pin = SavedRankingSource.capture(rt)
    w = rt.clock.ordinal
    first, last, expired, old_w1 = pin.read(rt.store, w(0, 7), w(1, 6), w(1, 7), w(1, 1))
    assert old_w1 == opened and last.fingerprint == expired.previous_fingerprint
    original = counted(first, "s0w6-")
    remaining = counted(last, "s0w6-")
    assert len(original) == 128 and remaining and remaining.items() <= original.items()
    assert not counted(expired, "s0w6-")
    assert counted(expired, "s0w7-") and counted(expired, "s0w61-") == counted(opened, "s0w61-")
    return {"w7": first.fingerprint, "next_w1": opened.fingerprint, "next_w7": expired.fingerprint,
            "w6_awards": len(original), "before_expiry": len(remaining), "after_expiry": 0}


def compare(rt, saved, ordinal):
    """Same open process and SQLite, alternating ABBA. Not an end-to-end benchmark."""
    store = rt.store
    records = {"linear": [], "saved": []}
    fingerprints = set()
    for mode in ("linear", "saved", "saved", "linear") * 2:
        reads, size = store.counters.blobs_read, store.counters.bytes_read
        start = time.perf_counter_ns()
        value = rt.ranking_at(ordinal) if mode == "linear" else saved.read(store, ordinal)[0]
        elapsed = (time.perf_counter_ns() - start) / 1e6
        records[mode].append({"ms": round(elapsed, 3), "blobs": store.counters.blobs_read - reads,
                              "decoded_bytes": store.counters.bytes_read - size})
        fingerprints.add(value.fingerprint)
    assert len(fingerprints) == 1
    return {k: {"median_ms": median(r["ms"] for r in v), "samples": v} for k, v in records.items()}


def entry_dates(rt, pin):
    """Read-only counterfactual for the 68 fully in-Run dates of #2108.

    Fixed, disjoint applicant pools chosen from W2. No AI, eligibility, notice,
    acceptance or draw is installed. Slot numbers here are fixture inputs.
    """
    def week(clock, number):
        return RunWeekPosition(calendar=clock, season_index=0, week=number)

    events = {e.event_id: e for e in calendar_copy().calendar.events}
    schedule = []
    for number in range(12, 80):
        event = events[f"FAX-ACCEPT-WT-{number:03d}"]
        assert event.season_week == 1 + (number - 1) * 61 // 80
        schedule.append((event.event_id, week(rt.clock, event.season_week - 6)))
    by_id = pin.for_entries(rt.store, schedule)
    assert by_id == pin.for_entries(rt.store, reversed(schedule))
    assert len(by_id) == 68
    rejected(ValueError, pin.for_entries, rt.store, [schedule[0], schedule[0]])
    foreign = RunCalendar(61, 36, 2000, 2)
    rejected(ValueError, pin.for_entries, rt.store, [schedule[0], ("foreign", week(foreign, 7))])
    life, _ = rt.history_at(rt.clock.ordinal(0, 2))
    ids = sorted(p.player_id for p in life.players if p.status == "active" and p.age < 45)
    assert len(ids) >= 128
    chosen = {}
    changed = {}
    # Use the following week's publication only as an explicit negative control.
    later = pin.read(rt.store, *(date.ordinal + 1 for _, date in schedule))
    for (eid, date), new in zip(schedule, later, strict=True):
        event = events[eid]
        group = ids[:64] if event.category == "GOLD" else ids[64:128]
        entries = [TournamentEntryApplication(
            run_id=rt.run_id, branch_id=rt.branch_id, event_id=eid, application_id=f"{eid}:{pid}",
            player_id=pid, entry_window="qualification" if i == 0 else "main",
            decision_slot_ordinal=date.week + (i == 0), nr_tie_break_token="test-" + pid,
        ) for i, pid in enumerate(group)]
        frozen = bind(event, by_id[eid], rt.clock)
        assert frozen.ranking_week == date
        field = field_for(event, frozen, entries)
        assert field == field_for(event, frozen, reversed(entries))
        assert field.ranking_snapshot_fingerprint == by_id[eid].fingerprint
        assert set(field.direct_main_player_ids).isdisjoint(field.qualification_player_ids)
        chosen[eid] = field.fingerprint
        wrong = field_for(event, bind(event, new, rt.clock), entries)
        gain = set(wrong.direct_main_player_ids) - set(field.direct_main_player_ids)
        if gain:
            changed[eid] = len(gain)
    assert changed
    return {"events": len(chosen), "publications": len({w.ordinal for _, w in schedule}),
            "fields": canonical_hash(chosen), "changed_if_one_week_late": changed}


def audit(driver):
    rt = driver.rt
    assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 7)
    pin = SavedRankingSource.capture(rt)
    store = rt.store
    changes = store.db.total_changes
    first = rt.summary["facts"]["initial_ranking_ordinal"]
    last = rt.cp.week.ordinal
    targets = tuple(range(first, last + 1))
    w = rt.clock.ordinal
    # Every exact Official object agrees with the existing lookup, also
    # at segment/page boundaries and after both windows have advanced.
    rows = pin.read(store, *targets)
    for pos, snapshot in zip(targets, rows, strict=True):
        assert snapshot == rt.ranking_at(pos)
    assert all(a.fingerprint == b.previous_fingerprint for a, b in zip(rows, rows[1:]))
    w7, w8, w61, w1, duplicate = pin.read(store, w(0, 7), w(0, 8), w(0, 61), w(1, 1), w(0, 7))
    assert duplicate == w7 and w1.previous_fingerprint == w61.fingerprint
    for i in range(2):
        event = rt.history_edition(f"s0w7-{i}")
        binding = event.ranking_authority
        kwargs = {"event_id": event.edition.edition_id, "ranking_week": binding.ranking_week}
        assert pin.verify_entry(store, binding, **kwargs) == w7
        rejected(ValueError, pin.verify_entry, store, binding, **{**kwargs, "event_id": f"s0w7-{1-i}"})
        late = rt.history_edition(f"s0w8-{i}").ranking_authority
        assert late.ranking_snapshot == w8
        rejected(ValueError, pin.verify_entry, store, binding, **{**kwargs, "ranking_week": late.ranking_week})
        swapped = binding.model_copy(update={"ranking_snapshot": w8})
        rejected(ValueError, pin.verify_entry, store, swapped, **kwargs)
    rejected(ValueError, pin.read, store, last, last + 1)
    rejected(ValueError, pin.read, store, first - 1)
    rejected(G2IntegrityError, replace(pin, branch_id="other").read, store, last)
    rejected(G2IntegrityError, replace(pin, run_id="other").read, store, last)
    rejected(G2ConflictError, replace(pin, root="0" * 64).read, store, last)
    timings = compare(rt, pin, w(0, 61))
    dates = entry_dates(rt, pin)
    assert store.db.total_changes == changes and pin == SavedRankingSource.capture(rt)
    # Count distinct accepted matches from Saved sporting events, independent
    # of worker counters. A one-match final follows the ordinary serial path.
    accepted = [item["match_id"] for digest in rt.closed["cp.events"].element_digests(store)
                for item in store.get_json(digest).get("accepted", ())]
    assert len(accepted) == len(set(accepted)) == rt.summary["closed_played"] == 145
    assert audit_checkpoint(store, pin.run_id, pin.revision_id, pin.root)["fingerprint"] == rt.cp_fp
    replay = replay_audit(store, pin.run_id, pin.branch_id)
    assert replay["head"] == pin.revision_id and replay["steps"] > 0
    assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    return {"first": first, "last": last, "publications": len(rows), "played": len(accepted), "w7": w7.fingerprint, "w61": w61.fingerprint,
            "next_w1": w1.fingerprint, "next_w7": rows[-1].fingerprint,
            "replay": replay, "single_w61": timings, "schedule": dates, "closed": rt.closed["tour.rankings"].base}


def fork_restore(driver):
    """Only on a private SQLite backup. Rewind the fork without touching the parent."""
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rt = driver.rt
    store = rt.store
    assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 7)
    original = SavedRankingSource.capture(rt)
    w61, w1, w7 = rt.clock.ordinal(0, 61), rt.clock.ordinal(1, 1), rt.clock.ordinal(1, 7)
    expected = original.read(store, w61, w1, w7)
    rt.fork("history-fork", "history-fork-start")
    fork = L5Runtime.open(store, rt.run_id, rt.branch_id, pointer="history-fork")
    try:
        prior = SavedRankingSource.capture(fork)
        assert prior != original and prior.read(store, w61, w1, w7) == expected
        rejected(G2ConflictError, replace(original, pointer_id=prior.pointer_id).read, store, w61)
        fork.restore(driver.args.target, "history-fork-rewound")
        restored = SavedRankingSource.capture(fork)
        assert restored.read(store, w61) == expected[:1]
        rejected(ValueError, restored.read, store, w1)
        rejected(G2ConflictError, prior.read, store, w61)
        assert original.read(store, w61, w1, w7) == expected
    finally:
        fork.close()
    assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    return {"parent": expected[-1].fingerprint, "fork": expected[0].fingerprint}


PHASES = {"fork_restore": fork_restore, "through_w61": through_w61, "rollover": rollover, "expire": expire, "audit": audit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=PHASES)
    parser.add_argument("store", type=Path)
    parser.add_argument("--target")
    args = parser.parse_args()
    if args.phase == "fork_restore" and not args.target:
        parser.error("fork_restore requires the W61 revision on a backup")
    driver = _Driver(SimpleNamespace(store=args.store, target=args.target), io.StringIO())
    try:
        before = driver.rt.head_root
        result = PHASES[args.phase](driver)
        result.update(phase=args.phase, start=before, end=driver.rt.head_root)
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
