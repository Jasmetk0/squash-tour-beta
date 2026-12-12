"""EXPERIMENT — DO NOT MERGE. Explicitly selected long test, synthetic data only."""

import json
import os
import sys

import pytest

from tests.experiment_gen2.test_g2_fax_entry import run


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_ARCHIVE_ENDURANCE") != "1",
                    reason="Use G2_ARCHIVE_ENDURANCE=1 on Linux for this isolated endurance test")
def test_25_rollovers_on_61_week_clock(tmp_path):
    seed, l2, db = (tmp_path / f"{n}.sqlite" for n in ("seed", "l2", "l5"))
    run("archive_history", "seed", seed)
    run("season", "l2-replay", seed, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "log.jsonl")
    migration = json.loads(run("season", "l5-migrate", l2, db, "--archive-seasons").strip().splitlines()[-1])
    root = migration["root"]
    seasons, saves, weeks = [], 0, 0
    for _ in range(5):
        row = json.loads(run("archive_history", "batch", db).strip().splitlines()[-1])
        assert row["start"] == root != row["end"]
        assert row["before"] == [x["archive"] for x in seasons]
        root = row["end"]
        seasons.extend(row["seasons"])
        saves += row["saves"]
        weeks += row["transitions"]
        print(json.dumps({**{k: v for k, v in row.items() if k not in ("before", "seasons")},
                          "closed": len(seasons), "entered": seasons[-1]["entered"],
                          "retired": seasons[-1]["retired"]}), flush=True)
    assert weeks == 25 * 61 - 1
    assert [r["season"] for r in seasons] == list(range(25))
    assert seasons[-1]["retired"] > 0
    assert all(r["closing"] == 440 for r in seasons if r["season"] != 1)
    assert all(r["official"] == 440 for r in seasons[1:])
    assert seasons[0]["official"] < 440 and seasons[1]["closing"] < 440
    report = json.loads(run("archive_history", "audit", db).strip().splitlines()[-1])
    assert root == report["start"] == report["end"]
    assert report["replay"]["started_at"] == migration["revision_id"]
    assert report["replay"]["revisions"] == saves
    assert report["replay"]["steps"] == saves + 2 * 50  # submit/approve/draw share each Entry Save
    assert report["archives"] == [r["archive"] for r in seasons]
    assert report["edges"] == [[r["last"], r["next"]] for r in seasons]
    assert report["pages"] > 1
    assert report["matches"] == 150 and report["publications"] == 1525
    print(json.dumps({**{k: v for k, v in report.items() if k not in ("archives", "edges")},
                      "archives_checked": len(report["archives"]), "weeks": weeks, "saves": saves}), flush=True)
