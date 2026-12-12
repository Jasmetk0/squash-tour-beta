"""EXPERIMENT — DO NOT MERGE. Inspect one pinned production FAX W4 Save."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

RUN = "run-216ef1fdd0e646678d64f2276fe5721f"
BRANCH = "branch-3b00f1ae65804f139e086b8dc1a29ae3"
REVISION = "saved-revision-1fec4f53d6654018bd051b10240c72e1"
TOUR = "calendar_tour_authority"
CHECKPOINT = "calendar_player_sporting_checkpoint"


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def read_source(database):
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(
            "SELECT r.payload_json, r.content_hash "
            "FROM run_branches b JOIN branch_saved_revisions r "
            "ON r.revision_id = b.saved_head_revision_id AND r.run_id = b.run_id "
            "AND r.branch_id = b.branch_id "
            "WHERE b.run_id = ? AND b.branch_id = ? AND r.revision_id = ?",
            (RUN, BRANCH, REVISION),
        ).fetchone()
        if row is None:
            raise ValueError("Pinned FAX W4 Saved HEAD was not found")
        payload = json.loads(read_payload(db, RUN, row[0]))
    content = payload["content"]
    checkpoint = parse_checkpoint_json(json.dumps(content[CHECKPOINT]["state"]))
    tour = content[TOUR]["state"]
    week = checkpoint.week.model_dump(mode="json")
    if week["season_index"] != 0 or week["week"] != 4 or week["calendar"]["weeks_per_year"] != 61:
        raise ValueError("The Saved HEAD does not identify FAX season 1 week 4")
    players = [player.model_dump(mode="json") for player in checkpoint.players]
    if len(players) != 1000 or len({p["player_id"] for p in players}) != 1000:
        raise ValueError("The Saved HEAD does not contain 1,000 distinct players")
    return {
        "saved_revision": REVISION,
        "run_id": RUN,
        "branch_id": BRANCH,
        "saved_content_hash": row[1],
        "week": week,
        "checkpoint_schema": checkpoint.schema_version,
        "tour_schema": tour["schema_version"],
        "checkpoint_fingerprint": tour["checkpoint_fingerprint"],
        "players": len(players),
        "players_sha": digest(players),
        "ranking_sha": digest(tour["rankings"][-1]),
    }


def production(database, output, source, report):
    from tests.api.test_calendar_tour_flow import command
    from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server, _request

    target = output / f"{report['engine']}.db"
    shutil.copyfile(database, target)
    report["stage"] = "production_inspect"
    with _configured_server(
        f"sqlite:///{target}", database.parent / "world-packages",
        database.parent / "fax-test-points-v1.json",
    ) as server:
        url = f"{server.base_url}/admin/runs/{RUN}/branches/{BRANCH}"
        start = time.perf_counter()
        status, view = _request("GET", url + "/calendar-tour")
        report["inspect_seconds"] = round(time.perf_counter() - start, 3)
        report["inspect_status"] = status
        if status != 200:
            raise ValueError(str(view)[:1000])
        if not view["saved"] or view["saved_head_revision_id"] != REVISION:
            raise ValueError("Production HTTP Inspect did not return the pinned clean Saved HEAD")
        if view["checkpoint_fingerprint"] != source["checkpoint_fingerprint"]:
            raise ValueError("Production HTTP Inspect checkpoint differs from the Saved input")
        if digest(view["state"]["rankings"][-1]) != source["ranking_sha"]:
            raise ValueError("Production HTTP Inspect ranking differs from the Saved input")
        report["transition_blockers"] = view["transition_blockers"]
        report["stage"] = "production_draw_adoption_review"
        status, plans = _request(
            "GET", url + f"/packages/fax-opening/adoptions?expected_revision_id={REVISION}"
        )
        report["adoption_status"] = status
        report["adoption_plans"] = [p["event_id"] for p in plans] if status == 200 else []
        report["adoption_ready"] = status == 200 and report["adoption_plans"] == [
            "FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006",
        ]
        if report["engine"] == "reference" and report["adoption_ready"]:
            review = command(view, "adopt-saved-draw", name="adopt-FAX-ACCEPT-WT-005", data=plans[0])
            report["stage"] = "reference_adoption_preview"
            status, preview = _request("POST", url + "/calendar-tour/preview", review)
            report["preview_status"] = status
            if status != 200:
                raise ValueError(str(preview)[:1000])
            (output / "adoption-command.txt").write_text(json.dumps(review), encoding="utf-8")


def gen2(database, output, report):
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    l2_path = output / "import-l2.db"
    l5_path = output / "migrated-l5.db"
    report["stage"] = "gen2_import"
    start = time.perf_counter()
    with closing(L2Store(l2_path, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, check_production_hash=True)
    report["import_seconds"] = round(time.perf_counter() - start, 3)
    report["imported_revisions"] = imported["revisions"]
    if imported["heads"].get(BRANCH) != REVISION:
        raise ValueError("L2 import selected a different Saved HEAD")
    report["stage"] = "gen2_migration"
    start = time.perf_counter()
    migration = migrate_from_l2(l2_path, l5_path, run_id=RUN, branch_id=BRANCH, semantic=True)
    report["migration_seconds"] = round(time.perf_counter() - start, 3)
    if migration["revision_id"] != REVISION:
        raise ValueError("L5 migration selected a different Saved HEAD")
    report["stage"] = "gen2_restart_process"
    report["process_id"] = os.getpid()
    completed = subprocess.run(
        [sys.executable, __file__, "gen2-reopen", str(database), str(output),
         "--expected-source", str(output / "source.json")],
        check=False,
    )
    if completed.returncode:
        raise ValueError(f"Gen II reopen process returned {completed.returncode}")


def gen2_reopen(output, source, report):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    report["stage"] = "gen2_reopen"
    report["process_id"] = os.getpid()
    start = time.perf_counter()
    with closing(L5Store(output / "migrated-l5.db", run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True, recover=False)) as runtime:
            report["reopen_seconds"] = round(time.perf_counter() - start, 3)
            view = runtime.tour_view()
            players = [player.model_dump(mode="json") for player in runtime.cp.players]
            ranking = runtime.state.rankings[-1].model_dump(mode="json")
            report.update(
                saved_revision=view["saved_head_revision_id"],
                week=view["week"],
                checkpoint_fingerprint=view["checkpoint_fingerprint"],
                players_sha=digest(players),
                ranking_sha=digest(ranking),
            )
            for key in ("saved_revision", "week", "checkpoint_fingerprint", "players_sha", "ranking_sha"):
                if report[key] != source[key]:
                    raise ValueError(f"L5 reopened W4 differs in {key}")
            review_path = output / "adoption-command.txt"
            if review_path.exists():
                from beta_engine.application.calendar_tour_service import CalendarTourCommand

                review = json.loads(review_path.read_text(encoding="utf-8"))
                for key in ("saved_head_revision_id", "checkpoint_fingerprint", "tour_fingerprint"):
                    field = "expected_saved_head" if key == "saved_head_revision_id" else f"expected_{key}"
                    review[field] = view[key]
                report["stage"] = "gen2_adoption_preview"
                runtime.preview(CalendarTourCommand.model_validate(review))
                report["preview_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("source", "production", "reference", "gen2", "gen2-reopen"))
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expected-source", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"engine": args.engine, "stage": "source", "passed": False}
    try:
        source = (
            json.loads(args.expected_source.read_text(encoding="utf-8"))["source"]
            if args.expected_source else read_source(args.database)
        )
        report["source"] = source
        if args.engine in ("production", "reference"):
            production(args.database, args.output, source, report)
        elif args.engine == "gen2":
            gen2(args.database, args.output, report)
        elif args.engine == "gen2-reopen":
            gen2_reopen(args.output, source, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        data = json.dumps(report, indent=2, sort_keys=True)
        (args.output / f"{args.engine}.json").write_text(data + "\n", encoding="utf-8")
        print(data, flush=True)


if __name__ == "__main__":
    main()
