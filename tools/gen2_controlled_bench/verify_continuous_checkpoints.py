"""Read-only evidence for authenticated checkpoints on one generated W52 campaign."""

import argparse
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.support.gen2_native import NativeCareer
from tests.support.gen2_native_qmain import complete_match_hashes
from tools.gen2_controlled_bench.native_scale import json_sha


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(database, progress):
    if (database.name != "synthetic.sqlite" or database.is_symlink()
            or database.parent != database.parent.resolve()
            or not database.parent.name.startswith("gen2-native-year-")):
        raise ValueError("This tool will only open a generated native-year SQLite file")
    rows = [json.loads(line) for line in progress.read_text().splitlines()]
    assert len({row.get("run") for row in rows if row["stage"] == "created"}) == 1
    case = next(row for row in rows if row["stage"] == "created")
    replay = next(row for row in rows if row["stage"] == "anchor_free_replay")
    saved = next(row for row in rows if row["stage"] == "season_saved")
    assert hash_file(database) == saved["sqlite_sha256"]
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert conn.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        [(branch, head, root)] = conn.execute(
            "SELECT branch_id, head_revision_id, head_root FROM l5_branches",
        ).fetchall()
        assert conn.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0] == replay["revisions"] + 1
        assert conn.execute(
            "SELECT revision_id FROM l5_revisions ORDER BY sequence LIMIT 1",
        ).fetchone() == (replay["started_at"],)
        assert head == replay["head"] == saved["checkpoint_revision"]
        chronological = []
        for sample in [row for row in rows if "checkpoint_revision" in row
                       and row["stage"] in ("completed_cohort", "season_saved")]:
            revision = sample["checkpoint_revision"]
            [(sequence, digest)] = conn.execute(
                "SELECT sequence, root FROM l5_revisions WHERE branch_id=? AND revision_id=?",
                (branch, revision),
            ).fetchall()
            assert not chronological or sequence >= chronological[-1]["sequence"]
            chronological.append({"stage": sample["stage"], "sequence": sequence,
                                  "signed_root": digest, "revision": revision})
        assert chronological[-1]["signed_root"] == root
    career = NativeCareer(database, {"revision_id": replay["started_at"],
                                     "branch_id": branch, "run_id": case["run"]})
    started = time.monotonic()
    with career.serve() as tour:
        view = tour.view()
    cold_seconds = time.monotonic() - started
    assert view["saved_head_revision_id"] == head
    assert view["saved_completed_seasons"] == [0] and view["draft_version"] == 0
    assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (1, 1)
    matches = [row for edition in view["edition_evidence"].values() for row in edition["matches"]]
    match_ids = [row["match_id"] for row in matches]
    assert len(matches) == len(set(match_ids)) == saved["played_matches"] == 36
    rallies = sum(row["rally_count"] for row in matches)
    assert rallies == saved["rallies"] and all(row["rally_count"] > 0 for row in matches)
    started = time.monotonic()
    details = complete_match_hashes(career, head, match_ids)
    detail_seconds = time.monotonic() - started
    assert set(details) == set(match_ids)
    assert hash_file(database) == saved["sqlite_sha256"]
    return {"checkpoints": chronological, "final_revision": head, "position": [1, 1],
            "matched": len(matches), "rallies": rallies, "ranking_contributions": len(_points(view)),
            "ranking_rows": len(view["state"]["rankings"][-1]["rows"]),
            "projection_sha256": json_sha(view), "full_details_sha256": json_sha(details),
            "sqlite_sha256": saved["sqlite_sha256"], "sqlite_bytes": database.stat().st_size,
            "independent_cold_seconds": round(cold_seconds, 3),
            "independent_detail_seconds": round(detail_seconds, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("progress", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.database, args.progress), indent=2))


if __name__ == "__main__":
    main()
