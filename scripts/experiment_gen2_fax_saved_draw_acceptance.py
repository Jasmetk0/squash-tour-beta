"""EXPERIMENT — DO NOT MERGE. Verify canonical FAX 005 adoption and replay."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiment_gen2_fax_saved_draw_probe import BRANCH, EVENT, RUN, archived_command, require

SAVED = "gen2-fax-005-adopted"


def reject(operation, message):
    try:
        operation()
    except ValueError as exc:
        require(message in str(exc), f"Unexpected failure: {exc}")
    else:
        raise ValueError(f"Incorrect acceptance: {message}")


def fingerprints(runtime):
    from beta_engine.domain.run_packages import canonical_hash

    return {
        "checkpoint": runtime.cp_fp,
        "roster": canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players]),
        "ranking": canonical_hash(runtime.state.rankings[-1].model_dump(mode="json")),
    }


def run(database, output, report):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2

    report["stage"] = "authenticate"
    sequence, command = archived_command(database)
    report["source_revision"] = command["expected_saved_head"]
    report["plan_fingerprint"] = command["data"]["source_plan_fingerprint"]
    l2 = output / "imported.db"
    l5 = output / "adoption.db"
    report["stage"] = "import"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, max_sequence=sequence)
    require(imported["heads"][BRANCH] == report["source_revision"], "Wrong imported source")
    report["imported_revisions"] = imported["revisions"]
    report["stage"] = "migrate"
    migrate_from_l2(
        l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True,
        saved_draw_events=((command["data"]["season"], EVENT),),
    )
    report["stage"] = "preview"
    with closing(L5Store(l5, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            initial_head = (runtime.head_id, runtime.head_root)
            require(initial_head[0] == command["expected_saved_head"], "Wrong L5 source")
            require(runtime.cp_fp == command["expected_checkpoint_fingerprint"], "Wrong L5 checkpoint")
            report.update(fingerprints=fingerprints(runtime), execute_pid=os.getpid())
            command["expected_tour_fingerprint"] = runtime.tour_fingerprint
            cmd = CalendarTourCommand.model_validate(command)
            tampered = {**command, "data": {**command["data"], "source_plan_fingerprint": "0" * 64}}
            reject(lambda: runtime.preview(CalendarTourCommand.model_validate(tampered)),
                   "Saved Draw adoption differs")
            preview = runtime.preview(cmd)[0]
            request = {
                "command": cmd.model_dump(mode="json"),
                "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True,
            }
            reject(lambda: runtime.execute({**request, "expected_preview_fingerprint": "0" * 64}),
                   "Confirmation is stale")
            require(not runtime.pending and store.branch_head(RUN, BRANCH) == initial_head,
                    "Preview or rejected confirmation changed authority")
            report["stage"] = "execute"
            started = time.monotonic()
            result = runtime.execute(request)
            report["execute_seconds"] = round(time.monotonic() - started, 3)
            require(result["adopted_source_plan_fingerprint"] == report["plan_fingerprint"],
                    "Executed the wrong Saved Draw plan")
            require(len(runtime.pending) == 1 and runtime.execute(request) == result
                    and len(runtime.pending) == 1, "Exact retry did not retain one receipt")
            require(store.branch_head(RUN, BRANCH) == initial_head, "Execute published without Save")
            require(fingerprints(runtime) == report["fingerprints"], "Draw changed sporting state")
            report["stage"] = "save"
            runtime.save(SAVED)
            require(store.branch_head(RUN, BRANCH)[0] == SAVED, "Save did not publish adopted Draw")
    (output / "expected.json").write_text(json.dumps(report), encoding="utf-8")
    report["stage"] = "restart"
    subprocess.run([sys.executable, __file__, "restart", str(database), str(output)], check=True)


def restart(output, report):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    expected = json.loads((output / "expected.json").read_text(encoding="utf-8"))
    report["restart_pid"] = os.getpid()
    require(report["restart_pid"] != expected["execute_pid"], "Restart reused the execute process")
    report["stage"] = "reopen"
    with closing(L5Store(output / "adoption.db", run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            require(runtime.head_id == SAVED and not runtime.pending, "Wrong reopened Saved HEAD")
            require(fingerprints(runtime) == expected["fingerprints"], "Reopened sporting state differs")
            adopted, = (a for a in runtime.state.editions if a.edition.edition_id == EVENT)
            require(adopted.canonical_binding.source_plan_fingerprint == expected["plan_fingerprint"],
                    "Reopened Draw source differs")
        report["stage"] = "replay"
        report["replay"] = replay_audit(store, RUN, BRANCH)
        require(report["replay"]["steps"] == 1 and report["replay"]["head"] == SAVED,
                "Replay missed the adopted Draw")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("run", "restart"))
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"phase": args.phase, "stage": "load", "passed": False}
    try:
        if args.phase == "run":
            run(args.database, args.output, report)
        else:
            restart(args.output, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.output / f"saved-draw-{args.phase}.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
