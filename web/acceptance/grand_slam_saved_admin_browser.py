"""Exercise the ATP Grand Slam Saved preview in real Chromium and SQLite."""

import argparse
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright


REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "tests" / "api")]

from scripts.native_tour_browser_acceptance import stop_process, wait_http
from test_atp_1990_reference_run_setup import GRAND_SLAM_MAIN_WINDOWS, _grand_slam_reference_fixture
from test_simulation_api import _request


@contextmanager
def serve(command, log, ready_url, *, env=None):
    with log.open("ab") as output:
        process = subprocess.Popen(
            command, cwd=REPO, env=env, stdout=output, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            wait_http(ready_url, process)
            yield
        finally:
            stop_process(process)


def request(method, url, expected, body=None):
    status, result = _request(method, url, body)
    assert status == expected, (method, url, status, result)
    return result


def select_target(page, url, run_id, branch_id):
    page.goto(url)
    runs = page.get_by_role("combobox", name="Target Run", exact=True)
    branches = page.get_by_role("combobox", name="Target Branch", exact=True)
    runs.select_option(run_id)
    branches.select_option(branch_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=False)
    artifacts = args.artifacts.resolve()

    api = "http://127.0.0.1:8022"
    web = "http://127.0.0.1:5173"
    admin = web + "/admin/packages/atp-tour-calendar-reference"
    backend = [
        sys.executable, "-c",
        "import sys, uvicorn; from beta_engine.main import create_app; "
        "uvicorn.run(create_app(database_url=sys.argv[1]), host='127.0.0.1', port=8022)",
        f"sqlite:///{artifacts / 'run.sqlite'}",
    ]
    frontend = [
        "npm", "--prefix", "web", "run", "dev", "--", "--host", "127.0.0.1",
        "--port", "5173", "--strictPort",
    ]
    expect.set_options(timeout=30_000)

    with sync_playwright() as driver, serve(
        frontend, artifacts / "vite.log", web, env={**os.environ, "VITE_API_BASE_URL": api}
    ):
        browser = driver.chromium.launch()
        with serve(backend, artifacts / "api.log", api + "/health"):
            run = request("POST", api + "/run-containers", 201, {
                "display_name": "ATP Earth Grand Slams 1990–1991",
                "calendar": {"start_year": 1990, "weeks_per_year": 52,
                             "season_start_year_week": 1, "season_count": 3},
            })
            run_id, branch_id = run["run_id"], run["viewer_branch_id"]
            target = f"/{quote(run_id, safe='')}/branches/{quote(branch_id, safe='')}"
            packages = api + "/admin/runs" + target + "/packages"
            draft_url = api + "/run-containers" + target + "/working-draft"
            preview_url = packages + "/saved-source-grand-slam-calendar/run-week-preview"
            document = _grand_slam_reference_fixture()
            reviewed = request("POST", packages + "/preview", 200, {"document": document})
            staged = request("POST", packages + "/confirm", 200, {
                "document": document,
                "command_id": "grand-slam-browser-test",
                "expected_head_revision_id": reviewed["saved_head_revision_id"],
                "expected_draft_version": reviewed["draft_version"],
                "expected_state_fingerprint": reviewed["current_state_fingerprint"],
                "expected_preview_fingerprint": reviewed["preview_fingerprint"],
                "conflict_resolutions": {},
            })
            page = browser.new_page()
            select_target(page, admin, run_id, branch_id)
            panel = page.get_by_role("region", name="Grand Slamy v týdnech Runu (W52)")
            with page.expect_response(lambda response: response.url == preview_url) as pending:
                panel.get_by_role("button", name="Načíst uložené termíny Grand Slamů").click()
            assert pending.value.status == 409, pending.value.text()
            expect(panel.get_by_role("alert")).to_be_visible()
            expect(panel.get_by_role("table")).to_have_count(0)
            page.screenshot(path=str(artifacts / "before-save.png"))
            saved = request("POST", draft_url + "/save", 201, {
                "expected_draft_version": staged["draft_version"],
            })
            saved_head = saved["saved_revision"]["revision_id"]
            page.context.close()

        with serve(backend, artifacts / "api.log", api + "/health"):
            draft_before = request("GET", draft_url, 200)
            assert draft_before["base_saved_revision_id"] == saved_head
            assert draft_before["status"] == "clean"
            page = browser.new_page()
            page.add_init_script("localStorage.setItem('squash-engine-language-v1', 'en')")
            select_target(page, admin, run_id, branch_id)
            panel = page.get_by_role("region", name="Grand Slams in Run weeks (W52)")
            with page.expect_response(lambda response: response.url == preview_url) as pending:
                panel.get_by_role("button", name="Preview Saved Grand Slam dates").click()
            response = pending.value
            assert response.status == 200, response.text()
            result = response.json()
            assert result["saved_head_revision_id"] == saved_head
            assert result["source_package"]["source_version"] == 1
            expect(panel.get_by_text("Package version 1", exact=False)).to_be_visible()
            rows = panel.locator("tbody tr")
            expect(rows).to_have_count(8)
            titles = ["Australian Open", "Roland Garros", "Wimbledon", "US Open"] * 2
            for index, (year, _, start, end, week) in enumerate(GRAND_SLAM_MAIN_WINDOWS):
                season = year - 1989
                expect(rows.nth(index).get_by_role("cell")).to_have_text([
                    str(year), titles[index], f"{start} – {end}",
                    f"S{season}/W{week:02d}, S{season}/W{week + 1:02d}",
                ])
            assert request("GET", draft_url, 200) == draft_before
            page.screenshot(path=str(artifacts / "after-restart.png"))
            (artifacts / "evidence.json").write_text(json.dumps({
                "before_save_http_status": 409, "after_restart": result,
                "rendered_rows": rows.count(), "working_draft_unchanged": True,
                "commit": os.environ.get("GITHUB_SHA"),
            }, indent=2), encoding="utf-8")
            browser.close()
    print("Chromium: unsaved Grand Slams hidden; eight Saved windows rendered after SQLite restart")


if __name__ == "__main__":
    main()
