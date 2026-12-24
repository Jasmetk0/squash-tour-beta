"""Managed Admin can display a verified position without claiming full history."""

from tests.api.test_gen2_managed_profiles import _operate, _save
from tests.support.gen2_managed import call, create, route, serve_managed


def test_opening_status_is_read_only_scoped_and_contains_no_command_authority(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, _):
        created = create(client, "Opening status fixture", "synthetic-w52-two-round-q-v1", "opening-status")
        url = route(created, "calendar-tour")
        status = url + "/opening-status"
        capability = call(client, "GET", "/admin/gen2/capabilities", 200).json()
        assert capability["tour_opening_status"] is True

        first = call(client, "GET", status, 200)
        assert "X-Gen2-Managed-Snapshot" not in first.headers
        assert first.headers["Cache-Control"] == "no-store"
        body = first.json()
        assert body == {
            "schema_version": "gen2_managed_tour_opening.v1",
            "run_id": created["run_id"], "branch_id": created["branch_id"],
            "saved_head_revision_id": call(client, "GET", url, 200).json()["saved_head_revision_id"],
            "season_index": 0, "week": 1, "pending_draft_entries": 0,
        }
        call(client, "GET", status + "?revision=foreign", 422)
        call(client, "POST", status, 404, data={})
        call(client, "GET", status.replace(created["branch_id"], "foreign"), 404)
        _operate(client, url, "advance-with-opening-status", "transition")
        draft = call(client, "GET", status, 200).json()
        assert draft == {**body, "week": 2, "pending_draft_entries": 1}
        latest = _save(client, url)["saved_head_revision_id"]
        saved = call(client, "GET", status, 200).json()
        assert saved == {**body, "week": 2, "saved_head_revision_id": latest}
    with serve_managed(root) as (client, _, _):
        assert call(client, "GET", status, 200).json() == saved


def test_external_change_at_same_head_requires_a_new_open(tmp_path):
    import sqlite3
    from contextlib import closing

    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, _):
        created = create(client, "Opening status fixture", "synthetic-w52-two-round-q-v1", "external-open")
        status = route(created, "calendar-tour/opening-status")
        original = call(client, "GET", status, 200).json()
        database, = root.rglob("career.sqlite")
        with closing(sqlite3.connect(database)) as writer, writer:
            # SQLite user_version is not part of the sporting state or signed HEAD.
            writer.execute("PRAGMA user_version=1")
        rejected = call(client, "GET", status, 409)
        assert "X-Gen2-Managed-Snapshot" not in rejected.headers
        assert call(client, "GET", status, 200).json() == original


def test_real_browser_renders_opening_without_exposing_controls_before_full_read(tmp_path):
    import json
    import os
    import subprocess
    from pathlib import Path

    import pytest
    if os.environ.get("SQUASH_MANAGED_BROWSER") != "1":
        pytest.skip("Explicit real local Chromium smoke")
    project = Path(__file__).resolve().parents[2]
    assert (project / "web/dist/index.html").is_file(), "Build the real Admin"
    root = tmp_path / "managed"
    with serve_managed(root) as (client, _, _):
        created = create(client, "Opening status browser", "synthetic-w52-two-round-q-v1", "opening-browser")
        url = route(created, "calendar-tour")
        head = call(client, "GET", url, 200).json()["saved_head_revision_id"]
    # New server/interpreter and real built UI; only initial response delivery is delayed.
    with serve_managed(root, web=True) as (_, base, _):
        observed = subprocess.run(
            ["node", str(project / "web/scripts/gen2-managed-opening-browser.mjs"),
             base, created["run_id"], created["branch_id"], head],
            check=True, stdout=subprocess.PIPE, text=True, timeout=100,
        )
        assert json.loads(observed.stdout) == {"opening": 200, "full": 200, "writes": 0, "head": head}
