"""Reproduce cross-season Restore on one exact retained generated endurance file."""

import argparse
import json
import shutil
import signal
import sqlite3
import stat
import subprocess
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from tests.api.test_saved_revision_history_api import _request

from .auto_entry_capacity import MIB, AdmissionStopped, CapacityGate, deadline_arg
from .auto_entry_endurance_resume import ObservedCareer
from .auto_entry_scale import checkpoint, replay
from .auto_entry_two_completed_seasons import cases
from .cold_saved_inspect import ID, SHA256, check_source, exact_checkpoint
from .native_scale import json_sha, require

PRODUCER = "9f8b070bfeaac1d454a8cd1d86817e9f8e9122a5"
PINS = (
    ("saved-revision-dd18cf34e1e004c245c66d8974c5223f",
     "fc8d35d41faf9fbf21cb01c777d5f3560ec0c8cc2bcd8f868722ae65c5573164",
     "d8ab9d2314ab755418b80593868768c5960bb7126548c9f49ad9efbe04831ca9", 1, 602112),
    ("gen2-saved-2af67d098f0744f686bb485be0394996",
     "2db73f8944864ac8de703b94113e682b8e01cb11cb9bd55fe1afd1af0a995270",
     "b1941670c7c313f9d49321845a207facf7983f95846f85d28e7dfa08aebc62b9", 174, 113795072),
    ("gen2-saved-46c7639e0b7749638eae16d108c6a5f5",
     "1a7a588843abd773e862ec37a23f08fe0073451f9767afae03170629df123105",
     "3966ce333580215ddf09e9ed4bfa59d8129adf3b5e1869ef1ddfe6cab0b16ede", 346, 254578688),
)
IDENTITY = ("head", "root", "sqlite_sha256", "revisions", "sqlite_bytes")


def expected_record(rows, stage, **attrs):
    selected = [row for row in rows if row.get("stage") == stage
                and all(row.get(key) == value for key, value in attrs.items())]
    require(len(selected) == 1, f"Missing or ambiguous producer evidence: {stage} {attrs}")
    return selected[0]


def validate_manifest(rows, *, pins=PINS):
    expected_record(rows, "workspace_generated", source=PRODUCER)
    created = expected_record(rows, "created", players=1000, installed_editions=24, horizon=3)
    target = expected_record(rows, "next_season_exact_cold", season=2, week=1)
    terminal = expected_record(rows, "next_season_exact_cold", season=3, week=1)
    for row in (created, target, terminal):
        require(isinstance(row.get("head"), str) and ID.fullmatch(row["head"])
                and all(isinstance(row.get(key), str) and SHA256.fullmatch(row[key])
                        for key in ("root", "sqlite_sha256"))
                and all(type(row.get(key)) is int and row[key] > 0 for key in ("revisions", "sqlite_bytes")),
                "Malformed producer Saved evidence")
    require(created["revisions"] == 1 < target["revisions"] < terminal["revisions"]
            and len({row["head"] for row in (created, target, terminal)}) == 3,
            "Producer Saved positions are not distinct ordered boundaries")
    require(tuple(tuple(row[k] for k in IDENTITY) for row in (created, target, terminal)) == pins,
            "Producer evidence differs from exact reviewed fixture pins")
    for marker, closed in ((target, [0]), (terminal, [0, 1])):
        require(marker.get("closed_seasons") == closed, "Expected exact closed-season boundaries")
        retained = expected_record(rows, "retained_clean_checkpoint", head=marker["head"])
        require(all(retained.get(key) == marker[key] for key in IDENTITY),
                "Retained bytes are not bound to the exact cold Saved position")
    return created, target, terminal


def source_owner(original, genesis, before):
    check_source(original, before["sqlite_sha256"])
    require(original.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0
            and original.stat().st_size == before["sqlite_bytes"], "Expected read-only exact retained fixture bytes")
    with closing(sqlite3.connect(original.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        (run,), = db.execute("SELECT value FROM l5_meta WHERE key='run_id'")
        (branch, head, root), = db.execute("SELECT branch_id,head_revision_id,head_root FROM l5_branches")
        actual, = db.execute("SELECT revision_id,root FROM l5_revisions WHERE sequence=1")
    require(all(ID.fullmatch(value) for value in (run, branch))
            and (head, root) == (before["head"], before["root"])
            and actual == (genesis["head"], genesis["root"])
            and exact_checkpoint(original, run, branch, head, root) == before["revisions"],
            "Expected one clean terminal branch and exact generated native birth")
    return {"run_id": run, "branch_id": branch, "revision_id": genesis["head"]}


def target_evidence(career, before, target):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    identity = career.database.stat()
    with closing(L5Store.inspection_reader(career.database, career.run, (identity.st_dev, identity.st_ino))) as store:
        lineage = store.authenticated_lineage(career.run, career.source,
                                              expected_head=(before["head"], before["root"]))
        found, = (row for row in lineage if row[0] == target["head"])
        require(len(lineage) == before["revisions"] and found[1] == target["root"]
                and found[2]["sequence"] == target["revisions"], "Incorrect authenticated Restore ancestry")
        with closing(L5Runtime(store, career.run, career.source)) as probe:
            probe._load_head(semantic=True, head=(target["head"], target["root"]))
            require(not probe.pending and (probe.signed.week.season_index, probe.signed.week.week) == (1, 1),
                    "Expected the exact authenticated S2 W1 bookmark")
            ranking = probe.signed.rankings[-1].model_dump(mode="json")
            require(ranking["week"] == {"season_index": 1, "week": 1}, "Bookmark ranking publication differs")
    return ranking, found[2]


def ranking(view):
    return view["state"]["rankings"][-1]


def counted(snapshot):
    return {(row["player_id"], item["edition_id"]): (item["qualification_points"], item["main_points"])
            for row in snapshot["rows"] for item in row["counted_results"]}


def exact_view(view, career, head, season, week, closed, draft=0):
    require(view["saved"] and view["sporting_saved"] and view["draft_version"] == draft
            and view["saved_head_revision_id"] == head and len(view["players"]) == 1000
            and (view["run_id"], view["branch_id"]) == (career.run, career.source)
            and view["saved_completed_seasons"] == closed
            and (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (season, week),
            "Native Admin did not open the exact clean Saved week")


def continuation(tour, restored, admit, emit):
    """Call the ordinary Preview once; surface a genuine typed blocker rather than bypass it."""
    command = {
        "action": "transition",
        "command_id": "synthetic-endurance-restore-advance-s2w2",
        "edition_id": None,
        "expected_saved_head": restored["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": restored["checkpoint_fingerprint"],
        "expected_tour_fingerprint": restored["tour_fingerprint"],
        "seed": 231,
        "operator_label": "Admin",
        "audit_reason": "Reviewed exact generated Restore continuation",
        "data": {},
    }
    admit("before_continuation_preview", 290)
    status, preview = _request("POST", tour.url + "/preview", command)
    require(tour.view() == restored, "Preview changed the exact restored state")
    if status == 409 and isinstance(preview.get("detail"), str) and preview["detail"]:
        emit("continuation_preview_conflict", status=status, response=preview)
        raise AdmissionStopped("native_continuation_preview_conflict")
    require(status == 200 and isinstance(preview.get("preview_fingerprint"), str), f"Invalid native Preview HTTP {status}")
    admit("before_continuation_execute_save", 520)
    receipt = tour.execute({"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                            "explicit_confirmation": True})
    require(isinstance(receipt, dict), "Missing native Execute receipt")
    return tour.save()


def prove(career, before, target, admit, emit, audit_timeout):
    s1 = {spec.edition_id for spec in cases(24) if spec.season_index == 0}
    s2 = {spec.edition_id for spec in cases(24) if spec.season_index == 1}
    admit("before_authenticated_bookmark", 160)
    expected_ranking, bookmarked = target_evidence(career, before, target)
    points = counted(expected_ranking)
    require(points and {eid for _, eid in points} <= s1, "Expected authentic pre-expiry first-season counted points")
    admit("before_terminal_cold", 160)
    start = time.monotonic()
    with career.serve() as tour:
        terminal = tour.view()
        exact_view(terminal, career, before["head"], 2, 1, [0, 1])
        require(set(terminal["edition_evidence"]) == s1 | s2
                and counted(ranking(terminal)) and {eid for _, eid in counted(ranking(terminal))} <= s2,
                "Terminal S3 W1 exact Edition evidence or expired contributions differ")
        retained_s1 = {eid: terminal["edition_evidence"][eid] for eid in sorted(s1)}
        matches = sum(len(evidence["matches"]) for evidence in retained_s1.values())
        require(matches > 0, "No actual S1 matches in the terminal history")
        old_header = tour.revision(before["head"])
        require(old_header["root"] == before["root"] and old_header["is_branch_head"],
                "Incorrect original S3 W1 Saved record")
        admit("before_restore_review_and_negative", 400)
        review = tour.restore_review(target["head"])
        require(review["review"]["expected_head_revision_id"] == before["head"]
                and review["review"]["expected_head_root"] == before["root"]
                and review["target_saved_revision"]["root"] == target["root"]
                and all(review["target_saved_revision"][key] == bookmarked[key]
                        for key in ("checkpoint_fingerprint", "tour_fingerprint")),
                "Restore preflight did not bind both authenticated Saved positions")
        bad = {**review, "review": {**review["review"], "expected_head_revision_id": target["head"]}}
        tour.restore(target["head"], review=bad, expected=409)
        require(tour.view() == terminal, "Stale Restore confirmation changed the terminal state")
        del terminal
        admit("before_restore_and_attest", 400)
        receipt = tour.restore(target["head"], review=review)
        head = receipt["saved_revision"]["revision_id"]
        root = receipt["saved_revision"]["content_hash"]
        restored = tour.view()
        exact_view(restored, career, head, 1, 1, [0])
        require(ranking(restored) == expected_ranking and restored["edition_evidence"] == retained_s1
                and all(restored[key] == bookmarked[key] for key in ("checkpoint_fingerprint", "tour_fingerprint"))
                and tour.revision(before["head"]) == {**old_header, "is_branch_head": False},
                "Restored S2 W1 or historical S3 W1 differs from exact authenticated evidence")
    require(exact_checkpoint(career.database, career.run, career.source, head, root) == before["revisions"] + 1,
            "Expected exactly one fresh clean Restore revision")
    emit("restored", head=head, root=root, elapsed_s=round(time.monotonic() - start, 3), s1_matches=matches,
         s1_counted_rows=len(points), s1_counted_points=sum(sum(pair) for pair in points.values()),
         retained_s1_evidence_sha256=json_sha(retained_s1), restored_ranking_sha256=json_sha(expected_ranking))

    admit("before_restored_cold", 160)
    with career.serve() as tour:
        require(tour.view() == restored, "Restored S2 W1 differs after cold HTTP startup")
        continued = continuation(tour, restored, admit, emit)
        child = continued["saved_head_revision_id"]
        exact_view(continued, career, child, 1, 2, [0], draft=1)
        require(continued["edition_evidence"] == retained_s1 and counted(ranking(continued)) == points,
                "Continued S2 W2 changed earlier sporting history or counted points")
    admit("before_continued_cold", 290)
    with career.serve() as tour:
        require(tour.view() == {**continued, "draft_version": 0}
                and tour.revision(before["head"]) == {**old_header, "is_branch_head": False},
                "Exact continued full HTTP view or historical terminal header differs after restart")
    saved = checkpoint(career)
    require(saved["head"] == child and saved["revisions"] == before["revisions"] + 2,
            "Expected a distinct clean S2 W2 Save after Restore")
    emit("continued_and_cold", **saved, s1_matches=matches, old_s3_w1_header_exact=True,
         projection_sha256=json_sha(continued))
    if audit_timeout:
        admit("before_independent_replay", audit_timeout + 20)
        try:
            proof = replay(career, saved, timeout=audit_timeout)
        except subprocess.TimeoutExpired as exc:
            raise AdmissionStopped("anchor_free_audit_deadline_exhausted") from exc
        original_audit = target.get("_original_audit")
        if original_audit is not None:
            require(proof["audit"]["steps"] == original_audit["steps"] + 1,
                    "Expected actual end-to-end command count to increase by only one sporting step")
        emit("independent_replay", **proof)


def cutoff_reached(_signal, _frame):
    raise AdmissionStopped("absolute_cutoff_reached")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, action="append", required=True,
                        help="Producer JSONL; repeat for creation, S2 W1 and S3 W1 evidence")
    parser.add_argument("--tmp-dir", type=Path, required=True)
    parser.add_argument("--deadline", type=deadline_arg, required=True)
    parser.add_argument("--min-memory-mib", type=int, choices=range(4608, 65537), required=True,
                        metavar="4608..65536", help="Pre-copy admission minimum; live threshold remains 2250 MiB")
    parser.add_argument("--min-free-mib", type=int, required=True)
    parser.add_argument("--audit-timeout-s", type=int, default=0, help="Optional anchor-free replay cutoff")
    args = parser.parse_args()
    if not __debug__ or min(args.min_memory_mib, args.min_free_mib) <= 0 or not 0 <= args.audit_timeout_s <= 3600:
        parser.error("Use assertions, positive capacity reserves and a replay deadline no larger than 3600s")

    def emit(stage, **fields):
        print(json.dumps({"stage": stage, **fields}, sort_keys=True), flush=True)

    original = args.checkpoint.absolute()
    verified_sha = None
    previous_alarm = None
    try:
        rows = [json.loads(line) for path in args.manifest
                for line in path.read_text().splitlines() if line.strip()]
        genesis, target, before = validate_manifest(rows)
        old_replay = [row["audit"] for row in rows if row.get("stage") in ("independent_replay", "s3w1_anchor_free_replay")
                      and row.get("audit", {}).get("head") == before["head"]]
        if len(old_replay) == 1 and old_replay[0].get("anchor") == "not-used":
            target = {**target, "_original_audit": old_replay[0]}
        gate = CapacityGate(args.tmp_dir, memory=2250 * MIB, disk=args.min_free_mib * MIB,
                            deadline=args.deadline, emit=emit, wait_seconds=0)

        def admit(phase, min_seconds=0, *, starting_disk=None, starting_memory=None):
            if (args.deadline - datetime.now(UTC)).total_seconds() <= min_seconds:
                raise AdmissionStopped(f"cutoff_no_budget_for_{phase}")
            gate.require(phase, starting_disk=starting_disk, starting_memory=starting_memory)

        admit("before_validate_and_copy", 180, starting_disk=gate.disk + before["sqlite_bytes"],
              starting_memory=args.min_memory_mib * MIB)
        previous_alarm = signal.signal(signal.SIGALRM, cutoff_reached)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, (args.deadline - datetime.now(UTC)).total_seconds()))
        owner = source_owner(original, genesis, before)
        verified_sha = before["sqlite_sha256"]
        with tempfile.TemporaryDirectory(prefix="gen2-exact-endurance-restore-", dir=args.tmp_dir) as scratch:
            copy = Path(scratch) / "synthetic.sqlite"
            shutil.copyfile(original, copy)
            check_source(copy, verified_sha)
            emit("copied_exact", source_sha256=verified_sha, before=before["head"], target=target["head"])
            prove(ObservedCareer(copy, owner, 120, emit), before, target, admit, emit, args.audit_timeout_s)
    except (RuntimeError, OSError, ValueError, sqlite3.Error, AssertionError, subprocess.SubprocessError) as exc:
        emit("blocked", error_type=type(exc).__name__, reason=str(exc)[:2048])
        return 75
    finally:
        if previous_alarm is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_alarm)
        if verified_sha is not None:
            check_source(original, verified_sha)
            emit("source_unchanged", sha256=verified_sha)
    emit("complete", independent_replay_requested=bool(args.audit_timeout_s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
