"""EXPERIMENT — DO NOT MERGE. Real pre-draw withdrawals on the L5 FAX calendar."""

import argparse
import io
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_checks import refused, state
from experiment_gen2_fax_entry import advance, assert_field, cohorts, enter, ordered, publication
from experiment_gen2_fax_saved import command, prepare, published_results, step
from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, adoption_input
from beta_engine.experiment_gen2.fax_entry import verify
from beta_engine.experiment_gen2.fax_rows import SLOT
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit


def dual(driver):
    result = prepare(driver, simultaneous=True)
    rt = driver.rt
    assert len(rt.fax.submissions) == 128 and len({s.player_id for s in rt.fax.submissions}) == 64
    return result


def setup(driver):
    rt = driver.rt
    assert rt.cp.week.week == 7 and rt.fax.overlap
    w7 = publication(rt, 7)
    groups = cohorts(rt, w7)
    mains, late, retract = {}, {}, {}
    dual_entries = len(rt.fax.submissions) == 128
    for i, eid in enumerate(rt.fax.ids(13)):
        order = groups[i]
        a = enter(driver, f"s0w7-{i}", order[-8:][::-1])
        assert_field(a, w7, order[-8:], 4)
        previous = [s for s in rt.fax.submissions if s.event_id == eid]
        early = {s.player_id for s in previous if s.player_id in order}
        retract.update({s.application_id: s.fingerprint for s in previous if s.player_id not in order})
        remaining = [pid for pid in order if pid not in early]
        assert len(early) == len(remaining) == 32
        mains[eid], late[eid] = remaining[1:], remaining[:1]
    assert len(retract) == (64 if dual_entries else 0)
    data = {"players": mains}
    if retract:
        data["retract_main"] = retract
    impact = step(driver, data)
    assert {r["application_id"]: r["fingerprint"] for r in impact.get("retracted_main", ())} == retract
    advance(driver)
    w8 = publication(rt, 8)
    assert w8.previous_fingerprint == w7.fingerprint
    for i, order in enumerate(groups):
        a = enter(driver, f"s0w8-{i}", ordered(w8, order)[::-1])
        assert_field(a, w8, order, 8)
    return late


def expected(rt, eid, late):
    event = rt.fax.events[eid]
    snapshot = publication(rt, 7)
    removed = {r["application_id"] for r in rt.receipt_ids.get("fax-w7").result["impact"].get("retracted_main", ())}
    early = [s for s in rt.fax.submissions if s.event_id == eid and s.entry_window == "main"
             and s.application_id not in removed]
    assert len(early) == 63
    direct = rt.receipt_ids.get("fax-w7").result["impact"]["direct"][eid]
    count = event.main_draw_size - event.qualifier_spots - event.wild_cards
    assert ordered(snapshot, [s.player_id for s in early])[:count] == direct
    assert rt.payload["content"][KEY]["events"][eid]["direct"] == direct
    pool = ordered(snapshot, [s.player_id for s in early if s.player_id not in direct] + late)
    # A Q-only application has no right to an original Direct, but leads the queue.
    assert len(late) == 1 and late == pool[:1] and late[0] not in direct
    n = 1 if event.category == "GOLD" else 2
    leaving = direct[:n]
    q = event.qualification_draw_size
    return {
        "refs": {s.application_id: s.fingerprint for s in early if s.player_id in leaving},
        "withdrawn": sorted(leaving), "original": direct, "promoted": pool[:n],
        "into_qualification": pool[q:q+n], "direct": ordered(snapshot, direct[n:] + pool[:n]),
        "q": pool[n:q+n], "prior_q": pool[:q], "prior_wc": pool[q:q+event.wild_cards],
        "wc": pool[q+n:q+n+event.wild_cards], "late": late,
    }


def probes(rt, revised, control, denied):
    eid, other = rt.fax.ids(13)
    refs = revised["withdraw_direct"]
    key = next(iter(refs[eid]))
    cut = rt.payload["content"][KEY]["events"][eid]
    active = cut.get("active_main", cut["main"])
    outsider = next(s for s in rt.fax.submissions if s.event_id == eid and s.fingerprint in active
                    and s.player_id not in cut["direct"])
    for name, changes, reason in (
        ("wrong-source", {eid: refs[other]}, "exact active"),
        ("damaged", {eid: {key: "0" * 64}}, "exact active"),
        ("unknown", {eid: {key: refs[eid][key], "absent": "0"*64}}, "exact active"),
        ("outside-main", {eid: {outsider.application_id: outsider.fingerprint}}, "exact active"),
        ("future", {"other": refs[eid]}, "nonempty subset"),
        ("empty", {eid: {}}, "nonempty subset"),
        ("missing", {}, "nonempty subset"),
    ):
        bad = {**revised, "withdraw_direct": {**refs, **changes} if changes else {}}
        with refused(rt, reason, denied, name):
            rt.preview(command(rt, bad))
    if cut.get("retracted_main"):
        old = cut["retracted_main"][0]
        bad = {**refs, eid: {old["application_id"]: old["fingerprint"]}}
        with refused(rt, "exact active", denied, "already-retracted"):
            rt.preview(command(rt, {**revised, "withdraw_direct": bad}))
    with refused(rt, "WC decision differs", denied, "stale-wc"):
        rt.preview(command(rt, {**revised, "wild_cards": control["command"]["data"]["wild_cards"]}))
    with refused(rt, "Stale FAX confirmation", denied, "stale-confirmation"):
        rt.execute({"command": command(rt, revised).model_dump(mode="json"), "explicit_confirmation": True,
                    "expected_preview_fingerprint": control["preview_fingerprint"]})


def close(driver):
    rt = driver.rt
    late = setup(driver)
    cases = {e: expected(rt, e, group) for e, group in late.items()}
    plain = {"players": late, "wild_cards": {e: c["prior_wc"] for e, c in cases.items()}}
    revised = {"players": late, "wild_cards": {e: c["wc"] for e, c in cases.items()},
               "withdraw_direct": {e: c["refs"] for e, c in cases.items()}}
    before, denied = state(rt), {}
    control = rt.preview(command(rt, plain))[0]
    assert "repairs" not in control["impact"]
    proposed = rt.preview(command(rt, revised))[0]
    assert proposed["preview_fingerprint"] != control["preview_fingerprint"]
    changed = deepcopy(revised)
    changed["withdraw_direct"] = {
        e: dict(reversed(list(refs.items()))) for e, refs in reversed(list(revised["withdraw_direct"].items()))
    }
    assert proposed == rt.preview(command(rt, changed))[0]
    probes(rt, revised, control, denied)
    assert state(rt) == before
    for eid, data in proposed["impact"]["repairs"].items():
        for key in ("withdrawn", "promoted", "into_qualification"):
            assert data[key] == cases[eid][key]
        assert data["ranking"] == publication(rt, 7).fingerprint
    assert step(driver, revised, save=False) == proposed["impact"]
    assert len(rt.pending) == 1
    return {"preview": proposed["preview_fingerprint"], "repairs": proposed["impact"]["repairs"],
            "denied": denied, "w7": publication(rt, 7).fingerprint, "w8": publication(rt, 8).fingerprint}


def saved_fields(rt):
    verify(rt)
    changes = rt.receipt_ids.get("fax-w8").result["impact"]["repairs"]
    assert set(changes) == set(rt.fax.ids(13))
    slots, cases = rt.payload["content"][SLOT], {}
    for eid, review in changes.items():
        late = [s.player_id for s in rt.fax.submissions if s.event_id == eid and s.entry_window == "qualification"]
        case = cases[eid] = expected(rt, eid, late)
        first, final = sorted((r for r in slots["entry_fields"] if r["event_id"] == eid),
                              key=lambda row: row["sequence"])
        assert (first["sequence"], final["sequence"]) == (1, 2)
        assert first["applications_json"] == final["applications_json"]
        assert first["field_fingerprint"] == final["predecessor_fingerprint"] == review["initial"]
        assert final["field_fingerprint"] == review["effective"]
        a, b = json.loads(first["payload_json"]), json.loads(final["payload_json"])
        assert a["ranking_snapshot_fingerprint"] == b["ranking_snapshot_fingerprint"] == review["ranking"]
        assert a["direct_main_player_ids"] == case["original"] and a["qualification_player_ids"] == case["prior_q"]
        assert b["direct_main_player_ids"] == case["direct"] and b["qualification_player_ids"] == case["q"]
        assert b["withdrawn_player_ids"] == case["withdrawn"]
        (wild,) = [r for r in slots["wild_card_authorities"] if r["event_id"] == eid]
        assert wild["field_sequence"] == 2 and wild["entry_field_fingerprint"] == review["effective"]
        assert json.loads(wild["payload_json"])["original_wild_card_player_ids"] == case["wc"]
    return changes, cases


def draw(driver):
    rt = driver.rt
    assert rt.cp.week.week == 8 and rt.recovery == {"status": "recovered", "entries": 1}
    request, _ = rt.pending[0]
    assert rt.execute(request) == rt.receipt_ids.get("fax-w8").result and len(rt.pending) == 1
    driver.save({"action": "save-repaired-fields"})
    changes, cases = saved_fields(rt)
    while rt.cp.week.week < 12:
        advance(driver)
    step(driver, {})
    for eid, case in cases.items():
        plan, _ = adoption_input(rt, eid)
        inputs = plan.source.draw_input
        assert inputs.field_sequence == 2 and inputs.entry_field_fingerprint == changes[eid]["effective"]
        assert inputs.ranking_snapshot_fingerprint == publication(rt, 7).fingerprint
        assert list(inputs.withdrawn_player_ids) == case["withdrawn"]
        assert list(inputs.direct_main_player_ids) == case["direct"]
        assert list(inputs.qualification_player_ids) == case["q"]
        assert list(inputs.wild_card_player_ids) == case["wc"]
    return {"preview": request["expected_preview_fingerprint"], "repairs": changes}


# Match projection adapted from the isolated comparison in #2134.
def sporting(m):
    result = m["result"]
    return {
        "seed": m["seed"], "players": [result["player_a_id"], result["player_b_id"]],
        "context": m["input_context"], "health": m["effective_health"],
        "winner": result["winner_player_id"], "sets": result["sets"],
        "scores": [event["score_after"] for event in result["rally_log"]["events"]],
        "termination": result["termination_reason"],
    }


def capture(rt, actual):
    stages, records, anchors = {}, {}, {}
    closed = [rt.store.get_json(h) for h in rt.closed["cp.events"].element_digests(rt.sink)]
    for slot in closed + [e.model_dump(mode="json") for e in rt.cp.events]:
        if slot.get("schema_version") == "calendar_native_sporting_week.v1":
            advance_row = slot["advance"]
            week = advance_row["target_week"]["week"]
            if week in (13, 14):
                assert week not in stages
                stages[week] = advance_row
        if slot.get("week", {}).get("week") == 13:
            for m in slot.get("accepted", ()):
                key = m["match_id"]
                assert key not in records
                records[key], anchors[key] = canonical_hash(sporting(m)), m["log_anchor_hash"]
    assert len(records) == 86 and set(stages) == {13, 14}
    return {"sports": records, "anchors": anchors, "stages": stages,
            "ranking": [(p.player_id, p.rank, p.points) for p in actual.rows]}


def audit(driver):
    rt = driver.rt
    assert driver.pool is None and rt.cp.week.week == 14 and not rt.pending
    changes, cases = saved_fields(rt)
    actual, proof, results, control = published_results(rt, 14)
    played, awards = {}, {}
    for eid in cases:
        played[eid] = {"main": set(), "qualification": set()}
        awards[eid] = {r.player_id: r.points for r in results if r.edition_id == eid}
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        for match in rt.store.get_json(digest).get("accepted", ()):
            key = match["match_id"].split(":")
            if key[0] in cases:
                played[key[0]][key[1]].update(match["result"][p] for p in ("player_a_id", "player_b_id"))
    summary = {}
    for eid, c in cases.items():
        main, q = played[eid]["main"], played[eid]["qualification"]
        assert main - q == set(c["direct"] + c["wc"]) and len(main & q) == 4
        assert q == set(c["q"]) and set(c["into_qualification"]) <= q
        assert set(c["promoted"]) <= main - q
        assert not set(c["withdrawn"]) & (main | q)
        assert set(awards[eid]) == main | q
        summary[eid] = {"late": c["late"], "main": len(main), "qualification": len(q),
                        "points": sum(awards[eid].values()), "wc": c["wc"],
                        "promoted_points": {p: awards[eid][p] for p in c["promoted"]}}
    checkpoint = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert checkpoint["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    evidence = capture(rt, actual)
    with driver.args.store.with_name("comparison.json").open("x") as out:
        json.dump(evidence, out, sort_keys=True)
    dropped = rt.receipt_ids.get("fax-w7").result["impact"].get("retracted_main", ())
    assert len({r["player_id"] for r in dropped}) == len(dropped)
    draws = {eid: rt.payload["content"][KEY]["events"][eid]["draw"] for eid in cases}
    return {"repairs": changes, "results": summary, "scored": len(results), "w14": actual.fingerprint,
            "dropped": len(dropped), "draws": draws, "sports": canonical_hash(evidence["sports"]),
            "without": control.fingerprint, "proof": proof.fingerprint, "replay": replay, "sqlite": "ok"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    phases = {fn.__name__: fn for fn in (dual, close, draw, audit)}
    parser.add_argument("phase", choices=phases)
    parser.add_argument("store", type=Path)
    args = parser.parse_args()
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    rt = driver.rt
    try:
        start = rt.head_root
        result = phases[args.phase](driver)
        result.update(phase=args.phase, start=start, end=rt.head_root, revision=rt.head_id,
                      cp=rt.cp_fp, week=rt.cp.week.week)
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"]
            result["parallel_checked"] = stats["checked"]
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()


if __name__ == "__main__":
    main()
