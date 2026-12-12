"""EXPERIMENT — DO NOT MERGE. One process per Save from #2130 W14 to W21."""

import argparse
import json
import time
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_checks import refused
from experiment_gen2_fax_entry import ordered, publication
from experiment_gen2_fax_saved import command, effect, inspect_results, step
from experiment_gen2_fax_scores import archive, current, write_matches
from experiment_gen2_season import _Driver, _rss

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, adoption_input, saved_plan
from beta_engine.experiment_gen2.fax_entry import ACTIONS, verify
from beta_engine.experiment_gen2.fax_rows import SLOT
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit

# Two manual operator inputs specific to this fixture. Neither applied to Main.
LATE = {"FAX-ACCEPT-WT-026": ["P-2000-BOG-0007"], "FAX-ACCEPT-WT-027": ["P-2000-BOG-0004"]}
REFERENCE = Path(__file__).resolve().parents[1] / "docs/diagnostics/experiment_gen2_fax_saved/pair-1040.json"


def identity(rt):
    assert not rt.pending and not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {
        "revision": rt.head_id,
        "root": rt.head_root,
        "cp": rt.cp_fp,
        "tour": rt.tour_fingerprint,
        "week": rt.cp.week.week,
        "matches": canonical_hash(current(rt)) if rt.cp.week.week == 20 else None,
    }


def stale(rt, denied):
    """Retry the real operation from the previous HEAD as a fresh request, bypassing idempotent retry."""
    request = rt.store.get_json(rt.header["steps"][0])
    cmd = request["command"]
    assert cmd["expected_saved_head"] == rt.header["parent_revision_id"] != rt.head_id
    name = "probe-" + cmd["command_id"]
    assert name not in rt.receipt_ids
    reason = "Stale, duplicate" if cmd["action"] in ACTIONS else "Source HEAD or sporting/Tour input changed"
    with refused(rt, reason, denied, "stale-source"):
        rt.execute({**request, "command": {**cmd, "command_id": name}})


def stale_confirmation(rt, cmd, denied):
    preview = rt.preview(cmd)[0]
    request = {
        "command": cmd.model_dump(mode="json"),
        "explicit_confirmation": True,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
    }
    with refused(rt, "Stale FAX confirmation", denied, "stale-preview"):
        rt.execute({**request, "expected_preview_fingerprint": "0" * 64})
    return request


def field_rows(rt, eid, key):
    (row,) = [r for r in rt.payload["content"][SLOT][key] if r["event_id"] == eid]
    return json.loads(row["payload_json"])


def fields(rt, reference):
    """Independently rank all 128 original Main entrants, then the two Q-only entrants."""
    w14 = publication(rt, 14)
    assert w14.fingerprint == reference["published"]
    assert set(rt.fax.ids(20)) == set(LATE) == set(reference["changes"])
    close = rt.receipt_ids.get("fax-w14").result["impact"]
    data = {}
    for eid, late in LATE.items():
        event = rt.fax.events[eid]
        signed = [s for s in rt.fax.submissions if s.event_id == eid]
        main = [s.player_id for s in signed if s.entry_window == "main"]
        assert len(set(main)) == len(main) == 64 and not set(late).intersection(main)
        direct = ordered(w14, main)[: event.main_draw_size - event.qualifier_spots - event.wild_cards]
        change = reference["changes"][eid]
        cut = rt.payload["content"][KEY]["events"][eid]
        assert close["ranking"] == w14.fingerprint
        assert cut["binding"]["ranking_snapshot"] == w14.model_dump(mode="json")
        assert direct == cut["direct"] == close["direct"][eid] == change["accepted"]
        assert sorted(set(direct) - set(change["without"])) == change["entered"]
        assert sorted(set(change["without"]) - set(direct)) == change["displaced"]
        rest = ordered(w14, [p for p in main if p not in direct] + late)
        q = rest[: event.qualification_draw_size]
        below = rest[len(q) :]
        wc = below[: event.wild_cards]
        assert late[0] in q
        if "fax-w15" in rt.receipt_ids:
            assert [
                (s.player_id, s.submission_week.week) for s in signed if s.entry_window == "qualification"
            ] == [(late[0], 15)]
            field = field_rows(rt, eid, "entry_fields")
            assert field["ranking_snapshot_fingerprint"] == w14.fingerprint
            assert field["direct_main_player_ids"] == direct
            assert field["qualification_player_ids"] == q
            assert field["below_qualification_cut_player_ids"] == below
            assert field_rows(rt, eid, "wild_card_authorities")["original_wild_card_player_ids"] == wc
        if "fax-w19" in rt.receipt_ids:
            inputs = field_rows(rt, eid, "draw_inputs")
            assert inputs["ranking_snapshot_fingerprint"] == w14.fingerprint
            assert inputs["direct_main_player_ids"] == direct and inputs["qualification_player_ids"] == q
            assert inputs["wild_card_player_ids"] == wc
        data[eid] = {
            "direct": direct,
            "qualification": q,
            "below": below,
            "wc": wc,
            "late": late,
            "entered": change["entered"],
            "displaced": change["displaced"],
        }
    assert sum(len(v["direct"]) for v in data.values()) == 44
    assert sum(len(v["entered"]) for v in data.values()) == 10
    return data


def qualify(driver, expected, denied):
    rt = driver.rt
    wild = {eid: v["wc"] for eid, v in expected.items()}
    data = {"players": LATE, "wild_cards": wild}
    example = next(iter(LATE))
    with refused(rt, "Missing reviewed FAX stage", denied, "skip-qualification"):
        driver.step("transition", "skip-qualification")
    with refused(rt, "Repeated Main or Q", denied, "duplicate-main"):
        reused = {**LATE, example: expected[example]["direct"][:1]}
        rt.preview(command(rt, {**data, "players": reused}))
    with refused(rt, "WC decision differs", denied, "wrong-wc"):
        reordered = {**wild, example: wild[example][::-1]}
        rt.preview(command(rt, {**data, "wild_cards": reordered}))
    review = stale_confirmation(rt, command(rt, data), denied)
    for key in ("expected_checkpoint_fingerprint", "expected_tour_fingerprint"):
        stale_value = rt.receipt_ids.get("fax-w14").request["command"][key]
        assert stale_value != review["command"][key]
        with refused(rt, "Stale, duplicate", denied, key):
            rt.execute({**review, "command": {**review["command"], key: stale_value}})
    cut = rt.payload["content"][KEY]["events"][example]
    original = cut["direct"]
    try:
        cut["direct"] = original[::-1]
        with refused(rt, "Direct differs", denied, "changed-w14"):
            verify(rt)
    finally:
        cut["direct"] = original
    step(driver, data)
    return {"fields": expected, "publication_w15": publication(rt, 15).fingerprint}


def draw(driver, denied):
    rt = driver.rt
    with refused(rt, "committed W19", denied, "before-draw"):
        adoption_input(rt, next(iter(LATE)))
    stale_confirmation(rt, command(rt, {}), denied)
    impact = step(driver, {})
    assert set(impact["draw_inputs"]) == set(LATE)
    return {"draw_inputs": impact["draw_inputs"], "saved_rows": rt.manifest_digests[SLOT]}


def adopt(driver, denied):
    rt = driver.rt
    source = rt.head_id
    negative_adoption(driver, denied)
    rows = {}
    for eid in LATE:
        plan, data = adoption_input(rt, eid)
        impact = step(driver, data.model_dump(mode="json"), eid, save=False)
        assert impact["source_plan"] == plan.fingerprint and impact["source_root"] == rt.head_root
        authority = rt.history_edition(eid)
        assert authority.created_saved_head == source
        assert authority.edition.schema_version == "calendar_tournament_edition.v4"
        assert authority.edition.announcement_week.week == 12 and authority.edition.week.week == 20
        rows[eid] = {
            "plan": plan.fingerprint,
            "draw": plan.source.draw.fingerprint,
            "schema": authority.edition.schema_version,
            "inputs": plan.source.draw_input.fingerprint,
            "ranking": plan.source.draw_input.ranking_snapshot_fingerprint,
            "seed": plan.source.draw_input.draw_seed,
        }
        if len(rows) == 1:
            with refused(rt, "complete set", denied, "partial-save"):
                rt.save("invalid-partial-adoption")
    driver.save({"action": "save-adoptions", "count": len(rows)})
    return {"draws": rows, "source_revision": source}


def negative_adoption(driver, denied):
    rt = driver.rt
    eid = next(iter(LATE))
    _, data = adoption_input(rt, eid)
    cmd = command(rt, data.model_dump(mode="json"), eid)
    request = stale_confirmation(rt, cmd, denied)
    with refused(rt, "must be adopted", denied, "skip-adoption"):
        driver.step("transition", "skip-adoption")
    old = rt.history_edition(rt.fax.ids(13)[0]).canonical_binding
    with refused(rt, "exact draw Save", denied, "w12-as-w19"):
        saved_plan(rt, eid, old.saved_revision_id, old.saved_content_hash)
    with refused(rt, "authenticated source", denied, "wrong-plan"):
        rt.preview(command(rt, {**cmd.data, "source_plan_fingerprint": old.source_plan_fingerprint}, eid))
    for name, key, attr, value in (
        ("wrong-ranking", "draw_inputs", "ranking_snapshot_fingerprint", publication(rt, 19).fingerprint),
        ("changed-wc", "wild_card_authorities", "original_wild_card_player_ids", []),
        ("altered-direct", "entry_fields", "direct_main_player_ids", []),
    ):
        (row,) = [r for r in rt.payload["content"][SLOT][key] if r["event_id"] == eid]
        original = row["payload_json"]
        try:
            row["payload_json"] = json.dumps({**json.loads(original), attr: value})
            with refused(rt, "differs from its Saved revision", denied, name):
                rt.execute(request)
        finally:
            row["payload_json"] = original


def participation(rows, expected):
    """Trace each T−6 Direct to a real Main match and check all other entry routes."""
    direct_matches = {}
    for eid, value in expected.items():
        main, q = {}, set()
        for row in rows:
            if row["edition"] != eid:
                continue
            for player in (row["a"], row["b"]):
                if ":main:" in row["match_id"]:
                    main.setdefault(player, row["match_id"])
                else:
                    assert ":qualification:" in row["match_id"]
                    q.add(player)
        assert q == set(value["qualification"])
        assert len(q.intersection(main)) == 4
        assert main.keys() - q == set(value["direct"] + value["wc"])
        direct_matches[eid] = {pid: main[pid] for pid in value["direct"]}
        assert set(value["entered"]) <= direct_matches[eid].keys()
        assert set(value["displaced"]).isdisjoint(direct_matches[eid])
    return direct_matches


def verify_publication(rt):
    from experiment_gen2_fax_saved import published_results

    actual, proof, results, control = published_results(rt, 21)
    counted = [r for row in actual.rows for r in row.counted_results if r.edition_id in LATE]
    assert len(counted) == len(results) == 88
    assert {r.player_id: r for r in counted} == {r.player_id: r for r in results}
    return {
        "w20": actual.previous_fingerprint,
        "w21": actual.fingerprint,
        "without_w20": control.fingerprint,
        "adoption": proof.fingerprint,
        "counted": len(counted),
        "awards": {eid: {r.player_id: r.points for r in counted if r.edition_id == eid} for eid in LATE},
    }


def audit(driver, denied):
    rt = driver.rt
    assert driver.pool is None and rt.cp.week.week == 21
    verify(rt)
    with refused(rt, "scope ends at W21", denied, "overrun"):
        driver.step("transition", "past-w21")
    ranking = verify_publication(rt)
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    scores = archive(rt)
    (first,) = rt.receipt_ids.get("s0w20-first-match").result["impact"]["selected_match_ids"]
    assert rt.match_detail(first).match_id == first
    started = time.perf_counter()
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    duration = time.perf_counter() - started
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {
        "sqlite": "ok",
        "foreign_key_errors": 0,
        "drafts": 0,
        "replay": replay,
        "replay_seconds": round(duration, 5),
        "checkpoint": proof,
        "publication": ranking,
        "matches": write_matches(driver.args.store.with_name("matches.jsonl"), scores),
        "w20_records": canonical_hash([m for m in scores if m["week"] == 20]),
    }


def advance(driver, target):
    rt = driver.rt
    assert rt.cp.week.week == target - 1
    assert driver.transition(rt.cp.week.model_dump(mode="json"))
    assert rt.cp.week.week == target
    return {"ranking": publication(rt, target).fingerprint}


def phase_step(driver, phase, denied, expected, reference):
    rt = driver.rt
    if phase == "guard":
        with refused(rt, "scope ends at W14", denied, "opt-out"):
            driver.step("transition", "s0w15")
        return {}
    if phase == "w15":
        actual = effect(rt)
        assert actual == reference
        assert len(rt.health.players) == 1040
        return {"w14": actual, **advance(driver, 15)}
    if phase == "qualify":
        return qualify(driver, expected, denied)
    if phase in ("w16", "w17", "w18", "w19", "w20"):
        return advance(driver, int(phase[1:]))
    if phase == "draw":
        return draw(driver, denied)
    if phase == "adopt":
        return adopt(driver, denied)
    if phase == "audit":
        return audit(driver, denied)
    assert rt.cp.week.week == 20
    if phase == "first":
        assert not current(rt)
        driver.save(driver.step("next-match", "s0w20-first-match"))
        (first,) = current(rt)
        return {"first": first}
    if phase.startswith("slot-"):
        driver.save(driver.step("next-slot", "s0w20-" + phase))
        return {"accepted": len(current(rt))}
    if phase in ("confirm-026", "confirm-027"):
        eid = "FAX-ACCEPT-WT-" + phase[-3:]
        driver.save(driver.step("confirm-result", eid + ":confirm", edition_id=eid))
        assert rt.history_edition(eid).result_confirmed
        if phase == "confirm-027":
            return {"played": inspect_results(rt)}
        return {"confirmed": eid}
    assert phase == "publish"
    played = inspect_results(rt)
    awards = {
        t.tournament_id: {a.player_id: a.ranking_points_awarded for a in t.ranking_awards}
        for t in rt.cp.tournaments
    }
    rows = current(rt)
    assert len(rows) == 86
    assert {
        m.match_id: canonical_hash(m.model_dump(mode="json")) for t in rt.cp.tournaments for m in t.matches
    } == {m["match_id"]: m["record"] for m in rows}
    return {
        "played": played,
        "awards": awards,
        "w20_records": canonical_hash(rows),
        "direct_matches": participation(rows, expected),
        **advance(driver, 21),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase")
    parser.add_argument("store", type=Path)
    parser.add_argument("--steps", type=Path, required=True)
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text())["reports"]["audit"]
    wall, cpu = time.perf_counter(), time.process_time()
    with args.steps.open("x", buffering=1) as out:
        driver = _Driver(SimpleNamespace(store=args.store), out)
        opened = time.perf_counter()
        rt = driver.rt
        try:
            start = identity(rt)
            if args.phase in ("guard", "w15"):
                assert (start["root"], start["revision"], start["cp"], start["tour"]) == (
                    reference["end"],
                    reference["revision"],
                    reference["cp"],
                    reference["tour"],
                )
            denied = {}
            stale(rt, denied)
            expected = fields(rt, reference["effect"])
            result = phase_step(driver, args.phase, denied, expected, reference["effect"])
            assert fields(rt, reference["effect"]) == expected
            if driver.pool:
                stats = driver.pool.stats
                assert not stats["restarts"] and not stats["parent_fallback"]
                assert stats["checked"] == stats["matches"]
                result["parallel_checked"] = stats["checked"]
            result.update(
                phase=args.phase,
                start=start,
                end=identity(rt),
                rejected=denied,
                fields_hash=canonical_hash(expected),
                wall=round(time.perf_counter() - wall, 5),
                cpu=round(time.process_time() - cpu, 5),
                open=round(opened - wall, 5),
                **_rss(),
            )
            print(json.dumps(result, sort_keys=True), flush=True)
        finally:
            rt.close()
            if driver.pool:
                driver.pool.close()
            driver.store.close()


if __name__ == "__main__":
    main()
