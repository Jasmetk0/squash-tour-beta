"""Reproduce Restore and continue on the exact retained synthetic two-season Save.

This accepts only the 128-player synthetic checkpoint whose immutable SHA-256,
Run/Branch and S3 W1 Saved head are pinned below, not arbitrary careers.
Competition calculations happen via the ordinary native Admin command routes.
"""

import argparse
import json
import shutil
import stat
import subprocess
import tempfile
import time
from contextlib import closing
from pathlib import Path

from tests.support.gen2_http import invoke
from tests.support.gen2_native import NativeCareer
from tools.gen2_controlled_bench.cold_saved_inspect import (
    check_source,
    exact_checkpoint,
)
from tools.gen2_controlled_bench.native_scale import json_sha, require

RUN = "run-74b283b9d877c2782adfec032b0632a2"
BRANCH = "branch-74b283b9d877c2782adfec032b0632a2"
BIRTH = "saved-revision-74b283b9d877c2782adfec032b0632a2"
BEFORE = "gen2-saved-819e3f31f05e41c5860261cf306823c2"
BEFORE_ROOT = "3a08bd62a058ffe487ea1b6912d23de49c697775350e29ca38ef022fb47a1f24"
BOOKMARK = "gen2-saved-e3f70147af384d138f894a56d690217a"
BOOKMARK_ROOT = "e1ea29066215d1f0585f3edc34c4bcfe71ee34d2ff402a307ecae71ffed2bb1a"
SHA = "09e7f63ae2bed5491dd415efde1d9ae7ead744b71a092258915e0df3bde9cdab"
S1 = {f"synthetic-two-seasons-1-{week:02d}-{side}" for week in (9, 52) for side in range(2)}
S2 = {f"synthetic-two-seasons-2-{week:02d}-{side}" for week in (9, 52) for side in range(2)}


def bookmark_evidence(copy):
    """Read the pre-expiry ranking directly from the authenticated bookmarked Save."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    identity = copy.stat()
    with closing(L5Store.inspection_reader(copy, RUN, (identity.st_dev, identity.st_ino))) as store:
        lineage = store.authenticated_lineage(RUN, BRANCH, expected_head=(BEFORE, BEFORE_ROOT))
        found, = (row for row in lineage if row[0] == BOOKMARK)
        require(len(lineage) == 186 and found[1] == BOOKMARK_ROOT and found[2]["sequence"] == 94,
                "Unexpected Saved bookmark ancestry")
        with closing(L5Runtime(store, RUN, BRANCH)) as probe:
            probe._load_head(semantic=True, head=(BOOKMARK, BOOKMARK_ROOT))
            require(not probe.pending and (probe.signed.week.season_index, probe.signed.week.week) == (1, 1),
                    "Expected the exact native S2 W1 bookmark")
            ranking = probe.signed.rankings[-1].model_dump(mode="json")
            require(ranking["week"] == {"season_index": 1, "week": 1}, "Bookmark ranking publication differs")
            return ranking, found[2]


def ranking(view):
    return view["state"]["rankings"][-1]


def position(view, season, week, closed, head, *, draft_version=0):
    require(view["saved"] and view["sporting_saved"] and view["draft_version"] == draft_version
            and view["saved_head_revision_id"] == head and len(view["players"]) == 128
            and (view["run_id"], view["branch_id"]) == (RUN, BRANCH)
            and view["saved_completed_seasons"] == closed
            and (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (season, week),
            "Native Admin did not open the exact clean Saved week")


def counted(snapshot):
    return {(row["player_id"], result["edition_id"]): (result["qualification_points"], result["main_points"])
            for row in snapshot["rows"] for result in row["counted_results"]}


def history(view):
    editions = view["edition_evidence"]
    return {eid: editions[eid] for eid in sorted(S1)}


def timing(start):
    return round(time.monotonic() - start, 3)


def prove(copy, emit, audit):
    career = NativeCareer(copy, {"run_id": RUN, "branch_id": BRANCH, "revision_id": BIRTH})
    expected_ranking, bookmarked = bookmark_evidence(copy)
    points = counted(expected_ranking)
    require(len(points) == 34 and {edition for _, edition in points} == S1,
            "Expected all S1 point contributions before expiry")
    started = time.monotonic()
    with career.serve() as tour:
        terminal = tour.view()
        position(terminal, 2, 1, [0, 1], BEFORE)
        retained = history(terminal)
        require(set(terminal["edition_evidence"]) == S1 | S2
                and sum(len(value["matches"]) for value in retained.values()) == 30
                and {edition for _, edition in counted(ranking(terminal))} == S2,
                "Terminal S3 W1 history or post-expiry ranking differs")
        old_header = tour.revision(BEFORE)
        require(old_header["root"] == BEFORE_ROOT and old_header["is_branch_head"],
                "S3 W1 Saved header not authenticated at original head")
        review = tour.restore_review(BOOKMARK)
        require(review["review"]["expected_head_revision_id"] == BEFORE
                and review["review"]["expected_head_root"] == BEFORE_ROOT
                and review["target_saved_revision"]["root"] == BOOKMARK_ROOT
                and all(review["target_saved_revision"][key] == bookmarked[key]
                        for key in ("checkpoint_fingerprint", "tour_fingerprint")),
                "Restore preview is not bound to both authenticated Saved positions")
        bad = {**review, "review": {**review["review"], "expected_head_revision_id": BOOKMARK}}
        tour.restore(BOOKMARK, review=bad, expected=409)
        require(tour.view() == terminal, "A stale Restore confirmation changed live state")
        restored_receipt = tour.restore(BOOKMARK, review=review)
        restored_head = restored_receipt["saved_revision"]["revision_id"]
        restored_root = restored_receipt["saved_revision"]["content_hash"]
        restored = tour.view()
        position(restored, 1, 1, [0], restored_head)
        require(ranking(restored) == expected_ranking and history(restored) == retained
                and set(restored["edition_evidence"]) == S1
                and all(restored[key] == bookmarked[key] for key in ("checkpoint_fingerprint", "tour_fingerprint")),
                "Restore did not re-establish exact pre-expiry ranking and first-season sporting history")
        require(tour.revision(BEFORE) == {**old_header, "is_branch_head": False},
                "Restore changed or lost the prior S3 W1 Saved header")
    emit("restored", head=restored_head, root=restored_root, elapsed_s=timing(started),
         s1_counted_rows=len(points), s1_counted_points=sum(sum(pair) for pair in points.values()),
         s1_matches=30, retained_s1_evidence_sha256=json_sha(retained), restored_ranking_sha256=json_sha(ranking(restored)))

    started = time.monotonic()
    with career.serve() as tour:
        require(tour.view() == restored, "Restored S2 W1 projection changed on cold restart")
        tour.step("transition", "synthetic-two-season-restored-advance-w2")
        continued = tour.save()
        child_head = continued["saved_head_revision_id"]
        position(continued, 1, 2, [0], child_head, draft_version=1)
        require(history(continued) == retained and counted(ranking(continued)) == points,
                "The continued S2 W2 week failed to retain exact S1 historical evidence and active points")
        require(tour.revision(BEFORE) == {**old_header, "is_branch_head": False},
                "Continuation changed or lost the prior S3 W1 Saved header")
        continued_root = tour.revision(child_head)["root"]
    with career.serve() as tour:
        require(tour.view() == {**continued, "draft_version": 0},
                "Continued S2 W2 projection changed on cold restart")
        require(tour.revision(BEFORE) == {**old_header, "is_branch_head": False},
                "Cold restart changed or lost the prior S3 W1 Saved header")
    emit("continued_and_cold", head=child_head, root=continued_root, elapsed_s=timing(started),
         s1_matches=30, s1_counted_rows=len(points), s1_closed_seasons=[0],
         prior_s3_w1_still_readable=True, projection_sha256=json_sha(continued))
    require(exact_checkpoint(copy, RUN, BRANCH, child_head, continued_root) == 188,
            "Expected exactly one Restore and one continued Save")
    if audit:
        started = time.monotonic()
        result = subprocess.run(invoke("audit", copy, *career.owner()), text=True,
                                capture_output=True, timeout=600, check=True)
        proof = json.loads(result.stdout)
        require(proof == {"head": child_head, "started_at": BIRTH, "anchor": "not-used",
                          "steps": 186, "revisions": 187}, "Independent replay did not prove the entire Save chain")
        require(exact_checkpoint(copy, RUN, BRANCH, child_head, continued_root) == 188,
                "Independent audit changed Saved ownership, HEAD or draft")
        emit("independent_replay", elapsed_s=timing(started), audit=proof)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tmp-dir", type=Path, help="Parent for the sole owned temporary copy")
    parser.add_argument("--audit", action="store_true", help="Also replay every revision from the native root")
    args = parser.parse_args()
    require(__debug__, "Use a non-optimized Python interpreter for assertions in HTTP fixture support")

    def emit(stage, **fields):
        print(json.dumps({"stage": stage, **fields}, sort_keys=True), flush=True)

    original = args.checkpoint.absolute()
    check_source(original, SHA)
    require(original.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0,
            "Synthetic source must be read-only")
    require(exact_checkpoint(original, RUN, BRANCH, BEFORE, BEFORE_ROOT) == 186,
            "Retained synthetic checkpoint does not match the two-season proof")
    try:
        with tempfile.TemporaryDirectory(prefix="gen2-exact-synthetic-two-season-restore-", dir=args.tmp_dir) as scratch:
            copy = Path(scratch) / "synthetic.sqlite"
            shutil.copyfile(original, copy)
            check_source(copy, SHA)
            emit("copied", source_sha256=SHA, source_head=BEFORE, source_root=BEFORE_ROOT,
                 source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
            prove(copy, emit, args.audit)
    finally:
        check_source(original, SHA)
    emit("complete", source_unchanged=True, input_sha256=SHA, independent_replay_requested=args.audit)


if __name__ == "__main__":
    main()
