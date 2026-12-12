"""EXPERIMENT — DO NOT MERGE. Real confirmed results, no second sporting authority."""

from collections import Counter
import hashlib
import json
import sqlite3
import sys

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l2 import CP_KEY
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
from beta_engine.experiment_gen2.season_archive import read_closing
from beta_engine.experiment_gen2.season_results import read_season_results
from beta_engine.experiment_gen2.season_projection import reconstruct_season_results
from tests.experiment_gen2.test_g2_fax_entry import run


@pytest.mark.pr_critical
def test_sqlite_reader_cannot_change_archive(tmp_path):
    path = tmp_path / "store #1 %20.sqlite"
    with pytest.raises(ValueError):
        L5Store(path, create=True, read_only=True)
    assert not path.exists()
    writer = L5Store(path, create=True)
    try:
        writer.move_branch("run", "branch", "seed", "a" * 64)
    finally:
        writer.close()
    store = L5Store(path, read_only=True)
    try:
        second = store.fresh_reader()
        try:
            for reader in (store, second):
                assert reader.branch_head("run", "branch") == ("seed", "a" * 64)
                with pytest.raises(sqlite3.OperationalError, match="readonly"):
                    reader.move_branch("run", "branch", "unexpected", "b" * 64)
        finally:
            second.close()
    finally:
        store.close()


def saved(store):
    return SavedRankingSource("run", "branch", "branch", *store.branch_head("run", "branch"))


def evidence(store, season, events, matches):
    pin = saved(store)
    before = store.db.total_changes
    report = read_season_results(store, pin, season)
    assert report["fingerprint"] == canonical_hash({k: v for k, v in report.items() if k != "fingerprint"})
    assert report["closing_ranking"] == read_closing(store, pin, season)["closing_ranking"]
    assert report["number_one"] == report["closing_ranking"]["rows"][0]["player_id"]
    assert report["matches"] == matches and report["rallies"] > matches
    assert len(report["tournaments"]) == events and report["coverage"]["missing_start"] == (season == 0)
    assert report["coverage"]["first_tour_week"] == (2 if season == 0 else 1)
    assert report["coverage"]["unknown_origin_players"] == 0
    assert sum(p["wins"] for p in report["players"]) == sum(p["losses"] for p in report["players"]) == matches
    assert sum(len(p["titles"]) for p in report["players"]) == sum(report["titles_by_origin"].values()) == events
    assert sum(p["awarded_points"] for p in report["players"]) == report["points_awarded"]
    assert sum((p["closing_points"] or 0) for p in report["players"]) == report["points_counted"]
    assert len({m["match_id"] for t in report["tournaments"] for m in t["matches"]}) == matches
    # In these v2 fixtures each winner is independently identified by
    # the complete win/loss tree, without ordering matches by their IDs.
    wins, losses = Counter(), Counter()
    for t in report["tournaments"]:
        winners = {m["winner"] for m in t["matches"]}
        losers = {m["loser"] for m in t["matches"]}
        assert winners - losers == {t["winner"]}
        assert t["winner"] == max(t["results"], key=lambda r: r["main_points"])["player_id"]
        assert len(t["results"]) == len(t["matches"]) + 1 and not t["walkovers"]
        assert t["edition_id"].startswith(f"s{season}w")
        wins.update(m["winner"] for m in t["matches"])
        losses.update(m["loser"] for m in t["matches"])
    for p in report["players"]:
        assert (p["wins"], p["losses"]) == (wins[p["player_id"]], losses[p["player_id"]])
    assert store.db.total_changes == before and saved(store) == pin
    print(json.dumps({k: v for k, v in report.items() if k not in ("closing_ranking", "players", "tournaments")}
                     | {"players": len(report["players"]), "titles": events,
                        "winners": [t["winner"] for t in report["tournaments"]]}), flush=True)
    return report


def reject_damaged_last_slot(store):
    pin = saved(store)
    closure = read_closing(store, pin, 0)
    marker = closure["marker"]
    header = store.read_header(pin.run_id, marker["base_revision_id"], marker["base_root"])
    manifest = store.get_json(header["components"][CP_KEY])
    digest = manifest["seqs"]["cp.events"]["window"][-1]
    assert store.get_json(digest)["accepted"]
    old, = store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
    try:
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (old[:-1], digest))
        assert read_closing(store, pin, 0) == closure
        with pytest.raises(G2IntegrityError):
            read_season_results(store, pin, 0)
        assert saved(store) == pin
    finally:
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (old, digest))
    assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def migrate(tmp_path, ref):
    l2, db = (tmp_path / f"{n}.sqlite" for n in ("l2", "l5"))
    run("season", "l2-replay", ref, l2, "--start-seq", "1000", "--compress", "--log", tmp_path / "log.jsonl")
    run("season", "l5-migrate", l2, db, "--archive-seasons")
    return db


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_titles_survive_best_one(tmp_path):
    ref = tmp_path / "ref.sqlite"
    run("fax_closing", "seed", ref)
    db = migrate(tmp_path, ref)
    run("fax_closing", "first", db)
    store = L5Store(db)
    try:
        with pytest.raises(ValueError, match="no Saved closure"):
            read_season_results(store, saved(store), 0)
    finally:
        store.close()
    run("fax_closing", "recover", db)
    store = L5Store(db)
    try:
        old = saved(store)
        previous = evidence(store, 0, 2, 6)
    finally:
        store.close()
    run("fax_closing", "second", db)
    store = L5Store(db)
    try:
        with pytest.raises(G2ConflictError):
            read_season_results(store, old, 0)
        assert previous == evidence(store, 0, 2, 6)
        current = evidence(store, 1, 2, 6)
        with pytest.raises(ValueError, match="Use the archive reader"):
            reconstruct_season_results(store, saved(store), 1)
        assert previous["points_awarded"] == current["points_awarded"] == previous["points_counted"] == 440
        assert current["points_counted"] < 440 and current["policy"]["best_n"] == 1
        assert sum(len(r["counted_results"]) for r in current["closing_ranking"]["rows"]) == 4
        assert sum(len(t["results"]) for t in current["tournaments"]) == 8
        reject_damaged_last_slot(store)
        assert previous == read_season_results(store, saved(store), 0)
    finally:
        store.close()
    assert json.loads(run("season_results", db, "--season", "2", "--json")) == current
    report = run("season_results", db, "--season", "1")
    assert previous["fingerprint"] in report and previous["number_one"] in report
    assert "Turnaje 2 · Zápasy 6" in report and "Začátek sezony není pokrytý" in report
    print(report, flush=True)

    # Reuse the identical L2 source on a second migration with no opt-in.
    legacy = tmp_path / "legacy.sqlite"
    run("season", "l5-migrate", tmp_path / "l2.sqlite", legacy)
    run("fax_closing", "legacy", legacy)
    store = L5Store(legacy, read_only=True)
    try:
        prior = saved(store)
        with pytest.raises(ValueError, match="did not opt"):
            read_season_results(store, prior, 0)
        with pytest.raises(ValueError, match="No Saved Season Transition"):
            reconstruct_season_results(store, prior, 1)
    finally:
        store.close()
    checksum = hashlib.sha256(legacy.read_bytes()).hexdigest()
    explicit = run("season_results", legacy, "--season", "1", "--reconstruct", "--json")
    derived = json.loads(explicit)
    assert derived["schema_version"] == "g2.l5.season_projection.v1" and derived["closure"] is None
    assert derived["reconstruction"]["mode"] == "reconstructed_from_saved_transition"
    assert derived["reconstruction"]["transition_revision"] == prior.revision_id
    for field in ("number_one", "players", "closing_ranking", "tournaments", "titles_by_origin",
                  "points_awarded", "points_counted", "matches", "rallies", "coverage"):
        assert derived[field] == previous[field], field
    print(json.dumps({"projected": derived["reconstruction"], "matches": derived["matches"],
                      "ranking": derived["closing_ranking"]["fingerprint"]}), flush=True)
    assert "Dopočítaný přehled" in run("season_results", legacy, "--season", "1", "--reconstruct")
    assert hashlib.sha256(legacy.read_bytes()).hexdigest() == checksum
    store = L5Store(legacy, read_only=True)
    try:
        assert saved(store) == prior and store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        with pytest.raises(ValueError, match="did not opt"):
            read_season_results(store, prior, 0)
    finally:
        store.close()


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux", reason="Gen II driver reads /proc/self/status")
def test_23_editions_and_simultaneous_slots(tmp_path):
    ref = tmp_path / "ref.sqlite"
    run("fax_entry", "bootstrap", ref, "--population", "144")
    db = migrate(tmp_path, ref)
    run("fax_history", "through_w61", db, workers=True)
    run("fax_history", "rollover", db)
    store = L5Store(db)
    try:
        first = evidence(store, 0, 23, 145)
        assert Counter(t["week"] for t in first["tournaments"]) == {4: 2, 6: 16, 7: 2, 8: 2, 61: 1}
        assert sum(len(t["results"]) for t in first["tournaments"]) == 168
    finally:
        store.close()
    run("fax_history", "expire", db)
    store = L5Store(db)
    try:
        assert first == read_season_results(store, saved(store), 0)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    finally:
        store.close()
