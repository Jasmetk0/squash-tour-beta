"""Replay the retained FAX 008 checkpoint with a caller-selected engine checkout."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import time
import traceback

from pydantic import ValidationError

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5audit import lineage, replay_audit
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state


RUN = "run-a76f936d4f174e168683f4d3dc4c19dc"
BRANCH = "branch-13a9036558594c46944d73577a6da009"
SOURCE = "saved-revision-8efa3068db2f43d68b706e88845eef6f"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_saved(runtime, week):
    assert runtime.summary["facts"]["migrated_from"]["revision_id"] == SOURCE
    assert runtime.clock.weeks_per_year == 61
    assert (runtime.state.week.season_index, runtime.state.week.week) == (0, week)
    assert runtime.state.slot_cursor == 0 and not runtime.pending
    packages = load_saved_run_package_state(runtime.payload, run_id=RUN, branch_id=BRANCH)
    projection = CalendarPackageRunAdapter.project_calendar(packages, package_id="calendar-2000-2001")
    ids = [e.event_id for e in projection.calendar.events if e.event_id.startswith("FAX-ACCEPT-WT-")]
    assert sorted(ids) == [f"FAX-ACCEPT-WT-{i:03d}" for i in range(1, 81)]
    players = {p.player_id: p.model_dump(mode="json") for p in runtime.cp.players}
    assert len(players) == len(runtime.cp.players) >= 1_000
    return {
        "saved": runtime.head_id,
        "root": runtime.head_root,
        "tour": runtime.tour_fingerprint,
        "checkpoint": runtime.cp_fp,
        "players": len(players),
        "player_state": canonical_hash(players),
        "ranking": runtime.state.rankings[-1].fingerprint,
        "weeks_per_year": runtime.clock.weeks_per_year,
        "planned": len(ids),
    }


def record_lineage(store, report):
    report["stage"] = "validate SQLite and Saved lineage"
    assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert store.db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    chain = lineage(store, RUN, BRANCH)
    assert chain[0][0] == SOURCE
    report["head"], report["root"] = chain[-1]
    report["lineage"] = len(chain)
    actions = []
    for revision, root in chain:
        header = store.read_header(RUN, revision, root)
        actions.extend(store.get_json(digest)["command"]["action"] for digest in header["steps"])
    report["actions"] = sorted(set(actions))
    report["commands"] = len(actions)


def require_foreign_root_rejection(store, report):
    report["stage"] = "open Saved checkpoint"
    try:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)):
            raise AssertionError("Recheck this compatibility boundary with the full replay probe")
    except ValidationError as error:
        if not any(issue["type"] == "literal_error" and issue["input"] == "fax_sporting_root.v1"
                   for issue in error.errors()):
            raise
    report["stage"] = "incompatible"
    report["rejected_schema"] = "fax_sporting_root.v1"


def verify_replay(store, report):
    report["stage"] = "open Saved checkpoint"
    with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
        report["stage"] = "verify population, calendar and sporting facts"
        report["facts"] = inspect_saved(runtime, report["week"])
    report["stage"] = "replay every command from migration"
    replay = replay_audit(store, RUN, BRANCH, from_anchor=False)
    assert replay["head"] == report["head"] and replay["steps"] == report["commands"]
    assert replay["revisions"] == report["lineage"] - 1
    report["replay"] = replay
    report["stage"] = "reopen and compare post-replay state"
    with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
        assert inspect_saved(runtime, report["week"]) == report["facts"]
    report["stage"] = "complete"


def export_slots(store, report, path):
    from gen2_fax_worker_comparison import FaxSlotExport

    assert report["week"] == 7
    with closing(FaxSlotExport(path)) as observer:
        store.slot_pool = observer
        verify_replay(store, report)
        report["export"] = observer.result()
    assert report["facts"]["player_state"] == "03d6e3299f58dd1e405ebbd0049ee4e14b7d0506d6fe33b3f7da07c01a4060e0"


def check(path, report, args):
    with closing(L5Store(path, run_id=RUN)) as store:
        record_lineage(store, report)
        if args.check_rejection:
            require_foreign_root_rejection(store, report)
        elif args.export_slots:
            export_slots(store, report, Path("slots.jsonl"))
        else:
            verify_replay(store, report)
        assert store.branch_head(RUN, BRANCH) == (report["head"], report["root"])
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", type=int, choices=(5, 7), required=True)
    parser.add_argument("--engine", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-rejection", action="store_true", help="Assert rejection of the foreign FAX root")
    mode.add_argument("--export-slots", action="store_true", help="Export frozen inputs from verified FAX replay")
    args = parser.parse_args()
    source = Path("source.db")
    digest = sha(source)
    copy = Path("engine.db") if args.check_rejection else Path("reference.db")
    output = Path("results/engine.json") if args.check_rejection else Path("results/reference.json")
    with source.open("rb") as src, copy.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    assert sha(copy) == digest
    report = {"week": args.week, "engine": args.engine, "input": digest}
    started = time.monotonic()
    try:
        check(copy, report, args)
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)[:1600]}
        report["trace"] = traceback.format_exc()[-2900:]
        raise
    finally:
        report["seconds"] = round(time.monotonic() - started, 3)
        report["source_unchanged"] = sha(source) == digest
        report["copy_unchanged"] = sha(copy) == digest
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
        print("FAX_CHECKPOINT", json.dumps(report), flush=True)
        assert report["source_unchanged"] and report["copy_unchanged"]


if __name__ == "__main__":
    main()
