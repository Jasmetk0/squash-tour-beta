"""Real ordinary-Branch history around one saved manually supplied match."""

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_full_run_archive_api import create_branch
from tests.api.test_run_branch_archive_api import manual_match
from tests.api.test_saved_revision_history_api import _request
from tests.application.test_run_archive_metadata_copy_service import _full_export

HISTORY_ADAPTER = "standalone_match_archive_copy.v2"


def save_current_viewer(server, run_id, owner, viewer):
    root = server.base_url + f"/run-containers/{run_id}/branches/{owner}/working-draft"
    status, current = _request("GET", root)
    assert status == 200, current
    status, draft = _request("PUT", root + "/viewer-branch", {
        "viewer_branch_id": viewer, "expected_draft_version": current["draft_version"],
    })
    assert status == 200, draft
    status, saved = _request("POST", root + "/save", {
        "expected_draft_version": draft["draft_version"],
    })
    assert status == 201, saved
    return saved


def extend_standalone_history_sources(server, standalone_v1, replay, shared_branch=None):
    original = Archive(standalone_v1)
    run_id, main = original.run.run_id, original.envelope.selected_branch_id
    initial = next(row.revision_id for row in original.revisions if row.parent_revision_id is None)
    empty = shared_branch
    if empty is None:
        empty = create_branch(server, run_id, main, initial)
    saved = create_branch(server, run_id, main, initial)
    save_current_viewer(server, run_id, saved, saved)
    owned_viewer = _full_export(server, run_id, main)
    save_current_viewer(server, run_id, main, empty)
    shared_viewer = _full_export(server, run_id, main)
    return {
        "archives": {"owned_viewer": owned_viewer, "shared_viewer": shared_viewer},
        "standalone_v1_archive": standalone_v1,
        "replay": replay, "run_id": run_id,
        "match_branch_id": main, "empty_branch_id": empty,
        "saved_branch_id": saved, "initial_revision_id": initial,
    }


def create_standalone_history_sources(server):
    run_id, main, played, _ = manual_match(server)
    return extend_standalone_history_sources(
        server, _full_export(server, run_id, main), played["stored_replay"],
    )
