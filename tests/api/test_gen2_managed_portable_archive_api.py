"""Real loopback Managed Gen II Admin HTTP workflow for Portable Full Archives."""

from __future__ import annotations

import shutil

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_portable_support import (
    download_url_http,
    serve_app_inprocess,
    step_and_save_http,
    upload_archive_http,
)

pytestmark = pytest.mark.pr_critical


def test_staged_upload_budget_holds_slots_until_cleanup(tmp_path, monkeypatch):
    import asyncio
    import errno
    from contextlib import closing
    from threading import BoundedSemaphore, get_ident
    from types import SimpleNamespace

    from fastapi import HTTPException, Request

    from beta_engine.api import gen2_managed_archives as archives

    def request():
        async def receive():
            return {"type": "http.request", "body": b"test archive bytes", "more_body": False}

        return Request({"type": "http"}, receive)

    async def test_budget():
        deps = SimpleNamespace(root=tmp_path, upload_slots=BoundedSemaphore(1))
        with closing(await archives._stage_archive_upload(deps, request())) as upload:
            upload.stream.seek(0)
            assert upload.stream.read() == b"test archive bytes"
            with pytest.raises(HTTPException) as busy:
                await archives._stage_archive_upload(deps, request())
            assert busy.value.status_code == 429
        assert upload.stream.closed

        async def no_space(_request, _stream):
            raise OSError(errno.ENOSPC, "simulated full volume")

        with monkeypatch.context() as change:
            change.setattr(archives, "_stream_upload_to_file", no_space)
            with pytest.raises(HTTPException) as full:
                await archives._stage_archive_upload(deps, request())
            assert full.value.detail["code"] == "storage_full"
        assert not list(tmp_path.iterdir())
        event_loop_thread = get_ident()

        def creation_failure(*, dir):
            assert dir == tmp_path
            assert get_ident() != event_loop_thread
            raise OSError(errno.ENOSPC, "simulated full volume during creation")

        with monkeypatch.context() as change:
            change.setattr(archives, "TemporaryFile", creation_failure)
            with pytest.raises(HTTPException) as full:
                await archives._stage_archive_upload(deps, request())
            assert full.value.detail["code"] == "storage_full"
        with closing(await archives._stage_archive_upload(deps, request())) as second:
            assert not second.stream.closed
        assert not list(tmp_path.iterdir())

    asyncio.run(test_budget())


def test_inprocess_managed_server_keeps_its_loopback_socket_until_shutdown(tmp_path, monkeypatch):
    import uvicorn

    run = uvicorn.Server.run
    listeners = []

    def observe_start(server, sockets=None):
        listeners.extend((sock, sock.getsockname()) for sock in sockets or [])
        return run(server, sockets=sockets)

    monkeypatch.setattr(uvicorn.Server, "run", observe_start)
    with serve_app_inprocess(tmp_path / "managed") as (_, client, headers):
        (listener, (host, port)), = listeners
        assert host == "127.0.0.1"
        assert client.base_url == headers["Origin"] == f"http://{host}:{port}"
        assert client.get("/health").json()["engine"] == "gen2-managed"
    assert listener.fileno() == -1


def test_unverified_replacement_cannot_close_a_run_or_open_a_user_supplied_path(tmp_path, monkeypatch):
    from beta_engine.api import gen2_managed_archives as archives

    archive_path = tmp_path / "local-only.sqg2"

    async def unexpected_lease(*args):
        pytest.fail("A replacement lease was requested before verification and confirmation")

    monkeypatch.setattr(archives, "_acquire_replace_lease", unexpected_lease)
    with serve_app_inprocess(tmp_path / "managed") as (app, client, _):
        service = app.state.archive_service
        created = create(client, "Portable Local", profiles.MANUAL, "source")
        run_id = created["run_id"]
        preview = service.export_preview(run_id)
        _, raw = service.export_bytes(
            run_id, expected_branch_heads=preview["expected_branch_heads"],
            expected_archive_digest=preview["archive_digest"],
        )
        archive_path.write_bytes(raw)
        endpoint = archives.ARCHIVE_BASE + "/import/confirm"
        query = {
            "archive": str(archive_path), "mode": "replace_existing", "command_id": "invalid-replacement",
            "explicit_confirmation": "true", "expected_preview_fingerprint": "0" * 64,
        }
        _, corrupt = upload_archive_http(client, endpoint, b"invalid archive", 409, query=query)
        assert corrupt["detail"]["code"] == "corrupt_archive"
        _, stale = upload_archive_http(client, endpoint, raw, 409, query=query)
        assert stale["detail"]["code"] == "stale_import_preview"
        assert archive_path.read_bytes() == raw
        assert service._journal.get_by_command(query["command_id"]) is None


def _upload_archive(client, path: str, raw: bytes, expected_status: int, *, query: dict[str, object] | None = None):
    return upload_archive_http(client, path, raw, expected_status, query=query)[1]


def _download_archive(client, payload: dict[str, object]) -> bytes:
    return download_url_http(client, "/admin/gen2/archives/export", method="POST", payload=payload)


def _step_and_save(client, branch_url: str, action: str, name: str, *, edition_id: str | None = None):
    return step_and_save_http(client, branch_url, action, name, edition_id=edition_id)


def test_managed_admin_http_full_export_destroy_source_cold_import_and_continue(tmp_path):
    """End-to-end loopback HTTP Admin: create -> play & fork -> export -> destroy -> cold import -> reopen -> continue."""
    root_a = tmp_path / "install-a"
    root_b = tmp_path / "install-b"

    with serve_managed(root_a) as (client, _, _):
        caps = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        assert caps["portable_archives"]["full_run"] is True

        run = create(client, "Portable Managed Tour", profiles.TOUR, "cmd-create-managed-port")
        primary_url = route(run, "calendar-tour")

        # Advance W1 -> W2 -> W3 and Save.
        w2_save = _step_and_save(client, primary_url, "transition", "m-open-w2")
        w2_rev = w2_save["saved_revision"]["revision_id"]
        _step_and_save(client, primary_url, "transition", "m-open-w3")

        # Create a managed Fork from W2 via HTTP.
        inspected = call(client, "GET", primary_url, 200)
        snap = inspected.headers["X-Gen2-Managed-Snapshot"]
        fork_cmd = {"command_id": "m-fork-1", "display_name": "Timeline 2", "target_revision_id": w2_rev}
        fork_prev = call(client, "POST", primary_url + "/fork/preview", 200, data=fork_cmd, snapshot=snap)
        fork_res = call(
            client,
            "POST",
            primary_url + "/fork/execute",
            201,
            data={
                "command": fork_cmd,
                "expected_preview_fingerprint": fork_prev.json()["preview_fingerprint"],
                "explicit_confirmation": True,
            },
            snapshot=fork_prev.headers["X-Gen2-Managed-Snapshot"],
        ).json()
        fork_branch_id = fork_res["branch_id"]

        # Create an unsaved draft on primary -> export preview MUST fail with 409 unsaved_changes!
        inspected = call(client, "GET", primary_url, 200)
        snap = inspected.headers["X-Gen2-Managed-Snapshot"]
        view = inspected.json()
        dirty_cmd = {
            "action": "transition",
            "command_id": "m-dirty-w4",
            "edition_id": None,
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"],
            "seed": 231,
            "operator_label": "Admin",
            "audit_reason": "Dirty draft guard check",
            "data": {},
        }
        p_dirty = call(client, "POST", primary_url + "/preview", 200, data=dirty_cmd, snapshot=snap)
        call(
            client,
            "POST",
            primary_url + "/execute",
            201,
            data={
                "command": dirty_cmd,
                "expected_preview_fingerprint": p_dirty.json()["preview_fingerprint"],
                "explicit_confirmation": True,
            },
            snapshot=p_dirty.headers["X-Gen2-Managed-Snapshot"],
        )
        dirty_err = call(
            client,
            "POST",
            "/admin/gen2/archives/export/preview",
            409,
            data={"run_id": run["run_id"], "mode": "full_run"},
        ).json()
        assert dirty_err["detail"]["code"] == "unsaved_changes"

        # Save the draft cleanly, then preview and download Full Archive!
        after_dirty = call(client, "GET", primary_url, 200)
        call(
            client,
            "POST",
            primary_url + "/save",
            201,
            data={
                "expected_draft_version": after_dirty.json()["draft_version"],
                "expected_calendar_tour_fingerprint": after_dirty.json()["tour_fingerprint"],
            },
            snapshot=after_dirty.headers["X-Gen2-Managed-Snapshot"],
        )

        orig_branches = call(client, "GET", f"/admin/gen2/runs/{run['run_id']}/branches", 200).json()
        orig_primary_view = call(client, "GET", primary_url, 200).json()

        exp_preview = call(
            client,
            "POST",
            "/admin/gen2/archives/export/preview",
            200,
            data={"run_id": run["run_id"], "mode": "full_run"},
        ).json()
        assert {b["branch_id"] for b in exp_preview["branches"]} == {run["branch_id"], fork_branch_id}

        archive_bytes = _download_archive(
            client,
            {
                "run_id": run["run_id"],
                "mode": "full_run",
                "expected_branch_heads": exp_preview["expected_branch_heads"],
                "expected_archive_digest": exp_preview["archive_digest"],
            },
        )
        assert len(archive_bytes) == exp_preview["archive_size_bytes"]

    # Destroy installation A completely!
    shutil.rmtree(root_a)
    assert not root_a.exists()

    # Import into completely empty independent installation B!
    with serve_managed(root_b) as (client, _, _):
        assert call(client, "GET", "/admin/gen2/runs", 200).json()["runs"] == []

        imp_preview = _upload_archive(client, "/admin/gen2/archives/import/preview", archive_bytes, 200)
        assert imp_preview["can_import"] is True
        assert imp_preview["run_id"] == run["run_id"]

        imp_receipt = _upload_archive(
            client,
            "/admin/gen2/archives/import/confirm",
            archive_bytes,
            201,
            query={
                "command_id": "http-imp-1",
                "expected_preview_fingerprint": imp_preview["preview_fingerprint"],
                "explicit_confirmation": "true",
                "mode": "new",
            },
        )
        assert imp_receipt["run_id"] == run["run_id"]
        assert set(imp_receipt["restored_branch_ids"]) == {run["branch_id"], fork_branch_id}

        # Idempotent retry returns exact same receipt!
        imp_retry = _upload_archive(
            client,
            "/admin/gen2/archives/import/confirm",
            archive_bytes,
            201,
            query={
                "command_id": "http-imp-1",
                "expected_preview_fingerprint": imp_preview["preview_fingerprint"],
                "explicit_confirmation": "true",
                "mode": "new",
            },
        )
        assert imp_retry == imp_receipt

    # Cold reopen installation B in a brand-new OS process, verify state, and continue simulation!
    with serve_managed(root_b) as (client, _, _):
        listed = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert len(listed) == 1 and listed[0]["run_id"] == run["run_id"]
        reopened_branches = call(client, "GET", f"/admin/gen2/runs/{run['run_id']}/branches", 200).json()
        assert reopened_branches == orig_branches

        reopened_primary = call(client, "GET", primary_url, 200).json()
        assert reopened_primary["saved_head_revision_id"] == orig_primary_view["saved_head_revision_id"]
        assert reopened_primary["tour_fingerprint"] == orig_primary_view["tour_fingerprint"]

        # Continue simulation on the imported fork branch and Save!
        fork_url = f"/admin/gen2/runs/{run['run_id']}/branches/{fork_branch_id}/calendar-tour"
        fork_saved = _step_and_save(client, fork_url, "transition", "post-import-fork-w3")
        assert fork_saved["saved_revision"]["content_hash_algorithm"] == "g2.l5"

    # Final cold reopen confirms post-import continuation persisted cleanly.
    with serve_managed(root_b) as (client, _, _):
        fork_url = f"/admin/gen2/runs/{run['run_id']}/branches/{fork_branch_id}/calendar-tour"
        final_view = call(client, "GET", fork_url, 200).json()
        assert final_view["saved_head_revision_id"] == fork_saved["saved_revision"]["revision_id"]
        assert final_view["state"]["week"]["week"] == 3
