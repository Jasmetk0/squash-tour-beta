"""EXPERIMENT — DO NOT MERGE. Replay actual reference FAX W4 through opening W6."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import time

from beta_engine.domain.run_packages import canonical_hash
from experiment_gen2_fax_saved_draw_probe import connect_read, require
from experiment_gen2_fax_w4_slot import CP, TOUR

RUN = "run-fc46c9acab8e436588112d6d601c3665"
BRANCH = "branch-1e426e15aea740f69ddea6805fcf2d03"

TARGET = "saved-revision-0b52b223ac0b452a99427f2adf8b8fc2"
TARGET_FINGERPRINT = "7dcf0571ae3932c23cbc4bfb8c8e0bf6db91043197bacb4b54399d58de2d1b70"


def source_range(database):
    """Pin one ancestry from the previously paired W4 head to the archived W6 head."""
    with closing(connect_read(database)) as conn:
        physical_head, = conn.execute(
            "SELECT saved_head_revision_id FROM run_branches WHERE run_id=? AND branch_id=?",
            (RUN, BRANCH),
        ).fetchone()
        require(physical_head == TARGET, "W6 archive has a different Run, Branch or Saved head")
        final = signed_revision(conn, TARGET)
        require(final[TOUR]["fingerprint"] == TARGET_FINGERPRINT, "Wrong archived W6 authority")
        first, = (r["request"]["command"] for r in final[TOUR]["state"]["receipts"]
                  if r["command_id"] == "slot-4-1")
        anchor = first["expected_saved_head"]
        start = signed_revision(conn, anchor)
        require(week_key(start[TOUR]["state"]["week"]) == (0, 4)
                and start[TOUR]["state"]["slot_cursor"] == 0
                and start[CP]["fingerprint"] == first["expected_checkpoint_fingerprint"],
                "The first W4 slot does not identify a clean archived source")
        cursor, revisions = TARGET, []
        while cursor:
            parent, sequence = conn.execute(
                "SELECT parent_revision_id, sequence FROM branch_saved_revisions "
                "WHERE revision_id=? AND run_id=? AND branch_id=?",
                (cursor, RUN, BRANCH),
            ).fetchone()
            if cursor == anchor:
                return anchor, sequence, list(reversed(revisions))
            revisions.append(cursor)
            cursor = parent
    raise ValueError("Archived W6 lacks the recorded W4 ancestor")


def signed_revision(conn, revision):
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    seq, parent, kind, schema, fingerprint, raw, changes = conn.execute(
        "SELECT sequence,parent_revision_id,kind,payload_schema_version,content_hash,"
        "payload_json,change_summary_json FROM branch_saved_revisions "
        "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, revision),
    ).fetchone()
    payload = json.loads(read_payload(conn, RUN, raw))
    require(saved_revision_content_hash(
        revision_id=revision, run_id=RUN, branch_id=BRANCH, sequence=seq,
        parent_revision_id=parent, kind=kind, payload_schema_version=schema,
        payload=payload, change_summary=json.loads(changes),
    ) == fingerprint, f"Archived Saved revision failed authentication: {revision}")
    return payload["content"]


def week_key(week):
    return week["season_index"], week["week"]


def source_slots(content):
    return {
        (*week_key(event["week"]), event["number"]): event
        for event in content[CP]["state"]["events"]
        if event.get("accepted")
    }


def play_command(runtime, recorded, slots, report):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand

    command = dict(recorded["request"]["command"])
    action = command["action"]
    sample = {"command": command["command_id"], "action": action}
    report["commands"].append(sample)
    report["stage"] = "preview"
    require(runtime.head_id == command["expected_saved_head"]
            and runtime.cp_fp == command["expected_checkpoint_fingerprint"],
            "Current Gen II inputs differ from the original Admin request")
    command["expected_tour_fingerprint"] = runtime.tour_fingerprint
    start = time.monotonic()
    preview = runtime.preview(CalendarTourCommand.model_validate(command))[0]
    sample["preview_seconds"] = round(time.monotonic() - start, 3)
    report["stage"] = "execute"
    start = time.monotonic()
    result = runtime.execute({
        "command": command,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    sample["execute_seconds"] = round(time.monotonic() - start, 3)
    original = recorded["result"]
    report["stage"] = "compare_command"
    if action == "next-slot":
        current = runtime.cp.events[-1].model_dump(mode="json")
        key = (*week_key(current["week"]), current["number"])
        sample.update(week=key[1], slot=key[2], matches=len(current["accepted"]))
        require(result["match_ids"] == original["match_ids"], "Slot match identities differ")
        require(current == slots[key], "Slot sporting record or match logs differ")
    if action == "confirm-result":
        require(result["results"] == original["results"], "Confirmed ranking awards differ")
    if "checkpoint_fingerprint" in original:
        require(runtime.cp_fp == original["checkpoint_fingerprint"],
                "Checkpoint differs after the recorded command")


def replay(database, output, report):
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2

    report["stage"] = "authenticate"
    anchor, sequence, revisions = source_range(database)
    report["source_head"] = anchor
    report["source_saved_revisions"] = len(revisions)
    l2, l5 = output / "span-l2.db", output / "span-l5.db"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        report["stage"] = "import"
        imported = import_run_l2(database, store, run_id=RUN, max_sequence=sequence)
    require(imported["heads"][BRANCH] == anchor, "Unexpected L2 source")
    report["stage"] = "migrate"
    migrate_from_l2(l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True)
    with closing(connect_read(database)) as conn, closing(L5Store(l5, run_id=RUN)) as store:
        base = signed_revision(conn, anchor)[TOUR]["state"]["receipts"]
        before = len(base)
        report["commands"] = []
        report["saves"] = []
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True, recover=False)) as runtime:
            for revision in revisions:
                report["stage"] = "read_revision"
                report["target_revision"] = revision
                content = signed_revision(conn, revision)
                tour = content[TOUR]["state"]
                receipts = tour["receipts"]
                require(receipts[:before] == base and len(receipts) > before,
                        "Archived receipt history is not append-only on the selected span")
                slots = source_slots(content)
                for rec in receipts[before:]:
                    play_command(runtime, rec, slots, report)
                report["stage"] = "compare_save"
                require(runtime.cp_fp == content[CP]["fingerprint"], "Checkpoint differs at Save")
                actual_ranking = runtime.state.rankings[-1].model_dump(mode="json")
                require(actual_ranking == tour["rankings"][-1], "Official ranking differs at Save")
                report["stage"] = "save"
                start = time.monotonic()
                runtime.save(revision)
                report["saves"].append({
                    "revision": revision, "week": tour["week"]["week"],
                    "slot_cursor": tour["slot_cursor"], "seconds": round(time.monotonic() - start, 3),
                })
                base, before = receipts, len(receipts)
            require(runtime.head_id == TARGET and runtime.cp.week.week == 6, "Replay did not reach Saved W6")
            require(content[TOUR]["fingerprint"] == TARGET_FINGERPRINT, "Wrong archived W6 authority")
            report.update(
                week=runtime.cp.week.week, checkpoint=runtime.cp_fp,
                ranking=canonical_hash(actual_ranking),
                roster=canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players]),
            )
    (output / "span-expected.json").write_text(json.dumps(report), encoding="utf-8")
    report["stage"] = "restart"
    subprocess.run([sys.executable, __file__, "restart", str(database), str(output)], check=True)


def restart(output, report):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    expected = json.loads((output / "span-expected.json").read_text(encoding="utf-8"))
    report["stage"] = "cold_open"
    start = time.monotonic()
    with closing(L5Store(output / "span-l5.db", run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            report["open_seconds"] = round(time.monotonic() - start, 3)
            require(runtime.head_id == TARGET and runtime.cp.week.week == 6 and not runtime.pending,
                    "Wrong authenticated Saved W6 after restart")
            require(runtime.cp_fp == expected["checkpoint"], "Restart changed the checkpoint")
            require(canonical_hash(runtime.state.rankings[-1].model_dump(mode="json")) == expected["ranking"],
                    "Restart changed the Official ranking")
            require(canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players]) == expected["roster"],
                    "Restart changed the roster")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("replay", "restart"))
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"phase": args.phase, "passed": False}
    try:
        if args.phase == "replay":
            replay(args.database, args.output, report)
        else:
            restart(args.output, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.output / f"span-{args.phase}.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
