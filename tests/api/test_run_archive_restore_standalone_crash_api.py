"""Hard process exit during real same-match replacement and selective return.

Use both actual Saved storage formats. Each abrupt exit happens after metadata
DELETE, in the live writer transaction, with independently pinned sporting rows.
No Python exception handler, finally block or connection disposal can roll back
the killed writer. The parent inspects raw SQLite before any application reopen.
"""

from __future__ import annotations

import hashlib
import subprocess

import pytest

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_run_archive_restore_standalone_api import standalone_restore_seed
from tests.api.test_run_archive_standalone_history_copy_api import standalone_history_source
from tests.api.test_run_restore_preparation_api import _follow, _stage_viewer
from tests.support.run_archive_standalone_copy import assert_standalone_copy_replay
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.run_restore_replacement import bundle_bytes, command_in_fresh_process
from tests.support.run_restore_standalone import (
    PROFILE, assert_empty_viewer, assert_other_run_unchanged,
    assert_replaced_standalone, assert_returned_standalone, assert_sources_unchanged,
    assert_standalone_identity_union, confirm_arguments, recovery_views,
    return_arguments, reviewed_standalone_target, runtime_rows,
)
from tests.support.sqlite_safety_backup import read_physical_database

# These independent process/replay scenarios run in their own bounded, mandatory
# archive acceptance job and in the Full Test Suite, not twice in Fast CI.
pytestmark = pytest.mark.smoke


def _runtime_digests(snapshot, run_id):
    return {
        table: hashlib.sha256(
            repr((content["columns"], content["rows"])).encode("utf-8"),
        ).hexdigest()
        for table, content in runtime_rows(snapshot, run_id).items()
    }


def _hard_exit_after_delete(target, call, directory):
    before = read_physical_database(target.database)
    sealed = bundle_bytes(target.operation)
    run_id = target.seed["run_id"]
    fault = {
        **call,
        "fault_after_delete": True,
        "fault_run_id": run_id,
        "fault_runtime_digests": _runtime_digests(before, run_id),
    }
    with pytest.raises(subprocess.CalledProcessError) as error:
        command_in_fresh_process(target.database, target.operation, fault, directory)
    # This sentinel is reachable only after the actual live DELETE and the
    # child-side raw seven-table assertions. A timeout or startup failure fails.
    assert error.value.returncode == 73, error.value.stderr
    assert read_physical_database(target.database) == before
    assert bundle_bytes(target.operation) == sealed


def _cold_api(target, directory):
    return ColdApiServer(database_url=f"sqlite:///{target.database}", directory=directory)


def _assert_original_after_reopen(target, directory):
    before = read_physical_database(target.database)
    with _cold_api(target, directory) as cold:
        assert recovery_views(cold, target.seed) == target.seed["views"]
        assert_empty_viewer(cold, target.seed["newer_raw"])
        assert_standalone_copy_replay(
            cold, Archive(target.seed["newer_raw"]), target.seed["replay"],
            branch_id=target.seed["match_branch_id"],
        )
    assert read_physical_database(target.database) == before


def _replace_after_crash(target, call, directory, before):
    _hard_exit_after_delete(target, call, directory)
    _assert_original_after_reopen(target, directory)
    receipt = command_in_fresh_process(target.database, target.operation, call, directory)
    assert receipt["status"] == "restored"
    assert receipt["review"]["profile"] == PROFILE
    assert receipt["before_fingerprint"] == target.preview["target_fingerprint"]
    after = read_physical_database(target.database)
    run_id = target.seed["run_id"]
    assert runtime_rows(after, run_id) == runtime_rows(before, run_id)
    assert_standalone_identity_union(before, after, run_id)
    assert_other_run_unchanged(before, after, target.seed)
    assert command_in_fresh_process(target.database, target.operation, call, directory) == receipt
    assert read_physical_database(target.database) == after
    return receipt


def _change_other_after_reopen(target, directory):
    before = read_physical_database(target.database)
    with _cold_api(target, directory) as cold:
        assert_replaced_standalone(cold, target.seed)
        assert read_physical_database(target.database) == before
        _follow(cold, target.seed["other_run_id"], True)
        _stage_viewer(
            cold, target.seed["other_run_id"], target.seed["other_branch_id"],
            target.seed["other_fork_id"],
        )
    after = read_physical_database(target.database)
    assert after != before
    return after


def test_hard_process_exit_rolls_back_same_match_replace_and_return(
    standalone_restore_seed, tmp_path,
):
    with reviewed_standalone_target(standalone_restore_seed, tmp_path) as target:
        before = read_physical_database(target.database)
        sealed = bundle_bytes(target.operation)
        confirm = {"method": "confirm", "kwargs": confirm_arguments(target)}
    # Close the authoring server first; only the independent subprocess owns
    # the write at the fault boundary.
    replaced = _replace_after_crash(target, confirm, tmp_path, before)
    before_return = _change_other_after_reopen(target, tmp_path)
    return_call = {
        "method": "return_to_backup", "kwargs": return_arguments(target, replaced),
    }
    _hard_exit_after_delete(target, return_call, tmp_path)
    with _cold_api(target, tmp_path) as cold:
        assert_replaced_standalone(cold, target.seed)
    assert read_physical_database(target.database) == before_return
    returned = command_in_fresh_process(target.database, target.operation, return_call, tmp_path)
    assert returned["status"] == "returned"
    assert returned["review"]["profile"] == PROFILE
    assert returned["before_fingerprint"] == replaced["after_fingerprint"]
    after = read_physical_database(target.database)
    assert_returned_standalone(before, after, target)
    assert_other_run_unchanged(before_return, after, target.seed)
    assert_standalone_identity_union(before_return, after, target.seed["run_id"])
    _assert_original_after_reopen(target, tmp_path)
    assert command_in_fresh_process(target.database, target.operation, return_call, tmp_path) == returned
    assert command_in_fresh_process(target.database, target.operation, confirm, tmp_path) == replaced
    assert read_physical_database(target.database) == after
    assert bundle_bytes(target.operation) == sealed
    assert_sources_unchanged(target.seed)
