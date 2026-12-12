"""EXPERIMENT — DO NOT MERGE. Paired policy changes on a real HTTP/SQLite seed."""

import json
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.season_archive import KEY, LEGACY, SUMMARY, summary_kind, verify_directory
from tests.experiment_gen2.test_g2_fax_entry import run


@pytest.mark.pr_critical
def test_opt_in_and_archive_boundaries():
    assert summary_kind({"ranking_results": []}) == LEGACY
    directory = {"start": 2, "entries": []}
    rt = SimpleNamespace(summary={KEY: directory}, cp=SimpleNamespace(week=SimpleNamespace(season_index=2)))
    assert summary_kind(rt.summary) == SUMMARY != LEGACY
    verify_directory(rt)
    for start in (0, 1, 3, -1, True):
        directory["start"] = start
        with pytest.raises(G2IntegrityError):
            verify_directory(rt)


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
@pytest.mark.parametrize("width", [30, 61])
def test_separate_closing_and_publication(tmp_path, width):
    seed, l2, db, backup = (tmp_path / f"{n}.sqlite" for n in ("seed", "l2", "l5", "fork"))
    run("fax_closing", "seed", seed, "--width", str(width))
    run("season", "l2-replay", seed, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "log.jsonl")
    run("season", "l5-migrate", l2, db, "--archive-seasons")

    def phase(name, path=db, *args):
        line = run("fax_closing", name, path, *args).strip().splitlines()[-1]
        print(line, flush=True)
        return json.loads(line)

    first = phase("first")
    recovered = phase("recover")
    second = phase("second")
    audit = phase("audit")
    assert first["end"] == recovered["start"]
    assert recovered["end"] == second["start"]
    assert second["end"] == audit["start"] == audit["end"]
    assert first["marker"] == recovered["marker"] == second["first"]["marker"]
    assert first["last"] == recovered["last"]
    assert [second["first"], second["second"]] == audit["archive"]
    assert [r["best"] for r in audit["archive"]] == [[15, 1], [1, 2]]
    assert audit["archive"][0]["closing_points"] == audit["archive"][1]["official_points"] == 440
    assert audit["replay"]["anchor"] == "not-used"
    original, copy = sqlite3.connect(db), sqlite3.connect(backup)
    try:
        original.backup(copy)
    finally:
        copy.close()
        original.close()
    branches = phase("fork", backup, "--target", recovered["head"])
    assert branches["start"] == branches["end"] == audit["end"]
    assert branches["parent"] == second["second"]
    assert branches["fork"] == second["first"]["archive"]


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_migration_without_opt_in_keeps_old_path(tmp_path):
    seed, l2, db = (tmp_path / f"{n}.sqlite" for n in ("seed", "l2", "l5"))
    run("fax_closing", "seed", seed, "--width", "30")
    run("season", "l2-replay", seed, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "old.jsonl")
    run("season", "l5-migrate", l2, db)
    line = run("fax_closing", "legacy", db).strip().splitlines()[-1]
    print(line, flush=True)
    data = json.loads(line)
    assert data["archived"] is False
    assert data["replay"]["steps"] > 30
