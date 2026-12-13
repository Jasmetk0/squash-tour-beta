"""Advance the same migrated FAX Run from W2 to its live-entry Draw in W5."""

import argparse
from contextlib import closing
import json
from pathlib import Path

from beta_engine.application.fax_first_live_qualification import _source
from beta_engine.application.fax_live_entry_draw import live_draw_at_cutoff
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2
from beta_engine.experiment_gen2.saved_draw import first_receipt
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from experiment_gen2_admin_opt_in_acceptance import serve_migrated_store
from experiment_gen2_fax_008_w2 import ADOPTIONS, BRANCH, EVENT, HEAD, OPENING, PATH, RUN, authenticated_input
from experiment_gen2_fax_saved_draw_probe import request, require

DUE = {
    2: (EVENT,),
    3: ("FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006"),
    4: ("FAX-ACCEPT-WT-007",),
    5: (OPENING,),
}


def command(view, action, command_id, *, edition_id=None, data=None):
    return {
        "action": action,
        "command_id": command_id,
        "edition_id": edition_id,
        "data": data or {},
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 231,
        "operator_label": "Admin",
        "audit_reason": "Verify FAX live qualification through its reviewed Draw week",
    }


def apply(url, report, cmd, *, reject_stale=False):
    stage = cmd["command_id"]
    preview = request(report, stage + "_preview", url + "/preview", 200, cmd)
    payload = {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    if reject_stale:
        request(report, stage + "_stale", url + "/execute", 409,
                dict(payload, expected_preview_fingerprint="0" * 64))
    executed = request(report, stage + "_execute", url + "/execute?include_inspection=true", 201, payload)
    live = executed["inspection"]
    require(not live["saved"] and live["saved_head_revision_id"] == cmd["expected_saved_head"],
            "Execute should leave a Working Draft anchored to its previous Save")
    report["commands"] += 1
    return live, executed["result"]


def save(url, report, live, stage):
    receipt = request(report, stage + "_save", url + "/save", 201, {
        "expected_draft_version": live["draft_version"],
        "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
    })
    view = request(report, stage + "_saved_view", url, 200)
    require(view["saved"] and view["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"],
            "Save did not publish the exact Working Draft")
    return view


def adopt_due(base, url, view, report, week):
    for index, event in enumerate(DUE[week]):
        query = base + ADOPTIONS + "?expected_revision_id=" + view["saved_head_revision_id"]
        require("saved_draw_required:" + event in view["transition_blockers"], "Draw is not due")
        plans = request(report, event + "_plans", query, 200)
        require(tuple(p["event_id"] for p in plans) == DUE[week][index:], "Unexpected approved Draws")
        stage = "adopt-" + event
        cmd = command(view, "adopt-saved-draw", stage, data=plans[0])
        if event == OPENING:
            wrong = dict(cmd, data=dict(plans[0], source_plan_fingerprint="0" * 64))
            request(report, stage + "_wrong_source", url + "/preview", 409, wrong)
        live, result = apply(url, report, cmd, reject_stale=event == OPENING)
        require(result["adopted_source_plan_fingerprint"] == plans[0]["source_plan_fingerprint"],
                "Authority does not bind the reviewed source")
        view = save(url, report, live, stage)
        require("saved_draw_required:" + event not in view["transition_blockers"], "Draw still marked as missing")
        report["adopted"][event] = view["saved_head_revision_id"]
    return view


def play_week(url, view, report, week):
    matches = set()
    for _ in range(8):
        if view["next_slot"] is None:
            break
        slot = view["next_slot"]["number"]
        stage = f"w{week}-slot-{slot}"
        view, result = apply(url, report, command(view, "next-slot", stage))
        selected = set(result["impact"]["selected_match_ids"])
        require(selected and matches.isdisjoint(selected), "Empty or repeated match slot")
        matches.update(selected)
    require(view["next_slot"] is None and matches, f"W{week} must play all scheduled slots")
    view = save(url, report, view, f"w{week}-played")
    for authority in view["state"]["editions"]:
        edition = authority["edition"]
        if edition["week"]["week"] == week:
            require(authority["tournament_fingerprint"] is not None, "A due Edition was not played")
            stage = "confirm-" + edition["edition_id"]
            view, _ = apply(url, report, command(view, "confirm-result", stage, edition_id=edition["edition_id"]))
            view = save(url, report, view, stage)
    require(not view["transition_blockers"], f"W{week} still has blockers: {view['transition_blockers']}")
    stage = f"w{week}-transition"
    view, _ = apply(url, report, command(view, "transition", stage))
    report["weeks"][week] = {"matches": len(matches)}
    return save(url, report, view, stage)


def verify(database, out, report):
    archived = authenticated_input(database)
    report["opening_receipt_hash"] = canonical_hash(archived)
    l2, l5 = out / "source-l2.db", out / "gen2-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, check_production_hash=True)
    require(imported["heads"][BRANCH] == HEAD, "A foreign W2 revision was imported")
    report["migration"] = migrate_from_l2(
        l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True,
        saved_draw_events=(("2000/2001", EVENT),),
    )

    with serve_migrated_store(l5, run_id=RUN, branch_id=BRANCH) as (base, pid):
        url = base + PATH + "/calendar-tour"
        view = request(report, "w2_initial", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == HEAD, "Expected the original W2 revision")
        for week in DUE:
            require(view["state"]["week"]["week"] == week and view["state"]["slot_cursor"] == 0,
                    "Unexpected Draw position")
            if week == 5:
                request(report, "w5_missing_008", url + "/preview", 409, command(view, "next-slot", "w5-early-slot"))
            view = adopt_due(base, url, view, report, week)
            if week < 5:
                view = play_week(url, view, report, week)
        final_id = view["saved_head_revision_id"]

    with serve_migrated_store(l5, run_id=RUN, branch_id=BRANCH) as (base, restarted_pid):
        require(pid != restarted_pid, "Restart did not open a new process")
        url = base + PATH + "/calendar-tour"
        view = request(report, "w5_restart", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == final_id, "Save was lost")
        require(view["state"]["week"]["week"] == 5 and view["state"]["slot_cursor"] == 0, "Restart changed week or slot")
        recovered = request(report, "w5_historic_retry", url + "/execute", 201, archived["request"])
        require(recovered == archived["result"], "Original opening receipt does not survive reopening")

    with closing(L5Store(l5, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            require(runtime.closed["tour.receipts"].base > 0, "The W1 receipt was never closed")
            require(first_receipt(runtime).model_dump(mode="json") == archived, "Closed receipt differs")
            packages = load_saved_run_package_state(runtime.payload, run_id=RUN, branch_id=BRANCH)
            life, _ = runtime.history_at(0)
            _, binding = _source(packages, life.week)
            inputs, draw = live_draw_at_cutoff(archived, binding=binding, week=runtime.cp.week, slot_cursor=0)
            adopted = runtime.history_edition(OPENING)
            require(adopted.canonical_binding.draw_input == inputs and adopted.draw == draw,
                    "Draw differs from the original field, ranking or wild cards")
            require(adopted.canonical_binding.saved_revision_id == runtime.header["parent_revision_id"],
                    "Draw is not bound to the exact pre-adoption W5 head")
            report["draw"] = {"fingerprint": draw.fingerprint, "saved": final_id,
                              "qualifiers": len(inputs.qualification_player_ids),
                              "direct": len(inputs.direct_main_player_ids),
                              "wild_cards": len(inputs.wild_card_player_ids)}
        report["replay"] = replay_audit(store, RUN, BRANCH, from_anchor=False)
        require(report["replay"]["steps"] == report["commands"], "Replay did not verify every new command")
        require(store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"adopted": {}, "weeks": {}, "commands": 0}
    try:
        verify(args.database, args.output, report)
    finally:
        (args.output / "fax-008-w5.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
