"""Real loopback Managed Gen II Admin HTTP workflow for Custom Export and Compact Snapshot."""

from __future__ import annotations

import shutil
from typing import NamedTuple

import pytest

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.portable import (
    COMPACT_SNAPSHOT_FORMAT,
    CUSTOM_ARCHIVE_FORMAT,
)
from tests.support.gen2_managed import call, create, route, serve_managed
from tests.support.gen2_portable_support import (
    download_url_http,
    managed_fork_http,
    step_and_save_http,
    upload_archive_http,
)

pytestmark = pytest.mark.pr_critical


def _download_archive(client, payload: dict[str, object]) -> bytes:
    return download_url_http(client, "/admin/gen2/archives/export", method="POST", payload=payload)


def _step_and_save(client, branch_url: str, action: str, name: str):
    return step_and_save_http(client, branch_url, action, name)


class _ForkSource(NamedTuple):
    run: dict
    keep: str
    drop: str
    url: str
    view: dict


def test_managed_admin_http_custom_and_compact_export_import_and_post_compact_fork(tmp_path):
    """HTTP Admin: capabilities -> Custom Export (prunes sibling) & Compact Snapshot (fork branch) -> import -> continue & fork."""
    root_src = tmp_path / "src-install"
    root_custom = tmp_path / "custom-install"
    root_compact = tmp_path / "compact-install"

    with serve_managed(root_src) as (client, _, _):
        source = _create_forks(client)
        custom_bytes, compact_bytes = _download_fork_archives(client, source)

    shutil.rmtree(root_src)
    _check_custom(root_custom, source, custom_bytes)
    _check_compact(root_compact, source, compact_bytes)


def _create_forks(client) -> _ForkSource:
    caps = call(client, "GET", "/admin/gen2/capabilities", 200).json()
    assert caps["portable_archives"] == {
        "full_run": True,
        "custom_branches": True,
        "compact_snapshot": True,
        "independent_copy": True,
        "streaming": True,
        "jobs": True,
        "commit_boundary_cancel": True,
        "startup_recovery": True,
        "bounded_jobs": True,
    }

    run = create(client, "Managed Multi Branch", profiles.TOUR, "cmd-create-cc")
    primary_url = route(run, "calendar-tour")
    w2_rev = _step_and_save(client, primary_url, "transition", "cc-w2")["saved_revision"]["revision_id"]
    w3_rev = _step_and_save(client, primary_url, "transition", "cc-w3")["saved_revision"]["revision_id"]

    fork_keep = managed_fork_http(
        client, primary_url, command_id="cc-fork-keep", display_name="Timeline 2", target_rev=w2_rev,
    )["branch_id"]
    fork_drop = managed_fork_http(
        client, primary_url, command_id="cc-fork-drop", display_name="Timeline 3", target_rev=w3_rev,
    )["branch_id"]

    fork_keep_url = f"/admin/gen2/runs/{run['run_id']}/branches/{fork_keep}/calendar-tour"
    _step_and_save(client, fork_keep_url, "transition", "cc-keep-w3")
    orig_keep_view = call(client, "GET", fork_keep_url, 200).json()
    return _ForkSource(run, fork_keep, fork_drop, fork_keep_url, orig_keep_view)


def _download_fork_archives(client, source: _ForkSource):
    run, fork_keep, fork_drop = source.run, source.keep, source.drop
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
    return custom_bytes, compact_bytes


def _check_custom(root_custom, source: _ForkSource, custom_bytes):
    run, fork_keep, fork_drop, fork_keep_url, orig_keep_view = source
    with serve_managed(root_custom) as (client, _, _):
        _, imp_prev = upload_archive_http(client, "/admin/gen2/archives/import/preview", custom_bytes, 200)
        assert imp_prev["can_import"] is True
        upload_archive_http(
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


def _check_compact(root_compact, source: _ForkSource, compact_bytes):
    run, fork_keep, _, fork_keep_url, orig_keep_view = source
    with serve_managed(root_compact) as (client, _, _):
        _, c_prev = upload_archive_http(client, "/admin/gen2/archives/import/preview", compact_bytes, 200)
        assert c_prev["can_import"] is True
        _, c_conf = upload_archive_http(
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
        viewer_url = f"/viewer/gen2/runs/{run['run_id']}/ranking"
        compact_ranking = call(client, "GET", viewer_url, 200).json()
        assert compact_ranking["viewer_branch_id"] == fork_keep
        omitted_revision = orig_keep_view["saved_head_revision_id"]
        call(client, "GET", f"{viewer_url}?revision_id={omitted_revision}", 404)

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
        post_compact_fork = managed_fork_http(
            client,
            fork_keep_url,
            command_id="cc-post-compact-fork",
            display_name="Post Compact Fork",
            target_rev=w4_rev,
        )["branch_id"]
        post_dir = call(client, "GET", f"/admin/gen2/runs/{run['run_id']}/branches", 200).json()
        assert {b["branch_id"] for b in post_dir["branches"]} == {fork_keep, post_compact_fork}
        assert call(client, "GET", viewer_url, 200).json()["viewer_branch_id"] == fork_keep
