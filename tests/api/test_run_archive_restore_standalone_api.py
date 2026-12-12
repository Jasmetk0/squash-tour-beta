"""Same authentic manual match survives selective Saved replacement and return.

HTTP authors and reads the real state; the production internal command performs
replacement. Existing Admin transport coverage remains separate. Every fault
case clones one closed seed; no fault case simulates another match.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.domain.run_branch_archive import Archive, ArchiveError
from beta_engine.infrastructure.db import run_restore_replacement as metadata_writer
from tests.api.test_run_archive_standalone_history_copy_api import standalone_history_source
from tests.api.test_run_restore_preparation_api import _follow, _inventory, _stage_viewer
from tests.support.run_archive_standalone_copy import assert_standalone_copy_replay
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.run_restore_replacement import (
    bundle_bytes, command_in_fresh_process,
    fixture_allocator, raise_fixture_allocator,
)
from tests.support.run_restore_standalone import (
    PROFILE, RUNTIME_TABLES, assert_empty_viewer, assert_other_run_unchanged,
    assert_replaced_standalone, assert_returned_standalone, assert_sources_unchanged,
    assert_standalone_identity_union,
    confirm_arguments, confirm_target, create_standalone_restore_seed,
    recovery_views, return_arguments, return_preview_arguments, return_target,
    reviewed_standalone_target, runtime_rows,
)
from tests.support.sqlite_safety_backup import read_physical_database

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module")
def standalone_restore_seed(standalone_history_source, tmp_path_factory):
    source = standalone_history_source
    directory = tmp_path_factory.mktemp("same-match-restore-" + source["storage"])
    return create_standalone_restore_seed(source, directory)


def _assert_replacement(target, before, replacement):
    assert replacement["status"] == "restored"
    assert replacement["review"]["profile"] == PROFILE
    assert replacement["before_fingerprint"] == target.preview["target_fingerprint"]
    assert replacement["after_fingerprint"] == _inventory(target.database, target.seed["run_id"]).fingerprint
    assert_replaced_standalone(target.server, target.seed)
    after = read_physical_database(target.database)
    assert runtime_rows(after, target.seed["run_id"]) == runtime_rows(before, target.seed["run_id"])
    assert_other_run_unchanged(before, after, target.seed)
    assert_standalone_identity_union(before, after, target.seed["run_id"])
    assert confirm_target(target) == replacement
    assert read_physical_database(target.database) == after
    return after


def _change_unrelated_run(target):
    seed = target.seed
    _follow(target.server, seed["other_run_id"], False)
    _stage_viewer(target.server, seed["other_run_id"], seed["other_branch_id"], seed["other_fork_id"])
    raise_fixture_allocator(target.database, seed["other_run_id"], 303)


def _read_return_review(target, replacement):
    before = read_physical_database(target.database)
    result = target.service.preview_return(
        target.operation, **return_preview_arguments(target, replacement),
    )
    assert result["can_return"] is True, result
    assert result["blockers"] == []
    assert result["current_target_fingerprint"] == replacement["after_fingerprint"]
    assert result["preview_fingerprint"] == target.preview["preview_fingerprint"]
    assert read_physical_database(target.database) == before


def _cold_return(target, replacement, before, directory):
    unchanged = read_physical_database(target.database)
    call = {"method": "confirm", "kwargs": confirm_arguments(target)}
    assert command_in_fresh_process(target.database, target.operation, call, directory) == replacement
    assert read_physical_database(target.database) == unchanged
    with ColdApiServer(database_url=f"sqlite:///{target.database}", directory=directory) as cold:
        assert_replaced_standalone(cold, target.seed)
    assert read_physical_database(target.database) == unchanged
    call = {"method": "return_to_backup", "kwargs": return_arguments(target, replacement)}
    returned = command_in_fresh_process(target.database, target.operation, call, directory)
    assert returned["status"] == "returned"
    assert returned["review"]["profile"] == PROFILE
    assert returned["before_fingerprint"] == replacement["after_fingerprint"]
    after = read_physical_database(target.database)
    assert_returned_standalone(before, after, target)
    assert_other_run_unchanged(unchanged, after, target.seed)
    assert_standalone_identity_union(unchanged, after, target.seed["run_id"])
    assert returned["after_fingerprint"] == _inventory(target.database, target.seed["run_id"]).fingerprint
    with ColdApiServer(database_url=f"sqlite:///{target.database}", directory=directory) as cold:
        assert recovery_views(cold, target.seed) == target.seed["views"]
        assert_empty_viewer(cold, target.seed["newer_raw"])
        assert_standalone_copy_replay(
            cold, Archive(target.seed["newer_raw"]), target.seed["replay"],
            branch_id=target.seed["match_branch_id"],
        )
    assert command_in_fresh_process(target.database, target.operation, call, directory) == returned
    call = {"method": "confirm", "kwargs": confirm_arguments(target)}
    assert command_in_fresh_process(target.database, target.operation, call, directory) == replacement
    assert read_physical_database(target.database) == after


def test_same_match_replace_and_selective_return_survive_cold_restart(
    standalone_restore_seed, tmp_path,
):
    with reviewed_standalone_target(standalone_restore_seed, tmp_path) as target:
        before = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        _follow(target.server, target.seed["other_run_id"], True)
        replace_before = read_physical_database(target.database)
        replacement = confirm_target(target)
        _assert_replacement(target, replace_before, replacement)
        _change_unrelated_run(target)
        _read_return_review(target, replacement)
        assert bundle_bytes(target.operation) == sealed
    _cold_return(target, replacement, before, tmp_path)
    assert fixture_allocator(target.database, target.seed["other_run_id"]) == 303
    assert bundle_bytes(target.operation) == sealed
    assert_sources_unchanged(target.seed)


@pytest.mark.parametrize("standalone_history_source", ("v1",), indirect=True)
def test_same_match_changed_target_refuses_original_consent_without_writes(
    standalone_restore_seed, tmp_path,
):
    with reviewed_standalone_target(standalone_restore_seed, tmp_path) as target:
        _follow(target.server, target.seed["run_id"], True)
        changed = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        with pytest.raises(ArchiveError) as error:
            confirm_target(target)
        assert error.value.code == "stale_restore_preview"
        assert read_physical_database(target.database) == changed
        assert bundle_bytes(target.operation) == sealed
    assert_sources_unchanged(target.seed)


_MUTATIONS = {
    "missing_slot": ("simulation_slots", None),
    "missing_group": ("simulation_event_groups", None),
    "missing_command": ("authoritative_simulation_commands", None),
    "tampered_slot": ("simulation_slots", "slot_start_fingerprint"),
    "tampered_group": ("simulation_event_groups", "command_fingerprint"),
    "tampered_command": ("authoritative_simulation_commands", "request_fingerprint"),
}


def _damage_one(connection, scope, mutation):
    table, field = _MUTATIONS[mutation]
    if field is None:
        changed = connection.execute(
            f"DELETE FROM {table} WHERE run_id=? AND branch_id=?", scope,
        )
    else:
        changed = connection.execute(
            f"UPDATE {table} SET {field}=? WHERE run_id=? AND branch_id=?", ("0" * 64, *scope),
        )
    assert changed.rowcount == 1


def _extra_command(connection, scope):
    row = connection.execute(
        "SELECT * FROM authoritative_simulation_commands WHERE run_id=? AND branch_id=?", scope,
    ).fetchone()
    assert row is not None
    changed = dict(row)
    changed["command_id"] = "unreviewed-extra-command"
    columns = ",".join(changed)
    marks = ",".join("?" for _ in changed)
    connection.execute(
        f"INSERT INTO authoritative_simulation_commands({columns}) VALUES({marks})", tuple(changed.values()),
    )


def _damage_target(target, mutation):
    scope = target.seed["run_id"], target.seed["match_branch_id"]
    with closing(sqlite3.connect(target.database)) as connection:
        connection.row_factory = sqlite3.Row
        if mutation == "extra_command":
            _extra_command(connection, scope)
        elif mutation == "missing_complete_triple":
            for name in ("missing_command", "missing_group", "missing_slot"):
                _damage_one(connection, scope, name)
        else:
            _damage_one(connection, scope, mutation)
        connection.commit()


@pytest.mark.parametrize("standalone_history_source", ("v1",), indirect=True)
@pytest.mark.parametrize("mutation", (*_MUTATIONS, "extra_command", "missing_complete_triple"))
def test_same_match_review_and_confirm_reject_changed_physical_match_evidence(
    standalone_restore_seed, tmp_path, mutation,
):
    with reviewed_standalone_target(standalone_restore_seed, tmp_path) as target:
        _damage_target(target, mutation)
        changed = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        preview = target.service.preview(
            target.operation, preparation_fingerprint=target.prepared.fingerprint,
            reviewed_at=target.preview["reviewed_at"],
        )
        assert preview["can_replace"] is False
        assert preview["blockers"][0]["code"] == "unsupported_restore_profile", preview
        assert read_physical_database(target.database) == changed
        with pytest.raises(ArchiveError) as error:
            confirm_target(target)
        assert error.value.code == "unsupported_restore_profile"
        assert read_physical_database(target.database) == changed
        assert bundle_bytes(target.operation) == sealed
    assert_sources_unchanged(target.seed)


class InterruptedMetadataDelete(RuntimeError):
    pass


def _assert_transaction_runtime(session, run_id, expected):
    for table in RUNTIME_TABLES:
        cursor = session.connection().exec_driver_sql(
            f"SELECT * FROM {table} WHERE run_id=?", (run_id,),
        )
        actual = {
            "columns": tuple(cursor.keys()),
            "rows": tuple(sorted((tuple(row) for row in cursor), key=repr)),
        }
        assert actual == expected[table]


def _after_actual_delete(original, target, observed):
    expected = runtime_rows(read_physical_database(target.database), target.seed["run_id"])

    def interrupt(session, run_id, check):
        original(session, run_id, check)
        if Path(session.get_bind().url.database).resolve() != target.database.resolve():
            return
        assert session.connection().connection.driver_connection.in_transaction
        for table in ("run_branches", "branch_saved_revisions"):
            assert session.connection().exec_driver_sql(
                f"SELECT COUNT(*) FROM {table} WHERE run_id=?", (run_id,),
            ).scalar_one() == 0
        _assert_transaction_runtime(session, run_id, expected)
        observed.append(run_id)
        raise InterruptedMetadataDelete("Interrupted after actual metadata DELETE")
    return interrupt


def _assert_delete_rolls_back(target, method, arguments, monkeypatch):
    before = read_physical_database(target.database)
    sealed = bundle_bytes(target.operation)
    observed = []
    interrupted = _after_actual_delete(metadata_writer.delete_metadata, target, observed)
    with monkeypatch.context() as guarded:
        guarded.setattr(metadata_writer, "delete_metadata", interrupted)
        with pytest.raises(InterruptedMetadataDelete):
            getattr(target.service, method)(target.operation, **arguments)
    assert observed == [target.seed["run_id"]]
    assert read_physical_database(target.database) == before
    assert bundle_bytes(target.operation) == sealed


@pytest.mark.parametrize("standalone_history_source", ("v1",), indirect=True)
def test_same_match_actual_delete_rolls_back_replace_and_return_then_exact_retry(
    standalone_restore_seed, tmp_path, monkeypatch,
):
    with reviewed_standalone_target(standalone_restore_seed, tmp_path) as target:
        before = read_physical_database(target.database)
        _assert_delete_rolls_back(target, "confirm", confirm_arguments(target), monkeypatch)
        replacement = confirm_target(target)
        _assert_replacement(target, before, replacement)
        _assert_delete_rolls_back(
            target, "return_to_backup", return_arguments(target, replacement), monkeypatch,
        )
        return_before = read_physical_database(target.database)
        returned = return_target(target, replacement)
        assert returned["status"] == "returned"
        after = read_physical_database(target.database)
        assert_returned_standalone(before, after, target)
        assert_standalone_identity_union(return_before, after, target.seed["run_id"])
        assert recovery_views(target.server, target.seed) == target.seed["views"]
        assert return_target(target, replacement) == returned
        assert confirm_target(target) == replacement
        assert read_physical_database(target.database) == after
    assert_sources_unchanged(target.seed)
