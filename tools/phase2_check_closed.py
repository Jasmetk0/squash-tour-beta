"""Separate cold read of the Gen II ledger after the pilot server has shut down."""

from contextlib import closing
import json
from pathlib import Path
import sys

from beta_engine.experiment_gen2.internal import configure_internal_runtime, check_store


def history(rt):
    from beta_engine.domain.players.calendar_native_competition import native_match_slot
    from beta_engine.domain.tournaments.calendar_global_slots import completed_tournaments
    from beta_engine.domain.tournaments.calendar_tour import edition_results
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    events = []
    for digest in rt.closed["cp.events"].element_digests(rt.sink):
        text = rt.sink.get_blob(digest)
        events.append(_event_model(json.loads(text)).model_validate_json(text))
    assert rt.closed["tour.editions"].base == 2 and not rt.state.editions
    result = {}
    for tournament in completed_tournaments(tuple(events)):
        eid = tournament.tournament_id
        authority = rt.history_edition(eid)
        assert authority is not None and authority.result_confirmed
        assert authority.edition.schema_version == "calendar_tournament_edition.v2"
        rows = edition_results(authority, tournament)
        evidence = [
            {**row.model_dump(mode="json"), "stage": award.reached_stage}
            for row, award in zip(rows, tournament.prepared_awards, strict=True)
        ]
        matches = []
        for i, recorded in enumerate(tournament.matches):
            match = rt.match_detail(recorded.match_id)
            assert match.model_dump_json() == recorded.model_dump_json()
            matches.append({
                "match_id": match.match_id, "slot": native_match_slot(authority, i),
                "player_a_id": match.result.player_a_id, "player_b_id": match.result.player_b_id,
                "winner_player_id": match.result.winner_player_id,
                "rally_count": len(match.result.rally_log.events),
            })
        assert len(matches) == 3 and len(evidence) == 4
        result[eid] = {"results": evidence, "matches": matches}
    assert sorted(result) == ["parallel-a", "parallel-b"]
    return result


def main():
    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from beta_engine.experiment_gen2.l5audit import replay_audit

    database = Path(sys.argv[1])
    check_store(database, "run", "branch")
    with closing(L5Store(database, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch", semantic=True)) as rt:
            head = rt.head_id, rt.head_root
            assert not rt.pending
            evidence = history(rt)
            published = [rt.ranking_at(rt.cp.week.ordinal - n).model_dump(mode="json") for n in (1, 0)]
            proof = {"checkpoint": rt.cp_fp, "head": rt.head_id,
                     "editions": evidence, "rankings": published}
        replay = replay_audit(store, "run", "branch", from_anchor=False)
        assert replay["head"] == head[0] and replay["steps"] == 7 and replay["revisions"] == 7
        assert store.branch_head("run", "branch") == head
    print("CLOSED_EVIDENCE", json.dumps(proof))


if __name__ == "__main__":
    main()
