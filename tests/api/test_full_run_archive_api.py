"""Whole-Run export through HTTP and independent SQLite cold restore."""

import json
import sqlite3
from contextlib import closing
from urllib.request import Request, urlopen

import pytest

from beta_engine.domain.run_branch_archive import (
    FULL_RUN_FORMAT, FULL_RUN_SCOPE, decode, encode,
)
from beta_engine.infrastructure.db import run_branch_archive
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import ENVELOPE_PREFIX
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_branch_archive_api import (
    archive_root, confirm, export, manual_match, raw_request, upload_preview,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.run_branch_archive_http import ColdApiServer

pytestmark = pytest.mark.pr_critical


def create_branch(server, rid, branch, revision):
    status, result = _request(
        "POST",
        server.base_url + f"/run-containers/{rid}/branches",
        {"source_branch_id": branch, "source_saved_revision_id": revision},
    )
    assert status == 201, result
    return result["branch_id"]


def full_preview(server, rid, branch):
    selection = {"run_id": rid, "branch_id": branch, "mode": "full_run"}
    status, preview = _request("POST", archive_root(server) + "/export/preview", selection)
    assert status == 200, preview
    return preview, {
        **selection,
        "expected_head_revision_id": preview["selected_head_revision_id"],
        "expected_archive_digest": preview["archive_digest"],
    }


def stage_viewer(server, rid, owner, viewer):
    draft_url = server.base_url + f"/run-containers/{rid}/branches/{owner}/working-draft"
    status, result = _request(
        "PUT", draft_url + "/viewer-branch",
        {"viewer_branch_id": viewer, "expected_draft_version": 0},
    )
    assert status == 200, result
    return draft_url, result["draft_version"]


def test_full_archive_cold_roundtrip_saved_v2_includes_every_branch(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source, target = tmp_path / "source.db", tmp_path / "target.db"
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        rid, branch, played, _ = manual_match(server)
        _, selected = export(server, rid, branch)
        initial = selected["history"][0]["revision_id"]
        fork = create_branch(server, rid, branch, initial)
        other = create_branch(server, rid, branch, initial)
        _, branch_preview = export(server, rid, branch)
        assert set(branch_preview["omitted_branch_ids"]) == {fork, other}
        draft, version = stage_viewer(server, rid, fork, fork)
        status, fork_saved = _request(
            "POST", draft + "/save", {"expected_draft_version": version}
        )
        assert status == 201, fork_saved
        before = _dump(source)

        preview, command = full_preview(server, rid, branch)
        assert (preview["format"], preview["scope"]) == (FULL_RUN_FORMAT, FULL_RUN_SCOPE)
        assert preview["omitted_branch_ids"] == []
        assert {b["branch_id"] for b in preview["branches"]} == {branch, fork, other}
        assert preview["viewer_branch_id"] == fork
        assert len(preview["history"]) == 3
        req = Request(
            archive_root(server) + "/export",
            headers={"Content-Type": "application/json"},
            data=encode(command),
        )
        with urlopen(req, timeout=120) as response:
            assert response.headers["Content-Disposition"] == 'attachment; filename="full-run-v1.sqbranch"'
            raw = response.read()
        assert decode(raw)["branch_ids"] == sorted([branch, fork, other])
        history = {
            bid: _request("GET", server.base_url + f"/run-containers/{rid}/branches/{bid}/saved-revisions")
            for bid in (branch, fork, other)
        }
        assert all(status == 200 for status, _ in history.values())
        assert _dump(source) == before
        with closing(sqlite3.connect(source)) as connection:
            (stored,) = connection.execute(
                "SELECT payload_json FROM branch_saved_revisions WHERE revision_id = ?",
                (preview["selected_head_revision_id"],),
            ).fetchone()
        assert stored.startswith(ENVELOPE_PREFIX)
        with monkeypatch.context() as limited:
            limited.setattr(run_branch_archive, "MAX_ARCHIVE_BYTES", len(stored))
            status, result = _request(
                "POST", archive_root(server) + "/export/preview",
                {"run_id": rid, "branch_id": branch, "mode": "full_run"},
            )
            assert status == 409 and result["detail"]["code"] == "archive_request_too_large"
        assert _dump(source) == before
    server.app.state.runtime.repository._engine.dispose()
    source.unlink()
    installation = tmp_path / "independent-installation"
    installation.mkdir()

    with ColdApiServer(database_url=f"sqlite:///{target}", directory=installation) as server:
        envelope = decode(raw)
        envelope["branch_ids"].remove(other)
        status, body = raw_request(archive_root(server) + "/import/preview", encode(envelope))
        assert status == 409 and json.loads(body)["detail"]["code"] == "invalid_manifest"
        review = upload_preview(server, raw)
        assert review["can_restore"]
        status, receipt = confirm(server, raw, review)
        assert status == 201, receipt
        assert set(receipt["restored_branch_ids"]) == {branch, fork, other}
    with ColdApiServer(database_url=f"sqlite:///{target}", directory=installation) as server:
        assert confirm(server, raw, review) == (201, receipt)
        for bid, expected in history.items():
            assert _request(
                "GET", server.base_url + f"/run-containers/{rid}/branches/{bid}/saved-revisions"
            ) == expected
        root = server.base_url + f"/admin/runs/{rid}/branches/{branch}/authoritative-simulation"
        assert _request("GET", root + "/match-replay?group_id=standalone-match-group-1") == (
            200, played["stored_replay"]
        )


def test_full_export_rejects_new_branch_or_dirty_branch_without_affecting_branch_mode(tmp_path):
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'stale.db'}") as server:
        status, run = _request(
            "POST", server.base_url + "/run-containers", {"display_name": "Full archive review"}
        )
        assert status == 201, run
        rid, branch = run["run_id"], run["viewer_branch_id"]
        first, command = full_preview(server, rid, branch)
        fork = create_branch(server, rid, branch, first["selected_head_revision_id"])
        status, body = raw_request(archive_root(server) + "/export", encode(command))
        assert status == 409 and json.loads(body)["detail"]["code"] == "stale_export_preview"

        _, command = full_preview(server, rid, branch)
        draft, version = stage_viewer(server, rid, fork, fork)
        for endpoint, payload in (
            ("/export/preview", {"run_id": rid, "branch_id": branch, "mode": "full_run"}),
            ("/export", command),
        ):
            status, result = _request("POST", archive_root(server) + endpoint, payload)
            assert status == 409 and result["detail"]["code"] == "unsaved_changes", result
        _, branch_preview = export(server, rid, branch)
        assert branch_preview["omitted_branch_ids"] == [fork]
        status, saved = _request("POST", draft + "/save", {"expected_draft_version": version})
        assert status == 201, saved
        status, body = raw_request(archive_root(server) + "/export", encode(command))
        assert status == 409 and json.loads(body)["detail"]["code"] == "stale_export_preview"


def _full_archive_bytes(server, run_id, branch_id):
    preview, command = full_preview(server, run_id, branch_id)
    status, raw = raw_request(archive_root(server) + "/export", encode(command))
    assert status == 200, raw.decode()
    return raw, preview


@pytest.mark.parametrize("storage", ["v1", "saved_v2"])
def test_same_run_archive_preview_compares_saved_history_without_target_writes(
    tmp_path, monkeypatch, storage,
):
    from sqlalchemy import event

    from tests.api.test_saved_revision_history_api import _create_run

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, storage)
    source, target = tmp_path / "compare-source.db", tmp_path / "compare-target.db"
    with ApiServer(database_url=f"sqlite:///{source}") as source_server:
        run_id, branch_id, initial = _create_run(
            source_server, display_name="Same identity archive",
        )
        raw, _ = _full_archive_bytes(source_server, run_id, branch_id)
        source_before = _dump(source)
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        first_review = upload_preview(server, raw)
        assert "same_run_comparison" not in first_review
        status, receipt = confirm(server, raw, first_review)
        assert status == 201, receipt
        engine = server.app.state.runtime.repository._engine
        writes = []

        def observe_target(_connection, _cursor, statement, _parameters, _context, _many):
            if statement.lstrip().split(None, 1)[0].upper() in {
                "INSERT", "UPDATE", "DELETE", "REPLACE",
            }:
                writes.append(statement)

        before = _dump(target)
        event.listen(engine, "before_cursor_execute", observe_target)
        try:
            matched = upload_preview(server, raw)
        finally:
            event.remove(engine, "before_cursor_execute", observe_target)
        assert not writes
        assert _dump(target) == before
        comparison = matched["same_run_comparison"]
        assert not matched["can_restore"]
        assert comparison["run_id"] == run_id
        assert comparison["archive_scope_complete"] is True
        assert comparison["status"] == "match"
        assert len(comparison["branches"]) == 1
        matching_branch = comparison["branches"][0]
        assert matching_branch["status"] == "match"
        assert matching_branch["archive"]["revision_count"] == 1
        assert matching_branch["target"]["revision_count"] == 1
        assert matching_branch["revisions"][0]["revision_id"] == initial
        assert matching_branch["revisions"][0]["status"] == "match"

        # Independently advance the local Saved lineage using real Admin commands.
        fork = create_branch(server, run_id, branch_id, initial)
        draft, version = stage_viewer(server, run_id, branch_id, fork)
        dirty_before = _dump(target)
        dirty_review = upload_preview(server, raw)
        assert _dump(target) == dirty_before
        dirty_branches = {
            row["branch_id"]: row for row in dirty_review["same_run_comparison"]["branches"]
        }
        assert dirty_branches[branch_id]["status"] == "match"
        status, saved = _request(
            "POST", draft + "/save", {"expected_draft_version": version},
        )
        assert status == 201, saved
        before = _dump(target)
        writes.clear()
        event.listen(engine, "before_cursor_execute", observe_target)
        try:
            changed = upload_preview(server, raw)
            repeated = upload_preview(server, raw)
        finally:
            event.remove(engine, "before_cursor_execute", observe_target)
        assert not writes
        assert _dump(target) == before
        assert changed == repeated
        assert changed["archive_digest"] == matched["archive_digest"]
        assert changed["preview_fingerprint"] != matched["preview_fingerprint"]
        comparison = changed["same_run_comparison"]
        assert comparison["status"] == "different"
        branches = {row["branch_id"]: row for row in comparison["branches"]}
        assert branches[fork]["archive"] is None
        assert branches[fork]["status"] == "different"
        assert branches[fork]["reason"] == "target_only"
        current = branches[branch_id]
        assert current["status"] == "different"
        assert current["archive"]["saved_head_revision_id"] == initial
        assert current["target"]["saved_head_revision_id"] != initial
        assert current["archive"]["revision_count"] == 1
        assert current["target"]["revision_count"] == 2
        revisions = {row["revision_id"]: row for row in current["revisions"]}
        assert revisions[initial]["status"] == "match"
        target_only = [row for row in revisions.values() if row["archive"] is None]
        assert len(target_only) == 1
        assert target_only[0]["status"] == "different"
        assert target_only[0]["reason"] == "target_only"
        # A reviewed conflict still cannot silently overwrite the local Run.
        assert confirm(server, raw, changed, command_id="must-not-overwrite")[0] == 409
        assert _dump(target) == before
        if storage == "saved_v2":
            with closing(sqlite3.connect(target)) as connection:
                payload, = connection.execute(
                    "SELECT payload_json FROM branch_saved_revisions WHERE revision_id = ?",
                    (initial,),
                ).fetchone()
            assert payload.startswith(ENVELOPE_PREFIX)
    assert _dump(source) == source_before


def test_partial_archive_comparison_keeps_dependency_future_and_omissions_unknown(tmp_path):
    from tests.api.test_saved_revision_history_api import _create_run

    path = tmp_path / "partial-comparison.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        run_id, original, initial = _create_run(
            server, display_name="Dependency prefix archive",
        )
        selected = create_branch(server, run_id, original, initial)
        omitted = create_branch(server, run_id, original, initial)
        draft, version = stage_viewer(server, run_id, selected, selected)
        status, saved = _request(
            "POST", draft + "/save", {"expected_draft_version": version},
        )
        assert status == 201, saved
        # The selected fork and Viewer need only the original Branch's initial
        # ancestor. A later original-Branch Save is outside this archive's scope.
        draft, version = stage_viewer(server, run_id, original, selected)
        status, saved = _request(
            "POST", draft + "/save", {"expected_draft_version": version},
        )
        assert status == 201, saved
        raw, exported = export(server, run_id, selected)
        archived = {branch["branch_id"]: branch for branch in exported["branches"]}
        assert archived[original]["role"] == "dependency"
        assert archived[original]["saved_head_revision_id"] == initial
        assert omitted in exported["omitted_branch_ids"]
        before = _dump(path)
        review = upload_preview(server, raw)
        assert _dump(path) == before
        comparison = review["same_run_comparison"]
        assert comparison["status"] == "unknown"
        assert comparison["archive_scope_complete"] is False
        branches = {row["branch_id"]: row for row in comparison["branches"]}
        assert branches[selected]["status"] == "match"
        assert branches[original]["status"] == "unknown"
        assert branches[original]["reason"] == "archive_dependency_prefix"
        assert branches[original]["archive"]["saved_head_revision_id"] == initial
        assert branches[original]["target"]["saved_head_revision_id"] != initial
        suffix = [
            row for row in branches[original]["revisions"] if row["archive"] is None
        ]
        assert len(suffix) == 1
        assert suffix[0]["status"] == "unknown"
        assert suffix[0]["reason"] == "archive_scope_omits_revision"
        assert branches[omitted]["status"] == "unknown"
        assert branches[omitted]["archive"] is None
        assert branches[omitted]["reason"] == "archive_scope_omits_branch"


def test_name_only_archive_collision_never_exposes_unrelated_run_history(tmp_path, monkeypatch):
    from tests.api.test_saved_revision_history_api import _create_run

    source, target = tmp_path / "name-source.db", tmp_path / "name-target.db"
    name = "A repeated display name"
    with ApiServer(database_url=f"sqlite:///{source}") as source_server:
        run_id, branch_id, _ = _create_run(source_server, display_name=name)
        raw, _ = _full_archive_bytes(source_server, run_id, branch_id)
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        other_run, other_branch, other_revision = _create_run(
            server, display_name=name,
        )
        assert other_run != run_id

        def reject_unrelated_history(**_kwargs):
            raise AssertionError("A name collision must not read another Run's Saved history")

        monkeypatch.setattr(
            server.app.state.runtime.repository,
            "_validated_branch_revision_lineage_in_session",
            reject_unrelated_history,
        )
        before = _dump(target)
        review = upload_preview(server, raw)
        assert not review["can_restore"]
        assert "same_run_comparison" not in review
        assert any(row["code"] == "run_name_exists" for row in review["conflicts"])
        serialized = json.dumps(review)
        for unrelated_id in (other_run, other_branch, other_revision):
            assert unrelated_id not in serialized
        assert _dump(target) == before


@pytest.mark.parametrize("corruption", ["saved_hash", "foreign_head"])
def test_same_run_archive_comparison_rejects_corrupted_target_saved_history(tmp_path, corruption):
    from tests.api.test_saved_revision_history_api import _create_run

    path = tmp_path / "corrupt-comparison.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        run_id, branch_id, initial = _create_run(
            server, display_name="Invalid local Saved evidence",
        )
        raw, _ = _full_archive_bytes(server, run_id, branch_id)
        _, _, foreign_revision = _create_run(
            server, display_name="Unrelated Saved boundary",
        )
        with closing(sqlite3.connect(path)) as connection:
            if corruption == "saved_hash":
                connection.execute(
                    "UPDATE branch_saved_revisions SET content_hash = ? WHERE revision_id = ?",
                    ("0" * 64, initial),
                )
            else:
                connection.execute(
                    "UPDATE run_branches SET saved_head_revision_id = ? WHERE branch_id = ?",
                    (foreign_revision, branch_id),
                )
            connection.commit()
        before = _dump(path)
        status, body = raw_request(archive_root(server) + "/import/preview", raw)
        assert status == 409, body.decode()
        assert "same_run_comparison" not in json.loads(body)
        assert _dump(path) == before
