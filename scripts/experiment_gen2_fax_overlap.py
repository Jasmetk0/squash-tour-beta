"""One real L5 decision over simultaneous FAX windows. Disposable fixture only."""

import argparse
import io
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_chain import choices, fields, submitted
from experiment_gen2_fax_checks import refused
from experiment_gen2_fax_entry import advance, cohorts, ordered, publication
from experiment_gen2_fax_saved import command, inspect_results, published_results, step
from experiment_gen2_fax_scores import score
from experiment_gen2_fax_w21 import field_rows, participation, stale_confirmation
from experiment_gen2_season import _Driver

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_draw import KEY, adoption_input
from beta_engine.experiment_gen2.fax_entry import verify
from beta_engine.experiment_gen2.fax_windows import OVERLAP, OVERLAP_WEEKS
from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit


def reserve(rt):
    eligible = [pid for group in cohorts(rt, publication(rt, 7)) for pid in group]
    return ordered(publication(rt, 19), eligible)[-1]


def part(rt, action, target):
    if action == "fax-draw":
        return {}
    if action == "fax-qualification":
        expected = fields(rt, target)
        return {"players": {eid: field["late"] for eid, field in expected.items()},
                "wild_cards": {eid: field["wc"] for eid, field in expected.items()}}
    mains, _ = choices(rt, target)
    if action == "fax-main":
        players = {eid: group[:32] for eid, group in mains.items()}
        if target == 26:
            # One player files two provisional applications in this slot.
            # Both remain below the final cuts. No conflict resolution is invented.
            pid = reserve(rt)
            for group in players.values():
                assert pid not in group
                group.append(pid)
    else:
        assert action == "fax-close-main"
        players = {eid: [pid for pid in group if pid not in submitted(rt, eid, "main")]
                   for eid, group in mains.items()}
    return {"players": players}


def plans(rt):
    week = rt.cp.week.week
    due = rt.fax.operations(week)
    assert rt.ranking_at(rt.clock.ordinal(0, week + 1)) is None
    assert all(t - 8 <= week for t in due.values())
    # No Execute between these decisions. No command reads a sibling's draft.
    parts = {action: part(rt, action, target) for action, target in due.items()}
    return parts if len(parts) != 1 else next(iter(parts.values()))


def probe(rt, data, denied):
    with refused(rt, "include every due operation", denied, "missing"):
        rt.preview(command(rt, {k: v for k, v in data.items() if k != "fax-main"}))
    with refused(rt, "include every due operation", denied, "future"):
        rt.preview(command(rt, {**data, "extra": {}}))
    with refused(rt, "outside its reviewed stage", denied, "split"):
        rt.preview(command(rt, data).model_copy(update={"action": "fax-draw", "data": {}}))
    with refused(rt, "cannot provide its own", denied, "forced-draw"):
        rt.preview(command(rt, {**data, "fax-draw": {"seed": 1}}))
    with refused(rt, "cover exactly", denied, "wrong-event"):
        rt.preview(command(rt, {**data, "fax-main": data["fax-close-main"]}))
    invalid = deepcopy(data)
    group = next(iter(invalid["fax-main"]["players"].values()))
    group.append(group[0])
    with refused(rt, "Duplicate or ineligible", denied, "same-event"):
        rt.preview(command(rt, invalid))
    invalid = deepcopy(data)
    next(iter(invalid["fax-qualification"]["wild_cards"].values())).reverse()
    with refused(rt, "WC decision differs", denied, "bad-wc"):
        rt.preview(command(rt, invalid))
    stale_confirmation(rt, command(rt, data), denied)
    forward = rt.preview(command(rt, data))[0]
    reverse = dict(reversed(list(data.items())))
    assert forward == rt.preview(command(rt, reverse))[0]
    assert set(forward["impact"]["draw_inputs"]) == set(rt.fax.ids(20))
    assert set(forward["impact"]["direct"]) == set(rt.fax.ids(25))
    assert forward["impact"]["ranking"] == publication(rt, 19).fingerprint
    assert not submitted(rt, rt.fax.ids(26)[0], "main")
    return forward["preview_fingerprint"]


def decision(rt, week):
    receipt = rt.receipt_ids.get(f"fax-w{week}")
    impact = receipt.result["impact"]
    operations = rt.fax.operations(week)
    if len(operations) > 1:
        assert impact["operations"] == operations
    recent = [s for s in rt.fax.submissions if s.submission_week.week == week]
    ids = {s.player_id for s in recent}
    if recent:
        assert {s.validation_authority_id for s in recent} == {receipt.command_id}
        assert len({s.validation_authority_fingerprint for s in recent}) == 1
        assert len({s.decision_position for s in recent}) == 1
    if "fax-close-main" in operations:
        target = operations["fax-close-main"]
        assert impact["ranking"] == publication(rt, week).fingerprint
        for eid in rt.fax.ids(target):
            main = submitted(rt, eid, "main")
            ranking = ordered(publication(rt, week), main)
            assert impact["direct"][eid] == ranking[:len(impact["direct"][eid])]
    if week == 19:
        assert len(recent) == 98 and len(ids) < len(recent)
        assert all(reserve(rt) in submitted(rt, eid, "main") for eid in rt.fax.ids(26))
        assert not any(rt.history_edition(eid) for eid in rt.fax.ids(20))
    return {"operations": operations, "submissions": len(recent), "players": len(ids),
            "batch": impact["batch"], "component": impact["component"]}


def open_windows(driver, denied):
    rt = driver.rt
    assert rt.cp.week.week == 14
    advance(driver)
    while rt.cp.week.week < 19:
        if rt.fax.operations(rt.cp.week.week):
            step(driver, plans(rt))
        advance(driver)
    assert {r["edition_id"] for r in rt.receipt_ids.get("s0w19").result["impact"]["fax_announcements"]} == (
        set(rt.fax.ids(27))
    )
    data = plans(rt)
    fingerprint = probe(rt, data, denied)
    before = rt.head_id, rt.head_root
    step(driver, data, save=False)
    assert len(rt.pending) == 1 and before == (rt.head_id, rt.head_root)
    assert rt.pending[0][0]["expected_preview_fingerprint"] == fingerprint
    return {"window": decision(rt, 19), "preview": fingerprint}


def recover(driver):
    rt = driver.rt
    assert rt.cp.week.week == 19 and rt.recovery == {"status": "recovered", "entries": 1}
    request, _ = rt.pending[0]
    assert rt.execute(request) == rt.receipt_ids.get("fax-w19").result and len(rt.pending) == 1
    window = decision(rt, 19)
    driver.save({"action": "save-complete-window"})
    verify(rt)
    return {"window": window, "preview": request["expected_preview_fingerprint"]}


def adopt(driver, target, denied):
    rt = driver.rt
    source = rt.head_id
    expected = fields(rt, target)
    for i, (eid, field) in enumerate(expected.items()):
        plan, data = adoption_input(rt, eid)
        item = plan.source.draw_input
        assert item.ranking_snapshot_fingerprint == publication(rt, target - 6).fingerprint
        assert list(item.direct_main_player_ids) == field["direct"]
        assert list(item.qualification_player_ids) == field["qualification"]
        assert list(item.wild_card_player_ids) == field["wc"]
        step(driver, data.model_dump(mode="json"), eid, save=False)
        assert rt.history_edition(eid).created_saved_head == source
        if not i and len(expected) > 1:
            with refused(rt, "complete set", denied, f"partial-{target}"):
                rt.save("invalid-subset")
    driver.save({"action": "save-adoptions"})
    return source


def play(driver, week):
    rt = driver.rt
    expected = fields(rt, week)
    driver.play_slots(rt.cp.week.model_dump(mode="json"))
    driver.confirm_results()
    played = inspect_results(rt)
    records = [score(m.model_dump(mode="json"), week, event.number)
               for event in rt.cp.events for m in getattr(event, "accepted", ())]
    participation(records, expected)
    if week == 26:
        pid = reserve(rt)
        for eid in expected:
            assert pid in field_rows(rt, eid, "entry_fields")["below_qualification_cut_player_ids"]
        assert not any(pid in (m["a"], m["b"]) for m in records)
    assert driver.transition(rt.cp.week.model_dump(mode="json"))
    actual, proof, results, control = published_results(rt, week + 1)
    assert sum(r.points for r in results) == sum(v["points"] for v in played.values())
    return {"played": {k: [r["matches"], r["rallies"], r["points"]] for k, r in played.items()},
            "ranking": actual.fingerprint, "proof": proof.fingerprint, "without": control.fingerprint}


def block(driver, until, denied):
    rt = driver.rt
    weeks = {}
    while rt.cp.week.week < until:
        w = rt.cp.week.week
        row = weeks[w] = {}
        due = rt.fax.operations(w)
        if due:
            if w != 19:
                step(driver, plans(rt))
            row["window"] = decision(rt, w)
        if "fax-draw" in due:
            row["source"] = adopt(driver, w + 1, denied)
        if w in OVERLAP:
            row.update(play(driver, w))
        else:
            advance(driver)
    return {"weeks": weeks}


def audit(driver, denied, *, expected_applications=579):
    rt = driver.rt
    assert driver.pool is None and rt.cp.week.week == 28 and not rt.pending
    verify(rt)
    with refused(rt, "scope ends at W28", denied, "overrun"):
        driver.step("transition", "past-28")
    editions = set(OVERLAP_WEEKS)
    assert all(rt.history_edition(e).result_confirmed for e in editions)
    assert set(rt.payload["content"][KEY]["events"]) == editions
    assert len(rt.fax.submissions) == expected_applications
    count, rallies = Counter(), 0
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        event = rt.store.get_json(digest)
        for m in event.get("accepted", ()):
            key = m["match_id"].split(":")[0]
            if key in editions:
                count[key] += 1
                rallies += len(m["result"]["rally_log"]["events"])
    assert set(count) == editions and sum(count.values()) == 395
    proof = audit_checkpoint(rt.store, rt.run_id, rt.head_id, rt.head_root)
    assert proof["fingerprint"] == rt.cp_fp
    replay = replay_audit(rt.store, rt.run_id, rt.branch_id, from_anchor=False)
    assert replay["head"] == rt.head_id and replay["steps"] and replay["anchor"] == "not-used"
    assert list(rt.store.db.execute("PRAGMA integrity_check")) == [("ok",)]
    assert not list(rt.store.db.execute("PRAGMA foreign_key_check"))
    assert not list(rt.store.db.execute("SELECT * FROM l5_drafts"))
    return {"sqlite": "ok", "replay": replay, "matches": count, "rallies": rallies,
            "applications": len(rt.fax.submissions), "provisional": reserve(rt)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("window", "recover", "first", "second", "audit"))
    parser.add_argument("store", type=Path)
    args = parser.parse_args()
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    rt = driver.rt
    try:
        assert rt.fax.overlap
        start, denied = rt.head_root, {}
        if args.phase == "window":
            result = open_windows(driver, denied)
        elif args.phase == "recover":
            result = recover(driver)
        elif args.phase == "first":
            assert rt.cp.week.week == 19
            result = block(driver, 24, denied)
        elif args.phase == "second":
            assert rt.cp.week.week == 24
            result = block(driver, 28, denied)
        else:
            result = audit(driver, denied)
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"]
            result["parallel_checked"] = stats["checked"]
        result.update(phase=args.phase, start=start, end=rt.head_root, denied=denied, revision=rt.head_id,
                      cp=rt.cp_fp, week=rt.cp.week.week)
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()


if __name__ == "__main__":
    main()
