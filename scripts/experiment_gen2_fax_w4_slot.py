"""EXPERIMENT — DO NOT MERGE. Compare the first archived FAX W4 slot."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from experiment_gen2_fax_saved_draw_probe import BRANCH, RUN, backup, connect_read, request, require
from beta_engine.domain.run_packages import canonical_hash

CP = "calendar_player_sporting_checkpoint"
TOUR = "calendar_tour_authority"
HEAD = "saved-revision-42d487bd40a04e60a90954333e8e5b2c"
COMMAND = "slot-4-1"
CANDIDATE_SAVE = "gen2-fax-w4-slot-1"


def read_source(database):
    from beta_engine.domain.run_revisions import saved_revision_content_hash
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    with closing(connect_read(database)) as conn:
        revision, = conn.execute(
            "SELECT saved_head_revision_id FROM run_branches WHERE run_id=? AND branch_id=?",
            (RUN, BRANCH),
        ).fetchone()
        require(revision == HEAD, "Unexpected FAX W4 Saved HEAD")
        seq, parent, kind, schema, fingerprint, raw, changes = conn.execute(
            "SELECT sequence,parent_revision_id,kind,payload_schema_version,content_hash,"
            "payload_json,change_summary_json FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, HEAD),
        ).fetchone()
        payload = json.loads(read_payload(conn, RUN, raw))
        require(saved_revision_content_hash(
            revision_id=HEAD, run_id=RUN, branch_id=BRANCH, sequence=seq,
            parent_revision_id=parent, kind=kind, payload_schema_version=schema,
            payload=payload, change_summary=json.loads(changes),
        ) == fingerprint, "Saved W4 envelope failed authentication")
        owners = {}
        for key, table in ((CP, "calendar_player_sporting_checkpoints"), (TOUR, "calendar_tour_authorities")):
            digest, body = conn.execute(
                f"SELECT fingerprint,payload_json FROM {table} WHERE run_id=? AND branch_id=?",
                (RUN, BRANCH),
            ).fetchone()
            state = json.loads(body)
            require(canonical_hash(state) == digest, f"Archived {key} fingerprint differs")
            owners[key] = (table, digest, state)
    saved = payload["content"]
    base = saved[CP]["state"]["events"]
    archived = owners[CP][2]["events"]
    require(len(archived) > len(base) and archived[:len(base)] == base, "Archived slot has a foreign prefix")
    tour = saved[TOUR]["state"]
    require(tour["week"]["week"] == 4 and tour["week"]["season_index"] == 0 and tour["slot_cursor"] == 0,
            "The authenticated W4 state does not precede all slots")
    event = archived[len(base)]
    require(event["number"] == 1 and event["week"] == tour["week"], "The archived event is not W4 slot 1")
    require(event["accepted"], "The archived slot contains no played matches")
    receipt, = (r for r in owners[TOUR][2]["receipts"] if r["command_id"] == COMMAND)
    cmd = receipt["request"]["command"]
    require(cmd["expected_saved_head"] == HEAD and cmd["expected_checkpoint_fingerprint"] == saved[CP]["fingerprint"],
            "Archived Admin receipt does not use this Saved input")
    require(cmd["action"] == "next-slot" and receipt["result"]["slot"] == 1, "Wrong archived command")
    return saved, owners, event, receipt


def expected_values(event, receipt):
    return {
        "event_sha": canonical_hash(event),
        "snapshot": receipt["result"]["snapshot_fingerprint"],
        "ids": receipt["result"]["match_ids"],
        "checkpoint": receipt["result"]["checkpoint_fingerprint"],
        "matches": len(event["accepted"]),
    }


def candidate(database, out, report):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, migrate_from_l2

    report["stage"] = "archive"
    saved, _, event, receipt = read_source(database)
    expected = expected_values(event, receipt)
    report["expected"] = expected
    l2, l5 = out / "source-l2.db", out / "played-l5.db"
    report["stage"] = "migration"
    with closing(L2Store(l2, create=True, compress=True)) as store:
        imported = import_run_l2(database, store, run_id=RUN, check_production_hash=True)
    require(imported["heads"][BRANCH] == HEAD, "L2 selected a different head")
    migrate_from_l2(l2, l5, run_id=RUN, branch_id=BRANCH, semantic=True)
    with closing(L5Store(l5, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True, recover=False)) as runtime:
            require(runtime.head_id == HEAD and runtime.cp_fp == saved[CP]["fingerprint"], "Wrong L5 source")
            command = dict(receipt["request"]["command"], expected_tour_fingerprint=runtime.tour_fingerprint)
            report["stage"] = "preview"
            start = time.monotonic()
            preview, _ = runtime.preview(CalendarTourCommand.model_validate(command))
            report["preview_seconds"] = round(time.monotonic() - start, 3)
            require(preview["impact"]["selected_match_ids"] == expected["ids"], "Different scheduled matches")
            require(preview["impact"]["snapshot_fingerprint"] == expected["snapshot"], "Different frozen slot")
            report["stage"] = "execute"
            start = time.monotonic()
            result = runtime.execute({"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                                      "explicit_confirmation": True})
            report["execute_seconds"] = round(time.monotonic() - start, 3)
            actual = runtime.cp.events[-1].model_dump(mode="json")
            report["actual_event_sha"] = canonical_hash(actual)
            report["actual_checkpoint"] = runtime.cp_fp
            require(actual == event, "Gen II slot differs from the archived reference (including match logs)")
            require(result["match_ids"] == expected["ids"] and runtime.cp_fp == expected["checkpoint"],
                    "Gen II result or checkpoint differs from the archived Admin receipt")
            require(store.branch_head(RUN, BRANCH)[0] == HEAD, "Execute published without Save")
            report["stage"] = "save"
            start = time.monotonic()
            runtime.save(CANDIDATE_SAVE)
            report["save_seconds"] = round(time.monotonic() - start, 3)
            report["players"] = canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players])
            report["ranking"] = canonical_hash(runtime.state.rankings[-1].model_dump(mode="json"))
    (out / "slot-expected.json").write_text(json.dumps(report), encoding="utf-8")
    report["stage"] = "restart"
    subprocess.run([sys.executable, __file__, "restart", str(database), str(out)], check=True)


def restart(out, report):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    expected = json.loads((out / "slot-expected.json").read_text(encoding="utf-8"))
    report["stage"] = "cold_open"
    start = time.monotonic()
    with closing(L5Store(out / "played-l5.db", run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as runtime:
            report["open_seconds"] = round(time.monotonic() - start, 3)
            require(runtime.head_id == CANDIDATE_SAVE and not runtime.pending, "Wrong post-restart Saved head")
            require(runtime.cp_fp == expected["expected"]["checkpoint"], "Restart changed the checkpoint")
            require(canonical_hash(runtime.cp.events[-1].model_dump(mode="json")) == expected["expected"]["event_sha"],
                    "Restart changed the slot")
            require(canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players]) == expected["players"],
                    "Restart changed the roster")
            require(canonical_hash(runtime.state.rankings[-1].model_dump(mode="json")) == expected["ranking"],
                    "Restart changed the ranking")


def production(database, out, report):
    from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server

    report["stage"] = "archive"
    saved, owners, event, receipt = read_source(database)
    expected = expected_values(event, receipt)
    report["expected"] = expected
    clone = out / "reference-trial.db"
    backup(database, clone)
    # Fixture setup only: the archived copy already played this slot in its Working
    # state. Replace only the two verified live rows with their exact Saved bytes.
    # The Saved revision, global inputs and production request logic are unchanged.
    with closing(sqlite3.connect(clone)) as conn, conn:
        for key, (table, original_digest, _) in owners.items():
            state = saved[key]
            require(canonical_hash(state["state"]) == state["fingerprint"], f"Wrong Saved {key} bytes")
            changed = conn.execute(
                f"UPDATE {table} SET fingerprint=?, payload_json=? "
                "WHERE run_id=? AND branch_id=? AND fingerprint=?",
                (state["fingerprint"], json.dumps(state["state"], ensure_ascii=False),
                 RUN, BRANCH, original_digest),
            ).rowcount
            require(changed == 1, "Disposable fixture live owner changed")
    api = _configured_server(f"sqlite:///{clone}", database.parent / "world-packages",
                             database.parent / "fax-test-points-v1.json")
    with api as server:
        url = server.base_url + f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
        view = request(report, "warmup_inspect", url, 200, timeout=300)
        require(view["saved"] and view["saved_head_revision_id"] == HEAD and view["next_slot"]["number"] == 1,
                "The production fixture does not start from the common Saved head and slot")
        command = receipt["request"]["command"]
        preview = request(report, "preview", url + "/preview", 200, command)
        require(preview["impact"]["snapshot_fingerprint"] == expected["snapshot"], "Different production slot")
        request(report, "execute", url + "/execute", 201, {
            "command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        view = request(report, "working", url, 200)
        outcome = request(report, "save", url + "/save", 201, {
            "expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
        })
        report["saved_head"] = outcome["saved_revision"]["revision_id"]
    from beta_engine.infrastructure.db.saved_v2_store import read_payload

    with closing(connect_read(clone)) as conn:
        raw, = conn.execute("SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?",
                            (report["saved_head"],)).fetchone()
        after = json.loads(read_payload(conn, RUN, raw))["content"][CP]
        require(after["state"]["events"][-1] == event and after["fingerprint"] == expected["checkpoint"],
                "New production Save differs from the archived slot")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("candidate", "restart", "production"))
    parser.add_argument("database", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    report = {"phase": args.phase, "passed": False}
    try:
        if args.phase == "restart":
            restart(args.out, report)
        else:
            (candidate if args.phase == "candidate" else production)(args.database, args.out, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        body = json.dumps(report, indent=2, sort_keys=True)
        (args.out / f"slot-{args.phase}.json").write_text(body + "\n", encoding="utf-8")
        print(body, flush=True)


if __name__ == "__main__":
    main()
