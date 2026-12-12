"""Shared copied history remains authoritative across unrelated branch reads."""

from __future__ import annotations

import sqlite3

import pytest

from beta_engine.domain.run_branch_archive import Archive, encode
from beta_engine.domain.run_revisions import ARCHIVE_COPY_SAVED_REVISION_KIND
from tests.api.test_full_run_archive_api import full_preview
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_standalone_copy_integrity import (
    _read_paths, _rehash_live_group,
)
from tests.api.test_run_archive_standalone_history_copy_api import standalone_history_source
from tests.api.test_run_branch_archive_api import archive_root, raw_request
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_archive_metadata_copy_service import _full_export
from tests.support.run_archive_copy_http import CREATED_AT, copy_confirm, copy_preview

pytestmark = [
    pytest.mark.pr_critical,
    pytest.mark.parametrize("standalone_history_source", ("v1",), indirect=True),
]


def _copy_shared_history(server, source):
    raw = source["archives"]["shared_viewer"]
    preview = copy_preview(
        server, raw, command_id="shared-history-integrity", created_at=CREATED_AT,
    )
    assert preview["copy_adapter"] == "standalone_match_archive_copy.v2"
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    copied = Archive(_full_export(
        server, receipt["run_id"], receipt["selected_branch_id"],
    ))
    assert len(copied.branches) == 3
    assert copied.envelope.selected_branch_id != copied.run.viewer_branch_id
    return copied


def _saved_root(server, archive, branch_id):
    return (
        server.base_url + f"/run-containers/{archive.run.run_id}"
        + f"/branches/{branch_id}/saved-revisions"
    )


def _simulation_root(server, archive, branch_id):
    return (
        server.base_url + f"/admin/runs/{archive.run.run_id}"
        + f"/branches/{branch_id}/authoritative-simulation"
    )


def _unrelated_read_pair(archive, changed_owner):
    primary = archive.envelope.selected_branch_id
    viewer = archive.run.viewer_branch_id
    sibling = next(branch.branch_id for branch in archive.branches
                   if branch.branch_id not in {primary, viewer})
    revisions = {
        "match_owner": next(row for row in archive.revisions
                            if row.kind == "authoritative_simulation"),
        "viewer_boundary": next(row for row in archive.revisions
                                if row.kind == ARCHIVE_COPY_SAVED_REVISION_KIND),
        "saved_sibling": next(row for row in archive.revisions if row.branch_id == sibling),
    }
    read_ids = {"match_owner": sibling, "viewer_boundary": primary, "saved_sibling": primary}
    branch = next(row for row in archive.branches if row.branch_id == read_ids[changed_owner])
    revision = revisions[changed_owner]
    assert revision.branch_id != branch.branch_id
    return revision, branch


def _warm_unrelated_saved(server, archive, revision, branch):
    root = _saved_root(server, archive, branch.branch_id)
    status, history = _request("GET", root)
    assert status == 200, history
    assert revision.revision_id not in {
        row["revision_id"] for row in history["saved_revisions"]
    }
    detail = root + "/" + branch.saved_head_revision_id
    for _ in range(2):
        status, body = _request("GET", detail)
        assert status == 200, body
    return detail


def _assert_reads_and_exports_rejected(server, archive, urls, command):
    for url in urls:
        status, body = _request("GET", url)
        assert status == 409, body
    status, body = _request("POST", archive_root(server) + "/export/preview", {
        "run_id": archive.run.run_id,
        "branch_id": archive.envelope.selected_branch_id,
        "mode": "full_run",
    })
    assert status == 409, body
    status, raw = raw_request(archive_root(server) + "/export", encode(command))
    assert status == 409, raw


@pytest.mark.parametrize("changed_owner", ("match_owner", "viewer_boundary", "saved_sibling"))
def test_shared_copy_rechecks_all_origin_owners_during_unrelated_reads(
    tmp_path, standalone_history_source, changed_owner,
):
    target = tmp_path / "changed-history.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        copied = _copy_shared_history(server, standalone_history_source)
        revision, branch = _unrelated_read_pair(copied, changed_owner)
        detail = _warm_unrelated_saved(server, copied, revision, branch)
        replay = _simulation_root(server, copied, copied.envelope.selected_branch_id)
        replay += "/match-replay?group_id=standalone-match-group-1"
        status, body = _request("GET", replay)
        assert status == 200, body
        _, command = full_preview(server, copied.run.run_id, copied.envelope.selected_branch_id)
        # Ordinary Saved content hashing does not protect created_at. The complete
        # sealed origin must still reject this valid scalar on an unrelated owner.
        changed_time = "2099-12-31 23:59:58"
        assert revision.created_at != changed_time
        with sqlite3.connect(target) as connection:
            result = connection.execute(
                "UPDATE branch_saved_revisions SET created_at=? WHERE revision_id=?",
                (changed_time, revision.revision_id),
            )
            assert result.rowcount == 1
        changed = _dump(target)
        _assert_reads_and_exports_rejected(server, copied, (detail, replay), command)
        assert _dump(target) == changed


def test_match_owner_live_proof_is_checked_when_current_viewer_has_empty_history(
    tmp_path, standalone_history_source,
):
    target = tmp_path / "changed-match.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        copied = _copy_shared_history(server, standalone_history_source)
        match_branch = copied.envelope.selected_branch_id
        root = _simulation_root(server, copied, match_branch)
        viewer = _simulation_root(server, copied, copied.run.viewer_branch_id)
        status, state = _request("GET", viewer + "/standalone-match")
        assert status == 200 and state["status"] == "empty", state
        assert state["workspace"] is None
        for path in _read_paths():
            status, body = _request("GET", root + path)
            assert status == 200, body
        with sqlite3.connect(target) as connection:
            connection.row_factory = sqlite3.Row
            _rehash_live_group(connection, (copied.run.run_id, match_branch))
        changed = _dump(target)
        for path in _read_paths():
            status, body = _request("GET", root + path)
            assert status == 409, body
        assert _dump(target) == changed
