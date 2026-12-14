"""Run against the authenticated archived input when FAX_V5_SEED is set."""

import os
from contextlib import closing
from pathlib import Path

import pytest

from tools.gen2_fax_regular import L5Runtime, L5Store, log, sha
from tools.gen2_fax_finals_source import REGULAR, SEED, seed_calendar
from tools.gen2_fax_finals_race import (
    check_award, completions, project, publication, selection, winner,
)
from beta_engine.experiment_gen2.internal import migrate


def test_foreign_database_is_not_a_finals_source(tmp_path):
    other = tmp_path / "other.db"
    other.write_bytes(b"not the signed v5")
    with pytest.raises(ValueError, match="pinned native"):
        seed_calendar(other)


@pytest.fixture(scope="module")
def opening(tmp_path_factory):
    source = os.environ.get("FAX_V5_SEED")
    if not source:
        pytest.skip("Set FAX_V5_SEED for the private 1,000-player W2 fixture")
    database = tmp_path_factory.mktemp("v5") / "opening.db"
    path = Path(source)
    run, branch, head, seed = seed_calendar(path)
    migrate(path, database, run_id=run, branch_id=branch, expected_head=head)
    with closing(L5Store(database, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as rt:
            assert rt.head_id == head and len(rt.cp.players) == 1000
            yield rt, seed
            assert rt.head_id == head and not rt.pending
    assert sha(path) == SEED


def test_two_completed_editions_and_no_final_selection(opening):
    rt, seed = opening
    race, played, summary = project(rt, seed, 2)
    assert set(played) == set(REGULAR[:2])
    assert race.eligible_result_count == 88
    assert sum(row.race_points for row in race.rows) == summary["eligible_points"]
    log("INTERIM_RACE", summary)
    for eid, result in played.items():
        assert winner(rt, eid, result) == (eid, result["winner_player_id"])
        with pytest.raises(ValueError, match="champion"):
            winner(rt, eid, dict(result, winner_player_id="forged"))
    with pytest.raises(ValueError, match="W60"):
        selection(rt, race, played)


def test_wrong_roster_cutoff_and_calendar(opening):
    rt, seed = opening
    for invalid in [True, 1, 3, 60]:
        with pytest.raises(ValueError, match="publication"):
            publication(rt, invalid)
    with pytest.raises(ValueError, match="Calendar"):
        project(rt, dict(seed, id="FAX-ACCEPT-WT-FINALS"), 2)


def test_reject_modified_race_and_source_award(opening):
    import json
    from beta_engine.domain.tournaments.point_award_authority import TournamentPlayerPointAwardAuthority

    rt, _ = opening
    played, _ = completions(rt)
    eid = REGULAR[0]
    award = TournamentPlayerPointAwardAuthority.model_validate_json(
        json.dumps(played[eid]["prepared_awards"][0]),
    )
    authority = rt.history_edition(eid)
    rows = rt.ranking_results(rt.state, rt.cp, rt.state.week, rt.clock)
    row, = [r for r in rows if r.edition_id == eid and r.player_id == award.player_id]
    check_award(row, award, authority, 1)
    for patch in ({"race_points_awarded": award.race_points_awarded + 1}, {"award_fingerprint": "0"*64}):
        with pytest.raises(ValueError, match="contribution"):
            check_award(row, award.model_copy(update=patch), authority, 1)
