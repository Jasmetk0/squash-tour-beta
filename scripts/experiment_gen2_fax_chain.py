"""EXPERIMENT — DO NOT MERGE. Driver for a new ten-Edition FAX fixture only.

The first two cohorts exercise the existing W13 and W20 decisions. Later
Main choices use the ranking already published before play at T-7. The
T-6 snapshot is used only after publication. This is a deterministic test
operator, not a model of player preference or an automatic Tour policy.
"""

import argparse
import io
import json
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_checks import refused
from experiment_gen2_fax_entry import advance, cohorts, ordered, publication
from experiment_gen2_fax_saved import command, inspect_results, published_results, step
from experiment_gen2_fax_scores import score
from experiment_gen2_fax_w21 import LATE, field_rows, participation, stale, stale_confirmation
from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, adoption_input, saved_plan
from beta_engine.experiment_gen2.fax_entry import verify
from beta_engine.experiment_gen2.fax_windows import EVENT_WEEK, TARGETS
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit


def seats(event):
    return event.main_draw_size - event.qualifier_spots - event.wild_cards


def allocate(ranked, ids):
    """Split the top eligible ranks across simultaneous events without duplication."""
    if not ids or len(ranked) < 64 * len(ids) or len(set(ranked)) != len(ranked):
        raise ValueError("Incomplete or duplicate FAX candidate set")
    # Keep one player for an explicit Q-only decision in each group.
    return {eid: ranked[i::len(ids)][:64] for i, eid in enumerate(ids)}


def choices(rt, target):
    assert target > 20 and target - 7 <= rt.cp.week.week
    entrants = [pid for group in cohorts(rt, publication(rt, 7)) for pid in group]
    earlier = publication(rt, target - 7)
    groups = allocate(ordered(earlier, entrants), rt.fax.ids(target))
    mains, late = {}, {}
    for eid, group in groups.items():
        reserve = seats(rt.fax.events[eid]) + 2
        mains[eid] = group[:reserve] + group[reserve + 1:]
        late[eid] = group[reserve:reserve + 1]
    return mains, late


def submitted(rt, eid, window):
    cut = rt.payload["content"].get(KEY, {}).get("events", {}).get(eid, {})
    removed = {row["application_id"] for row in cut.get("retracted_main", ())}
    return [s.player_id for s in rt.fax.submissions if s.event_id == eid and s.entry_window == window
            and s.application_id not in removed]


def close_main(driver, target):
    """Compare two cuts with exactly the same applicants. Only results are removed."""
    rt = driver.rt
    cut = target - 6
    assert rt.cp.week.week == cut
    ranking, proof, results, control = published_results(rt, cut)
    if target > 20:
        groups, _ = choices(rt, target)
        for eid, group in groups.items():
            assert set(submitted(rt, eid, "main")) == set(group[:32])
        step(driver, {"players": {eid: group[32:] for eid, group in groups.items()}})
    close = rt.receipt_ids.get(f"fax-w{cut}").result["impact"]
    assert close["ranking"] == ranking.fingerprint
    changes = {}
    for eid in rt.fax.ids(target):
        event = rt.fax.events[eid]
        signed = submitted(rt, eid, "main")
        assert len(set(signed)) == len(signed) == (64 if target == 20 else 63)
        if target > 20:
            assert set(signed) == set(groups[eid])
        direct = ordered(ranking, signed)[:seats(event)]
        old = ordered(control, signed)[:len(direct)]
        stored = rt.payload["content"][KEY]["events"][eid]
        assert direct == close["direct"][eid] == stored["direct"]
        assert stored["binding"]["ranking_snapshot"] == ranking.model_dump(mode="json")
        entered = sorted(set(direct) - set(old))
        assert set(entered) <= {r.player_id for r in results}
        changes[eid] = {
            "direct": direct, "without": old, "entered": entered, "displaced": sorted(set(old) - set(direct)),
        }
    return {
        "w": cut, "ranking": ranking.fingerprint, "without": control.fingerprint, "proof": proof.fingerprint,
        "decisions": changes, "counted": len(results), "points": sum(r.points for r in results),
    }


def fields(rt, target):
    ranking = publication(rt, target - 6)
    late = LATE if target == 20 else choices(rt, target)[1]
    result = {}
    for eid in rt.fax.ids(target):
        event = rt.fax.events[eid]
        main = submitted(rt, eid, "main")
        assert not set(late[eid]).intersection(main)
        direct = ordered(ranking, main)[:seats(event)]
        assert direct == rt.payload["content"][KEY]["events"][eid]["direct"]
        rest = ordered(ranking, [p for p in main if p not in direct] + late[eid])
        size = event.qualification_draw_size
        wc = rest[size:size + event.wild_cards]
        result[eid] = {
            "direct": direct, "qualification": rest[:size], "wc": wc, "late": late[eid],
            "entered": [], "displaced": [],
        }
        if f"fax-w{target - 5}" in rt.receipt_ids:
            assert submitted(rt, eid, "qualification") == late[eid]
            actual = field_rows(rt, eid, "entry_fields")
            assert actual["ranking_snapshot_fingerprint"] == ranking.fingerprint
            assert actual["direct_main_player_ids"] == direct
            assert actual["qualification_player_ids"] == rest[:size]
            assert actual["below_qualification_cut_player_ids"] == rest[size:]
            assert field_rows(rt, eid, "wild_card_authorities")["original_wild_card_player_ids"] == wc
    return result


def setup_draw(driver, target, denied):
    rt = driver.rt
    assert rt.cp.week.week == target - 6
    advance(driver)
    expected = fields(rt, target)
    data = {"players": {eid: row["late"] for eid, row in expected.items()},
            "wild_cards": {eid: row["wc"] for eid, row in expected.items()}}
    eid = next(iter(expected))
    with refused(rt, "Missing reviewed FAX stage", denied, "skip-q"):
        driver.step("transition", "skip-q")
    with refused(rt, "Repeated Main or Q", denied, "duplicate-q"):
        invalid = {**data["players"], eid: expected[eid]["direct"][:1]}
        rt.preview(command(rt, {**data, "players": invalid}))
    with refused(rt, "WC decision differs", denied, "reserve-order"):
        invalid = {**data["wild_cards"], eid: expected[eid]["wc"][::-1]}
        rt.preview(command(rt, {**data, "wild_cards": invalid}))
    step(driver, data)
    assert fields(rt, target) == expected
    while rt.cp.week.week < target - 1:
        advance(driver)
    with refused(rt, "committed W", denied, "early-adoption"):
        adoption_input(rt, eid)
    stale_confirmation(rt, command(rt, {}), denied)
    impact = step(driver, {})
    assert set(impact["draw_inputs"]) == set(expected)
    return {"draws": impact["draw_inputs"], "fields": canonical_hash(expected)}


def adopt_draw(driver, target, denied):
    rt = driver.rt
    assert rt.cp.week.week == target - 1
    expected = fields(rt, target)
    source = rt.head_id
    old = rt.history_edition(rt.fax.ids(target - 7)[0]).canonical_binding
    with refused(rt, "exact draw Save", denied, "previous-draw"):
        saved_plan(rt, next(iter(expected)), old.saved_revision_id, old.saved_content_hash)
    with refused(rt, "must be adopted", denied, "skip-adoption"):
        driver.step("transition", "skip-adoption")
    inputs = {}
    for i, (eid, field) in enumerate(expected.items()):
        plan, data = adoption_input(rt, eid)
        item = plan.source.draw_input
        assert item.ranking_snapshot_fingerprint == publication(rt, target - 6).fingerprint
        assert list(item.direct_main_player_ids) == field["direct"]
        assert list(item.qualification_player_ids) == field["qualification"]
        assert list(item.wild_card_player_ids) == field["wc"]
        impact = step(driver, data.model_dump(mode="json"), eid, save=False)
        authority = rt.history_edition(eid)
        assert authority.created_saved_head == source and impact["source_root"] == rt.head_root
        assert authority.edition.schema_version == "calendar_tournament_edition.v4"
        assert authority.edition.announcement_week.week == target - 8
        inputs[eid] = item.fingerprint
        if not i and len(expected) > 1:
            with refused(rt, "complete set", denied, "partial-adoption"):
                rt.save("partial-adoption")
    driver.save({"action": "save-adoptions", "count": len(expected)})
    advance(driver)
    assert rt.cp.week.week == target and not rt.cp.tournaments
    if target + 7 in TARGETS:
        groups, _ = choices(rt, target + 7)
        assert rt.ranking_at(rt.clock.ordinal(0, target + 1)) is None
        step(driver, {"players": {eid: g[:32] for eid, g in groups.items()}})
    if target == 27:
        driver.save(driver.step("next-match", "s0w27-first-match"))
        assert len(rt.cp.events[-1].accepted) == 1
    return {"draws": inputs, "fields": canonical_hash(expected), "draw_save": source}


def play(driver, target):
    rt = driver.rt
    assert rt.cp.week.week == target
    expected = fields(rt, target)
    if target == 27:
        assert len(rt.cp.events[-1].accepted) == 1 and "s0w27-first-match" in rt.receipt_ids
    driver.play_slots(rt.cp.week.model_dump(mode="json"))
    driver.confirm_results()
    played = inspect_results(rt)
    records = [score(m.model_dump(mode="json"), target, event.number)
               for event in rt.cp.events for m in getattr(event, "accepted", ())]
    assert len(records) == sum(v["matches"] for v in played.values())
    direct = participation(records, expected)
    awards = {a.player_id: a.ranking_points_awarded for t in rt.cp.tournaments for a in t.ranking_awards}
    assert driver.transition(rt.cp.week.model_dump(mode="json"))
    assert rt.cp.week.week == target + 1
    published = publication(rt, target + 1)
    counted = {r.player_id: r.points for row in published.rows for r in row.counted_results
               if r.edition_id in played}
    assert counted == awards
    if target + 7 in TARGETS:
        close = close_main(driver, target + 7)
    else:
        actual, proof, results, control = published_results(rt, target + 1)
        close = {"w": target + 1, "ranking": actual.fingerprint, "without": control.fingerprint,
                 "proof": proof.fingerprint, "decisions": {}, "counted": len(results),
                 "points": sum(r.points for r in results)}
    assert close["points"] == sum(v["points"] for v in played.values())
    return {"played": played, "direct": direct, "close": close, "records": canonical_hash(records)}


def boundary(driver):
    rt = driver.rt
    assert rt.cp.week.week == 56 and rt.cp.week.season_index == 0
    while rt.cp.week.week < 61:
        advance(driver)
    out = publication(rt, 61)
    verify(rt)
    assert driver.transition(rt.cp.week.model_dump(mode="json"))
    assert (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)
    incoming = rt.ranking_at(rt.cp.week.ordinal)
    assert incoming.previous_fingerprint == out.fingerprint
    return {"last": out.fingerprint, "incoming": incoming.fingerprint,
            "first": incoming.rows[0].player_id, "points": incoming.rows[0].points}


def audit(driver, denied):
    rt = driver.rt
    assert driver.pool is None and (rt.cp.week.season_index, rt.cp.week.week) == (1, 1)
    assert "season_archive" not in rt.summary
    verify(rt)
    with refused(rt, "ends at S1W1", denied, "overrun"):
        driver.step("transition", "past-chain")
    assert len(rt.fax.submissions) == 642
    for target in TARGETS:
        for eid in rt.fax.ids(target):
            a = rt.history_edition(eid)
            assert a.result_confirmed and a.edition.schema_version == "calendar_tournament_edition.v4"
            assert a.canonical_binding.plan(a.draw).source.draw_input.ranking_snapshot_fingerprint == (
                publication(rt, target - 6).fingerprint
            )
    opening = rt.payload["content"]["calendar_standalone_match"]["state"]
    rows = [score(m, opening["week"]["week"], m["slot"]) for m in opening["matches"]]
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        event = rt.store.get_json(digest)
        for match in event.get("accepted", ()):
            assert match["week"] == event["week"]
            rows.append(score(match, event["week"]["week"], event["number"]))
    assert not any(getattr(e, "accepted", ()) for e in rt.cp.events)
    assert len(rows) == len({row["match_id"] for row in rows}) == 571
    assert Counter(row["week"] for row in rows) == {
        1: 3, 4: 6, 6: 112, 7: 6, 8: 14, 13: 86, 20: 86, 27: 51, 34: 35, 41: 51, 48: 35, 55: 86,
    }
    fax = [row for row in rows if row["edition"] in EVENT_WEEK]
    assert len(fax) == 430
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    started = time.perf_counter()
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {
        "sqlite": "ok", "replay": replay, "replay_seconds": round(time.perf_counter() - started, 3),
        "matches": len(rows), "match_hash": canonical_hash(rows), "rallies": sum(m["rallies"] for m in rows),
        "fax_rallies": sum(m["rallies"] for m in fax),
        "records": {w: canonical_hash([m for m in fax if m["week"] == w]) for w in TARGETS},
        "applications": len(rt.fax.submissions),
        "players": len({s.player_id for s in rt.fax.submissions}),
        "last": publication(rt, 61).fingerprint, "incoming": rt.ranking_at(rt.cp.week.ordinal).fingerprint,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("draw", "adopt", "play", "boundary", "audit"))
    parser.add_argument("week", type=int)
    parser.add_argument("store", type=Path)
    args = parser.parse_args()
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    rt = driver.rt
    try:
        assert rt.fax.chain and set(rt.fax.events) == set(EVENT_WEEK)
        start, denied = rt.head_root, {}
        if args.phase == "draw":
            stale(rt, denied)
            close = close_main(driver, 20) if args.week == 20 else None
            result = setup_draw(driver, args.week, denied)
            if close:
                result["initial"] = close
        elif args.phase == "adopt":
            stale(rt, denied)
            result = adopt_draw(driver, args.week, denied)
        elif args.phase == "play":
            result = play(driver, args.week)
        elif args.phase == "boundary":
            result = boundary(driver)
        else:
            result = audit(driver, denied)
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"]
            result["parallel_checked"] = stats["checked"]
        result.update(
            phase=args.phase, start=start, end=rt.head_root, rejected=denied, revision=rt.head_id,
            checkpoint=rt.cp_fp, tour=rt.tour_fingerprint,
            position=[rt.cp.week.season_index, rt.cp.week.week],
        )
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()


if __name__ == "__main__":
    main()
