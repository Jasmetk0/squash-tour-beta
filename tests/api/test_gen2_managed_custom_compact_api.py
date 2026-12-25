"""Real loopback Managed Gen II Admin HTTP workflow for Custom Export and Compact Snapshot."""

from __future__ import annotations

import json
import shutil
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.portable_archive import (
    ARCHIVE_MEDIA_TYPE,
    COMPACT_SNAPSHOT_FORMAT,
    CUSTOM_ARCHIVE_FORMAT,
)
from tests.support.gen2_managed import call, create, route, serve_managed

pytestmark = pytest.mark.pr_critical


def _upload_archive(client, path: str, raw: bytes, expected_status: int, *, query: dict[str, object] | None = None):
    qs = ("?" + urlencode({k: v for k, v in (query or {}).items() if v is not None})) if query else ""
    headers = {
        "Origin": str(client.base_url).rstrip("/"),
        "X-Squash-Gen2-Intent": "managed-v1",
        "Content-Type": ARCHIVE_MEDIA_TYPE,
        "Accept": "application/json",
    }
    req = Request(client.base_url + path + qs, method="POST", headers=headers, data=raw)
    try:
        resp = client.opener.open(req, timeout=120)
        with resp:
            status = resp.status
            body = resp.read().decode("utf-8")
    except HTTPError as exc:
        with exc:
            status = exc.code
            body = exc.read().decode("utf-8")
    assert status == expected_status, (path, status, body[:900])
    return json.loads(body)


def _download_archive(client, payload: dict[str, object]) -> bytes:
    headers = {
        "Origin": str(client.base_url).rstrip("/"),
        "X-Squash-Gen2-Intent": "managed-v1",
        "Content-Type": "application/json",
    }
    req = Request(
        client.base_url + "/admin/gen2/archives/export",
        method="POST",
        headers=headers,
        data=json.dumps(payload).encode("utf-8"),
    )
    with client.opener.open(req, timeout=120) as resp:
        assert resp.status == 200
        assert resp.headers["Content-Type"] == ARCHIVE_MEDIA_TYPE
        return resp.read()


def _step_and_save(client, branch_url: str, action: str, name: str):
    inspected = call(client, "GET", branch_url, 200)
    snap = inspected.headers["X-Gen2-Managed-Snapshot"]
    view = inspected.json()
    cmd = {
        "action": action,
        "command_id": name,
        "edition_id": None,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 231,
        "operator_label": "Admin",
        "audit_reason": "Managed custom/compact archive HTTP test",
        "data": {},
    }
    preview = call(client, "POST", branch_url + "/preview", 200, data=cmd, snapshot=snap)
    call(
        client,
        "POST",
        branch_url + "/execute",
        201,
        data={
            "command": cmd,
            "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=preview.headers["X-Gen2-Managed-Snapshot"],
    )
    after_exec = call(client, "GET", branch_url, 200)
    v = after_exec.json()
    return call(
        client,
        "POST",
        branch_url + "/save",
        201,
        data={
            "expected_draft_version": v["draft_version"],
            "expected_calendar_tour_fingerprint": v["tour_fingerprint"],
        },
        snapshot=after_exec.headers["X-Gen2-Managed-Snapshot"],
    ).json()


def _managed_fork(client, branch_url: str, *, command_id: str, display_name: str, target_rev: str) -> str:
    inspected = call(client, "GET", branch_url, 200)
    fork_cmd = {"command_id": command_id, "display_name": display_name, "target_revision_id": target_rev}
    prev = call(
        client,
        "POST",
        branch_url + "/fork/preview",
        200,
        data=fork_cmd,
        snapshot=inspected.headers["X-Gen2-Managed-Snapshot"],
    )
    res = call(
        client,
        "POST",
        branch_url + "/fork/execute",
        201,
        data={
            "command": fork_cmd,
            "expected_preview_fingerprint": prev.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=prev.headers["X-Gen2-Managed-Snapshot"],
    ).json()
    return res["branch_id"]


def test_managed_admin_http_custom_and_compact_export_import_and_post_compact_fork(tmp_path):
    """HTTP Admin: capabilities -> Custom Export (prunes sibling) & Compact Snapshot (fork branch) -> import -> continue & fork."""
    root_src = tmp_path / "src-install"
    root_custom = tmp_path / "custom-install"
    root_compact = tmp_path / "compact-install"

    with serve_managed(root_src) as (client, _, _):
        caps = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        assert caps["portable_archives"] == {
            "full_run": True,
            "custom_branches": True,
            "compact_snapshot": True,
        }

        run = create(client, "Managed Multi Branch", profiles.TOUR, "cmd-create-cc")
        primary_url = route(run, "calendar-tour")
        w2_rev = _step_and_save(client, primary_url, "transition", "cc-w2")["saved_revision"]["revision_id"]
        w3_rev = _step_and_save(client, primary_url, "transition", "cc-w3")["saved_revision"]["revision_id"]

        fork_keep = _managed_fork(client, primary_url, command_id="cc-fork-keep", display_name="Timeline 2", target_rev=w2_rev)
        fork_drop = _managed_fork(client, primary_url, command_id="cc-fork-drop", display_name="Timeline 3", target_rev=w3_rev)

        fork_keep_url = f"/admin/gen2/runs/{run['run_id']}/branches/{fork_keep}/calendar-tour"
        _step_and_save(client, fork_keep_url, "transition", "cc-keep-w3")
        orig_keep_view = call(client, "GET", fork_keep_url, 200).json()

        # 1. Custom Export selecting ONLY fork_keep -> auto-includes primary dependency, omits fork_drop!
        custom_prev = call(
            client,
            "POST",
            "/admin/gen2/archives/export/preview",
            200,
            data={"run_id": run["run_id"], "mode": "custom_branches", "selected_branch_ids": [fork_keep]},
        ).json()
        assert custom_prev["format"] == CUSTOM_ARCHIVE_FORMAT
        assert custom_prev["omitted_branch_ids"] == [fork_drop]
        custom_bytes = _download_archive(
            client,
            {
                "run_id": run["run_id"],
                "mode": "custom_branches",
                "selected_branch_ids": [fork_keep],
                "expected_branch_heads": custom_prev["expected_branch_heads"],
                "expected_archive_digest": custom_prev["archive_digest"],
            },
        )

        # 2. Compact Snapshot of fork_keep -> single revision, omits primary & fork_drop!
        compact_prev = call(
            client,
            "POST",
            "/admin/gen2/archives/export/preview",
            200,
            data={"run_id": run["run_id"], "mode": "compact_snapshot", "branch_id": fork_keep},
        ).json()
        assert compact_prev["format"] == COMPACT_SNAPSHOT_FORMAT
        assert compact_prev["revision_count"] == 1
        assert set(compact_prev["omitted_branch_ids"]) == {run["branch_id"], fork_drop}
        compact_bytes = _download_archive(
            client,
            {
                "run_id": run["run_id"],
                "mode": "compact_snapshot",
                "branch_id": fork_keep,
                "expected_branch_heads": compact_prev["expected_branch_heads"],
                "expected_archive_digest": compact_prev["archive_digest"],
            },
        )

    # Destroy source completely!
    shutil.rmtree(root_src)

    # Import Custom Archive into fresh Managed installation -> verify branch directory & continuation!
    with serve_managed(root_custom) as (client, _, _):
        imp_prev = _upload_archive(client, "/admin/gen2/archives/import/preview", custom_bytes, 200)
        assert imp_prev["can_import"] is True
        _upload_archive(
            client,
            "/admin/gen2/archives/import/confirm",
            custom_bytes,
            201,
            query={
                "command_id": "imp-custom-http-1",
                "expected_preview_fingerprint": imp_prev["preview_fingerprint"],
                "explicit_confirmation": "true",
                "mode": "new",
            },
        )
        directory = call(client, "GET", f"/admin/gen2/runs/{run['run_id']}/branches", 200).json()
        dir_ids = {b["branch_id"] for b in directory["branches"]}
        assert dir_ids == {run["branch_id"], fork_keep}
        assert fork_drop not in dir_ids

        keep_view = call(client, "GET", fork_keep_url, 200).json()
        assert keep_view["tour_fingerprint"] == orig_keep_view["tour_fingerprint"]
        _step_and_save(client, fork_keep_url, "transition", "cc-custom-w4")
        assert call(client, "GET", fork_keep_url, 200).json()["state"]["week"]["week"] == 4

    # Import Compact Snapshot of fork_keep into a third fresh Managed installation -> reopen, continue & fork!
    with serve_managed(root_compact) as (client, _, _):
        c_prev = _upload_archive(client, "/admin/gen2/archives/import/preview", compact_bytes, 200)
        assert c_prev["can_import"] is True
        c_conf = _upload_archive(
            client,
            "/admin/gen2/archives/import/confirm",
            compact_bytes,
            201,
            query={
                "command_id": "imp-compact-http-1",
                "expected_preview_fingerprint": c_prev["preview_fingerprint"],
                "explicit_confirmation": "true",
                "mode": "new",
            },
        )
        assert c_conf["profile_key"] == profiles.IMPORTED_NATIVE
        assert c_conf["branch_id"] == fork_keep

        c_view = call(client, "GET", fork_keep_url, 200).json()
        assert c_view["tour_fingerprint"] == orig_keep_view["tour_fingerprint"]
        assert c_view["checkpoint_fingerprint"] == orig_keep_view["checkpoint_fingerprint"]

        c_hist = call(client, "GET", fork_keep_url + "/saved-revisions", 200).json()
        assert c_hist["includes_pre_migration_history"] is False
        assert c_hist["total_count"] == 1

        # Continue simulation & Save on imported Compact Snapshot!
        w4_save = _step_and_save(client, fork_keep_url, "transition", "cc-compact-w4")
        w4_rev = w4_save["saved_revision"]["revision_id"]
        assert call(client, "GET", fork_keep_url, 200).json()["state"]["week"]["week"] == 4

        # Even creating a brand-new Managed Fork on top of the imported Compact Snapshot works cleanly!
        post_compact_fork = _managed_fork(
            client,
            fork_keep_url,
            command_id="cc-post-compact-fork",
            display_name="Post Compact Fork",
            target_rev=w4_rev,
        )
        post_dir = call(client, "GET", f"/admin/gen2/runs/{run['run_id']}/branches", 200).json()
        assert {b["branch_id"] for b in post_dir["branches"]} == {fork_keep, post_compact_fork}
