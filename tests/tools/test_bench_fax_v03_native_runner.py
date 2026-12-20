"""Run the actual benchmark driver on a disposable synthetic native portfolio."""
from contextlib import closing
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.experiment_gen2.test_native_finals_reservation import synthetic_document
from beta_engine.experiment_gen2 import native_entry_portfolio
from tools import bench_fax_v03_full_season as bench


@pytest.mark.smoke
def test_runner_native_finals_saved_resume_and_nonmutating_restore(tmp_path, monkeypatch):
    clock = RunCalendar(52, 1, 2030, 2)
    document = synthetic_document(clock)
    # Inject only the test clock and source package; every native runtime
    # command, Save, match lookup, ranking, reopen, audit and Restore is real.
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    monkeypatch.setattr(bench, "build_fax_v03_portfolio_document", lambda *a, **kw: document)
    monkeypatch.setattr(bench, "build_fax_v03_ordinary_portfolio_document",
                        lambda *a, **kw: native_entry_portfolio.reviewed_package(clock))
    db = tmp_path / "career.sqlite"
    config = dict(players=72, seed=802, db_path=db, verbose=False)
    before = bench.run_benchmark(**config, target_ordinal=9, verify_reopen_restore=False)
    assert before["config"]["owned_editions"] == 3
    assert before["finals"]["status"] == "planned"
    assert before["sporting_counts"]["ordinary_editions_confirmed"] == 2
    assert before["sporting_counts"]["finals_matches_played"] == 0
    with pytest.raises(ValueError, match="frozen Saved career"):
        bench.run_benchmark(**config, target_ordinal=10, run_finals=False,
                            verify_reopen_restore=False)
    after = bench.run_benchmark(**config, target_ordinal=10)
    assert after["finals"]["status"] == "confirmed"
    assert after["finals"]["participant_count"] == 8
    assert after["finals"]["group_match_count"] == 12
    assert after["finals"]["knockout_match_count"] == 3
    assert after["finals"]["champion_player_id"]
    assert after["finals"]["source_saved_head"] == before["integrity"]["final_head_id"]
    counts = after["sporting_counts"]
    assert counts["ordinary_editions_confirmed"] == 2
    assert counts["ordinary_matches_played"] == before["sporting_counts"]["ordinary_matches_played"]
    assert counts["session_ordinary_matches_played"] == 0
    assert counts["finals_editions_confirmed"] == 1
    assert counts["finals_matches_played"] == 15
    assert counts["persisted_matches_played"] == counts["ordinary_matches_played"] + 15
    assert counts["diagnostic_finals_matches_played_this_session"] == 0
    assert sum(w["finals_matches"] for w in after["weeks"]) == 15
    assert after["integrity"]["restore_check"]["scope"] == "isolated_sqlite_backup"
    assert after["integrity"]["restore_check"]["target_revision_id"] == before["integrity"]["final_head_id"]
    owner = json.loads(db.with_suffix(".meta.json").read_text())
    with (closing(bench.L5Store(db, run_id=owner["run_id"])) as store,
          closing(bench.L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
        assert (rt.head_id, rt.head_root) == (after["integrity"]["final_head_id"],
                                              after["integrity"]["final_head_root"])
        snapshot = rt.ranking_at(10)
        assert any(r.edition_id == "synthetic-finals" for row in snapshot.rows for r in row.counted_results)
    resumed = bench.run_benchmark(**config, target_ordinal=10, verify_reopen_restore=False)
    assert not resumed["weeks"]
    assert resumed["finals"] == after["finals"]
    assert resumed["saved_state_digest"] == after["saved_state_digest"]
    assert resumed["integrity"]["final_head_id"] == after["integrity"]["final_head_id"]
