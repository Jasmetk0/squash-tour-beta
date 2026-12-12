"""EXPERIMENT — DO NOT MERGE. Post-migration Saved v4 through real L5 operations."""

import argparse
import io
import json
import time
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_entry import (
    advance,
    assert_field,
    cohorts,
    enter,
    ordered,
    publication,
)
from experiment_gen2_season import _Driver, _rss

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, adoption_input
from beta_engine.experiment_gen2.fax_entry import FaxCommand, verify


def command(rt, data, eid=None):
    week = rt.cp.week.week
    return FaxCommand(
        action="adopt-saved-draw" if eid else rt.fax.stages[week],
        command_id="fax-adopt-" + eid if eid else f"fax-w{week}",
        expected_saved_head=rt.head_id,
        expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint,
        operator_label="FAX fixture operator",
        audit_reason="Manual applications, reviewed first reserve WC policy and Run-owned calendar",
        seed=200001,
        data=data,
    )


def step(driver, data, eid=None, *, save=True):
    rt = driver.rt
    cmd = command(rt, data, eid)
    before = rt.tour_view()
    rt.timers.clear()
    wall, cpu = time.perf_counter(), time.process_time()
    preview = rt.preview(cmd)[0]
    assert rt.tour_view() == before
    prepared = time.perf_counter()
    request = {
        "command": cmd.model_dump(mode="json"),
        "explicit_confirmation": True,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    }
    answer = rt.execute(request)
    elapsed = time.perf_counter()
    assert preview["impact"] == answer["impact"]
    retry = rt.execute(request)
    assert retry == answer
    record = {
        "action": cmd.action,
        "name": cmd.command_id,
        "impact": answer["impact"],
        "preview": round(prepared - wall, 5),
        "execute": round(elapsed - prepared, 5),
        "execute_cpu": round(time.process_time() - cpu, 5),
        "review": preview["preview_fingerprint"],
    }
    if save:
        driver.save(record)
    else:
        driver.write(record)
    return answer["impact"]


def prepare(driver, *, simultaneous=False):
    rt = driver.rt
    assert (rt.clock.weeks_per_year, rt.clock.season_start_year_week, rt.clock.start_year) == (61, 37, 2000)
    assert rt.cp.week.week == 2 and not rt.fax.submissions and not rt.cp.tournaments
    assert all(not a.draw and not a.submissions for a in rt.state.editions)
    assert KEY not in rt.comp_texts
    advance(driver)
    advance(driver)
    assert rt.cp.week.week == 4 and not rt.fax.submissions
    assert all(
        not set(rt.fax.events).intersection(t.public_event["announced_edition_ids"])
        for t in rt.state.transitions
    )
    first = set()
    for week, count, size in ((4, 16, 8), (5, 2, 4), (6, 2, 8)):
        assert rt.cp.week.week == week
        if week == 5:
            assert rt.state.transitions[-1].target_week == rt.cp.week
            assert not rt.fax.submissions and not any(rt.history_edition(e) for e in rt.fax.events)
            assert {
                a["edition_id"] for a in rt.state.transitions[-1].public_event["fax_announcements"]
            } == set(rt.fax.ids(13))
        driver.args.editions, driver.args.size = count, size
        driver.create_editions(rt.cp.week.model_dump(mode="json"))
        if week in (4, 6):
            life = rt.lifecycle[rt.cp.week.ordinal]
            ids = sorted(
                p.player_id
                for p in life.players
                if p.status == "active" and p.age < 45 and p.player_id not in first
            )
            entrants, capacity = (8, 4) if week == 4 else (128, 8)
            assert len(ids) >= entrants
            for index in range(entrants // capacity):
                enter(driver, f"s0w{week}-{index}", ids[capacity * index : capacity * (index + 1)])
            if week == 4:
                first.update(ids[:8])
            else:
                groups = {eid: ids[i * 64 : i * 64 + 32] for i, eid in enumerate(rt.fax.ids(13))}
                if simultaneous:
                    assert rt.fax.overlap and len(groups) == 2
                    both = sorted(pid for group in groups.values() for pid in group)
                    assert len(set(both)) == len(both) == 64
                    groups = {eid: list(both) for eid in groups}
                step(driver, {"players": groups})
        advance(driver)
    return {"population": len(rt.health.players), "w7": publication(rt, 7).fingerprint}


def draw(driver):
    rt = driver.rt
    w7 = publication(rt, 7)
    groups = cohorts(rt, w7)
    assert rt.cp.week.week == 7 and rt.ranking_at(rt.clock.ordinal(0, 8)) is None
    for i, order in enumerate(groups):
        a = enter(driver, f"s0w7-{i}", order[-8:][::-1])
        assert_field(a, w7, order[-8:], 4)
    mains, late, wild = {}, {}, {}
    for i, eid in enumerate(rt.fax.ids(13)):
        early = {s.player_id for s in rt.fax.submissions if s.event_id == eid}
        remaining = [pid for pid in groups[i] if pid not in early]
        assert len(early) == len(remaining) == 32
        mains[eid] = remaining[1:]
        late[eid] = remaining[:1]
    from experiment_gen2_fax_checks import refused

    denied = {}
    example = rt.fax.ids(13)[0]
    with refused(rt, "Repeated Main", denied, "duplicate-application"):
        duplicate = next(s.player_id for s in rt.fax.submissions if s.event_id == example)
        rt.preview(command(rt, {"players": {**mains, example: [duplicate]}}))
    with refused(rt, "ineligible", denied, "foreign-player"):
        rt.preview(command(rt, {"players": {**mains, example: ["non-roster"]}}))
    step(driver, {"players": mains})
    cuts = rt.payload["content"][KEY]["events"]
    advance(driver)
    w8 = publication(rt, 8)
    assert w8.previous_fingerprint == w7.fingerprint
    for i, order in enumerate(groups):
        a = enter(driver, f"s0w8-{i}", ordered(w8, order)[::-1])
        assert_field(a, w8, order, 8)
    for i, eid in enumerate(rt.fax.ids(13)):
        e = rt.fax.events[eid]
        direct = e.main_draw_size - e.qualifier_spots - e.wild_cards
        order = groups[i]
        assert cuts[eid]["direct"] == [p for p in order if p not in late[eid]][:direct]
        start = direct + e.qualification_draw_size
        wild[eid] = order[start : start + e.wild_cards]
    with refused(rt, "WC decision differs", denied, "invalid-nomination"):
        rt.preview(
            command(rt, {"players": late, "wild_cards": {**wild, example: list(reversed(wild[example]))}})
        )
    step(driver, {"players": late, "wild_cards": wild})
    while rt.cp.week.week < 12:
        advance(driver)
    with refused(rt, "committed W12", denied, "adopt-before-draw"):
        adoption_input(rt, example)
    step(driver, {})
    rows = {}
    for eid in rt.fax.ids(13):
        plan, _ = adoption_input(rt, eid)
        source = plan.source
        inputs = source.draw_input
        assert inputs.ranking_snapshot_fingerprint == w7.fingerprint
        assert inputs.wild_card_player_ids == tuple(wild[eid])
        assert late[eid][0] in inputs.qualification_player_ids
        assert list(inputs.direct_main_player_ids) == cuts[eid]["direct"]
        rows[eid] = {
            "plan": plan.fingerprint,
            "draw": source.draw.fingerprint,
            "inputs": inputs.fingerprint,
            "main": len(inputs.direct_main_player_ids),
            "q": len(inputs.qualification_player_ids),
            "wc": inputs.wild_card_player_ids,
            "late": late[eid],
        }
    return {
        "w7": w7.fingerprint,
        "w8": w8.fingerprint,
        "draws": rows,
        "rejected": denied,
        "saved_rows": rt.manifest_digests["simulation_slot_match_state"],
    }


def adopt(driver):
    rt = driver.rt
    source = rt.head_id
    ids = rt.fax.ids(13)
    for eid in ids:
        plan, data = adoption_input(rt, eid)
        impact = step(driver, data.model_dump(mode="json"), eid, save=False)
        if eid != ids[-1]:
            try:
                rt.save("invalid-partial-adoption")
            except ValueError as exc:
                assert "complete set" in str(exc)
            else:
                raise AssertionError("Incomplete adoption was saved")
        assert impact["source_plan"] == plan.fingerprint
        assert rt.history_edition(eid).created_saved_head == source
    verify(rt)
    assert rt.head_id == source
    return {"draw_revision": source, "pending": len(rt.pending)}


def recover(driver):
    rt = driver.rt
    source = rt.head_id
    count = len(rt.fax.ids(13))
    assert rt.recovery == {"status": "recovered", "entries": count}
    assert all(rt.history_edition(eid).created_saved_head == source for eid in rt.fax.ids(13))
    driver.save({"action": "save-adoptions", "count": count})
    advance(driver)
    assert rt.cp.week.week == 13
    return {"draw_revision": source, "w13": publication(rt, 13).fingerprint}


def following(rt):
    groups = cohorts(rt, publication(rt, 7))
    return {eid: groups[0 if rt.fax.events[eid].category == "GOLD" else 1] for eid in rt.fax.ids(20)}


def partial(driver):
    rt = driver.rt
    assert rt.cp.week.week == 13 and not rt.cp.tournaments
    step(driver, {"players": {eid: group[:32] for eid, group in following(rt).items()}})
    driver.save(driver.step("next-match", "s0w13-first-match"))
    assert len(rt.cp.events[-1].accepted) == 1
    match = rt.cp.events[-1].accepted[0]
    return {"first": match.match_id, "log": canonical_hash(match.model_dump(mode="json"))}


def inspect_results(rt):
    from experiment_gen2_fax_draw import score_check

    from beta_engine.application.native_canonical_ranked_awards import (
        prepare_native_canonical_ranked_awards,
    )

    played = {}
    for tournament in rt.cp.tournaments:
        eid = tournament.tournament_id
        a = rt.history_edition(eid)
        assert a.result_confirmed and tournament.fingerprint == a.tournament_fingerprint
        plan = a.canonical_binding.plan(a.draw)
        matches = tournament.matches
        by_id = {m.match_id: m for m in matches}
        assert set(by_id) == {node.match_id for node in plan.topology.plans}
        assert set(by_id).isdisjoint(plan.topology.bye_match_ids)
        assert len(plan.topology.qualifier_promotions) == 4
        for promotion in plan.topology.qualifier_promotions:
            main = by_id[promotion.target_match_id].result
            promoted = main.player_a_id if promotion.target_side == "top" else main.player_b_id
            assert promoted == by_id[promotion.source_match_id].result.winner_player_id
        projected = prepare_native_canonical_ranked_awards(plan=plan, matches=matches)
        awards = {a.player_id: a for a in projected.awards.awards}
        assert {a.player_id: a.ranking_points_awarded for a in tournament.ranking_awards} == {
            k: v.ranking_points_awarded for k, v in awards.items()
        }
        event = rt.fax.events[eid]
        count = event.main_draw_size - 1 + event.qualification_draw_size - event.qualifier_spots
        assert len(awards) == len(matches) + 1 == count + 1
        assert all(
            m.result.rally_log.events and m.result.timeline_log and m.result.stamina_log for m in matches
        )
        played[eid] = {
            **score_check(plan, by_id, awards),
            "matches": len(matches),
            "award_rows": len(awards),
            "champion": projected.result.champion_player_id,
            "played": tournament.fingerprint,
            "rallies": sum(len(m.result.rally_log.events) for m in matches),
            "records": canonical_hash([m.model_dump(mode="json") for m in matches]),
            "awards": projected.awards.fingerprint,
        }
    assert set(played) == set(rt.fax.ids(rt.cp.week.week))
    return played


def play(driver):
    rt = driver.rt
    assert rt.cp.week.week == 13
    match = rt.cp.events[-1].accepted[0]
    week = rt.cp.week.model_dump(mode="json")
    driver.play_slots(week)
    driver.confirm_results()
    return {
        "first": match.match_id,
        "log": canonical_hash(match.model_dump(mode="json")),
        "played": inspect_results(rt),
    }


def publish(driver):
    rt = driver.rt
    assert rt.cp.week.week == 13
    played = inspect_results(rt)
    transitioned = driver.transition(rt.cp.week.model_dump(mode="json"))
    assert transitioned
    assert rt.cp.week.week == 14
    ranking = publication(rt, 14)
    step(driver, {"players": {eid: group[32:] for eid, group in following(rt).items()}})
    return {"played": played, "w14": ranking.fingerprint}


def published_results(rt, week):
    """Rebuild the publication, then remove only the preceding pair's results."""
    from beta_engine.domain.players.calendar_native_ranking_bridge import (
        calculate_native_ranking_from_signed_lifecycle,
    )
    from beta_engine.infrastructure.db.run_prospect_source_state import (
        RunProspectSourceSnapshot,
    )

    previous, actual = publication(rt, week - 1), publication(rt, week)
    assert rt.cp.week.week == week
    ordinal = rt.cp.week.ordinal
    all_results = rt.ranking_results(rt.state, rt.cp, rt.cp.week, rt.clock)
    args = {
        "states": tuple(rt.history_at(i)[0] for i in range(ordinal + 1)),
        "source": rt.source
        or RunProspectSourceSnapshot("run_prospect_source.v1", rt.run_id, (), canonical_hash([])),
        "world_package_id": rt.world.world_package_id,
        "previous": previous,
        "policy": previous.policy,
        "submissions": tuple(s for s in rt.all_submissions(()) if s.submission_week.ordinal < ordinal),
    }
    reproduced, proof = calculate_native_ranking_from_signed_lifecycle(**args, results=all_results)
    assert reproduced == actual
    assert (
        proof.fingerprint == rt.receipt_ids.get(f"s0w{week}").result["impact"]["ranking_adoption_fingerprint"]
    )
    ids = rt.fax.ids(week - 1)
    results = [r for r in all_results if r.edition_id in ids]
    assert all(r.first_publication_week == actual.week and r.completed_week == previous.week for r in results)
    assert all(r.edition_id not in ids for row in previous.rows for r in row.counted_results)
    expected = sum(
        rt.fax.events[e].main_draw_size + rt.fax.events[e].qualification_draw_size
        - rt.fax.events[e].qualifier_spots for e in ids
    )
    assert expected and len({r.player_id for r in results}) == len(results) == expected
    without, _ = calculate_native_ranking_from_signed_lifecycle(
        **args, results=tuple(r for r in all_results if r.edition_id not in ids)
    )
    prior = {r.player_id: r.points for r in without.rows}
    gained = {r.player_id: r.points for r in results}
    assert {r.player_id: r.points for r in actual.rows} == {p: v + gained.get(p, 0) for p, v in prior.items()}
    assert actual.previous_fingerprint == without.previous_fingerprint == previous.fingerprint
    return actual, proof, results, without


def effect(rt):
    """Keep actual players, history, clock, policy and applications. Remove W13 results alone."""
    from beta_engine.experiment_gen2.fax_draw import resolve

    actual, proof, results, without = published_results(rt, 14)
    ids = rt.fax.ids(13)
    gained = {r.player_id: r.points for r in results}
    changes = {}
    for eid, group in following(rt).items():
        event = rt.fax.events[eid]
        submitted = tuple(s for s in rt.fax.submissions if s.event_id == eid)
        assert {s.player_id for s in submitted} == set(group)
        cmd = rt.receipt_ids.get("fax-w14").command_id
        binding, field = resolve(rt, event, submitted, cmd, actual)
        frozen = rt.payload["content"][KEY]["events"][eid]
        assert frozen["binding"] == binding.model_dump(mode="json") and frozen["direct"] == list(
            field.direct_main_player_ids
        )
        before = ordered(without, group)[: len(field.direct_main_player_ids)]
        after = list(field.direct_main_player_ids)
        assert after == ordered(actual, group)[: len(after)]
        new = set(after) - set(before)
        assert new <= gained.keys() and new
        changes[eid] = {
            "accepted": after,
            "without": before,
            "entered": sorted(new),
            "displaced": sorted(set(before) - set(after)),
            "field": field.fingerprint,
        }
    return {
        "control": without.fingerprint,
        "published": actual.fingerprint,
        "adoption": proof.fingerprint,
        "points": {eid: sum(r.points for r in results if r.edition_id == eid) for eid in ids},
        "changes": changes,
        "scored": len(results),
    }


def decisions(rt):
    from collections import Counter

    rows = {}
    for eid, event in rt.fax.events.items():
        cuts = rt.payload["content"][KEY]["events"][eid]
        applications = [s for s in rt.fax.submissions if s.event_id == eid]
        counts = Counter((s.submission_week.week, s.entry_window) for s in applications)
        weeks = {f"W{week}-{window}": n for (week, window), n in counts.items()}
        when = event.season_week - 8
        announcement = rt.receipt_ids.get(f"s0w{when}").result["impact"]["fax_announcements"]
        assert eid in {n["edition_id"] for n in announcement}
        stored = rt.history_edition(eid)
        rows[eid] = {
            "announced": when,
            "notice": canonical_hash(announcement),
            "applications": weeks,
            "submission_hash": canonical_hash([s.fingerprint for s in applications]),
            "direct": cuts["direct"],
            "cut": event.season_week - 6,
            "ranking": publication(rt, event.season_week - 6).fingerprint,
            "binding": canonical_hash(cuts["binding"]),
        }
        if stored:
            assert weeks == {"W6-main": 32, "W7-main": 31, "W8-qualification": 1}
            rows[eid].update(
                schema=stored.edition.schema_version,
                execution=stored.execution_fingerprint,
                draw=stored.draw.fingerprint,
                wc=cuts["wild_cards"],
                field=cuts["field"],
                source_revision=stored.created_saved_head,
                source_root=stored.canonical_binding.saved_content_hash,
            )
        else:
            assert weeks == {"W13-main": 32, "W14-main": 32}
    return rows


def audit(driver):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit

    rt = driver.rt
    assert driver.pool is None and rt.cp.week.week == 14
    verify(rt)
    comparison = effect(rt)
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    first = rt.match_detail(rt.receipt_ids.get("s0w13-first-match").result["impact"]["selected_match_ids"][0])
    started = time.perf_counter()
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    seconds = time.perf_counter() - started
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {
        "sqlite": "ok",
        "replay": replay,
        "replay_seconds": round(seconds, 5),
        "checkpoint": proof,
        "decisions": decisions(rt),
        "effect": comparison,
        "archived": canonical_hash(first.model_dump(mode="json")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from experiment_gen2_fax_checks import reject

    phases = {
        fn.__name__: fn for fn in (prepare, draw, reject, adopt, recover, partial, play, publish, audit)
    }
    parser.add_argument("phase", choices=phases)
    parser.add_argument("store", type=Path)
    parser.add_argument("--steps", type=Path)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    out = args.steps.open("x", buffering=1) if args.steps else io.StringIO()
    driver = _Driver(SimpleNamespace(store=args.store), out)
    opened = time.perf_counter()
    try:
        rt = driver.rt
        start = rt.head_root
        result = phases[args.phase](driver)
        result.update(
            phase=args.phase,
            start=start,
            end=rt.head_root,
            revision=rt.head_id,
            cp=rt.cp_fp,
            tour=rt.tour_fingerprint,
            week=rt.cp.week.week,
            wall=round(time.perf_counter() - wall, 5),
            cpu=round(time.process_time() - cpu, 5),
            open=round(opened - wall, 5),
            **_rss(),
        )
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"]
            result["parallel_checked"] = stats["checked"]
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        driver.rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()
        out.close()


if __name__ == "__main__":
    main()
