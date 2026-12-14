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
    assert summary["roster"] == 881 and summary["eligible_points"] == 19613
    assert race.fingerprint == "9218b765aba831ea961e2690b3bb2220ac95de693e35d5458ac519787047ee2a"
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


def test_a_redigested_relabel_still_conflicts_with_the_competition_root(opening):
    """Even a new inner package fingerprint cannot turn 080 into Finals on this timeline."""
    from types import SimpleNamespace
    from beta_engine.experiment_gen2.fax_regular_sources import sources
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from tools.gen2_fax_finals_source import LAST, FINALS

    rt, seed = opening
    packages, _, _ = sources(rt)
    assert packages.fingerprint == rt.saved.competition_root.package_fingerprint == seed["packages"]
    changed = []
    for entity in packages.entities:
        if entity.source_entity_id == LAST:
            entity = entity.model_copy(update={
                "source_entity_id": FINALS,
                "payload": dict(entity.payload, event_id=FINALS, category="FINALS"),
            })
        changed.append(entity)
    foreign = packages.model_copy(update={"entities": tuple(changed)})
    assert foreign.fingerprint != seed["packages"]
    bad = {"state": foreign.model_dump(mode="json"), "fingerprint": foreign.fingerprint}
    payload = {"content": {"run_package_state": bad}}
    detached = SimpleNamespace(
        run_id=rt.run_id, branch_id=rt.branch_id, saved=rt.saved, payload=payload,
    )
    with pytest.raises(G2IntegrityError, match="packages changed since the opening"):
        sources(detached)
    assert sources(rt)[0].fingerprint == seed["packages"]
    log("REJECTED_RELABEL", {"original": seed["packages"], "detached": foreign.fingerprint})


def test_separate_field_control_keeps_race_order_after_direct_entry_and_decline():
    """Synthetic unit test only. No decisions on behalf of real v5 participants."""
    from beta_engine.domain.finals import (
        WorldTourFinalsRaceInput, WorldTourFinalsRacePlayer,
        calculate_world_tour_finals_race, decide_race_replacement,
        initial_effective_participant_state, preview_race_replacement,
    )
    from beta_engine.domain.rankings.official import RankingWeek
    from tools.gen2_fax_finals_race import qualify

    race = calculate_world_tour_finals_race(WorldTourFinalsRaceInput(
        run_id="control", branch_id="control", target_season_index=0,
        cutoff_week=RankingWeek(season_index=0, week=60),
        cutoff_official_ranking_fingerprint="e" * 64, eligibility_fingerprint="d" * 64,
        policy_id="control-only", best_n=15,
        players=tuple(WorldTourFinalsRacePlayer(player_id=f"P{i:02}", tie_break_token=f"T{i:02}")
                      for i in range(1, 13)), eligible_results=(),
    ))
    champions = ((REGULAR[2], "P12"), (REGULAR[3], "P12"))
    with pytest.raises(ValueError, match="configured events"):
        qualify(race, champions[:1])
    selected = qualify(race, champions)
    assert [p.race_rank for p in selected.participants] == [1, 2, 3, 4, 5, 6, 7, 12]
    assert selected.participants[-1].direct_entry_event_ids == REGULAR[2:4]
    state = initial_effective_participant_state(selected, command_id="unit-initial")
    args = dict(race=race, selection=selected, effective=state)
    offer = preview_race_replacement(
        **args, withdrawn_player_id="P12", withdrawal_reason="synthetic control",
        vacancy_id="vacancy", command_id="unit-offer",
    )
    assert offer.offered_candidate_player_id == "P08"
    second, pending = decide_race_replacement(
        **args, preview=offer, decision="decline", command_id="unit-decline",
    )
    assert pending is None and second.offered_candidate_player_id == "P09"
    _, final = decide_race_replacement(
        **args, preview=second, decision="accept", command_id="unit-accept",
    )
    assert [p.race_rank for p in final.participants] == [1, 2, 3, 4, 5, 6, 7, 9]
    with pytest.raises(ValueError, match="stale"):
        decide_race_replacement(
            race=race, selection=selected, effective=final, preview=second,
            decision="accept", command_id="unit-stale",
        )
