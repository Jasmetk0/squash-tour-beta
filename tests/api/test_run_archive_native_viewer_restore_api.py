"""Real native tournament, older Viewer recovery and exact selective return."""

from __future__ import annotations

import pytest

from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.application.run_restore_preparation_service import (
    PrepareRunRestoreRequest, prepare_run_restore,
)
from beta_engine.domain.run_branch_archive import Archive, ArchiveError
from beta_engine.domain.run_restore_command_receipt import NATIVE_VIEWER_PROFILE
from beta_engine.domain.run_restore_native_history import require_native_viewer_prefix
from beta_engine.infrastructure.db.run_restore_native_projection import RETAINED_NATIVE_TABLES
from beta_engine.infrastructure.db.run_restore_reservations import TABLE as RESERVATIONS
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_full_run_archive_api import _full_archive_bytes
from tests.api.test_native_fork_public_continuation import Tour
from tests.api.test_run_archive_native_coverage_api import _author_ranked_native_fork
from tests.api.test_run_restore_preparation_api import _follow, _stage_viewer
from tests.api.test_saved_revision_history_api import ApiServer, _create_run
from tests.support.run_archive_native_coverage import branch_history, stored_replay
from tests.support.run_archive_standalone_history_copy import save_current_viewer
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.run_restore_replacement import bundle_bytes, run_rows
from tests.support.sqlite_safety_backup import get_json, read_physical_database

pytestmark = pytest.mark.smoke


def _retained(snapshot):
    rows = run_rows(snapshot, "run")
    return {name: rows.get(name) for name in RETAINED_NATIVE_TABLES}


def _histories(server, fork):
    return {branch: branch_history(server, "run", branch) for branch in ("branch", fork)}


def _replays(server, fork, matches):
    return {match: stored_replay(server, "run", fork, match) for match in matches}


def _draft(server, branch):
    return get_json(server, f"/run-containers/run/branches/{branch}/working-draft")


def _assert_restored(server, fork, matches, old_histories, replays):
    assert _histories(server, fork) == old_histories
    assert _replays(server, fork, matches) == replays
    assert get_json(server, "/run-containers/run")["viewer_branch_id"] == "branch"
    assert all(_draft(server, branch)["status"] == "clean" for branch in ("branch", fork))
    ranking = Tour(server, fork).view()["state"]["rankings"][-1]["rows"]
    assert sorted(row["points"] for row in ranking) == [30, 30, 60, 100]


def _return_fields(prepared, preview, receipt):
    return {
        "preparation_fingerprint": prepared.fingerprint,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "replacement_command_id": receipt["command_id"],
        "expected_current_fingerprint": receipt["after_fingerprint"],
    }


def _author_viewer_suffix(server, fork):
    raw, _ = _full_archive_bytes(server, "run", fork)
    old = Archive(raw)
    histories = _histories(server, fork)
    save_current_viewer(server, "run", "branch", fork)
    newer_raw, _ = _full_archive_bytes(server, "run", fork)
    newer = Archive(newer_raw)
    suffix = require_native_viewer_prefix(old, newer)
    assert len(suffix) == 1
    assert old.run.viewer_branch_id == "branch" and newer.run.viewer_branch_id == fork
    with pytest.raises(ArchiveError):
        require_native_viewer_prefix(newer, old)
    _stage_viewer(server, "run", "branch", "branch")
    _follow(server, "run", False)
    return raw, histories


def _restore_and_return(server, database, operation, raw, fork, matches, old_histories, replays):
    original_histories = _histories(server, fork)
    original_draft = _draft(server, "branch")
    assert original_draft["status"] == "dirty"
    other, _, _ = _create_run(server, display_name="Independent native recovery witness")
    _follow(server, other, False)
    before = read_physical_database(database)
    prepared = prepare_run_restore(PrepareRunRestoreRequest(raw, "run"), database, operation)
    service = RunRestoreCommandService(server.app.state.runtime.repository)
    preview = service.preview(operation, preparation_fingerprint=prepared.fingerprint,
                              reviewed_at="2026-12-12 16:00:00")
    assert preview["profile"] == NATIVE_VIEWER_PROFILE and preview["can_replace"], preview
    assert read_physical_database(database) == before
    sealed = bundle_bytes(operation)
    common = {"explicit_confirmation": True, "operator_label": "Native restore acceptance",
              "audit_reason": "Restore only the earlier Viewer selection"}
    confirm = {
        **common, "preparation_fingerprint": prepared.fingerprint,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "reviewed_at": preview["reviewed_at"], "command_id": "native-viewer-replace",
    }
    receipt = service.confirm(operation, **confirm)
    assert receipt["status"] == "restored"
    _assert_restored(server, fork, matches, old_histories, replays)
    replaced = read_physical_database(database)
    assert _retained(replaced) == _retained(before)
    assert service.confirm(operation, **confirm) == receipt
    assert read_physical_database(database) == replaced
    _follow(server, other, True)
    changed_other = read_physical_database(database)
    return_fields = _return_fields(prepared, preview, receipt)
    assert service.preview_return(operation, **return_fields)["can_return"]
    returned_call = {**common, **return_fields, "command_id": "native-viewer-return"}
    returned = service.return_to_backup(operation, **returned_call)
    assert returned["status"] == "returned"
    assert _histories(server, fork) == original_histories
    assert _draft(server, "branch") == original_draft
    assert _replays(server, fork, matches) == replays
    after = read_physical_database(database)
    assert run_rows(before, "run", excluded={RESERVATIONS}) == run_rows(after, "run", excluded={RESERVATIONS})
    assert run_rows(changed_other, other, excluded={RESERVATIONS}) == run_rows(after, other, excluded={RESERVATIONS})
    assert service.return_to_backup(operation, **returned_call) == returned
    assert service.confirm(operation, **confirm) == receipt
    assert read_physical_database(database) == after
    assert bundle_bytes(operation) == sealed
    return original_histories, original_draft, after


def test_native_ranked_history_older_viewer_restore_and_return(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    database = tmp_path / "native-restore.db"
    operation = tmp_path / "operation"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        repository, fork, matches = _author_ranked_native_fork(server)
        raw, old_histories = _author_viewer_suffix(server, fork)
        replays = _replays(server, fork, matches)
        histories, draft, after = _restore_and_return(
            server, database, operation, raw, fork, matches, old_histories, replays,
        )
    repository._engine.dispose()
    fresh = tmp_path / "fresh-installation"
    fresh.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{database}", directory=fresh) as cold:
        assert _histories(cold, fork) == histories
        assert _draft(cold, "branch") == draft
        assert _replays(cold, fork, matches) == replays
    assert read_physical_database(database) == after
