"""Restore the identical inherited draws on three private L5 copies, choosing A/B/A IDs."""

import argparse
import os
import resource
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from edition_checks import digest, encoded, equal, read_trace
from edition_controls import exercise
from edition_fields import compare as fields
from edition_fields import l5
from edition_history import compare, differences, inspect_arm
from edition_probe import PIN, git, play, replay, sha, verify_standalone
from edition_receipts import check

from tests.api import gen2_season_pair as pair
from tests.api.test_gen2_internal import TOUR, call, serve

IDS = ("restored-s2w4-a", "restored-s2w4-b", "restored-s2w4-a")


def restore(db, previous, target, revision, *, history=6, position=-1):
    # Same L5 API as #2221. The caller supplies the new Restore revision ID.
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(db, run_id="run")) as store,
        closing(L5Runtime.open(store, "run", "branch")) as rt,
    ):
        original = rt.ancestors()
        equal(original[0][0], previous)
        equal(original[position][0], target)
        equal(len(original), history)
        try:
            rt.restore("missing-revision", "invalid-restore")
        except ValueError as exc:
            assert "not an authenticated ancestor" in str(exc)
        else:
            raise AssertionError("Invalid restore accepted")
        equal(rt.ancestors(), original)
        equal(store.branch_head("run", "branch"), original[0])
        result = rt.restore(target, revision)
        equal(rt.header["kind"], "branch_restore_saved_revision")
        equal(
            rt.header["change_summary"],
            {"previous_head_revision_id": previous, "target_saved_revision_id": target},
        )
        equal(rt.header["steps"], [])
        equal(rt.ancestors(), [(revision, result["root"]), *original])
        equal(store.branch_head("run", "branch"), (revision, result["root"]))
        return result


def trial(work, previous, start, revision):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    db = work / "trial.db"
    target = start["saved_head_revision_id"]
    restored = restore(db, previous, target, revision)
    record, proof = verified_play(
        work, dict(start, saved_head_revision_id=revision), target, 10, 11
    )
    proof["restore"] = restored
    return record, proof


def verified_play(work, expected, target, steps, revisions):
    db = work / "trial.db"
    with serve(db, *pair.IDENTITY) as (base, health):
        equal(health["engine"], "gen2")
        url = base + TOUR
        initial = call("GET", url, 200)
        equal(initial, expected)
        final = play(work, "control", url, initial)
    with serve(db, *pair.IDENTITY) as (base, _):
        equal(call("GET", base + TOUR, 200), dict(final, draft_version=0))
    audit = replay(db, target, final["saved_head_revision_id"], steps, revisions)
    view, rolls, draws = inspect_arm(work, "control", db)
    equal(view["first_played_head"], expected["saved_head_revision_id"])
    actual = {}
    for (pid, attribute), row in rolls.items():
        actual.setdefault(pid, {})[attribute] = row[1]
    return (view, rolls, draws), {
        "target_attribute_maps_sha256": digest(actual),
        "replay": audit,
        "whole_initial_view": digest(initial),
        "rejected_missing_ancestor": True,
        "negative_control": exercise(work, "control"),
        "receipt_audit": check(work, "control", db.name, view),
    }


def files(db):
    manifest = {}
    for suffix in ("", "-wal", "-shm", "-journal"):
        path = Path(str(db) + suffix)
        assert not path.is_symlink()
        manifest[suffix] = sha(path) if path.exists() else None
    return manifest


def freeze(cp):
    # Initial GlobalSlot is formed before schedule projections and match results.
    return {
        k: v for k, v in cp["events"][-3].items() if k not in ("scheduled", "accepted")
    }


def run(capture, output):
    source = capture / "remigrated.db"
    original = files(source)
    verify_standalone(source, original[""])
    trace = read_trace(capture, "play", "control")
    previous = trace["heads"][-1]
    trials = []
    records = []
    for i, rid in enumerate(IDS):
        work = output / str(i + 1)
        work.mkdir(mode=0o700)
        db = work / "trial.db"
        verify_standalone(source, original[""])
        with db.open("xb") as stream:
            stream.write(source.read_bytes())
        verify_standalone(db, original[""])
        record, proof = pair._in_fresh_process(
            trial, work, previous, trace["start"], rid
        )
        equal(files(source), original)
        proof["arm"] = record[0]
        records.append(record)
        trials.append(proof)
        print("RESTORE", rid, record[0]["final_checkpoint"], flush=True)
    a, b, c = records
    # Later Saves have store-local IDs, which may also enter Tour receipts.
    # Require identity of every other field including all match hashes.
    assert differences(a[0], c[0]) in (["http"], ["final_tour", "http"])
    assert set(a[0]["http"]["play"]["heads"][1:]).isdisjoint(
        c[0]["http"]["play"]["heads"][1:]
    )
    equal(compare(a, c)["development_differences"], [])
    equal(trials[0]["restore"], trials[2]["restore"])
    equal(trials[0]["whole_initial_view"], trials[2]["whole_initial_view"])
    for other in (b, c):
        for key in (
            "created_heads",
            "rank_points",
            "completed_players",
            "health",
            "lifecycle",
        ):
            equal(a[0][key], other[0][key])
        equal(
            a[0]["checkpoint_before_each_slot_and_week"][0],
            other[0]["checkpoint_before_each_slot_and_week"][0],
        )
    equal(
        trials[0]["receipt_audit"]["command_inputs_sha256"],
        trials[1]["receipt_audit"]["command_inputs_sha256"],
    )
    equal(
        trials[0]["receipt_audit"]["command_inputs_sha256"],
        trials[2]["receipt_audit"]["command_inputs_sha256"],
    )

    def raw(index):
        work = output / str(index + 1)
        cp = l5(work / "trial.db", trials[index]["replay"]["head"])
        equal(digest(cp), records[index][0]["final_checkpoint"])
        rank = read_trace(work, "play", "control")["after"]["s-1-w5"]["state"][
            "rankings"
        ][-1]
        return cp, rank

    left, right = raw(0), raw(1)
    before = freeze(left[0])
    equal(before, freeze(right[0]))
    delta = compare(a, b)
    return {
        "pre_schedule_sha256": digest(before),
        "changed_before_schedule": {},
        "source_unchanged": original,
        "control_trace": trace["decoded_sha256"],
        "previous": previous,
        "initial": digest(trace["start"]),
        "trials": trials,
        "A_B": delta,
        "A_B_changed_leaves": fields(left, right),
        "A_A": compare(a, c),
        "development_mismatch": bool(delta["development_differences"]),
    }


def main(run=run, filename="restore", description=__doc__):

    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assert not git("status", "--porcelain")
    assert not git("diff", "--name-only", PIN, "HEAD", "--", ".", ":!docs")
    checkout = git("rev-parse", "HEAD")
    flags = {
        k: v
        for k, v in os.environ.items()
        if k.startswith(("BETA_ENGINE_", "SQUASH_", "GLOBAL_SLOT_", "G2_", "SAVED_V2_"))
    }
    equal(flags, {"BETA_ENGINE_MATCH_WORKERS": "0"})
    args.output.mkdir(mode=0o700)
    clock = time.monotonic()
    stamp = datetime.now(UTC).isoformat()
    report = run(args.capture, args.output)
    elapsed = time.monotonic() - clock
    equal(git("rev-parse", "HEAD"), checkout)
    assert not git("status", "--porcelain")
    report.update(
        start=stamp,
        elapsed_s=elapsed,
        script=sha(Path(run.__code__.co_filename)),
        checkout=checkout,
        settings=flags,
        affinity=sorted(os.sched_getaffinity(0)),
    )
    for label, who in (
        ("main", resource.RUSAGE_SELF),
        ("waited_children", resource.RUSAGE_CHILDREN),
    ):
        usage = resource.getrusage(who)
        report[label] = {
            name: getattr(usage, "ru_" + name)
            for name in ("utime", "stime", "maxrss", "inblock", "oublock")
        }
    (args.output / (filename + ".json")).write_bytes(encoded(report) + b"\n")
    print(
        "EDITION_" + filename.upper(),
        digest(report),
        "development_mismatch",
        report["development_mismatch"],
    )
    raise SystemExit(int(report["development_mismatch"]))


if __name__ == "__main__":
    main()
