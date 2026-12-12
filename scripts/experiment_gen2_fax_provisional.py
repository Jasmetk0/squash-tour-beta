"""EXPERIMENT — DO NOT MERGE. Retract a real competing Main choice before the cut."""

import argparse
import io
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_fax_chain import fields, submitted
from experiment_gen2_fax_checks import refused, state
from experiment_gen2_fax_entry import advance, ordered, publication
from experiment_gen2_fax_overlap import adopt, audit, block, plans, play
from experiment_gen2_fax_saved import command, step
from experiment_gen2_season import _Driver

from beta_engine.experiment_gen2.fax_draw import KEY
from beta_engine.experiment_gen2.fax_entry import verify

DROP = "FAX-ACCEPT-WT-034"
KEEP = "FAX-ACCEPT-WT-035"


def original(rt):
    rows = [s for s in rt.fax.submissions if s.submission_week.week == 19 and s.entry_window == "main"]
    both = set(s.player_id for s in rows if s.event_id == DROP) & set(
        s.player_id for s in rows if s.event_id == KEEP
    )
    # The lower ranked volunteer from #2140 remains below both cuts.
    assert len(both) == 2
    pid = ordered(publication(rt, 19), both)[0]
    (source,) = [s for s in rows if s.player_id == pid and s.event_id == DROP]
    return source


def propose(driver, denied):
    rt = driver.rt
    assert rt.cp.week.week == 14 and rt.fax.overlap
    advance(driver)
    block(driver, 19, denied)
    data = plans(rt)
    players = data["fax-main"]["players"]
    pid = ordered(publication(rt, 19), players[DROP])[0]
    assert pid not in players[KEEP]
    players[KEEP].append(pid)
    step(driver, data)
    source = original(rt)
    assert source.player_id == pid
    assert all(pid in submitted(rt, eid, "main") for eid in (DROP, KEEP))
    return {"player": pid, "application": source.application_id, "fingerprint": source.fingerprint}


def amended(data, refs):
    changed = deepcopy(data)
    changed["fax-close-main"]["retract_main"] = refs
    return changed


def negative(rt, data, source, denied):
    foreign = next(s for s in rt.fax.submissions if s.event_id not in {DROP, KEEP})
    new_player = data["fax-close-main"]["players"][DROP][0]
    invalid = {
        "foreign": {foreign.application_id: foreign.fingerprint},
        "changed": {source.application_id: "0" * 64},
        "nonexistent": {"unsubmitted": source.fingerprint},
        "not-previous": {f"{DROP}:{new_player}": source.fingerprint},
        "partly-valid": {source.application_id: source.fingerprint, "forged": source.fingerprint},
    }
    for label, refs in invalid.items():
        with refused(rt, "exact earlier Main application", denied, label):
            rt.preview(command(rt, amended(data, refs)))
    with refused(rt, "explicit references", denied, "empty"):
        rt.preview(command(rt, amended(data, {})))
    unexpected = deepcopy(data)
    unexpected["fax-main"]["retract_main"] = {source.application_id: source.fingerprint}
    with refused(rt, "cover exactly", denied, "other-stage"):
        rt.preview(command(rt, unexpected))


def close(driver, denied):
    rt = driver.rt
    assert rt.cp.week.week == 19
    adopt(driver, 20, denied)
    advance(driver)
    source = original(rt)
    pid = source.player_id
    data = plans(rt)
    before = state(rt)
    control = rt.preview(command(rt, data))[0]
    assert control["impact"]["multiple_direct"] == {pid: [DROP, KEEP]}
    assert "retracted_main" not in control["impact"]
    negative(rt, data, source, denied)
    revised = amended(data, {source.application_id: source.fingerprint})
    cmd = command(rt, revised)
    review = rt.preview(cmd)[0]
    assert review["preview_fingerprint"] != control["preview_fingerprint"]
    assert state(rt) == before
    with refused(rt, "Stale FAX confirmation", denied, "other-preview"):
        rt.execute({"command": cmd.model_dump(mode="json"), "explicit_confirmation": True,
                    "expected_preview_fingerprint": control["preview_fingerprint"]})
    first, after = control["impact"], review["impact"]
    assert first["ranking"] == after["ranking"] == publication(rt, 20).fingerprint
    assert "multiple_direct" not in after
    assert first["direct"][KEEP] == after["direct"][KEEP] and pid in after["direct"][KEEP]
    assert set(first["direct"][DROP]) - set(after["direct"][DROP]) == {pid}
    (promoted,) = set(after["direct"][DROP]) - set(first["direct"][DROP])
    assert len(after["direct"][DROP]) == 26 and len(after["direct"][KEEP]) == 18
    assert after["retracted_main"] == [{"player_id": pid, "event_id": DROP,
                                        "application_id": source.application_id, "fingerprint": source.fingerprint}]
    assert step(driver, revised, save=False) == after
    assert len(rt.pending) == 1
    return {"player": pid, "promoted": promoted, "ranking": after["ranking"],
            "preview": review["preview_fingerprint"], "conflicts_before": first["multiple_direct"],
            "retracted": after["retracted_main"]}


def evidence(rt):
    source = original(rt)
    pid = source.player_id
    record = rt.payload["content"][KEY]["events"][DROP]
    assert source.fingerprint in record["main"] and source.fingerprint not in record["active_main"]
    assert set(record["main"]) - set(record["active_main"]) == {source.fingerprint}
    assert [r["application_id"] for r in record["retracted_main"]] == [source.application_id]
    assert pid not in submitted(rt, DROP, "main") and pid in submitted(rt, KEEP, "main")
    active = submitted(rt, DROP, "main")
    ranking = publication(rt, 20)
    order = ordered(ranking, active)
    assert order[:26] == record["direct"]
    control = ordered(ranking, [*active, pid])[:26]
    (promoted,) = set(order[:26]) - set(control)
    return {"player": pid, "promoted": promoted, "fingerprint": source.fingerprint,
            "ranking": ranking.fingerprint}


def recover(driver, denied):
    rt = driver.rt
    assert rt.recovery == {"status": "recovered", "entries": 1}
    request, _ = rt.pending[0]
    assert rt.execute(request) == rt.receipt_ids.get("fax-w20").result and len(rt.pending) == 1
    driver.save({"action": "save-provisional-choice"})
    verify(rt)
    checked = evidence(rt)
    play(driver, 20)
    plan = plans(rt)
    source = original(rt)
    plan["fax-qualification"]["retract_main"] = {source.application_id: source.fingerprint}
    with refused(rt, "cover exactly", denied, "after-close"):
        rt.preview(command(rt, plan))
    return {**checked, "preview": request["expected_preview_fingerprint"]}


def through_draw(driver, denied):
    rt = driver.rt
    assert rt.cp.week.week == 21
    block(driver, 26, denied)
    checked = evidence(rt)
    expected = fields(rt, 26)
    for eid, value in expected.items():
        authority = rt.history_edition(eid)
        inputs = authority.canonical_binding.plan(authority.draw).source.draw_input
        assert inputs.ranking_snapshot_fingerprint == checked["ranking"]
        assert list(inputs.direct_main_player_ids) == value["direct"]
        assert list(inputs.wild_card_player_ids) == value["wc"]
        assert list(inputs.qualification_player_ids) == value["qualification"]
    assert checked["player"] in expected[KEEP]["direct"]
    assert checked["promoted"] in expected[DROP]["direct"]
    assert all(checked["player"] not in expected[DROP][field] for field in ("direct", "qualification", "wc"))
    return checked


def finish(driver, denied):
    rt = driver.rt
    assert rt.cp.week.week == 26
    checked = evidence(rt)
    played = block(driver, 28, denied)["weeks"][26]["played"]
    appearances = {pid: [] for pid in (checked["player"], checked["promoted"])}
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        event = rt.store.get_json(digest)
        for match in event.get("accepted", ()):
            mid = match["match_id"]
            if mid.split(":")[0] not in {DROP, KEEP}:
                continue
            result = match["result"]
            for pid in (result["player_a_id"], result["player_b_id"]):
                if pid in appearances:
                    appearances[pid].append(mid)
    for pid, eid in ((checked["player"], KEEP), (checked["promoted"], DROP)):
        assert appearances[pid] and all(mid.startswith(eid + ":main:") for mid in appearances[pid])
    return {**checked, "played": played, "matches": appearances}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    phases = {fn.__name__: fn for fn in (propose, close, recover, through_draw, finish)}
    parser.add_argument("phase", choices=(*phases, "audit"))
    parser.add_argument("store", type=Path)
    args = parser.parse_args()
    driver = _Driver(SimpleNamespace(store=args.store), io.StringIO())
    rt = driver.rt
    try:
        start, denied = rt.head_root, {}
        if args.phase == "audit":
            result = {**audit(driver, denied, expected_applications=580), **evidence(rt)}
        else:
            result = phases[args.phase](driver, denied)
        if driver.pool:
            stats = driver.pool.stats
            assert not stats["restarts"] and not stats["parent_fallback"]
            assert stats["checked"] == stats["matches"]
            result["parallel_checked"] = stats["checked"]
        result.update(phase=args.phase, start=start, end=rt.head_root, denied=denied,
                      head=rt.head_id, week=rt.cp.week.week, cp=rt.cp_fp)
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        rt.close()
        if driver.pool:
            driver.pool.close()
        driver.store.close()


if __name__ == "__main__":
    main()
