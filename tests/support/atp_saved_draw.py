"""Synthetic players and explicit fields for two isolated Saved ATP Draw checks.

Like the existing Rotterdam component fixture this supplies a disposable
published ranking. No actual historical player or simulated Entry deadline.
"""
from beta_engine.domain.tournaments.entry_field import TournamentEntryApplication, TournamentEntryFieldCapacity
from beta_engine.infrastructure.db.models import PublishedOfficialRankingModel
from beta_engine.infrastructure.db.tournament_draw_authority import TournamentDrawAuthorityStore
from beta_engine.infrastructure.db.tournament_draw_input_authority import TournamentDrawInputAuthorityStore
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore
from beta_engine.infrastructure.db.tournament_ranking_snapshot_authority import TournamentRankingSnapshotAuthorityStore
from beta_engine.infrastructure.db.tournament_wild_card_authority import TournamentWildCardAuthorityStore
from tests.infrastructure.test_tournament_draw_authority import ranking_snapshot

CASES = {"atp_2025_rotterdam": (32, 4), "atp_2025_stuttgart": (28, 3)}


def stage_saved_draws(repo, run, branch):
    players = tuple(f"P{i:03d}" for i in range(44))
    snapshot = ranking_snapshot(players).model_copy(update={"run_id": run, "branch_id": branch})
    with repo._session_factory.begin() as session:
        session.add(PublishedOfficialRankingModel(
            run_id=run, branch_id=branch, week_ordinal=snapshot.week.ordinal,
            snapshot_fingerprint=snapshot.fingerprint, payload_json=snapshot.model_dump_json(),
        ))
    draws = {}
    for eid, (main, wc) in CASES.items():
        field = players[:main+12]
        owner = {"run_id": run, "branch_id": branch, "event_id": eid}
        with repo._session_factory.begin() as session:
            TournamentRankingSnapshotAuthorityStore(session).adopt(
                **owner, ranking_week=snapshot.week, command_id=eid+"-ranking",
            )
            TournamentEntryFieldStore(session).stage_initial(
                **owner, command_id=eid+"-field",
                capacity=TournamentEntryFieldCapacity.for_main_entrant_count(
                    main_entrant_count=main, qualification_draw_size=16, qualifier_spots=4, wild_card_slots=wc,
                ),
                applications=tuple(TournamentEntryApplication(
                    application_id=eid+"-app-"+pid, **owner, player_id=pid, entry_window="main",
                    decision_slot_ordinal=10, nr_tie_break_token=pid, eligible=True,
                ) for pid in field[:-wc]),
            )
            TournamentWildCardAuthorityStore(session).resolve(
                **owner, command_id=eid+"-wc", original_wild_card_player_ids=field[-wc:],
            )
            TournamentDrawInputAuthorityStore(session).commit(**owner, command_id=eid+"-input", draw_seed=555)
            draws[eid] = TournamentDrawAuthorityStore(session).generate(**owner, command_id=eid+"-draw")
    return draws
