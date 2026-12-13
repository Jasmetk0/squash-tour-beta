"""Compare one migrated FAX W2 with its original stock Admin branch."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
from beta_engine.experiment_gen2.l5audit import replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Store, migrate_from_l2
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from experiment_gen2_admin_opt_in_acceptance import serve_migrated_store
from experiment_gen2_fax_saved_draw_probe import backup, connect_read, request, require
from tests.api.test_fax_native_opening import _restart

RUN = "run-a76f936d4f174e168683f4d3dc4c19dc"
BRANCH = "branch-13a9036558594c46944d73577a6da009"
HEAD = "saved-revision-8efa3068db2f43d68b706e88845eef6f"
TOUR = "4975ef29dcb91451b0fc68073b58d0ec2aa2a6acba5d8d4a379c1f3d74f489be"
EVENT = "FAX-ACCEPT-WT-004"
OPENING = "FAX-ACCEPT-WT-008"
PATH = f"/admin/runs/{RUN}/branches/{BRANCH}"
ADOPTIONS = PATH + "/packages/fax-opening/adoptions"


def authenticated_input(database):
    with closing(connect_read(database)) as conn:
        row = conn.execute(
            "SELECT r.payload_json FROM run_branches b JOIN branch_saved_revisions r "
            "ON r.revision_id=b.saved_head_revision_id AND r.run_id=b.run_id "
            "AND r.branch_id=b.branch_id WHERE b.run_id=? AND b.branch_id=? AND r.revision_id=?",
            (RUN, BRANCH, HEAD),
        ).fetchone()
        require(row is not None, "W2 archive does not have the recorded HEAD")
        payload = json.loads(read_payload(conn, RUN, row[0]))
    tour = payload["content"]["calendar_tour_authority"]
    require(tour["fingerprint"] == TOUR, "W2 Tour differs from recorded input")
    receipt = tour["state"]["receipts"][0]
    require(canonical_hash(receipt) == "5d9aa47aab2ce41c944b8b70b652aa418000db45507e003d357d988b39707163",
            "W1 receipt differs from the original verification")
    entry = receipt["result"]["entry"]
    require(
        entry["event_id"] == OPENING and entry["main_count"] == 416
        and entry["qualification_count"] == 120,
        "Expected the original W1 live entry receipt",
    )
    return receipt


def adopt(base, label, report, *, expected_plan=None):
    url = base + PATH + "/calendar-tour"
    view = request(report, label + "_inspect", url, 200)
    require(view["saved"] and view["saved_head_revision_id"] == HEAD, "Expected clean original W2")
    require(view["state"]["week"]["week"] == 2 and view["state"]["slot_cursor"] == 0, "Wrong W2 position")
    require("saved_draw_required:" + EVENT in view["transition_blockers"], "004 was not due in W2")
    plans = request(report, label + "_plans", base + ADOPTIONS + "?expected_revision_id=" + HEAD, 200)
    require([plan["event_id"] for plan in plans] == [EVENT], "Only 004 should be due")
    plan = plans[0]
    if expected_plan is not None:
        require(plan == expected_plan, "Gen II Draw plan differs from stock Admin")

    cmd = {
        "action": "adopt-saved-draw", "command_id": "pilot-adopt-004",
        "expected_saved_head": HEAD,
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 231, "operator_label": "Admin", "audit_reason": "Verify the reviewed W2 Draw 004",
        "data": plan,
    }
    preview = request(report, label + "_preview", url + "/preview", 200, cmd)
    commit = {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    if expected_plan is not None:
        request(report, "gen2_stale_confirm", url + "/execute", 409,
                dict(commit, expected_preview_fingerprint="0" * 64))
    executed = request(report, label + "_execute", url + "/execute?include_inspection=true", 201, commit)
    require(executed["result"] == preview["impact"], "Confirmed Draw differs from preview")
    live = executed["inspection"]
    require(live["saved_head_revision_id"] == HEAD and not live["saved"], "Execute changed Saved HEAD")
    authority, = (item for item in live["state"]["editions"] if item["edition"]["edition_id"] == EVENT)
    return plan, authority, live


def verify(database, out, report):
    archived = authenticated_input(database)
    report["opening_receipt_hash"] = canonical_hash(archived)
    l2, l5 = out / "source-l2.db", out / "gen2-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, check_production_hash=True)
    require(imported["heads"][BRANCH] == HEAD, "A foreign W2 revision was imported")

    stock = out / "stock"
    shutil.copytree(database.parent, stock, ignore=shutil.ignore_patterns("pair.db*"))
    backup(database, stock / "pair.db")
    with _restart(stock) as server:
        plan, expected, _ = adopt(server.base_url, "stock", report)

    report["migration"] = migrate_from_l2(
        l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True,
        saved_draw_events=((plan["season"], EVENT),),
    )
    with serve_migrated_store(l5, run_id=RUN, branch_id=BRANCH) as (base, pid):
        url = base + PATH + "/calendar-tour"
        request(report, "gen2_stale_source", base + ADOPTIONS + "?expected_revision_id=stale", 409)
        _, authority, live = adopt(base, "gen2", report, expected_plan=plan)
        require(authority == expected, "Gen II changed the adopted Draw authority")
        request(report, "gen2_dirty_source", base + ADOPTIONS + "?expected_revision_id=" + HEAD, 409)
        saved = request(report, "gen2_save", url + "/save", 201, {
            "expected_draft_version": live["draft_version"],
            "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
        })["saved_revision"]
        require(saved["parent_revision_id"] == HEAD, "Save rewrote the migration anchor")

    with serve_migrated_store(l5, run_id=RUN, branch_id=BRANCH) as (reopened, restarted_pid):
        require(restarted_pid != pid, "Expected a different OS process")
        url = reopened + PATH + "/calendar-tour"
        view = request(report, "gen2_restart", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == saved["revision_id"], "Save was lost")
        authority, = (item for item in view["state"]["editions"] if item["edition"]["edition_id"] == EVENT)
        require(authority == expected, "Draw authority changed after restart")
        require("saved_draw_required:" + EVENT not in view["transition_blockers"], "Saved Draw still blocked")
        recovered = request(report, "gen2_historic_retry", url + "/execute", 201, archived["request"])
        require(recovered == archived["result"], "Original opening receipt does not survive reopening")
        changed = dict(archived["request"], command=dict(archived["request"]["command"], audit_reason="changed"))
        request(report, "gen2_historic_mutation", url + "/execute", 409, changed)
        final = request(report, "gen2_final", url, 200)
        require(final == view, "Retry changed the Saved branch or the Working Draft")

    with closing(L5Store(l5, run_id=RUN)) as store:
        report["replay"] = replay_audit(store, RUN, BRANCH, from_anchor=False)
        require(report["replay"]["steps"] == 1, "The adoption is not the only new command")
        require(store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")
    report["adopted_event"] = EVENT
    report["plan_fingerprint"] = plan["source_plan_fingerprint"]
    report["saved"] = saved["revision_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {}
    try:
        verify(args.database, args.output, report)
    finally:
        (args.output / "fax-008-w2.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
