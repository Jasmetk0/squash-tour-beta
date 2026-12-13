"""FAX season acceptance through the opt-in Admin, for two declared fixture scopes."""

import argparse
from contextlib import closing
import io
import json
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_admin_opt_in_acceptance import serve_migrated_store
from experiment_gen2_fax_saved_draw_probe import backup, connect_read, request, require


def position(view):
    week = view["state"]["week"]
    return week["season_index"], week["week"]


def command(view, action, command_id):
    return {
        "action": action, "command_id": command_id, "edition_id": None, "data": {},
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 231, "operator_label": "Admin",
        "audit_reason": "Reviewed actual configured native Tour operation",
    }


def boundary_http(driver):
    """Compare direct and HTTP rollover from two SQLite copies of the same Saved W61."""
    from experiment_gen2_season import _Driver

    rt = driver.rt
    original = rt.store.path
    control_path = Path(original).with_name("w61-direct-control.sqlite")
    require(rt.cp.week.week == 61 and not rt.pending, "The boundary needs a clean Saved W61")
    header, checkpoint = rt.head_id, rt.cp_fp
    require(not control_path.exists(), "Use a fresh boundary control")
    backup(Path(original), control_path)
    control = _Driver(SimpleNamespace(store=control_path), io.StringIO())
    try:
        require(control.rt.head_id == header and control.rt.cp_fp == checkpoint,
                "The direct control did not start at the same authority")
        require(control.transition(control.rt.cp.week.model_dump(mode="json")), "Direct rollover blocked")
        expected_checkpoint = control.rt.cp_fp
        expected_ranking = control.rt.state.rankings[-1].model_dump(mode="json")
    finally:
        control.rt.close()
        if control.pool:
            control.pool.close()
        control.store.close()
    scope = {"run_id": rt.run_id, "branch_id": rt.branch_id}
    route = f"/admin/runs/{rt.run_id}/branches/{rt.branch_id}/calendar-tour"
    report = {"scope": "ten_selected_editions", "source": header}
    with serve_migrated_store(original, **scope) as (base_url, first_pid):
        url = base_url + route
        view = request(report, "w61_inspect", url, 200)
        require(view["saved"] and view["saved_head_revision_id"] == header
                and view["checkpoint_fingerprint"] == checkpoint and position(view) == (0, 61),
                "The HTTP server did not start from the same Saved W61")
        cmd = command(view, "season-transition", "s0-season-transition")
        preview = request(report, "rollover_preview", url + "/preview", 200, cmd)
        result = request(report, "rollover_execute", url + "/execute?include_inspection=true", 201, {
            "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        view = result["inspection"]
        require(position(view) == (1, 1) and not view["saved"] and view["saved_head_revision_id"] == header,
                "The rollover did not preserve the explicit Save boundary")
        require(view["checkpoint_fingerprint"] == expected_checkpoint
                and view["state"]["rankings"][-1] == expected_ranking, "Rollover differs from the direct control")
        saved = request(report, "rollover_save", url + "/save", 201, {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
        })["saved_revision"]
        require(saved["parent_revision_id"] == header, "Wrong season rollover lineage")
    with serve_migrated_store(original, **scope) as (base_url, second_pid):
        after = request(report, "rollover_restart", base_url + route, 200)
        require(first_pid != second_pid and after["saved"] and position(after) == (1, 1)
                and after["saved_head_revision_id"] == saved["revision_id"]
                and after["checkpoint_fingerprint"] == expected_checkpoint
                and after["state"]["rankings"][-1] == expected_ranking
                and after["players"] == view["players"], "Restart changed the new season")
    rt._load_head(semantic=True)
    require(rt.head_id == saved["revision_id"] and rt.cp_fp == expected_checkpoint, "Wrong reopened driver")
    report.update(
        target=rt.head_id, checkpoint=rt.cp_fp,
        ranking=rt.state.rankings[-1].fingerprint,
        first_pid=first_pid, second_pid=second_pid, passed=True,
    )
    Path(original).with_name("season-admin-boundary.json").write_text(json.dumps(report), encoding="utf-8")
    print(json.dumps({"admin_boundary": report}, sort_keys=True), flush=True)


def w6_gate(database, output, report):
    from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2
    from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
    import experiment_gen2_fax_w4_w6 as span

    scope = {"run_id": span.RUN, "branch_id": span.BRANCH}
    _, _, revisions = span.source_range(database)
    require(revisions and revisions[-1] == span.TARGET, "Wrong reference lineage")
    with closing(connect_read(database)) as conn:
        reference = span.signed_revision(conn, span.TARGET)
    packages = load_saved_run_package_state({"content": reference}, **scope)
    calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id="calendar-2000-2001")
    expected = {f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 81)}
    editions = {e.event_id for e in calendar.calendar.events if str(e.event_id).startswith("FAX-ACCEPT-WT-")}
    require(editions == expected, "The preserved FAX calendar is incomplete")
    state = reference[span.TOUR]["state"]
    played = {e["edition"]["edition_id"] for e in state["editions"] if e["result_confirmed"]}
    require(played == {f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 8)}, "Unexpected confirmed FAX editions")
    report.update(planned=len(editions), confirmed=len(played), saved_source=span.TARGET)
    l2, l5 = output / "gate-l2.db", output / "gate-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=span.RUN, check_production_hash=True)
    require(imported["heads"][span.BRANCH] == span.TARGET, "Wrong imported reference head")
    migrate_from_l2(l2, l5, **scope, semantic=True)
    route = f"/admin/runs/{span.RUN}/branches/{span.BRANCH}/calendar-tour"
    with serve_migrated_store(l5, **scope) as (base_url, _):
        url = base_url + route
        before = request(report, "w6_inspect", url, 200)
        require(position(before) == (0, 6) and before["saved"]
                and before["saved_head_revision_id"] == span.TARGET
                and before["checkpoint_fingerprint"] == reference[span.CP]["fingerprint"],
                "Wrong Saved W6")
        blocker = "saved_draw_required:FAX-ACCEPT-WT-008"
        require(before["transition_blockers"] == [blocker], "Unexpected W6 blockers")
        conflict = request(report, "w6_transition_rejected", url + "/preview", 409,
                           command(before, "transition", "verify-w6-game-required"))
        require(blocker in conflict["detail"]["message"], "Wrong reason for rejecting W6 transition")
        slot = request(report, "w6_slot_rejected", url + "/preview", 409,
                       command(before, "next-slot", "verify-w6-saved-draw-required"))
        require("Missing due Saved Draws: FAX-ACCEPT-WT-008" in slot["detail"]["message"],
                "The W6 play block did not identify 008")
        after = request(report, "w6_unchanged", url, 200)
        for key in ("saved", "saved_head_revision_id", "checkpoint_fingerprint",
                    "tour_fingerprint", "draft_version"):
            require(after[key] == before[key], "Rejected W6 preview changed authority")
    report.update(blocker=blocker, week=6, passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"passed": False}
    try:
        w6_gate(args.database, args.output, report)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        data = json.dumps(report, indent=2, sort_keys=True)
        (args.output / "season-w6-gate.json").write_text(data + "\n", encoding="utf-8")
        print(data, flush=True)


if __name__ == "__main__":
    main()
