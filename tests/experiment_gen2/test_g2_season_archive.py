"""EXPERIMENT — DO NOT MERGE. Paired policy changes on a real HTTP/SQLite seed."""

import json
import os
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


@pytest.mark.smoke
@pytest.mark.skipif(os.getenv("G2_CHECK_FAX_PEER") != "1", reason="Only in the pinned #2130 compatibility job")
def test_combined_1040_pair_with_archive_enabled(tmp_path):
    """The peer's driver is provided only in the throwaway compatibility checkout."""
    from tests.experiment_gen2.test_g2_fax_saved import run as invoke, sha

    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
    from beta_engine.experiment_gen2.season_archive import read_closing

    ref, l2, db = (tmp_path / f"{n}.sqlite" for n in ("seed", "l2", "l5"))
    seed = json.loads(invoke(tmp_path, "seed", "fax_seed", ref, "--population", 1040, "--pair")[-1])
    invoke(tmp_path, "extract", "season", "l2-replay", ref, l2, "--start-seq", "1000", "--compress",
           "--log", tmp_path / "l2.jsonl")
    migration = json.loads(invoke(tmp_path, "migration", "season", "l5-migrate", l2, db, "--archive-seasons")[-1])
    assert migration["revision_id"] == seed["revision"]
    root, reports = migration["root"], {}
    for phase in ("prepare", "draw", "reject", "adopt", "recover", "partial", "play", "publish", "audit"):
        before = sha(db)
        row = reports[phase] = json.loads(invoke(
            tmp_path, phase, "fax_saved", phase, db,
            workers=phase in {"prepare", "draw", "partial", "play"},
        )[-1])
        assert row["phase"] == phase and row["start"] == root
        if phase in ("audit", "reject"):
            assert before == sha(db) and row["end"] == root
        root = row["end"]
    draw, play, published, audit = (reports[k] for k in ("draw", "play", "publish", "audit"))
    assert reports["prepare"]["population"] == 1040
    assert reports["prepare"]["parallel_checked"] == 118 and draw["parallel_checked"] == 20
    assert reports["prepare"]["w7"] == draw["w7"] != draw["w8"]
    assert draw["revision"] == reports["adopt"]["draw_revision"] == reports["recover"]["draw_revision"]
    assert reports["adopt"]["pending"] == len(draw["draws"]) == 2
    assert len(draw["rejected"]) == 4 and len(reports["reject"]["rejected"]) == 26
    assert reports["partial"]["log"] == play["log"] == audit["archived"]
    assert play["played"] == published["played"]
    assert reports["partial"]["parallel_checked"] == 0 and play["parallel_checked"] == 85
    assert audit["sqlite"] == "ok" and audit["checkpoint"]["fingerprint"] == published["cp"]
    assert audit["replay"]["started_at"] == migration["revision_id"]
    assert audit["replay"]["head"] == published["revision"]
    assert audit["effect"]["published"] == published["w14"] != audit["effect"]["control"]
    assert all(v["entered"] for v in audit["effect"]["changes"].values())
    store = L5Store(db)
    try:
        source = SavedRankingSource("run", "branch", "branch", published["revision"], root)
        w7, w8, w13, w14 = source.read(store, 6, 7, 12, 13)
        assert w7.fingerprint == draw["w7"] and w8.fingerprint == draw["w8"]
        assert w13.fingerprint == reports["recover"]["w13"]
        assert w14.fingerprint == published["w14"]
        for suffix, matches in (("017", 35), ("018", 51)):
            eid = "FAX-ACCEPT-WT-" + suffix
            evidence = audit["decisions"][eid]
            assert evidence["schema"] == "calendar_tournament_edition.v4"
            assert evidence["source_root"] == draw["end"] and evidence["draw"] == draw["draws"][eid]["draw"]
            assert evidence["ranking"] == w7.fingerprint
            assert play["played"][eid]["matches"] == matches
            assert not any(r.edition_id == eid for row in w13.rows for r in row.counted_results)
            awards = [r for row in w14.rows for r in row.counted_results if r.edition_id == eid]
            assert len(awards) == len({r.player_id for r in awards}) == matches + 1
            assert sum(a.points for a in awards) == audit["effect"]["points"][eid] == play["played"][eid]["points"]
            assert sum(a.main_points > 0 and a.qualification_points > 0 for a in awards) == 4
        with pytest.raises(ValueError, match="no Saved closure"):
            read_closing(store, source, 0)
    finally:
        store.close()
    print(json.dumps({"played": play["played"], "effect": audit["effect"], "replay": audit["replay"],
                      "sqlite": audit["sqlite"], "week": published["week"]}, sort_keys=True), flush=True)
