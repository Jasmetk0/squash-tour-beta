"""Diagnostic-only source substitution; never a production PR patch.

Run on the pinned A checkout, with a second separately checked-out copy.
Only changes the speculative cold prevalidation scheduling. All ordinary
validators and the final lineage walk remain unmodified. No timeout change.
"""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "src/beta_engine/infrastructure/db/repositories.py"
text = path.read_text()
begin = text.index("            # Every gate below proves each revision's exact stored text canonical.")
end = text.index("\n    def _prevalidate_oldest_first(", begin)
original = text[begin:end]
assert "PROOFS.prove" in original
assert "self._prevalidate_oldest_first(" in original
assert "is_global_slot_row(head_model" in original
replacement = """            # DIAGNOSTIC ONLY: screen actual oldest-first gates without
            # speculative HEAD replay or separate canonical prewarm.
            # The normal lineage walk still follows, unchanged.
            if not is_global_slot_row(head_model, repository=self):
                return
            try:
                from beta_engine.domain.tournaments.calendar_global_slots import global_replay_projection_scope
                from beta_engine.infrastructure.db.calendar_global_slot_origins import cold_lineage_shared_decodes
                with global_replay_projection_scope(_reuse_simulated_matches=True):
                    with cold_lineage_shared_decodes():
                        self._prevalidate_unproven_oldest_first(
                            session, unproven, sporting_component_proofs)
            except (BranchRevisionStateConflictError, KeyError, TypeError, ValueError):
                return  # ordinary walk remains authoritative
"""
path.write_text(text[:begin] + replacement + text[end:])
print("Applied diagnostic-only orchestration substitution")
