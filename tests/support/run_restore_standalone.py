"""Real same-Run standalone history, commands and exact physical evidence.

The shared source fixture authors one match per storage format. This helper
imports its older Saved archive and advances only Viewer metadata, so its cold
import receipt does not falsely authorize removing one of its declared revisions.
"""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy import event

from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.application.run_restore_preparation_service import (
    PrepareRunRestoreRequest, prepare_run_restore,
)
from beta_engine.domain.run_branch_archive import Archive, decode
from beta_engine.infrastructure.db.run_restore_reservations import TABLE as RESERVATIONS
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_full_run_archive_api import create_branch
from tests.api.test_run_archive_copy_api import _install_original
from tests.api.test_run_restore_preparation_api import _delete_database, _follow, _stage_viewer
from tests.api.test_saved_revision_history_api import ApiServer, _create_run
from tests.application.test_run_archive_metadata_copy_service import _full_export
from tests.support.run_archive_standalone_copy import assert_standalone_copy_replay
from tests.support.run_archive_standalone_history_copy import save_current_viewer
from tests.support.run_restore_replacement import (
    _physical_identity_keys, _reserved_identity_keys,
    assert_immutable_nodes_retained, assert_only_declared_reservation_schema_added,
    assert_spent_identity_union, command_row, fixture_allocator,
    raise_fixture_allocator, run_rows,
)
from tests.support.sqlite_safety_backup import get_json, read_physical_database

PROFILE = "standalone_same_match_existing_run_restore.v1"
REVIEWED_AT = "2026-12-12 15:00:00"
JOURNAL = "run_branch_archive_receipts"
_SAVED_AUDIT_FIELDS = {
    "base_saved_revision_id", "draft_id", "previous_viewer_branch_id",
    "saved_draft_version", "viewer_branch_id",
}
RUNTIME_TABLES = (
    "initial_world_states", "player_lifecycle_week_states",
    "player_health_week_states", "player_sporting_week_states",
    "simulation_slots", "simulation_event_groups", "authoritative_simulation_commands",
)
_RUNTIME_WRITE = re.compile(
    r"^(?:INSERT INTO|UPDATE|DELETE FROM)\s+(?:MAIN\.)?("
    + "|".join(name.upper() for name in RUNTIME_TABLES) + r")\b"
)


@dataclass(frozen=True)
class StandaloneRestoreTarget:
    seed: dict
    server: object
    database: Path
    operation: Path
    prepared: object
    preview: dict
    service: RunRestoreCommandService


def recovery_views(server, seed):
    run_id = seed["run_id"]
    branches = (seed["match_branch_id"], seed["empty_branch_id"], seed["saved_branch_id"])
    paths = [
        f"/run-containers/{run_id}",
        f"/run-containers/{run_id}/branches/{seed['match_branch_id']}/working-draft",
        f"/admin/runs/{run_id}/follows",
    ]
    paths.extend(f"/run-containers/{run_id}/branches/{branch}/saved-revisions" for branch in branches)
    return {path: get_json(server, path) for path in paths}


def runtime_rows(snapshot, run_id):
    owned = run_rows(snapshot, run_id)
    return {
        name: owned.get(name, {"columns": snapshot["tables"][name]["columns"], "rows": ()})
        for name in RUNTIME_TABLES
    }


def _author_target(server, source):
    raw = source["archives"]["owned_viewer"]
    _install_original(server, raw)
    run_id, branch = source["run_id"], source["match_branch_id"]
    save_current_viewer(server, run_id, branch, source["empty_branch_id"])
    newer_raw = _full_export(server, run_id, branch)
    older, newer = Archive(raw), Archive(newer_raw)
    assert len(older.revisions) == 3 and len(newer.revisions) == 4
    assert {row.branch_id for row in older.branches} == {row.branch_id for row in newer.branches}
    assert newer.run.viewer_branch_id == source["empty_branch_id"]
    assert older.run.viewer_branch_id == source["saved_branch_id"]
    _stage_viewer(server, run_id, branch, source["saved_branch_id"])
    _follow(server, run_id, False)
    other, other_branch, initial = _create_run(server, display_name="Independent recovery Run")
    other_fork = create_branch(server, other, other_branch, initial)
    _follow(server, other, False)
    return {
        **source, "raw": raw, "newer_raw": newer_raw,
        "other_run_id": other, "other_branch_id": other_branch, "other_fork_id": other_fork,
    }


def _assert_saved_storage(snapshot, seed):
    owned = run_rows(snapshot, seed["run_id"])
    saved = owned["branch_saved_revisions"]
    payload = saved["columns"].index("payload_json")
    compact = seed["storage"] == "saved_v2"
    assert bool(owned.get("run_saved_storage_formats")) is compact
    assert all(row[payload].startswith('{"saved_v2":') is compact for row in saved["rows"])


def create_standalone_restore_seed(source, directory):
    database = directory / "authored-target.db"
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(ENVIRONMENT_VARIABLE, source["storage"])
        server = ApiServer(database_url=f"sqlite:///{database}")
        try:
            with server:
                seed = _author_target(server, source)
                seed["views"] = recovery_views(server, seed)
                assert_standalone_copy_replay(
                    server, Archive(seed["newer_raw"]), seed["replay"],
                    branch_id=seed["match_branch_id"],
                )
        finally:
            server.app.state.runtime.repository._engine.dispose()
    raise_fixture_allocator(database, seed["run_id"], 101)
    raise_fixture_allocator(database, seed["other_run_id"], 202)
    physical = read_physical_database(database)
    _assert_saved_storage(physical, seed)
    assert _historical_draft_keys(physical, seed["run_id"]) - _physical_identity_keys(
        physical, seed["run_id"],
    )
    runtime = runtime_rows(physical, seed["run_id"])
    assert all(table["rows"] for table in runtime.values())
    seed.update(database_bytes=database.read_bytes(), physical=physical, seed_path=database)
    _delete_database(database)
    assert not seed["source_path"].exists()
    return seed


@contextmanager
def reviewed_standalone_target(seed, directory):
    database, operation = directory / "target.db", directory / "operation"
    database.write_bytes(seed["database_bytes"])
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(ENVIRONMENT_VARIABLE, seed["storage"])
        server = ApiServer(database_url=f"sqlite:///{database}")
        try:
            with server:
                before = read_physical_database(database)
                prepared = prepare_run_restore(
                    PrepareRunRestoreRequest(seed["raw"], seed["run_id"]), database, operation,
                )
                service = RunRestoreCommandService(server.app.state.runtime.repository)
                preview = service.preview(
                    operation, preparation_fingerprint=prepared.fingerprint, reviewed_at=REVIEWED_AT,
                )
                assert preview["profile"] == PROFILE
                assert preview["can_replace"] is True, preview
                assert preview["blockers"] == []
                assert preview["target_fingerprint"] == prepared.to_dict()["target_inventory_fingerprint"]
                assert read_physical_database(database) == before
                assert read_physical_database(operation / "backup" / "engine.db") == before
                yield StandaloneRestoreTarget(seed, server, database, operation, prepared, preview, service)
        finally:
            server.app.state.runtime.repository._engine.dispose()


def confirm_arguments(target):
    return {
        "preparation_fingerprint": target.prepared.fingerprint,
        "expected_preview_fingerprint": target.preview["preview_fingerprint"],
        "reviewed_at": target.preview["reviewed_at"],
        "command_id": "replace-same-standalone-match",
        "explicit_confirmation": True,
        "operator_label": "Standalone recovery acceptance",
        "audit_reason": "Replace only Saved and Viewer history around the identical match",
    }


def return_preview_arguments(target, replacement):
    return {
        "preparation_fingerprint": target.prepared.fingerprint,
        "expected_preview_fingerprint": target.preview["preview_fingerprint"],
        "replacement_command_id": replacement["command_id"],
        "expected_current_fingerprint": replacement["after_fingerprint"],
    }


def return_arguments(target, replacement):
    return {
        **return_preview_arguments(target, replacement),
        "command_id": "return-same-standalone-backup",
        "explicit_confirmation": True,
        "operator_label": "Standalone recovery acceptance",
        "audit_reason": "Return the original dirty Draft and Viewer history",
    }


@contextmanager
def no_runtime_writes(repository):
    writes = []

    def observe(*arguments):
        statement = arguments[2]
        normalized = statement.upper().replace('"', "").strip()
        if _RUNTIME_WRITE.match(normalized):
            writes.append(statement)

    event.listen(repository._engine, "before_cursor_execute", observe)
    try:
        yield
    finally:
        event.remove(repository._engine, "before_cursor_execute", observe)
        assert writes == []


def confirm_target(target):
    with no_runtime_writes(target.server.app.state.runtime.repository):
        return target.service.confirm(target.operation, **confirm_arguments(target))


def return_target(target, replacement):
    with no_runtime_writes(target.server.app.state.runtime.repository):
        return target.service.return_to_backup(target.operation, **return_arguments(target, replacement))


def assert_empty_viewer(server, raw):
    archive = Archive(raw)
    branch = next(row for row in archive.branches if row.branch_id == archive.run.viewer_branch_id)
    head = next(row for row in archive.revisions if row.revision_id == branch.saved_head_revision_id)
    assert "simulation_slot_match_state" not in decode(head.payload_json)["content"]
    run = get_json(server, f"/run-containers/{archive.run.run_id}")
    assert run["viewer_branch_id"] == branch.branch_id
    assert branch.branch_id != archive.envelope.selected_branch_id


def assert_replaced_standalone(server, seed):
    installed = Archive(_full_export(server, seed["run_id"], seed["match_branch_id"]))
    incoming = Archive(seed["raw"])
    assert installed.run == incoming.run
    assert installed.branches == incoming.branches
    assert installed.revisions == incoming.revisions
    assert installed.audits == incoming.audits
    assert installed.allocator >= incoming.allocator
    draft = get_json(
        server, f"/run-containers/{seed['run_id']}/branches/{seed['match_branch_id']}/working-draft",
    )
    assert draft["status"] == "clean"
    assert draft["base_saved_revision_id"] == incoming.envelope.selected_head_revision_id
    assert_empty_viewer(server, seed["raw"])
    assert_standalone_copy_replay(
        server, installed, seed["replay"], branch_id=seed["match_branch_id"],
    )


def _historical_draft_keys(snapshot, run_id):
    content = snapshot["tables"]["branch_revision_audit_events"]
    keys = set()
    for values in content["rows"]:
        row = dict(zip(content["columns"], values, strict=True))
        if row["run_id"] != run_id:
            continue
        assert row["event_kind"] == "saved_revision_created"
        payload = json.loads(row["payload_json"])
        assert isinstance(payload, dict)
        assert set(payload) == _SAVED_AUDIT_FIELDS
        draft_id = payload["draft_id"]
        assert type(draft_id) is str
        assert draft_id.strip()
        keys.add(("branch_working_drafts", draft_id, run_id))
    return keys


def assert_standalone_identity_union(before, after, run_id):
    """Include the original Draft identities retained only by this Run's audits."""
    expected = _reserved_identity_keys(before, run_id)
    expected |= _physical_identity_keys(before, run_id)
    expected |= _physical_identity_keys(after, run_id)
    expected |= _historical_draft_keys(before, run_id)
    expected |= _historical_draft_keys(after, run_id)
    actual = _reserved_identity_keys(after, run_id)
    assert actual == expected, {
        "missing": sorted(expected - actual),
        "unexpected": sorted(actual - expected),
    }
    return expected


def assert_other_run_unchanged(before, after, seed):
    run_id = seed["other_run_id"]
    assert run_rows(before, run_id, excluded={RESERVATIONS}) == run_rows(
        after, run_id, excluded={RESERVATIONS},
    )
    assert_spent_identity_union(before, after, run_id)
    assert command_row(before, JOURNAL, "original-import") == command_row(
        after, JOURNAL, "original-import",
    )


def assert_returned_standalone(before, after, target):
    run_id = target.seed["run_id"]
    excluded = {RESERVATIONS, "saved_revision_nodes", "run_package_identity_allocators"}
    assert run_rows(before, run_id, excluded=excluded) == run_rows(after, run_id, excluded=excluded)
    assert runtime_rows(before, run_id) == runtime_rows(after, run_id)
    assert_only_declared_reservation_schema_added(before, after)
    assert before["pragmas"] == after["pragmas"]
    assert_immutable_nodes_retained(before, after, run_id)
    assert fixture_allocator(target.database, run_id) >= 101


def assert_sources_unchanged(seed):
    for variant, path in seed["archive_files"].items():
        assert path.read_bytes() == seed["archives"][variant]
    assert not seed["source_path"].exists()
    assert not seed["seed_path"].exists()
