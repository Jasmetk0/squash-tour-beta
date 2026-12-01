"""Diagnostic-only source substitution; never a production PR patch.

Run on the pinned A checkout, with a second separately checked-out copy.
Only changes the speculative cold prevalidation scheduling. All ordinary
validators and the final lineage walk remain unmodified. No timeout change.
"""
from pathlib import Path
import sys
import os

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
text = text[:begin] + replacement + text[end:]
if os.environ.get("COLD_ORDER_SCREEN_VARIANT") == "bounded-parent":
    # Separate diagnostic hypothesis: a materialized parent record is needed
    # only while verifying its child. Remove the completed full-record memo
    # entries after each ordinary ancestor validator has returned. This is
    # conservative eviction, not proof creation. The metadata-only proof and
    # all original integrity checks remain; later full consumers revalidate.
    start = text.index("    def _prevalidate_unproven_oldest_first(")
    stop = text.index("\n    def _validated_branch_revision_lineage_in_session(", start)
    segment = text[start:stop]
    marker = "            # Its metadata proof is complete;"
    assert segment.count(marker) == 1
    segment = segment.replace(marker, """            # DIAGNOSTIC ONLY: count and drop complete materialized records
            # from this snapshot's memo after the validator returns.
            from beta_engine.infrastructure.db.native_fork_runtime_state import snapshot_proofs
            memo = snapshot_proofs(session)
            full_keys = [
                key for key in memo
                if type(key) is tuple and len(key) == 3
                and key[0] == id(session) and key[2] is True
                and isinstance(memo[key], BranchSavedRevisionRecord)
                and memo[key].payload
            ]
            if full_keys:
                print("COLD_FULL_PARENT_EVICT", model.sequence, len(full_keys), flush=True)
            for key in full_keys:
                del memo[key]
""" + marker)
    text = text[:start] + segment + text[stop:]
path.write_text(text)
print("Applied diagnostic-only orchestration substitution")
