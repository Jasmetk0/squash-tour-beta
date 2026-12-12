"""EXPERIMENT — DO NOT MERGE. Review and adopt one archived FAX 005 Draw."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

EVENT = "FAX-ACCEPT-WT-005"
RUN = "run-72d6f72b79cc432184aa8182e2ee3b5c"
BRANCH = "branch-0c94bf5dc44a49d5a61f2bce260670e8"
TOUR = "calendar_tour_authority"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def connect_read(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def backup(database, output):
    with closing(connect_read(database)) as source, closing(sqlite3.connect(output)) as target:
        source.backup(target)


def find_source(database):
    """Select the most recent Saved ancestor before the first adoption in W3."""
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    with closing(connect_read(database)) as connection:
        head, = connection.execute(
            "SELECT saved_head_revision_id FROM run_branches WHERE run_id=? AND branch_id=?",
            (RUN, BRANCH),
        ).fetchone()
        revision = head
        while revision:
            parent, raw = connection.execute(
                "SELECT parent_revision_id, payload_json FROM branch_saved_revisions "
                "WHERE revision_id=? AND run_id=? AND branch_id=?",
                (revision, RUN, BRANCH),
            ).fetchone()
            saved = json.loads(read_payload(connection, RUN, raw))
            tour = saved["content"].get(TOUR, {}).get("state")
            if tour and tour["week"]["week"] < 3:
                break
            if (tour and tour["week"]["season_index"] == 0 and tour["week"]["week"] == 3
                    and tour["slot_cursor"] == 0
                    and not any(a["edition"]["edition_id"] == EVENT for a in tour["editions"])):
                return head, revision
            revision = parent
    raise ValueError("No reachable W3 predecessor of the first Saved Draw adoption")


def request(report, stage, url, expected, body=None, *, timeout=120):
    report["stage"] = stage
    started = time.monotonic()
    try:
        args = {} if body is None else {
            "data": json.dumps(body).encode(), "headers": {"Content-Type": "application/json"},
        }
        try:
            response = urlopen(Request(url, **args), timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            status = response.code
            result = json.load(response)
    finally:
        report.setdefault("seconds", {})[stage] = round(time.monotonic() - started, 3)
    report.setdefault("statuses", {})[stage] = status
    print(stage, status, report["seconds"][stage], flush=True)
    require(status == expected, str(result)[:1200])
    return result


def production(database, out, report):
    from tests.api.test_calendar_tour_flow import command
    from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server

    report["stage"] = "find_source"
    head, target = find_source(database)
    report.update(input_head=head, restore_target=target)
    trial = out / "reference-trial.db"
    backup(database, trial)

    def server():
        return _configured_server(
            f"sqlite:///{trial}", database.parent / "world-packages",
            database.parent / "fax-test-points-v1.json",
        )

    with server() as api:
        scope = f"/run-containers/{RUN}/branches/{BRANCH}"
        tour = api.base_url + f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
        restore = api.base_url + scope + f"/saved-revisions/{target}/restore"
        # This one setup request can warm caches. The actual operation budget is 120 s.
        review = request(report, "warmup_restore_preflight", restore + "-preflight", 200, timeout=300)
        require(review["can_restore"] and review["saved_head_revision_id"] == head, str(review))
        outcome = request(report, "restore", restore, 201, {
            "expected_head_saved_revision_id": head,
            "expected_draft_version": review["draft_version"],
            "expected_current_viewer_branch_id": review["current_viewer_branch_id"],
            "explicit_confirmation": True,
        })
        restored = outcome["saved_revision"]["revision_id"]
        report["restored_head"] = restored
        view = request(report, "inspect_restored", tour, 200)
        require(view["saved"] and view["saved_head_revision_id"] == restored, "Wrong restored HEAD")
        require(view["state"]["week"]["week"] == 3, "The restored week is not W3")
        plans = request(report, "read_adoption_plan",
                        tour.removesuffix("/calendar-tour") + "/packages/fax-opening/"
                        + "adoptions?expected_revision_id=" + restored, 200)
        require([p["event_id"] for p in plans] == [EVENT, "FAX-ACCEPT-WT-006"], str(plans)[:550])
        cmd = command(view, "adopt-saved-draw", name="adopt-" + EVENT, data=plans[0])
        (out / "adoption-command.txt").write_text(json.dumps(cmd), encoding="utf-8")
        backup(trial, out / "restored.db")
        preview = request(report, "preview_adoption", tour + "/preview", 200, cmd)
        execution = request(report, "execute_adoption", tour + "/execute?include_inspection=true", 201, {
            "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        working = execution["inspection"]
        saved = request(report, "save_adoption", tour + "/save", 201, {
            "expected_draft_version": working["draft_version"],
            "expected_calendar_tour_fingerprint": working["tour_fingerprint"],
        })
        report["adopted_head"] = saved["saved_revision"]["revision_id"]
    # A separate invocation of this test can later cover a real process restart.
    with server() as api:
        tour = api.base_url + f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
        view = request(report, "inspect_reopened", tour, 200)
        require(view["saved_head_revision_id"] == report["adopted_head"] and view["saved"],
                "The adoption is not Saved")
        matches = [a for a in view["state"]["editions"] if a["edition"]["edition_id"] == EVENT]
        require(len(matches) == 1, "The Saved adoption did not survive reopening")


def archived_command(database):
    """Authenticate the archived W3 envelope even if the HTTP restore times out."""
    from beta_engine.application.saved_fax_knockout_feeders import (
        freeze_knockout_feeder_plan,
        read_saved_fax_draw,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.application.fax_opening_play import opening_schedule
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    _, revision = find_source(database)
    with closing(connect_read(database)) as conn:
        sequence, parent, kind, schema, fingerprint, raw, changes = conn.execute(
            "SELECT sequence, parent_revision_id, kind, payload_schema_version, content_hash, "
            "payload_json, change_summary_json FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, revision),
        ).fetchone()
        payload = json.loads(read_payload(conn, RUN, raw))
    require(saved_revision_content_hash(
        revision_id=revision, run_id=RUN, branch_id=BRANCH, sequence=sequence,
        parent_revision_id=parent, kind=kind, payload_schema_version=schema,
        payload=payload, change_summary=json.loads(changes),
    ) == fingerprint, "The original Saved W3 envelope failed authentication")
    season = "2000/2001"
    source = read_saved_fax_draw(payload, run_id=RUN, branch_id=BRANCH, season=season, event_id=EVENT)
    plan = freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id=revision, source_saved_content_hash=fingerprint,
        calendar=RunCalendar.from_metadata(payload["run"]["run_calendar"]),
    )
    authority = payload["content"][TOUR]
    return sequence, {
        "action": "adopt-saved-draw", "command_id": "adopt-" + EVENT, "seed": 231,
        "operator_label": "Admin", "audit_reason": "Reviewed actual configured native Tour operation",
        "expected_saved_head": revision,
        "expected_checkpoint_fingerprint": authority["state"]["checkpoint_fingerprint"],
        "expected_tour_fingerprint": authority["fingerprint"],
        "data": {"event_id": EVENT, "season": season, "source_plan_fingerprint": plan.fingerprint,
                 "schedule": opening_schedule(source).model_dump(mode="json")},
    }


def candidate(database, out, report):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2

    restored = out / "restored.db"
    l2 = out / "restored-l2.db"
    l5 = out / "restored-l5.db"
    report["stage"] = "source"
    command_path = out / "adoption-command.txt"
    sequence = None
    if command_path.exists() and restored.exists():
        cmd = json.loads(command_path.read_text(encoding="utf-8"))
        report["source"] = "restored_http"
    else:
        sequence, cmd = archived_command(database)
        restored = database
        report["source"] = "authenticated_archived_predecessor"
    report["revision"] = cmd["expected_saved_head"]
    report["plan_fingerprint"] = cmd["data"]["source_plan_fingerprint"]
    report["stage"] = "import"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(restored, store, run_id=RUN, check_production_hash=True, max_sequence=sequence)
    require(imported["heads"][BRANCH] == cmd["expected_saved_head"], "Wrong imported revision")
    report["stage"] = "migrate"
    migrate_from_l2(l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True)
    report["stage"] = "open"
    with closing(L5Store(l5, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True, recover=False)) as runtime:
            view = runtime.tour_view()
            require(view["saved_head_revision_id"] == cmd["expected_saved_head"], "Wrong Gen II HEAD")
            require(view["checkpoint_fingerprint"] == cmd["expected_checkpoint_fingerprint"],
                    "Gen II checkpoint differs")
            cmd["expected_tour_fingerprint"] = view["tour_fingerprint"]
            report["stage"] = "preview_adoption"
            runtime.preview(CalendarTourCommand.model_validate(cmd))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("production", "candidate"))
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"engine": args.engine, "stage": "load", "passed": False}
    try:
        if args.engine == "production":
            production(args.database, args.output, report)
        else:
            candidate(args.database, args.output, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.output / f"{args.engine}-adoption.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
