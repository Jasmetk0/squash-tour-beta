"""Confirmed archive copies through the real HTTP API and independent SQLite."""

from __future__ import annotations

import json

import pytest

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import (
    confirm, export, manual_match, upload_preview,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_archive_copy_planning_service import (
    _full_metadata_archive, _save_viewer, _target_reads_only,
)
from tests.application.test_run_archive_metadata_copy_service import (
    _full_export, _histories,
)
from tests.support.run_archive_copy_http import (
    CREATED_AT, copy_confirm, copy_preview, copy_request,
)
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module")
def metadata_archives(tmp_path_factory):
    directory = tmp_path_factory.mktemp("copy-api-sources")
    archives = {}
    with pytest.MonkeyPatch.context() as environment:
        for storage in ("v1", "saved_v2"):
            source = directory / (storage + ".db")
            archives[storage] = _full_metadata_archive(source, storage, environment)
            source.unlink()
    return archives


def _create_named_run(server, name):
    status, result = _request(
        "POST", server.base_url + "/run-containers", {"display_name": name},
    )
    assert status == 201, result
    return result


def _review_arguments(preview):
    return {
        "command_id": preview["command_id"],
        "target_display_name": preview["target_display_name"],
        "created_at": preview["created_at"],
    }


def _assert_review_binding(server, raw, preview, target):
    before = _dump(target)
    invalid_requests = (
        (raw, {"explicit_confirmation": "false"}),
        (raw, {"operator_label": " "}),
        (raw, {"audit_reason": ""}),
        (raw, {"target_display_name": "A different copy name"}),
        (raw, {"created_at": "2026-12-11 12:00:01"}),
        (raw, {"expected_preview_fingerprint": "0" * 64}),
        (raw, {"expected_source_archive_digest": "0" * 64}),
        (raw, {"expected_candidate_archive_digest": "0" * 64}),
        (raw, {"expected_plan_fingerprint": "0" * 64}),
        (raw + b" ", {}),
    )
    for different_raw, changes in invalid_requests:
        status, rejected = copy_confirm(server, different_raw, preview, **changes)
        assert status == 409, rejected
        assert _dump(target) == before


def _install_original(server, raw):
    review = upload_preview(server, raw)
    status, receipt = confirm(server, raw, review, command_id="original-import")
    assert status == 201, receipt


def _copy_and_continue(server, raw, preview, target):
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    copied_raw = _full_export(
        server, receipt["run_id"], receipt["selected_branch_id"],
    )
    copied = Archive(copied_raw)
    source = Archive(raw)
    assert copied.run.run_id != source.run.run_id
    assert copied.run.display_name == preview["target_display_name"]
    assert len(copied.branches) == len(source.branches)
    assert len(copied.revisions) == len(source.revisions) + 1
    assert len(copied.audits) == len(source.audits) + 1
    assert copied.run.viewer_branch_id != source.run.viewer_branch_id
    after_first = _dump(target)
    assert copy_confirm(server, raw, preview) == (201, receipt)
    assert _dump(target) == after_first
    for changes in ({"operator_label": "Another operator"}, {"audit_reason": "Another reason"}):
        status, rejected = copy_confirm(server, raw, preview, **changes)
        assert status == 409, rejected
        assert rejected["detail"]["code"] == "command_id_reused"
        assert _dump(target) == after_first
    _save_viewer(
        server, copied.run.run_id, copied.run.viewer_branch_id,
        copied.envelope.selected_branch_id,
    )
    continued = _full_export(
        server, copied.run.run_id, copied.envelope.selected_branch_id,
    )
    return receipt, continued, _histories(server, Archive(continued))


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_copy_review_confirmation_and_retry_survive_later_save_and_restart(
    tmp_path, storage, metadata_archives,
):
    raw = metadata_archives[storage]
    original = Archive(raw)
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        _install_original(server, raw)
        repository = server.app.state.runtime.repository
        with _target_reads_only(repository, target):
            collision = upload_preview(server, raw)
            assert collision["same_run_comparison"]["run_id"] == original.run.run_id
            preview = copy_preview(server, raw, created_at=CREATED_AT)
            assert copy_preview(server, raw, **_review_arguments(preview)) == preview
        assert preview["target_display_name"] == original.run.display_name + " (copy)"
        _assert_review_binding(server, raw, preview, target)

        # The file owns the copied history. A newer Save in the original Run
        # must neither change the copy nor be overwritten by its confirmation.
        _save_viewer(
            server, original.run.run_id, original.envelope.selected_branch_id,
            original.envelope.selected_branch_id,
        )
        original_now = _full_export(
            server, original.run.run_id, original.envelope.selected_branch_id,
        )
        assert original_now != raw
        receipt, continued, histories = _copy_and_continue(server, raw, preview, target)
        assert _full_export(
            server, original.run.run_id, original.envelope.selected_branch_id,
        ) == original_now
    repository._engine.dispose()

    installation = tmp_path / "cold-installation"
    installation.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=installation) as reopened:
        before_retry = _dump(target)
        assert copy_confirm(reopened, raw, preview) == (201, receipt)
        assert _dump(target) == before_retry
        copied = Archive(continued)
        assert _histories(reopened, copied) == histories
        status, run = _request(
            "GET", reopened.base_url + f"/run-containers/{copied.run.run_id}",
        )
        assert status == 200 and run["display_name"] == preview["target_display_name"]
        assert _full_export(
            reopened, copied.run.run_id, copied.envelope.selected_branch_id,
        ) == continued
        assert _full_export(
            reopened, original.run.run_id, original.envelope.selected_branch_id,
        ) == original_now
    assert raw == metadata_archives[storage]


def test_copy_proposes_unique_editable_name_without_foreign_run_history(
    tmp_path, metadata_archives,
):
    raw = metadata_archives["saved_v2"]
    source = Archive(raw)
    target = tmp_path / "names.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        foreign = _create_named_run(server, source.run.display_name)
        _create_named_run(server, source.run.display_name + " (copy)")
        repository = server.app.state.runtime.repository
        with _target_reads_only(repository, target):
            ordinary = upload_preview(server, raw)
            assert "same_run_comparison" not in ordinary
            proposed = copy_preview(server, raw, created_at=CREATED_AT)
            assert proposed["target_display_name"] == source.run.display_name + " (copy 2)"
            assert foreign["run_id"] not in json.dumps(proposed)
            assert foreign["viewer_branch_id"] not in json.dumps(proposed)
            blocked = copy_preview(
                server, raw, command_id=proposed["command_id"], created_at=CREATED_AT,
                target_display_name=source.run.display_name,
            )
        before = _dump(target)
        assert copy_confirm(server, raw, blocked)[0] == 409
        assert _dump(target) == before
        with _target_reads_only(repository, target):
            chosen = copy_preview(
                server, raw, command_id=proposed["command_id"], created_at=CREATED_AT,
                target_display_name="Moje nezávislá kopie",
            )
        assert chosen["preview_fingerprint"] != proposed["preview_fingerprint"]
        status, result = copy_confirm(server, raw, chosen)
        assert status == 201, result
        assert result["display_name"] == "Moje nezávislá kopie"
        status, unchanged = _request(
            "GET", server.base_url + f"/run-containers/{foreign['run_id']}",
        )
        assert status == 200
        assert unchanged["display_name"] == foreign["display_name"]
        assert unchanged["viewer_branch_id"] == foreign["viewer_branch_id"]


@pytest.fixture(scope="module")
def other_archives(tmp_path_factory):
    directory = tmp_path_factory.mktemp("other-copy-api-sources")
    path = directory / "source.db"
    with ApiServer(database_url=f"sqlite:///{path}") as source:
        run_id, branch_id, _, saved = manual_match(source)
        original = Archive(_full_export(source, run_id, branch_id))
        initial = next(row for row in original.revisions if row.parent_revision_id is None)
        status, restored = _request(
            "POST", source.base_url + f"/run-containers/{run_id}/branches/{branch_id}"
            + f"/saved-revisions/{initial.revision_id}/restore",
            {
                "expected_head_saved_revision_id": saved["saved_revision"]["revision_id"],
                "expected_draft_version": saved["working_draft"]["draft_version"],
                "expected_current_viewer_branch_id": branch_id,
                "explicit_confirmation": True,
            },
        )
        assert status == 201, restored
        assert restored["saved_revision"]["kind"] == "branch_restore"
        assert restored["safety_checkpoint"]["kind"] == "pre_restore_saved_revision"
        sporting = _full_export(source, run_id, branch_id)
        plain = _create_named_run(source, "Partial metadata archive")
        partial, _ = export(source, plain["run_id"], plain["viewer_branch_id"])
        long = _create_named_run(source, "Ž" * 256)
        long_name = _full_export(source, long["run_id"], long["viewer_branch_id"])
    source.app.state.runtime.repository._engine.dispose()
    path.unlink()
    return {"sporting_with_checkpoint": sporting, "partial": partial, "long_name": long_name}


@pytest.mark.parametrize("kind", ("sporting_with_checkpoint", "partial"))
def test_valid_unsupported_copy_is_rejected_before_target_reads(
    tmp_path, monkeypatch, other_archives, kind,
):
    raw = other_archives[kind]
    target = tmp_path / "unsupported.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        # The ordinary, identity-preserving path still supports this real file.
        original = upload_preview(server, raw)
        assert original["can_restore"]
        repository = server.app.state.runtime.repository
        before = _dump(target)
        with monkeypatch.context() as guarded:
            def unexpected_target_session(*_args, **_kwargs):
                raise AssertionError("Unsupported copy opened the target database")
            guarded.setattr(repository, "_session_factory", unexpected_target_session)
            status, rejected = copy_request(
                server, raw, "preview", command_id="unsupported", created_at=CREATED_AT,
            )
            assert status == 409, rejected
        assert _dump(target) == before
        status, result = confirm(server, raw, original)
        assert status == 201, result


def test_proposed_copy_name_respects_real_run_name_limit(tmp_path, other_archives):
    raw = other_archives["long_name"]
    target = tmp_path / "long-name.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        first = copy_preview(server, raw, command_id="long-1", created_at=CREATED_AT)
        assert len(first["target_display_name"]) == 256
        assert first["target_display_name"].endswith(" (copy)")
        _create_named_run(server, first["target_display_name"])
        second = copy_preview(server, raw, command_id="long-2", created_at=CREATED_AT)
        assert len(second["target_display_name"]) == 256
        assert second["target_display_name"].endswith(" (copy 2)")
        assert second["target_display_name"] != first["target_display_name"]
