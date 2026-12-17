"""Small authenticated ranking read from one immutable Saved Tour revision."""

from beta_engine.api.gen2_admin import _consistent_history
from beta_engine.experiment_gen2.ledger import G2ConflictError

MAX_ROWS = 30


def saved_ranking(runtime, target_id):
    """Use actual saved ranking rows, not a reconstruction from current results."""
    def inspect(chain):
        selected = next((item for item in chain if item[0] == target_id), None)
        if selected is None:
            raise G2ConflictError("Ranking target is outside this authenticated lineage")
        revision, root, header = selected
        sporting = header.get("sporting_branch_id", header["branch_id"])
        probe = type(runtime)(runtime.store, runtime.run_id, sporting, pointer=runtime.pointer_id)
        try:
            probe._load_head(semantic=True, head=(revision, root))
            snapshot = probe.signed.rankings[-1]
            names = {p.player_id: p.name for p in probe.world.players}
            rows = [{"rank": row.rank, "player_id": row.player_id, "display_name": names.get(row.player_id),
                     "points": row.points} for row in snapshot.rows[:MAX_ROWS]]
            return {
                "schema_version": "gen2_managed_saved_ranking.v1",
                "run_id": runtime.run_id, "branch_id": runtime.pointer_id, "revision_id": revision, "root": root,
                "ranking_week": snapshot.week.model_dump(mode="json"), "ranking_fingerprint": snapshot.fingerprint,
                "total_rows": len(snapshot.rows), "rows": rows,
            }
        finally:
            probe.close()

    return _consistent_history(runtime, inspect)
