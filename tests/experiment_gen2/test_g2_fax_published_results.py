"""Paired against the exact recorded #2136 matches, not a second scoring rule."""

import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.saved_rankings import SavedRankingSource
from beta_engine.experiment_gen2.season_archive import binds_fax_draws
from beta_engine.experiment_gen2.season_projection import read_published_results, reconstruct_season_results


@pytest.mark.pr_critical
@pytest.mark.parametrize("adapter", ["experiment.gen2.fax-w13.v1", "experiment.gen2.fax-chain.v1"])
def test_before_first_draw_archive_is_already_incompatible(adapter):
    def package(name):
        return {"run_package_state": {"state": {"package_versions": [
            {"provenance": {}}, {"provenance": {"adapter": name}},
        ]}}}

    assert not binds_fax_draws({})
    assert not binds_fax_draws(package("calendar.test.other"))
    assert binds_fax_draws(package(adapter))
    assert binds_fax_draws({"experiment_gen2_fax": {}})


@pytest.mark.pr_critical
def test_invalid_publication_never_falls_back_to_season_closing():
    for value in (None, False, "14", 1.0):
        with pytest.raises(ValueError, match="publication week"):
            read_published_results(None, None, 0, value)


def checked_report(store, pin, week, fixture):
    report = read_published_results(store, pin, 0, week)
    assert report["schema_version"] == "g2.l5.published_results.v1"
    assert report["publication_week"] == week
    assert report["coverage"]["last_tour_week"] == week - 1
    assert report["coverage"]["first_tour_week"] == 2 and report["coverage"]["missing_start"]
    assert report["reconstruction"]["mode"] == "official_opening_publication"
    assert not ({"closing_ranking", "closure"} & report.keys())
    snapshot, = pin.read(store, week - 1)
    assert report["official_ranking"] == snapshot.model_dump(mode="json")
    assert report["reconstruction"]["next_official"] == snapshot.fingerprint
    expected = {m["match_id"]: m for m in fixture if 1 < m["week"] < week}
    matches = {m["match_id"]: m for e in report["tournaments"] for m in e["matches"]}
    assert report["matches"] == len(expected) and matches.keys() == expected.keys()
    for mid, m in matches.items():
        ref = expected[mid]
        assert {m["winner"], m["loser"]} == {ref["a"], ref["b"]}
        assert (m["winner"], m["rallies"]) == (ref["winner"], ref["rallies"])
    assert report["rallies"] == sum(m["rallies"] for m in expected.values())
    assert all(t["week"] < week for t in report["tournaments"])
    assert sum(p["wins"] for p in report["players"]) == sum(p["losses"] for p in report["players"]) == len(matches)
    assert sum(p["awarded_points"] for p in report["players"]) == report["points_awarded"]
    published = {p["player_id"]: (p["published_rank"], p["published_points"])
                 for p in report["players"] if p["published_rank"] is not None}
    assert published == {p.player_id: (p.rank, p.points) for p in snapshot.rows}
    assert all("closing_rank" not in p and "closing_points" not in p for p in report["players"])
    assert canonical_hash({k: v for k, v in report.items() if k != "fingerprint"}) == report["fingerprint"]
    print(json.dumps({"week": week, "matches": len(matches), "rallies": report["rallies"],
                      "number_one": report["number_one"], "points": report["points_awarded"],
                      "events": len(report["tournaments"]), "ranking": snapshot.fingerprint,
                      "report": report["fingerprint"]}), flush=True)
    return report


def reject_archive(tmp_path, sha):
    from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
    from beta_engine.experiment_gen2.runtime_l5 import migrate_from_l2

    src = tmp_path / "rebuild" / "l2.sqlite"
    dest = tmp_path / "archive-must-not-exist.sqlite"
    before = sha(src)
    with pytest.raises(G2Unsupported, match="change the FAX draw source"):
        migrate_from_l2(src, dest, archive_seasons=True)
    assert not dest.exists() and sha(src) == before


@pytest.mark.smoke
@pytest.mark.skipif(sys.platform != "linux" or os.getenv("G2_CHECK_PUBLICATIONS") != "1",
                    reason="Only in the disposable pinned FAX checkout")
def test_read_only_at_three_dates(tmp_path, monkeypatch):
    from tests.experiment_gen2.test_g2_fax_saved import run, sha
    from tests.experiment_gen2.test_g2_fax_w21 import test_pair_from_binding_w14_to_w21

    for key in ("FAX_W21_EVIDENCE", "FAX_W14_DB"):
        monkeypatch.delenv(key, raising=False)
    from beta_engine.experiment_gen2 import runtime_l2

    # L2 resolves INCR and SHARE at import. Fail immediately on a wrong launch.
    assert runtime_l2.INCR and runtime_l2.SHARE and not runtime_l2.CHECK
    for name in ("G2_FAX_V4", "G2_FAX_W21"):
        monkeypatch.setenv(name, "1")
    test_pair_from_binding_w14_to_w21(tmp_path)
    folder = tmp_path / "w21"
    db = folder / "l5.sqlite"
    original = Path("docs/diagnostics/experiment_gen2_fax_w21/matches.jsonl").read_bytes()
    assert original == (folder / "matches.jsonl").read_bytes()
    fixture = [json.loads(row) for row in original.splitlines()]
    assert len(fixture) == 313
    start = sha(db)
    store = L5Store(db, read_only=True)
    try:
        rid, root = store.branch_head("run", "branch")
        assert root == "923bdd239f663453d07e4762ebd4b045b204be0b88d70d636475612fa8498efb"
        pin = SavedRankingSource("run", "branch", "branch", rid, root)
        with pytest.raises(G2ConflictError, match="HEAD moved"):
            read_published_results(store, replace(pin, root="0" * 64), 0, 14)
        with pytest.raises(ValueError, match="No Saved publication"):
            read_published_results(store, pin, 0, 22)
        with pytest.raises(ValueError, match="in-season"):
            read_published_results(store, pin, 0, 1)
        with pytest.raises(ValueError, match="No Saved Season Transition"):
            reconstruct_season_results(store, pin, 0)
        reports = [checked_report(store, pin, w, fixture) for w in (13, 14, 21)]
        assert [r["matches"] for r in reports] == [138, 224, 310]
        before, first, last = (r["points_awarded"] for r in reports)
        assert (first - before, last - first) == (19728, 19886)
        assert store.branch_head("run", "branch") == (rid, root)
    finally:
        store.close()
    line = run(tmp_path, "cli", "season_results", db, "--season", "1",
               "--publication-week", "14", "--json", w21=True)[-1]
    assert json.loads(line) == reports[1]
    assert sha(db) == start
    reject_archive(tmp_path, sha)
    print(json.dumps({"sha256_unchanged": start, "root": root, "matches_equal": len(fixture),
                      "archive_blocked_before_creation": True}), flush=True)
