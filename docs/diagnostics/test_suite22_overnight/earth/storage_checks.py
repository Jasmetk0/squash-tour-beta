"""Fault controls for the diagnostic row hashes, on a fresh two-revision Run."""

from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import measure

from scripts.profile_native_week_ab import copy_fixture, file_sha, require, write

CASE = "tests/api/test_saved_revision_history_api.py::test_saved_revision_history_api_supports_historical_branching"


def controls(seed, expected, base, directory):
    interrupted = directory / "interrupted.db"

    def interrupt(status, remaining, total):
        if remaining:
            raise KeyboardInterrupt("stop private backup")

    with (
        closing(sqlite3.connect(seed.as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(interrupted)) as target,
    ):
        try:
            src.backup(target, pages=1, progress=interrupt)
        except KeyboardInterrupt as exc:
            require(str(exc) == "stop private backup", "Unexpected interruption")
        else:
            raise ValueError("Did not interrupt backup")
    require(file_sha(interrupted) != expected, "Partial backup accepted")
    private = directory / "retry.db"
    copy_fixture(seed, private, expected)
    require(measure.evidence(private) == base, "Bad retry")
    with closing(sqlite3.connect(private)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        run, branch, revision, text = db.execute(
            "SELECT run_id,branch_id,revision_id,change_summary_json "
            "FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        owner = run, branch
        original = measure.evidence(private, owner)
        index = next(
            i for i, char in enumerate(text) if char.isascii() and char.isalpha()
        )
        changed = text[:index] + text[index].swapcase() + text[index + 1 :]
        require(
            len(changed) == len(text) and json.loads(changed) != json.loads(text),
            "Bad mutation",
        )
        with db:
            db.execute(
                "UPDATE branch_saved_revisions SET change_summary_json=? WHERE revision_id=?",
                (changed, revision),
            )
        altered = measure.evidence(private)
        require(
            altered.keys() == base.keys()
            and all(row["count"] == base[t]["count"] for t, row in altered.items())
            and [t for t, row in altered.items() if row != base[t]]
            == ["branch_saved_revisions"]
            and measure.evidence(private, owner) != original,
            "Same-length history corruption escaped",
        )
        with db:
            db.execute(
                "UPDATE branch_saved_revisions SET change_summary_json=?, created_at=? WHERE revision_id=?",
                (text, "2000-01-01 00:00:00", revision),
            )
        require(
            measure.evidence(private) == base
            and measure.evidence(private, owner) != original,
            "Incorrect wall-clock normalization",
        )
    require(file_sha(seed) == expected, "Source changed")
    return {
        "seed_sha256": expected,
        "interrupted_backup_distinct": True,
        "fresh_retry_matches": True,
        "same_length_history_change_detected": True,
        "same_row_counts": True,
        "changed_created_at_detected_within_branch_only": True,
        "unchanged_seed": True,
    }


def run(output):
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp).resolve()
        source = directory / "original"
        measure.CASES["small_history"] = (CASE, "revision-history-api.db", ())
        status = measure.run(
            argparse.Namespace(
                case="small_history",
                output=source,
                sample=False,
                fixed_ids=False,
                keep_seed=True,
            )
        )
        meta = json.loads((source / "report.json").read_text(encoding="utf-8"))
        require(
            not status
            and meta["passed"]
            and meta["node"] == CASE
            and meta["sqlite"]["revisions"] == 2,
            "Unexpected history",
        )
        write(
            output,
            {
                "commit": meta["metadata"]["commit"],
                "node": CASE,
                "driver_sha256": file_sha(Path(__file__)),
                "measure_sha256": meta["metadata"]["driver_sha256"],
                "pytest_exit": meta["pytest_exit"],
                "checks": controls(
                    source / "seed.sqlite",
                    meta["seed_sha256"],
                    meta["tables"],
                    directory,
                ),
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
