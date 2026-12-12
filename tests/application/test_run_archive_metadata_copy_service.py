"""Prepared copies use real SQLite, HTTP restore and fresh process reopening."""

from __future__ import annotations

import sqlite3
from functools import partial

import pytest

from beta_engine.application import run_branch_archive_service
from beta_engine.application.run_archive_metadata_copy_service import (
    RunArchiveMetadataCopyService,
)
from beta_engine.domain.run_branch_archive import Archive, decode, encode, fail
from beta_engine.domain.run_revisions import ARCHIVE_COPY_ORIGIN_REFERENCE
from beta_engine.infrastructure.db.models import (
    BranchRevisionAuditEventModel,
    BranchSavedRevisionModel,
)
from tests.api.test_full_run_archive_api import full_preview
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import (
    archive_root,
    confirm,
    raw_request,
    upload_preview,
)
from tests.api.test_run_branch_archive_boundaries import resign
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_archive_copy_planning_service import (
    _full_metadata_archive,
    _save_viewer,
    _target_reads_only,
    _target_repository,
)
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical
CREATED_AT = "2026-12-11 12:00:00"


def _prepare(repository, raw, *, name="Independent copy", created_at=CREATED_AT):
    return RunArchiveMetadataCopyService(repository).prepare(
        raw, command_id="metadata-copy-request",
        target_display_name=name, created_at=created_at,
    )


def _full_export(server, run_id, branch_id):
    _, command = full_preview(server, run_id, branch_id)
    status, raw = raw_request(archive_root(server) + "/export", encode(command))
    assert status == 200, raw
    return raw


def _histories(server, archive):
    result = {}
    for branch in archive.branches:
        url = server.base_url + f"/run-containers/{archive.run.run_id}"
        status, history = _request(
            "GET", url + f"/branches/{branch.branch_id}/saved-revisions",
        )
        assert status == 200, history
        result[branch.branch_id] = history
    return result


def _review_copy_without_target_writes(target, raw, original):
    with _target_repository(target) as repository:
        with _target_reads_only(repository, target):
            prepared = _prepare(repository, raw)
            repeat = _prepare(repository, raw)
            later = _prepare(repository, raw, created_at="2026-12-11 12:00:01")
        assert prepared.to_dict() == repeat.to_dict()
        assert prepared.candidate.raw == repeat.candidate.raw
        assert prepared.fingerprint != later.fingerprint
        assert prepared.target_conflicts == ()
        assert prepared.plan.source_raw == raw
        assert prepared.to_dict()["confirmation_available"] is False
        assert prepared.to_dict()["stage"] == "metadata_copy_prepared"
        assert "raw" not in prepared.to_dict()["candidate"]
    copied = Archive(prepared.candidate.raw)
    assert copied.run.run_id != original.run.run_id
    assert copied.run.display_name == "Independent copy"
    assert len(copied.revisions) == len(original.revisions) + 1
    assert len(copied.audits) == len(original.audits) + 1
    return prepared, copied


def _confirm_copy_with_explicit_consent(server, prepared, copied, target):
    review = upload_preview(server, prepared.candidate.raw)
    assert review["can_restore"]
    before = _dump(target)
    assert confirm(
        server, prepared.candidate.raw, review,
        command_id="install-copy", explicit=False,
    )[0] == 409
    assert _dump(target) == before
    status, receipt = confirm(
        server, prepared.candidate.raw, review, command_id="install-copy",
    )
    assert status == 201, receipt
    assert set(receipt["restored_branch_ids"]) == {
        branch.branch_id for branch in copied.branches
    }
    assert confirm(
        server, prepared.candidate.raw, review, command_id="install-copy",
    ) == (201, receipt)
    return review, receipt


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_prepared_copy_cold_restores_reexports_and_reopens_without_source(
    tmp_path, monkeypatch, storage,
):
    source, target = tmp_path / "source.db", tmp_path / "target.db"
    raw = _full_metadata_archive(source, storage, monkeypatch)
    original = Archive(raw)
    source.unlink()
    directory = tmp_path / "installation"
    directory.mkdir()
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=directory) as server:
        original_review = upload_preview(server, raw)
        assert confirm(server, raw, original_review, command_id="install-original")[0] == 201

    prepared, copied = _review_copy_without_target_writes(target, raw, original)

    with ColdApiServer(database_url=f"sqlite:///{target}", directory=directory) as server:
        review, receipt = _confirm_copy_with_explicit_consent(server, prepared, copied, target)
        history = _histories(server, copied)
        assert _full_export(
            server, original.run.run_id, original.envelope.selected_branch_id,
        ) == raw

    with ColdApiServer(database_url=f"sqlite:///{target}", directory=directory) as server:
        assert confirm(
            server, prepared.candidate.raw, review, command_id="install-copy",
        ) == (201, receipt)
        assert _histories(server, copied) == history
        # The source has three branches; the activation boundary is on the
        # shared-ancestry Viewer branch, outside this selected branch's lineage.
        selected = copied.envelope.selected_branch_id
        assert selected != copied.run.viewer_branch_id
        assert prepared.candidate.boundary_revision_id not in {
            item["revision_id"] for item in history[selected]["saved_revisions"]
        }
        roundtrip = _full_export(server, copied.run.run_id, selected)
        assert Archive(roundtrip).raw_digest == copied.raw_digest
        # Ordinary Viewer Save remains available after the copy boundary.
        _save_viewer(server, copied.run.run_id, copied.run.viewer_branch_id, selected)
        exported = _full_export(server, copied.run.run_id, selected)
        continued = Archive(exported)
        assert len(continued.revisions) == len(copied.revisions) + 1
        assert continued.run.viewer_branch_id == selected
        assert continued.run.display_name == "Independent copy"
        assert next(
            row.change_summary_json for row in continued.revisions
            if row.revision_id == prepared.candidate.boundary_revision_id
        ) == next(
            row.change_summary_json for row in copied.revisions
            if row.revision_id == prepared.candidate.boundary_revision_id
        )
        later_history = _histories(server, continued)
        assert _full_export(
            server, original.run.run_id, original.envelope.selected_branch_id,
        ) == raw
    target.unlink()

    reopened = tmp_path / "reopened.db"
    with ColdApiServer(database_url=f"sqlite:///{reopened}", directory=directory) as server:
        final_review = upload_preview(server, exported)
        status, result = confirm(server, exported, final_review, command_id="reexported-copy")
        assert status == 201, result
    with ColdApiServer(database_url=f"sqlite:///{reopened}", directory=directory) as server:
        assert _histories(server, continued) == later_history
        assert _full_export(
            server, continued.run.run_id, continued.envelope.selected_branch_id,
        ) == exported


def test_preparation_reports_new_boundary_identities_and_name_collisions(tmp_path, monkeypatch):
    raw = _full_metadata_archive(tmp_path / "source.db", "v1", monkeypatch)
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        repository = server.app.state.runtime.repository
        with _target_reads_only(repository, target):
            free = _prepare(repository, raw)
        copied = Archive(free.candidate.raw)
        boundary = next(
            row for row in copied.revisions
            if row.revision_id == free.candidate.boundary_revision_id
        )
        audit = next(
            row for row in copied.audits
            if row.audit_event_id == free.candidate.boundary_audit_id
        )
        status, named = _request(
            "POST", server.base_url + "/run-containers",
            {"display_name": free.plan.target_display_name},
        )
        assert status == 201, named
        with repository._session_factory.begin() as session:
            # Namespace collisions are invalid orphan rows, never installed
            # copy history or a valid target source.
            session.add(BranchSavedRevisionModel(**{
                **boundary.model_dump(), "run_id": "unrelated-run",
                "branch_id": "unrelated-branch",
            }))
            session.add(BranchRevisionAuditEventModel(**{
                **audit.model_dump(), "run_id": "unrelated-run",
                "branch_id": "unrelated-branch",
            }))
        with _target_reads_only(repository, target):
            blocked = _prepare(repository, raw)
        identities = {item.identity for item in blocked.target_conflicts}
        assert free.candidate.boundary_revision_id in identities
        assert free.candidate.boundary_audit_id in identities
        assert free.plan.target_display_name in identities
        assert blocked.fingerprint != free.fingerprint
        assert blocked.candidate.raw == free.candidate.raw


def _change_sibling_timestamp(connection, sibling_id):
    connection.execute(
        "UPDATE branch_saved_revisions SET created_at = ? WHERE revision_id = ?",
        ("2026-12-11 12:34:56", sibling_id),
    )


def _change_audit_draft_version_to_boolean(connection, source, plan, sibling_revision_id):
    audit_id = plan.target_id(
        "audit", next(a.audit_event_id for a in source.audits if a.saved_revision_id == sibling_revision_id),
    )
    (payload_json,) = connection.execute(
        "SELECT payload_json FROM branch_revision_audit_events WHERE audit_event_id = ?",
        (audit_id,),
    ).fetchone()
    payload = decode(payload_json)
    payload["saved_draft_version"] = True
    connection.execute(
        "UPDATE branch_revision_audit_events SET payload_json = ? WHERE audit_event_id = ?",
        (encode(payload).decode(), audit_id),
    )


def _change_sibling_timeline_to_float(connection, row):
    payload = decode(row["payload_json"])
    payload["run"]["timeline_start_season"] = float(payload["run"]["timeline_start_season"])
    connection.execute(
        "UPDATE branch_saved_revisions SET payload_json = ? WHERE revision_id = ?",
        (encode(payload).decode(), row["revision_id"]),
    )


def _strip_sibling_copy_origin(connection, row, original_schema):
    summary = decode(row["change_summary_json"])
    del summary[ARCHIVE_COPY_ORIGIN_REFERENCE]
    row["change_summary_json"] = encode(summary).decode()
    row["payload_schema_version"] = original_schema
    resign(row)
    connection.execute(
        "UPDATE branch_saved_revisions SET change_summary_json = ?, "
        "payload_schema_version = ?, content_hash = ? WHERE revision_id = ?",
        (row["change_summary_json"], row["payload_schema_version"], row["content_hash"], row["revision_id"]),
    )


@pytest.mark.parametrize("mutation", (
    "sibling_time", "audit_boolean", "sibling_float", "stripped_schema",
))
def test_warm_unrelated_branch_read_rechecks_actual_copy_origin(
    tmp_path, monkeypatch, mutation,
):
    raw = _full_metadata_archive(tmp_path / "source.db", "v1", monkeypatch)
    source = Archive(raw)
    target = tmp_path / "tampered.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        prepared = _prepare(server.app.state.runtime.repository, raw)
        copied = Archive(prepared.candidate.raw)
        review = upload_preview(server, prepared.candidate.raw)
        assert confirm(server, prepared.candidate.raw, review)[0] == 201
        primary = copied.envelope.selected_branch_id
        primary_head = copied.envelope.selected_head_revision_id
        url = server.base_url + f"/run-containers/{copied.run.run_id}"
        url += f"/branches/{primary}/saved-revisions/{primary_head}"
        assert _request("GET", url)[0] == 200
        assert _request("GET", url)[0] == 200

        sibling = next(row for row in source.revisions if row.branch_id != source.envelope.selected_branch_id)
        sibling_id = prepared.plan.target_id("revision", sibling.revision_id)
        assert sibling_id not in {
            item["revision_id"] for item in _histories(server, copied)[primary]["saved_revisions"]
        }
        with sqlite3.connect(target) as connection:
            connection.row_factory = sqlite3.Row
            row = dict(connection.execute(
                "SELECT * FROM branch_saved_revisions WHERE revision_id = ?", (sibling_id,),
            ).fetchone())
            mutations = {
                "sibling_time": partial(_change_sibling_timestamp, connection, sibling_id),
                "audit_boolean": partial(
                    _change_audit_draft_version_to_boolean,
                    connection, source, prepared.plan, sibling.revision_id,
                ),
                "sibling_float": partial(_change_sibling_timeline_to_float, connection, row),
                "stripped_schema": partial(
                    _strip_sibling_copy_origin, connection, row, sibling.payload_schema_version,
                ),
            }
            mutations[mutation]()
        status, result = _request("GET", url)
        assert status == 409, result
        if mutation == "stripped_schema":
            # This row no longer advertises a copy origin: the Run-level
            # discovery must still find its surviving boundary and reject it.
            assert _request(
                "GET", server.base_url + f"/run-containers/{copied.run.run_id}"
                + f"/branches/{prepared.plan.target_id('branch', sibling.branch_id)}"
                + f"/saved-revisions/{sibling_id}",
            )[0] == 409
        assert _request(
            "GET", server.base_url + f"/run-containers/{copied.run.run_id}"
            + f"/branches/{primary}/saved-revisions",
        )[0] == 409


def test_copy_candidate_installation_rolls_back_after_physical_activation(tmp_path, monkeypatch):
    raw = _full_metadata_archive(tmp_path / "source.db", "v1", monkeypatch)
    target = tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        original_review = upload_preview(server, raw)
        assert confirm(server, raw, original_review, command_id="original")[0] == 201
        prepared = _prepare(server.app.state.runtime.repository, raw)
        review = upload_preview(server, prepared.candidate.raw)
        before = _dump(target)
        install = run_branch_archive_service.install_archive

        def interrupted(repository, session, archive):
            install(repository, session, archive)
            fail("test_copy_interruption", "Interrupted after physical activation")

        with monkeypatch.context() as guarded:
            guarded.setattr(run_branch_archive_service, "install_archive", interrupted)
            status, failed = confirm(
                server, prepared.candidate.raw, review, command_id="copy-rollback",
            )
            assert status == 409, failed
            assert failed["detail"]["code"] == "test_copy_interruption"
        # Run, branches, drafts, history, audits, allocator and receipt are atomic.
        assert _dump(target) == before
        status, receipt = confirm(
            server, prepared.candidate.raw, review, command_id="copy-rollback",
        )
        assert status == 201, receipt
        assert confirm(
            server, prepared.candidate.raw, review, command_id="copy-rollback",
        ) == (201, receipt)
