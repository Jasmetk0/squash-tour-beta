"""One real manually supplied match keeps its engine truth through copy/restart."""

from __future__ import annotations

import sqlite3

import pytest

from beta_engine.domain.run_branch_archive import Archive
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_copy_api import _install_original
from tests.api.test_run_branch_archive_api import confirm, manual_match, upload_preview
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_archive_copy_planning_service import _target_reads_only
from tests.application.test_run_archive_metadata_copy_service import _full_export, _histories
from tests.support.run_archive_copy_http import CREATED_AT, copy_confirm, copy_preview
from tests.support.run_archive_standalone_copy import (
    STANDALONE_ADAPTER, assert_standalone_copy_archive, assert_standalone_copy_replay,
)
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module", params=("v1", "saved_v2"))
def standalone_source(tmp_path_factory, request):
    directory = tmp_path_factory.mktemp("standalone-copy-" + request.param)
    path, archive_file = directory / "source.db", directory / "source.sqbranch"
    with pytest.MonkeyPatch.context() as environment:
        environment.delenv(ENVIRONMENT_VARIABLE, raising=False)
        if request.param == "saved_v2":
            environment.setenv(ENVIRONMENT_VARIABLE, request.param)
        with ApiServer(database_url=f"sqlite:///{path}") as source:
            run_id, branch_id, played, _ = manual_match(source)
            raw = _full_export(source, run_id, branch_id)
        source.app.state.runtime.repository._engine.dispose()
    if request.param == "saved_v2":
        with sqlite3.connect(path) as connection:
            rows = connection.execute("SELECT payload_json FROM branch_saved_revisions").fetchall()
        assert rows and all(row[0].startswith('{"saved_v2":') for row in rows)
    archive_file.write_bytes(raw)
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    assert not path.exists()
    return raw, played["stored_replay"], archive_file


def _review_standalone_copy(server, raw, target):
    repository = server.app.state.runtime.repository
    with _target_reads_only(repository, target):
        ordinary = upload_preview(server, raw)
        assert not ordinary["can_restore"]
        assert ordinary["same_run_comparison"]["run_id"] == Archive(raw).run.run_id
        preview = copy_preview(server, raw, command_id="standalone-copy", created_at=CREATED_AT)
    assert preview["copy_adapter"] == STANDALONE_ADAPTER
    assert preview["candidate"]["branch_count"] == 1
    assert preview["candidate"]["revision_count"] == 3
    assert preview["can_copy"] is True
    before = _dump(target)
    status, rejected = copy_confirm(server, raw, preview, explicit_confirmation="false")
    assert status == 409, rejected
    assert _dump(target) == before
    return preview


def _copy_standalone_from_http(server, source, target):
    raw, replay, _ = source
    _install_original(server, raw)
    original = Archive(raw)
    preview = _review_standalone_copy(server, raw, target)
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    copied_raw = _full_export(server, receipt["run_id"], receipt["selected_branch_id"])
    copied = assert_standalone_copy_archive(raw, copied_raw)
    assert copied.raw_digest == receipt["archive_digest"]
    assert_standalone_copy_replay(server, copied, replay)
    histories = _histories(server, copied)
    assert _full_export(
        server, original.run.run_id, original.envelope.selected_branch_id,
    ) == raw
    original_url = server.base_url + f"/admin/runs/{original.run.run_id}"
    original_url += f"/branches/{original.run.viewer_branch_id}/authoritative-simulation"
    assert _request("GET", original_url + "/match-replay?group_id=standalone-match-group-1") == (200, replay)
    before_retry = _dump(target)
    assert copy_confirm(server, raw, preview) == (201, receipt)
    assert _dump(target) == before_retry
    return preview, receipt, copied_raw, histories


def _verify_persisted_standalone(server, evidence, replay):
    preview, receipt, copied_raw, histories = evidence
    copied = Archive(copied_raw)
    assert _histories(server, copied) == histories
    assert _full_export(server, receipt["run_id"], receipt["selected_branch_id"]) == copied_raw
    assert_standalone_copy_replay(server, copied, replay)
    status, run = _request("GET", server.base_url + f"/run-containers/{copied.run.run_id}")
    assert status == 200 and run["display_name"] == preview["target_display_name"], run


def test_real_standalone_copy_replays_after_restart_and_independent_cold_import(
    tmp_path, standalone_source,
):
    raw, replay, archive_file = standalone_source
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        evidence = _copy_standalone_from_http(server, standalone_source, target)
    server.app.state.runtime.repository._engine.dispose()
    preview, receipt, copied_raw, _ = evidence
    installation = tmp_path / "fresh-installation"
    installation.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=installation) as reopened:
        before = _dump(target)
        assert copy_confirm(reopened, raw, preview) == (201, receipt)
        assert _dump(target) == before
        _verify_persisted_standalone(reopened, evidence, replay)
        original = Archive(raw)
        assert _full_export(
            reopened, original.run.run_id, original.envelope.selected_branch_id,
        ) == raw
    # A third empty database receives only the exported copy, with no source
    # database, command cache or original Run available to reconstruct replay.
    third = tmp_path / "independent.db"
    with ColdApiServer(database_url=f"sqlite:///{third}", directory=installation) as restored:
        review = upload_preview(restored, copied_raw)
        assert review["can_restore"]
        status, imported = confirm(restored, copied_raw, review, command_id="cold-copy")
        assert status == 201, imported
        _verify_persisted_standalone(restored, evidence, replay)
    with ColdApiServer(database_url=f"sqlite:///{third}", directory=installation) as restarted:
        _verify_persisted_standalone(restarted, evidence, replay)
    assert archive_file.read_bytes() == raw
    assert not archive_file.with_name("source.db").exists()
