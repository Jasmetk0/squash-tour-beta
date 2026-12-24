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

INCOMPATIBLE_CALENDAR = "incompatible_saved_calendar_events"


def _state_schema(content, key):
    value = content.get(key)
    state = value.get("state") if isinstance(value, dict) else None
    return state.get("schema_version") if isinstance(state, dict) else None


def saved_calendar_blockers(payload, *, run_id, branch_id):
    """List owned Calendar events outside the Run clock; never repair or drop them."""
    from beta_engine.domain.calendar.calendar_import_compatibility import saved_calendar_incompatibilities
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.saved_run_package_component import load_saved_run_package_state

    state = load_saved_run_package_state(payload, run_id=run_id, branch_id=branch_id)
    if state is None:
        return {}
    # A Saved root without explicit metadata keeps its original legacy W61 clock.
    metadata = payload["run"].get("run_calendar")
    clock = RunCalendar.from_metadata(metadata) if metadata is not None else RunCalendar.legacy_fax()
    return {label: list(reasons) for label, reasons in saved_calendar_incompatibilities(state, clock).items()}


def _fork_dependencies(revision, records, rows, manifests, visiting):
    """Describe the real stock overlay's immutable input closure, not an L5 conversion."""
    from beta_engine.infrastructure.db.native_fork_runtime_state import SAVED_SCHEMA, load_runtime

    rid = revision.revision_id
    if rid in manifests:
        return manifests[rid]
    if rid in visiting:
        raise ValueError("Cycle in native fork migration source dependencies")
    visiting.add(rid)
    runtime = load_runtime(revision.payload)
    if (runtime.run_id, runtime.branch_id) != (revision.run_id, revision.branch_id):
        raise ValueError("Native fork migration dependency has a foreign owner")
    binding = runtime.baseline.source_binding
    required = {}

    def add(rid, owner, expected_hash=None):
        row = rows.get(rid)
        if row is None or row["branch_id"] != owner or (
                expected_hash is not None and row["content_hash"] != expected_hash):
            raise ValueError("Native fork migration dependency differs from its actual Saved row")
        required[rid] = row
        return row

    source = binding.source
    add(source.revision_id, source.branch_id, source.content_hash)
    original = records(source.revision_id)
    if (original.run_id, original.branch_id, original.content_hash) != (
            revision.run_id, source.branch_id, source.content_hash):
        raise ValueError("Native fork historical source is not authenticated")
    # Explicitly compare each COMPLETE component to the verified original
    # Saved row; never substitute the source Branch's newer current HEAD.
    for component in binding.components:
        value = original.payload["content"].get(component.key)
        if value is None or canonical_hash(value) != component.content_hash:
            raise ValueError("Native fork migration source component differs")
    if original.payload_schema_version == SAVED_SCHEMA:
        _, inherited = _fork_dependencies(original, records, rows, manifests, visiting)
        required.update(inherited)
    for item in binding.historical_sources:
        add(item.revision_id, item.branch_id, item.content_hash)
    root = add(runtime.root_saved_revision_id, revision.branch_id)
    if (root["kind"], root["payload_schema_version"]) != ("branch_fork_materialized", SAVED_SCHEMA):
        raise ValueError("Native fork migration root is not its actual installation")
    journal = []
    for event in runtime.journal:
        past = event.request["command"]["expected_saved_head"]
        add(past, revision.branch_id)
        journal.append(past)

    # The stock repository has already validated the aggregate, actual source
    # and root/journal lineage, including any inherited source dependencies.
    # This inventory records exact required inputs; it does not re-execute
    # the journal or expose an installable/operable Gen II fork.
    manifest = {
        "revision_id": rid, "branch_id": revision.branch_id,
        "source_binding": binding.model_dump(mode="json"),
        "source_binding_fingerprint": binding.fingerprint,
        "baseline_fingerprint": runtime.baseline.fingerprint,
        "runtime_fingerprint": runtime.fingerprint,
        "root_saved_revision_id": runtime.root_saved_revision_id,
        "root_content_hash": root["content_hash"],
        "checkpoint_fingerprint": runtime.checkpoint_fingerprint,
        "tour_fingerprint": runtime.tour.fingerprint,
        "lifecycle_fingerprint": runtime.lifecycle.fingerprint,
        "health_fingerprint": runtime.health.fingerprint,
        "inherited_transition_count": runtime.tour.inherited_transition_count,
        "journal_command_count": len(journal),
        "journal_saved_heads": journal,
        "required_saved_revision_ids": sorted(required),
    }
    manifests[rid] = (manifest, required)
    visiting.remove(rid)
    return manifest, required


def inspect_snapshot(path, run_id, *, capture=None, capture_native_restore_branch=None):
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
            # Metadata only, never load every historical payload merely to
            # build the plan. Actual fork aggregate validation resolves its
            # historical rows using the stock repository.
            rows = {r[0]: {"revision_id": r[0], "branch_id": r[1], "content_hash": r[2],
                           "kind": r[3], "payload_schema_version": r[4], "sequence": r[5]}
                    for r in db.execute(
                        "SELECT revision_id, branch_id, content_hash, kind, payload_schema_version, sequence "
                        "FROM branch_saved_revisions WHERE run_id=?", (run_id,))}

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

        verified, dependencies, manifests = {}, {}, {}

        def records(rid):
            if rid not in verified:
                value = repo.get_branch_saved_revision(revision_id=rid)
                if value is None or value.run_id != run_id:
                    raise ValueError("Stock Branch has a missing or foreign Saved HEAD")
                verified[rid] = value
            return verified[rid]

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
                revision = records(head)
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
                calendar_owner = revision
                entry["checkpoint_schema_version"] = _state_schema(content, CP_KEY)
                entry["tour_schema_version"] = _state_schema(content, TOUR_KEY)
                if revision.payload_schema_version == SAVED_SCHEMA or KEY in content:
                    entry["migration_format"] = "stock_native_fork_overlay"
                    blockers.append("stock_native_fork_adapter_required")
                    manifest, required = _fork_dependencies(revision, records, rows, manifests, set())
                    entry["stock_native_fork_dependencies"] = manifest
                    dependencies.update(required)
                    # An overlay keeps its Packages in the bound stock source;
                    # a nested fork reaches it through its parent overlays.
                    while calendar_owner.revision_id in manifests:
                        binding = manifests[calendar_owner.revision_id][0]["source_binding"]
                        calendar_owner = records(binding["source"]["revision_id"])
                elif (entry["checkpoint_schema_version"], entry["tour_schema_version"]) == (
                    "calendar_sporting_checkpoint.v13", "calendar_tour_authority.v5"
                ):
                    entry["migration_format"] = "direct_native_v13"
                else:
                    blockers.append("unsupported_saved_sporting_format")
                incompatible = saved_calendar_blockers(
                    calendar_owner.payload, run_id=run_id, branch_id=calendar_owner.branch_id)
                if incompatible:
                    # Present only for an affected Branch, so every clean plan
                    # keeps its exact existing shape and fingerprint.
                    entry["incompatible_calendar_events"] = incompatible
                    blockers.append(INCOMPATIBLE_CALENDAR)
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
            "native_fork_required_saved_rows": [dependencies[rid] for rid in sorted(dependencies)],
            "native_fork_dependency_manifests": [manifests[rid][0] for rid in sorted(manifests)],
            "global_viewer_migration_supported": False,
            "full_run_migration_supported": False,
            "full_run_blockers": [
                "run_level_viewer_transaction_not_implemented",
                *(["multiple_stock_branch_migration_not_implemented"] if len(entries) > 1 else []),
                *(["one_or_more_branch_inputs_unsupported"] if any(e["blockers"] for e in entries) else []),
            ],
        }
        if capture_native_restore_branch is not None:
            from sqlalchemy import select, text
            from beta_engine.infrastructure.db.models import BranchWorkingDraftModel
            from beta_engine.infrastructure.db.full_simulation_command_scope import pending_native_task_parents

            selected = capture_native_restore_branch
            actual_viewer = next(b for b in branches if b.branch_id == run.viewer_branch_id)
            if run.read_only or actual_viewer.read_only or actual_viewer.status != "active":
                raise ValueError("Restore staging requires an active writable Saved Viewer Branch")
            with repo._session_factory() as session:
                session.execute(text("BEGIN"))
                actual = session.scalar(select(BranchWorkingDraftModel).where(
                    BranchWorkingDraftModel.run_id == run_id,
                    BranchWorkingDraftModel.branch_id == selected))
                previous = drafts.get(selected)
                if (actual is None or previous is None or not actual.draft_id
                        or (actual.base_revision_id, actual.status, actual.change_count,
                            actual.draft_version) != previous[:4]):
                    raise ValueError("Restore staging requires the actual clean stock draft identity")
                if pending_native_task_parents(session, run_id=run_id, branch_id=selected):
                    raise ValueError("Stop the pending native Full Simulation before Restore staging")
                report["native_restore_scope"] = {
                    "draft_id": actual.draft_id, "viewer_branch_id": run.viewer_branch_id,
                    "viewer_writable": True, "native_task_parents_absent": True,
                }
        report["plan_fingerprint"] = canonical_hash(report)
        # Internal-only capture while authenticated records and the disposable
        # repository are live. Normal plan callers still receive just the report.
        return report if capture is None else capture(report, records)
    finally:
        stock.repository._engine.dispose()
