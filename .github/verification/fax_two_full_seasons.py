"""Strict generated FAX two-season, separate-process acceptance stages."""
import json
from pathlib import Path
import sys

from tools import bench_fax_v03_full_season as bench
from tools.verify_fax_v03_historical_restore import verify_historical_finals_restore


root = Path(sys.argv[1])
stage = sys.argv[2]
db = root / "career.sqlite"


def read(name):
    return json.loads((root / (name + ".json")).read_text())


def verify_season(report, seasons):
    counts, config = report["sporting_counts"], report["config"]
    finals = report["finals_reservations"]
    assert report["schema_version"] == "fax_v03_multi_season_benchmark.v4"
    assert config["players"] == 1040 and config["planned_seasons"] == 2
    assert config["owned_editions"] == 152 and config["chronological_closure"]
    assert counts["ordinary_editions_drawn"] == counts["ordinary_editions_confirmed"] == 75 * seasons
    assert counts["finals_editions_drawn"] == counts["finals_editions_confirmed"] == seasons
    assert counts["finals_matches_played"] == 15 * seasons
    assert counts["persisted_matches_played"] == counts["total_matches_played"] == counts["ordinary_matches_played"] + 15 * seasons
    assert not counts["session_ordinary_editions_insufficient"]
    assert counts["diagnostic_finals_matches_played_this_session"] == 0
    assert len(finals) == 2
    assert [row["season_index"] for row in finals] == [1, 2]
    all_ids = set()
    for row in finals[:seasons]:
        assert row["confirmed"] and row["drawn"] and row["status"] == "confirmed"
        assert row["participant_count"] == 8
        assert row["group_match_count"] == 12 and row["knockout_match_count"] == 3
        assert row["source_saved_head"] and row["admission_fingerprint"] and row["champion_player_id"]
        ids = set(row["played_match_ids"])
        assert len(ids) == 15 and not all_ids.intersection(ids)
        all_ids.update(ids)
    if seasons == 1:
        assert not finals[1]["confirmed"] and not finals[1]["drawn"]
        assert not finals[1]["played_match_ids"]
    return counts


if stage in ("first", "second"):
    seasons = 1 if stage == "first" else 2
    # S0 preseason followed by two actual W61 sporting seasons. S2 W61
    # is the last week of this configured Run; it executes without a later
    # Season Transition into an unconfigured fourth season.
    report = bench.run_benchmark(players=1040, seed=2030001, planned_seasons=2,
                                 target_ordinal=122 if seasons == 1 else 183,
                                 db_path=db, verify_reopen_restore=False, verbose=True)
    (root / f"{stage}.json").write_text(json.dumps(report, sort_keys=True))
    counts = verify_season(report, seasons)
    week = report["integrity"]["final_week"]
    assert (week["season_index"], week["week"]) == ((2, 1) if seasons == 1 else (2, 61))
    if seasons == 2:
        first = read("first")
        assert report["config"]["portfolio_fingerprint"] == first["config"]["portfolio_fingerprint"]
        assert report["finals_reservations"][0] == first["finals_reservations"][0]
        assert counts["ordinary_matches_played"] - first["sporting_counts"]["ordinary_matches_played"] == counts["session_ordinary_matches_played"]
        assert counts["session_ordinary_editions_confirmed"] == 75
        assert counts["session_finals_matches_played"] == 15
        assert counts["session_finals_editions_confirmed"] == 1
        assert [row["season_index"] for row in report["session_by_season"]] == [2]
    print("FAX_TWO_SEASON_STAGE", json.dumps({
        "stage": stage, "counts": counts, "totals": report["totals"],
        "sqlite": report["sqlite"], "final_week": week,
        "head_root": report["integrity"]["final_head_root"],
        "saved_digest": report["saved_state_digest"],
    }, sort_keys=True), flush=True)
elif stage == "restore":
    second = read("second")
    result = verify_historical_finals_restore(db, season_index=1)
    assert result["source_head_root"] == second["integrity"]["final_head_root"]
    assert result["source_head_id"] == second["integrity"]["final_head_id"]
    assert result["target_revision_id"] == second["finals_reservations"][0]["source_saved_head"]
    assert result["future_finals_matches_hidden"] == 30
    assert result["earlier_finals_matches_preserved"] == 0
    assert result["cold_reopen_verified"] and result["source_unchanged"]
    print("FAX_TWO_SEASON_RESTORE", json.dumps(result, sort_keys=True), flush=True)
else:
    raise ValueError("Unknown verification stage")
