"""Read-only inventory of a stock Run before scoped Gen II migration.

A plan is advisory, never permission to publish or to reinterpret a fork.
The real migration independently rechecks its exact clean source and folds
its complete sporting authority. No global Viewer selection is installed.
"""
from contextlib import closing
import json
import sqlite3

from beta_engine.domain.run_revisions import saved_viewer_branch_id
from beta_engine.domain.run_packages import canonical_hash


def _state_schema(content, key):
    value = content.get(key)
    state = value.get("state") if isinstance(value, dict) else None
    return state.get("schema_version") if isinstance(state, dict) else None


def inspect_snapshot(path, run_id):
    """Use actual stock repository verification on a disposable stable copy."""
    from beta_engine.api.deps import build_runtime
    from beta_engine.experiment_gen2.l2 import CP_KEY, TOUR_KEY
    from beta_engine.infrastructure.db.native_fork_runtime_state import KEY, SAVED_SCHEMA

    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        try:
            if not db.execute("SELECT 1 FROM runs WHERE run_id=?", (run_id,)).fetchone():
                raise ValueError("Stock Run was not found")
            drafts = {
                r[0]: r[1:] for r in db.execute(
                    "SELECT branch_id, base_revision_id, status, change_count, draft_version, changes_json "
                    "FROM branch_working_drafts WHERE run_id=?", (run_id,)
                )
            }
        except sqlite3.DatabaseError as exc:
            raise ValueError("Migration plan requires a stock Run database") from exc

    stock = build_runtime(database_url="sqlite:///" + path.as_posix())
    repo = stock.repository
    try:
        run = repo.get_run_container(run_id=run_id)
        branches = repo.list_run_branches(run_id=run_id)
        if run is None or not branches or run.viewer_branch_id not in {b.branch_id for b in branches}:
            raise ValueError("Stock Run has no valid saved Viewer Branch")
        if set(drafts) - {b.branch_id for b in branches}:
            raise ValueError("Stock Run has a draft with no owned Branch")

        entries = []
        for branch in branches:
            bid, head = branch.branch_id, branch.saved_head_revision_id
            blockers = []
            if branch.read_only or branch.status != "active" or run.read_only:
                blockers.append("read_only_or_inactive")
            draft = drafts.get(bid)
            if draft is None:
                blockers.append("missing_working_draft")
            elif (draft[:3] != (head, "clean", 0) or json.loads(draft[4]) != []):
                blockers.append("not_exact_clean_saved_head")
            entry = {
                "branch_id": bid, "saved_head_revision_id": head,
                "is_current_viewer_branch": bid == run.viewer_branch_id,
                "draft_status": draft[1] if draft else None,
                "draft_version": draft[3] if draft else None,
                "revision_branch_id": None, "source_content_hash": None,
                "payload_schema_version": None, "historical_saved_viewer_branch_id": None,
                "checkpoint_schema_version": None, "tour_schema_version": None,
                "migration_format": "unsupported",
            }
            if head is None:
                blockers.append("missing_saved_head")
            else:
                revision = repo.get_branch_saved_revision(revision_id=head)
                if revision is None or revision.run_id != run_id:
                    raise ValueError("Stock Branch has a missing or foreign Saved HEAD")
                entry.update(revision_branch_id=revision.branch_id,
                             source_content_hash=revision.content_hash,
                             payload_schema_version=revision.payload_schema_version)
                if revision.branch_id != bid:
                    blockers.append("shared_head_not_owned_by_selected_branch")
                try:
                    entry["historical_saved_viewer_branch_id"] = saved_viewer_branch_id(revision.payload)
                except ValueError:
                    blockers.append("missing_historical_viewer_binding")
                content = revision.payload.get("content", {})
                entry["checkpoint_schema_version"] = _state_schema(content, CP_KEY)
                entry["tour_schema_version"] = _state_schema(content, TOUR_KEY)
                if revision.payload_schema_version == SAVED_SCHEMA or KEY in content:
                    entry["migration_format"] = "stock_native_fork_overlay"
                    blockers.append("stock_native_fork_adapter_required")
                elif (entry["checkpoint_schema_version"], entry["tour_schema_version"]) == (
                    "calendar_sporting_checkpoint.v13", "calendar_tour_authority.v5"
                ):
                    entry["migration_format"] = "direct_native_v13"
                else:
                    blockers.append("unsupported_saved_sporting_format")
            entry["blockers"] = blockers
            # This is structural eligibility after authenticated repository reads,
            # not a successful Gen II semantic migration or a durable consent.
            entry["selected_branch_migration_candidate"] = not blockers
            entries.append(entry)

        report = {
            "schema_version": "gen2_stock_migration_plan.v1",
            "run_id": run_id,
            "source_current_viewer_branch_id": run.viewer_branch_id,
            "branches": entries,
            "global_viewer_migration_supported": False,
            "full_run_migration_supported": False,
            "full_run_blockers": [
                "run_level_viewer_transaction_not_implemented",
                *(["multiple_stock_branch_migration_not_implemented"] if len(entries) > 1 else []),
                *(["one_or_more_branch_inputs_unsupported"] if any(e["blockers"] for e in entries) else []),
            ],
        }
        report["plan_fingerprint"] = canonical_hash(report)
        return report
    finally:
        stock.repository._engine.dispose()
