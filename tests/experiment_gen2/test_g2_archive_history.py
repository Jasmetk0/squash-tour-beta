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
    measure = os.getenv("G2_BENCHMARK_DIRECTORIES") == "1"
    options = ["--batch-directories"] if measure else []
    for _ in range(5):
        row = json.loads(run("archive_history", "batch", db, *options).strip().splitlines()[-1])
        if measure:
            assert row["directory_mode"] == "1"
            assert row["probe"]["length"] == (len(seasons) + 5) * 61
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
    assert report["directory_mode"] == "0"  # independent full replay on the old algorithm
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


@pytest.mark.pr_critical
def test_directory_uses_ordered_verified_rows_and_respects_pending(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import k27, l5store
    from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
    from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import _Sink, acc_fold

    monkeypatch.setattr(l5store, "PAGE", 7)
    store = L5Store(tmp_path / "segments.sqlite", create=True)
    try:
        sink = _Sink(store)
        seq = ClosedSeq(k27.LIFE)
        ids = [f"{i:064x}" for i in range(515)]
        for i, d in enumerate(ids):
            seq.append(sink, [d], [], start=i)
        window = SimpleNamespace(acc=acc_fold(GENESIS, ids))
        rt = SimpleNamespace(store=store, sink=sink, windows={k27.LIFE: window}, closed={k27.LIFE: seq})
        for opt in ("0", "1"):
            monkeypatch.setenv("G2_K27_BATCH", opt)
            assert k27._ids(rt, k27.LIFE) == ids
            with pytest.raises(G2IntegrityError):
                k27._ids(rt, k27.LIFE, persisted=True)
        sink.flush()
        assert k27._ids(rt, k27.LIFE, persisted=True) == ids
        for key in (seq.pages[0], seq.segments(store)[500], seq.tail[-1]):
            original, = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (key,)).fetchone()
            try:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (original[:-1], key))
                with pytest.raises(G2IntegrityError):
                    k27._ids(rt, k27.LIFE, persisted=True)
            finally:
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (original, key))
        window.acc = GENESIS
        with pytest.raises(G2IntegrityError, match="accumulator"):
            k27._ids(rt, k27.LIFE)
    finally:
        store.close()
