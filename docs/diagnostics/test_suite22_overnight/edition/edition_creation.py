"""Isolate a second edition's creation HEAD while retaining a common first-play source."""

import gzip
import json
import sqlite3
from collections import Counter
from contextlib import closing
from types import SimpleNamespace

from edition_checks import PLAN, digest, equal, read_trace
from edition_fields import changed_paths, l5
from edition_fields import compare as fields
from edition_history import compare, differences
from edition_probe import trace, verify_standalone
from edition_receipts import PROOF, bind, l5_header
from edition_restore import files, freeze, main, restore, verified_play

from tests.api import gen2_season_pair as pair
from tests.api import test_native_season_archive_wide as wide
from tests.api.test_gen2_internal import TOUR, serve

IDS = ("creation-a", "creation-b", "creation-a")
COMMON = "restored-common-play"
PRELUDE = "pre-restore-first-slot"


def intent(cmd):
    return {k: v for k, v in cmd.items() if k not in PROOF}


def tail(work, db, start, requests):
    """Reissue the archived plan after s2-a:create, with live local preconditions."""
    with (
        serve(db, *pair.IDENTITY) as (base, _),
        trace(work, "tail", "control", base + TOUR),
    ):
        server = SimpleNamespace(base_url=base)
        equal(wide.inspect(server), start)
        for old in requests:
            cmd = wide.command(
                wide.inspect(server),
                old["action"],
                name=old["command_id"],
                edition_id=old["edition_id"],
                data=old["data"],
            )
            equal(intent(cmd), intent(old))
            wide.execute(server, cmd)
            if cmd["command_id"] in PLAN[1:5] + [PLAN[7], PLAN[10]]:
                wide.save_tour(server)
        drawn = wide.inspect(server)
        # Make the drawn state a real ancestor. Keep all the resulting history.
        last = pair.commit(
            base + TOUR, drawn, pair.TourOperation("next-slot", PRELUDE)
        ).saved
    with gzip.open(work / "tail-control.json.gz") as stream:
        rows = json.load(stream)
    head = start["saved_head_revision_id"]
    changes = []
    commands = []
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        for i, (_, route, _, body, reply) in enumerate(rows):
            if route == "/preview":
                equal(body["expected_saved_head"], head)
                commands.append(intent(body))
            if route == "/save":
                saved = reply["saved_revision"]
                equal(saved["parent_revision_id"], head)
                head = saved["revision_id"]
                bind(saved, l5_header(con, head), "g2.l5", rows[i + 1][-1])
                changes.append(head)
    equal([cmd["command_id"] for cmd in commands], PLAN[1:] + [PRELUDE])
    equal(len(set(changes)), 7)
    equal(
        changes[-2:], [drawn["saved_head_revision_id"], last["saved_head_revision_id"]]
    )
    return drawn, {
        "decoded_sha256": digest(rows),
        "requests": len(rows),
        "heads": changes,
        "intent": digest(commands),
    }


def trial(work, data, start, requests, revision):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    db = work / "trial.db"
    current = data["replay"]["ledger"]["head"]
    origin = restore(
        db, current, start["saved_head_revision_id"], revision, history=20, position=11
    )
    before = dict(start, saved_head_revision_id=revision, draft_version=0)
    drawn, setup = tail(work, db, before, requests)
    again = restore(
        db, setup["heads"][-1], setup["heads"][-2], COMMON, history=28, position=1
    )
    record, proof = verified_play(
        work,
        dict(drawn, saved_head_revision_id=COMMON, draft_version=0),
        data["root"],
        39,
        33,
    )
    equal(record[0]["created_heads"][1], revision)
    proof.update(restore=origin, planned=setup, rejoined=again)
    return record, proof


def run(capture, output):
    data = json.loads((capture / "capture.json").read_bytes())
    assert data["databases"]["ledger"] in ("dry-l5.db", "l5.db")
    source = capture / data["databases"]["ledger"]
    original = files(source)
    verify_standalone(source, original[""])
    plan = read_trace(capture, "plan", "ledger")
    with gzip.open(capture / "plan-ledger.json.gz") as stream:
        raw = json.load(stream)
    equal(digest(raw), plan["decoded_sha256"])
    requests = [r[3] for r in raw if r[1] == "/preview"][1:]
    equal([r["command_id"] for r in requests], PLAN[1:])
    start = plan["after"][PLAN[0]]
    records, trials, states = [], [], []
    for i, rid in enumerate(IDS):
        work = output / str(i + 1)
        work.mkdir(mode=0o700)
        db = work / "trial.db"
        with db.open("xb") as stream:
            stream.write(source.read_bytes())
        verify_standalone(db, original[""])
        record, proof = pair._in_fresh_process(trial, work, data, start, requests, rid)
        equal(files(source), original)
        proof["arm"] = arm = record[0]
        cp = l5(db, proof["replay"]["head"])
        equal(digest(cp), arm["final_checkpoint"])
        rank = read_trace(work, "play", "control")["after"]["s-1-w5"]["state"][
            "rankings"
        ][-1]
        states.append((cp, rank))
        records.append(record)
        trials.append(proof)
        print("CREATION", rid, arm["final_checkpoint"], flush=True)
    a, b, c = records
    equal(trials[0]["restore"], trials[2]["restore"])
    assert differences(a[0], c[0]) in (["http"], ["final_tour", "http"])
    equal(states[0], states[2])
    for item in trials:
        arm = item["arm"]
        equal(item["planned"]["intent"], trials[0]["planned"]["intent"])
        equal(
            item["receipt_audit"]["command_inputs_sha256"],
            trials[0]["receipt_audit"]["command_inputs_sha256"],
        )
        equal(arm["created_heads"][0], plan["heads"][0])
        equal(arm["first_played_head"], COMMON)
        equal(
            arm["checkpoint_before_each_slot_and_week"][0],
            plan["after"][PLAN[-1]]["checkpoint_fingerprint"],
        )
        for key in ("completed_players", "health", "lifecycle", "rank_points"):
            equal(arm[key], a[0][key])
    inputs = [freeze(cp) for cp, _ in states]
    changed = dict(Counter(changed_paths(inputs[0], inputs[1])))
    equal(changed, {"authorities[].created_saved_head": 1})
    equal(inputs[0], inputs[2])
    delta = compare(a, b)
    return {
        "source_unchanged": original,
        "control_trace": plan["decoded_sha256"],
        "previous": data["replay"]["ledger"]["head"],
        "initial": digest(start),
        "pre_schedule_sha256": [digest(frame) for frame in inputs],
        "changed_before_schedule": changed,
        "trials": trials,
        "A_B": delta,
        "A_B_changed_leaves": fields(states[0], states[1]),
        "A_A": compare(a, c),
        "development_mismatch": bool(delta["development_differences"]),
    }


if __name__ == "__main__":
    main(run, "creation", __doc__)
