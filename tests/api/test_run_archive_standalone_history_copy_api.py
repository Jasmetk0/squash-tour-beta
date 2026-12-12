"""Real full-Run copy v2 with ordinary shared roots and later Viewer Saves."""

from __future__ import annotations

import sqlite3

import pytest

from beta_engine.domain.run_branch_archive import Archive, decode
from beta_engine.domain.run_revisions import VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_copy_api import _install_original
from tests.api.test_run_branch_archive_api import confirm, upload_preview
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_archive_copy_planning_service import _target_reads_only
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories
from tests.support.run_archive_copy_http import CREATED_AT, copy_confirm, copy_preview
from tests.support.run_archive_standalone_copy import assert_standalone_copy_replay
from tests.support.run_archive_standalone_history_assertions import assert_standalone_history_copy_archive
from tests.support.run_archive_standalone_history_copy import HISTORY_ADAPTER, create_standalone_history_sources
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical


def _assert_source_history(source):
    owned = Archive(source["archives"]["owned_viewer"])
    shared = Archive(source["archives"]["shared_viewer"])
    assert len(owned.revisions) == 3 and len(shared.revisions) == 4
    assert owned.run.viewer_branch_id == source["saved_branch_id"]
    assert shared.run.viewer_branch_id == source["empty_branch_id"]
    branches = {row.branch_id: row for row in shared.branches}
    assert branches[source["empty_branch_id"]].saved_head_revision_id == source["initial_revision_id"]
    saved = next(row for row in shared.revisions if (
        row.branch_id == source["match_branch_id"]
        and row.kind == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND
    ))
    assert shared.run.activation_revision_id == saved.revision_id
    assert decode(saved.payload_json)["content"]["simulation_slot_match_state"]["groups"]
    summary = decode(saved.change_summary_json)["changes"][0]
    audit = next(row for row in shared.audits if row.saved_revision_id == saved.revision_id)
    assert summary["previous_viewer_branch_id"] == source["match_branch_id"]
    assert decode(audit.payload_json)["previous_viewer_branch_id"] == source["saved_branch_id"]


@pytest.fixture(scope="module", params=("v1", "saved_v2"))
def standalone_history_source(tmp_path_factory, request):
    directory = tmp_path_factory.mktemp("standalone-history-copy-" + request.param)
    path = directory / "source.db"
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(ENVIRONMENT_VARIABLE, request.param)
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            source = create_standalone_history_sources(server)
        server.app.state.runtime.repository._engine.dispose()
    _assert_source_history(source)
    if request.param == "saved_v2":
        with sqlite3.connect(path) as connection:
            rows = connection.execute("SELECT payload_json FROM branch_saved_revisions").fetchall()
        assert rows and all(row[0].startswith('{"saved_v2":') for row in rows)
    files = {}
    for variant, raw in source["archives"].items():
        files[variant] = directory / (variant + ".sqbranch")
        files[variant].write_bytes(raw)
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    assert not path.exists()
    return {**source, "archive_files": files, "source_path": path, "storage": request.param}


def _review_history_copy(server, raw, target, variant):
    with _target_reads_only(server.app.state.runtime.repository, target):
        ordinary = upload_preview(server, raw)
        assert not ordinary["can_restore"]
        assert ordinary["same_run_comparison"]["run_id"] == Archive(raw).run.run_id
        preview = copy_preview(
            server, raw, command_id="history-copy-" + variant, created_at=CREATED_AT,
        )
    assert preview["copy_adapter"] == HISTORY_ADAPTER
    assert preview["candidate"]["branch_count"] == 3
    assert preview["can_copy"] is True
    assert preview["candidate"]["selected_branch_id"] != preview["candidate"]["viewer_branch_id"]
    assert preview["candidate"]["saved_head_revision_id"] != preview["candidate"]["boundary_revision_id"]
    before = _dump(target)
    status, rejected = copy_confirm(server, raw, preview, explicit_confirmation="false")
    assert status == 409, rejected
    assert _dump(target) == before
    return preview


def _copy_one_history(server, source, target, variant):
    raw = source["archives"][variant]
    preview = _review_history_copy(server, raw, target, variant)
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    copied_raw = _full_export(server, receipt["run_id"], receipt["selected_branch_id"])
    copied = assert_standalone_history_copy_archive(raw, copied_raw, preview)
    assert copied.raw_digest == receipt["archive_digest"]
    assert receipt["saved_head_revision_id"] == copied.envelope.selected_head_revision_id
    assert_standalone_copy_replay(
        server, copied, source["replay"], branch_id=copied.envelope.selected_branch_id,
    )
    before = _dump(target)
    assert copy_confirm(server, raw, preview) == (201, receipt)
    assert _dump(target) == before
    return {
        "preview": preview, "receipt": receipt, "raw": copied_raw,
        "histories": _histories(server, copied),
    }


def _verify_history_copies(server, source, copies):
    for evidence in copies.values():
        copied = Archive(evidence["raw"])
        assert _histories(server, copied) == evidence["histories"]
        assert _full_export(
            server, copied.run.run_id, copied.envelope.selected_branch_id,
        ) == evidence["raw"]
        assert_standalone_copy_replay(
            server, copied, source["replay"], branch_id=copied.envelope.selected_branch_id,
        )
        status, run = _request("GET", server.base_url + f"/run-containers/{copied.run.run_id}")
        assert status == 200, run
        assert run["display_name"] == evidence["preview"]["target_display_name"]
        assert run["viewer_branch_id"] == copied.run.viewer_branch_id


def _cold_import_copies(server, copies):
    for variant, evidence in copies.items():
        review = upload_preview(server, evidence["raw"])
        assert review["can_restore"]
        status, receipt = confirm(
            server, evidence["raw"], review, command_id="cold-history-" + variant,
        )
        assert status == 201, receipt


def test_full_shared_history_copy_preserves_both_states_and_cold_replay(
    tmp_path, standalone_history_source,
):
    source = standalone_history_source
    original = source["archives"]["shared_viewer"]
    target = tmp_path / "target.db"
    copies = {}
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        _install_original(server, original)
        for variant in ("owned_viewer", "shared_viewer"):
            copies[variant] = _copy_one_history(server, source, target, variant)
            assert _full_export(server, source["run_id"], source["match_branch_id"]) == original
    server.app.state.runtime.repository._engine.dispose()
    installation = tmp_path / "fresh-installation"
    installation.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=installation) as reopened:
        before = _dump(target)
        for variant, evidence in copies.items():
            assert copy_confirm(
                reopened, source["archives"][variant], evidence["preview"],
            ) == (201, evidence["receipt"])
        _verify_history_copies(reopened, source, copies)
        assert _full_export(reopened, source["run_id"], source["match_branch_id"]) == original
        assert _dump(target) == before
    third = tmp_path / "independent.db"
    with ColdApiServer(database_url=f"sqlite:///{third}", directory=installation) as restored:
        _cold_import_copies(restored, copies)
        _verify_history_copies(restored, source, copies)
        assert _request("GET", restored.base_url + f"/run-containers/{source['run_id']}")[0] == 404
    with ColdApiServer(database_url=f"sqlite:///{third}", directory=installation) as restarted:
        _verify_history_copies(restarted, source, copies)
    for variant, archive_file in source["archive_files"].items():
        assert archive_file.read_bytes() == source["archives"][variant]
    assert not source["source_path"].exists()
