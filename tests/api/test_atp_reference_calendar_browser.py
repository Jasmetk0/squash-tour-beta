"""Opt-in browser proof for the historical reference Setup on disposable SQLite."""
import json
import os
from pathlib import Path
import subprocess

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import pytest

from test_simulation_api import ApiServer, _request
from tests.api.test_atp_reference_draft_recovery import _command, _select_viewer
from tests.api.test_atp_saved_run_week_preview_api import _make_run
from tests.api.viewer_saved_revision_helpers import save_simulation
from tests.support.atp_saved_draw import stage_saved_draws

WEB = Path(__file__).resolve().parents[2] / "web"
SCRIPT = WEB / "scripts" / "atp-reference-browser.mjs"
PAGE = "/admin/packages/atp-tour-calendar-reference"
pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_ATP_REFERENCE_BROWSER") != "1", reason="Explicit Chromium acceptance"),
]


def _server(uri, assets):
    server = ApiServer(database_url=uri)
    app = server.server.config.app
    app.mount("/assets", StaticFiles(directory=assets / "assets"))

    @app.get(PAGE)
    def page():
        return FileResponse(assets / "index.html")

    return server


def _browser(server, run, branch, phase):
    result = subprocess.run(
        ["node", str(SCRIPT), server.base_url, run, branch, phase],
        stdout=subprocess.PIPE, text=True, timeout=1200 if phase == "knockouts" else 300, check=True,
    )
    report = json.loads(result.stdout)
    assert report["phase"] == phase
    assert report["proposals"] == (19 if phase == "knockouts" else 0)
    assert report["drawChecks"] == (3 if phase == "knockouts" else 0)
    assert report["privateCompared"] is (phase == "inspect" and bool(os.environ.get("SQUASH_ATP_W52_WINDOW_FILE")))
    print("ATP Calendar browser", report)
    return report["writes"]


def _read(server, route):
    status, data = _request("GET", server.base_url + route)
    assert status == 200
    return data


def test_reference_calendar_draft_recovery_and_saved_w52_preview(tmp_path):
    # Compile a same-origin app for this test only. No listener on a fixed
    # port and no contact with a developer's usual local installation.
    assets = tmp_path / "dist"
    subprocess.run(
        ["node", "node_modules/vite/bin/vite.js", "build", "--outDir", str(assets)],
        cwd=WEB, env=dict(os.environ, VITE_API_BASE_URL=""), timeout=300, check=True, stdout=subprocess.PIPE,
    )
    uri = f"sqlite:///{tmp_path / 'reference.sqlite'}"
    with _server(uri, assets) as server:
        run, branch = _make_run(server, name="ATP W52 dates only", start=2000, count=3)
        draft = f"/run-containers/{run}/branches/{branch}/working-draft"
        packages = f"/admin/runs/{run}/branches/{branch}/packages"
        original = _read(server, draft)
        assert _read(server, packages)["state"] is None
        assert _browser(server, run, branch, "stage") == [packages + "/source-atp-reference-calendar/confirm"]
        staged = _read(server, draft)
        assert staged["status"] == "dirty" and staged["draft_version"] == original["draft_version"] + 1
        assert staged["base_saved_revision_id"] == original["base_saved_revision_id"]
        installed = _read(server, packages)
        catalog = _read(server, "/admin/reference-packages/atp-tour-1990-2026-calendar")
        versions = installed["state"]["package_versions"]
        # The persisted collection is sorted by package ID and source version.
        assert [(v["package_id"], v["source_version"], v["source_fingerprint"]) for v in versions] == sorted(
            (v["package_id"], v["source_version"], v["source_fingerprint"])
            for v in (catalog, *catalog["children"])
        )
        assert len(installed["state"]["entities"]) == sum(child["entity_count"] for child in catalog["children"])
    with _server(uri, assets) as server:
        assert _read(server, draft) == staged
        assert _browser(server, run, branch, "recover") == [draft + "/save"]
        saved = _read(server, draft)
        assert saved["status"] == "clean" and saved["base_saved_revision_id"] != staged["base_saved_revision_id"]
    with _server(uri, assets) as server:
        assert _read(server, draft) == saved
        assert _browser(server, run, branch, "inspect") == []
        assert _read(server, packages) == installed
        assert _read(server, draft) == saved
        viewer = _select_viewer(server.base_url + f"/run-containers/{run}/branches", server.base_url + draft)
    with _server(uri, assets) as server:
        assert _browser(server, run, branch, "viewer") == []
        assert _read(server, packages) == installed
        assert _read(server, draft) == viewer
    _knockout_proposals(uri, assets)


def _knockout_proposals(uri, assets):
    with _server(uri, assets) as server:
        run, branch = _make_run(server, name="ATP manual slot proposals", start=2024, count=2)
        draft = f"/run-containers/{run}/branches/{branch}/working-draft"
        packages = f"/admin/runs/{run}/branches/{branch}/packages"
        ref = server.base_url + packages + "/source-atp-reference-calendar"
        code, source = _request("POST", ref + "/preview", {})
        assert code == 200
        code, staged = _request("POST", ref + "/confirm", _command(source, "schedule-source"))
        assert code == 200
        code, _ = _request("POST", server.base_url + draft + "/save", {"expected_draft_version": staged["draft_version"]})
        assert code == 201
        # Two complete synthetic fields in addition to the Saved reference profiles.
        # The third Draw check must fail on an otherwise valid proposal.
        stage_saved_draws(server.server.config.app.state.runtime.repository, run, branch)
        save_simulation(server, run, branch)
        saved = _read(server, draft)
        installed = _read(server, packages)
    with _server(uri, assets) as server:
        assert _browser(server, run, branch, "knockouts") == []
        assert _read(server, packages) == installed
        assert _read(server, draft) == saved
