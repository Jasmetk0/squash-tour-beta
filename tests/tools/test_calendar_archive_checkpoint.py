"""One real pre-restore safety checkpoint through a whole-Run cold import."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import pytest

from beta_engine.domain.run_branch_archive import Archive, encode
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_full_run_archive_api import create_branch, full_preview, stage_viewer
from tests.api.test_run_branch_archive_api import archive_root, confirm, raw_request, upload_preview
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request
from tests.support.run_branch_archive_http import ColdApiServer


def _dump(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        return tuple(connection.iterdump())


def _restore_initial(server, run, owner, initial):
    fork = create_branch(server, run, owner, initial)
    draft, version = stage_viewer(server, run, owner, fork)
    status, saved = _request("POST", draft + "/save", {"expected_draft_version": version})
    assert status == 201, saved
    previous = saved["saved_revision"]["revision_id"]
    status, result = _request(
        "POST",
        server.base_url + f"/run-containers/{run}/branches/{owner}/saved-revisions/{initial}/restore",
        {
            "expected_head_saved_revision_id": previous,
            "expected_draft_version": saved["working_draft"]["draft_version"],
            "expected_current_viewer_branch_id": fork,
            "explicit_confirmation": True,
        },
    )
    assert status == 201, result
    assert result["viewer_branch_id"] == owner
    assert result["previous_viewer_branch_id"] == fork
    assert result["saved_revision"]["parent_revision_id"] == previous
    checkpoint = result["safety_checkpoint"]
    assert checkpoint["saved_revision_id"] == previous
    assert checkpoint["restore_saved_revision_id"] == result["saved_revision"]["revision_id"]
    return fork, checkpoint["checkpoint_id"]


def _histories(server, run, owner, fork):
    root = server.base_url + f"/run-containers/{run}/branches/"
    paths = (owner + "/saved-revisions", fork + "/saved-revisions",
             owner + "/saved-revision-recovery-activity")
    result = []
    for path in paths:
        status, body = _request("GET", root + path)
        assert status == 200, body
        result.append(body)
    return result


def _download(server, source):
    run, owner, initial = _create_run(server, display_name="Checkpoint roundtrip")
    fork, checkpoint = _restore_initial(server, run, owner, initial)
    histories = _histories(server, run, owner, fork)
    activity = histories[-1]
    assert [c["checkpoint_id"] for c in activity["safety_checkpoints"]] == [checkpoint]
    assert activity["audit_events"][-1]["payload"]["checkpoint_id"] == checkpoint
    before = _dump(source)
    preview, command = full_preview(server, run, owner)
    status, raw = raw_request(archive_root(server) + "/export", encode(command))
    assert status == 200, raw[:2000]
    archive = Archive(raw)
    assert archive.raw_digest == preview["archive_digest"]
    assert [c.checkpoint_id for c in archive.checkpoints] == [checkpoint]
    assert _dump(source) == before
    return raw, (run, owner, fork), histories


@pytest.mark.smoke
def test_full_archive_restores_safety_checkpoint_and_audit(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    target = tmp_path / "checkpoint-target.db"
    download = tmp_path / "checkpoint.sqbranch"
    # The source owns its entire disposable directory, including SQLite WAL and SHM.
    with TemporaryDirectory(dir=tmp_path) as directory:
        source = Path(directory) / "source.db"
        with ApiServer(database_url=f"sqlite:///{source}") as server:
            raw, identities, expected = _download(server, source)
            download.write_bytes(raw)
        server.app.state.runtime.repository._engine.dispose()
    assert not source.parent.exists()
    assert not list(tmp_path.rglob("source.db*"))
    assert not target.exists()
    installation = tmp_path / "installation"
    installation.mkdir()
    url = f"sqlite:///{target}"
    with ColdApiServer(database_url=url, directory=installation) as server:
        raw = download.read_bytes()
        preview = upload_preview(server, raw)
        assert preview["can_restore"], preview
        status, receipt = confirm(server, raw, preview)
        assert status == 201, receipt
        assert _histories(server, *identities) == expected
    with ColdApiServer(database_url=url, directory=installation) as server:
        assert _histories(server, *identities) == expected
        before = _dump(target)
        assert confirm(server, raw, preview) == (201, receipt)
        assert _dump(target) == before
        assert _histories(server, *identities) == expected
