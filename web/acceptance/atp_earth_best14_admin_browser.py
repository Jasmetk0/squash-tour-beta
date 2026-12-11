"""Choose and Save historical ATP Earth Best 14 in real Chromium."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager, suppress
from pathlib import Path

from playwright.sync_api import Error as BrowserError, expect, sync_playwright


REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from beta_engine.domain.calendar.run_calendar import RunCalendar
from scripts.native_tour_browser_acceptance import stop_process, wait_http
from tests.api.test_atp_earth_best14_native_policy import _prepare_atp_population
from tests.api.test_calendar_tour_flow import inspect, setup
from tests.api.test_saved_revision_history_api import ApiServer


@contextmanager
def serve(command, log_path, ready_url, *, env=None):
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            command, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            wait_http(ready_url, process)
            yield
        finally:
            stop_process(process)


def request_seen(page, url, method):
    return page.expect_response(
        lambda response: response.url == url and response.request.method == method
    )


def tour_panel(page, url, head):
    page.goto(url)
    panel = page.get_by_role("region", name="Configured native Tour")
    expect(panel).to_have_attribute("data-saved-head", head)
    return panel


def chosen_ranking(state):
    return state["rankings"][-1]


def best14_is_visible(panel):
    expect(panel.get_by_role("heading", name="Official ranking · W2 · Best 14")).to_be_visible()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=False)
    output = args.artifacts.resolve()
    clock = RunCalendar.earth_default(start_year=1990, season_count=3)

    # Prepare a small saved ATP Earth sporting Week 2 via production HTTP.
    # Leave Tour uninitialized so the browser owns all three Tour writes.
    with ApiServer(database_url=f"sqlite:///{output / 'tour.sqlite'}") as fixture:
        _, prepared = setup(
            fixture, clock, count=4, initialize=False,
            prepare_population=_prepare_atp_population,
        )
        initial = inspect(fixture)
        initial_head = prepared["revision_id"]
        assert initial["saved_head_revision_id"] == initial_head
        assert initial["run_calendar"] == clock.to_metadata()
        assert initial["can_initialize"] is True and initial["state"] is None

    api, web = "http://127.0.0.1:8022", "http://127.0.0.1:5173"
    tour = api + "/admin/runs/run/branches/branch/calendar-tour"
    url = web + "/admin/runs/run/tour/editions?branch=branch"
    backend = [
        sys.executable, str(REPO / "scripts/native_tour_browser_acceptance.py"),
        "--serve", "--root", str(output), "--api-port", "8022",
    ]
    frontend = [
        "npm", "--prefix", "web", "run", "dev", "--", "--host", "127.0.0.1",
        "--port", "5173", "--strictPort",
    ]
    expect.set_options(timeout=120_000)
    with sync_playwright() as driver, serve(
        frontend, output / "frontend.log", web, env={**os.environ, "VITE_API_BASE_URL": api}
    ):
        browser = driver.chromium.launch(
            executable_path=shutil.which("google-chrome"),
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        try:
            def new_page():
                context = browser.new_context(viewport={"width": 1536, "height": 1100})
                context.add_init_script("localStorage.setItem('squash-engine-language-v1','en')")
                page = context.new_page()
                page.set_default_timeout(120_000)
                return page

            with serve(backend, output / "backend.log", api + "/health"):
                page = new_page()
                panel = tour_panel(page, url, initial_head)
                panel.get_by_label("Tour operation reason").fill("ATP Earth 1990 Best 14 browser trial")
                option = panel.get_by_role("checkbox", name="Use Best 14 to initialize ATP Earth Tour")
                expect(option).not_to_be_checked()
                option.check()

                with request_seen(page, tour + "/preview", "POST") as pending:
                    panel.get_by_role("button", name="Review Tour initialization").click()
                response = pending.value
                assert response.status == 200, response.text()
                reviewed = response.json()
                assert response.request.post_data_json["data"] == {"best_n": 14}
                assert reviewed["command"]["expected_saved_head"] == initial_head
                assert reviewed["command"]["data"] == {"best_n": 14}
                review = panel.get_by_role("region", name="Tour command review")
                expect(review.get_by_text("Results counted toward ranking: Best 14")).to_be_visible()
                execute = review.get_by_role("button", name="Execute confirmed operation")
                expect(execute).to_be_disabled()
                page.screenshot(path=str(output / "best14-review.png"))
                review.get_by_label("Confirm Tour command").check()

                with request_seen(page, tour + "/execute?include_inspection=true", "POST") as pending:
                    execute.click()
                response = pending.value
                assert response.status == 201, response.text()
                body = response.request.post_data_json
                assert body["command"] == reviewed["command"]
                assert body["expected_preview_fingerprint"] == reviewed["preview_fingerprint"]
                assert body["explicit_confirmation"] is True
                staged = response.json()["inspection"]
                assert staged["saved"] is False
                assert staged["saved_head_revision_id"] == initial_head
                assert chosen_ranking(staged["state"])["policy"]["best_n"] == 14
                expect(panel.get_by_text("Working Draft candidate;", exact=False)).to_be_visible()
                save = panel.get_by_role("button", name="Manual Tour Save", exact=True)
                expect(save).to_be_disabled()
                panel.get_by_label("Confirm Tour Save").check()

                with request_seen(page, tour + "/save", "POST") as pending:
                    save.click()
                response = pending.value
                assert response.status == 201, response.text()
                receipt = response.json()
                saved_id = receipt["saved_revision"]["revision_id"]
                assert saved_id != initial_head
                assert receipt["working_draft"]["status"] == "clean"
                assert receipt["working_draft"]["base_saved_revision_id"] == saved_id
                expect(panel).to_have_attribute("data-saved-head", saved_id)
                page.context.close()

            with serve(backend, output / "backend.log", api + "/health"):
                page = new_page()
                with request_seen(page, tour, "GET") as pending:
                    panel = tour_panel(page, url, saved_id)
                response = pending.value
                assert response.status == 200, response.text()
                reopened = response.json()
                assert reopened["saved"] is True and reopened["run_calendar"] == clock.to_metadata()
                assert reopened["saved_head_revision_id"] == saved_id
                assert reopened["tour_fingerprint"] == staged["tour_fingerprint"]
                assert chosen_ranking(reopened["state"]) == chosen_ranking(staged["state"])
                best14_is_visible(panel)
                expect(panel.get_by_text("Published in Saved revision.", exact=True)).to_be_visible()
                expect(panel.get_by_role("checkbox", name="Use Best 14 to initialize ATP Earth Tour")).to_have_count(0)
                page.screenshot(path=str(output / "best14-after-restart.png"))
                (output / "evidence.json").write_text(json.dumps({
                    "commit": os.environ.get("GITHUB_SHA"), "calendar": reopened["run_calendar"],
                    "preview_command": reviewed["command"],
                    "before_save_head": initial_head, "after_restart_head": saved_id,
                    "tour_fingerprint": reopened["tour_fingerprint"],
                    "ranking": chosen_ranking(reopened["state"]),
                }, indent=2), encoding="utf-8")
        except Exception:
            with suppress(BrowserError, UnboundLocalError):
                page.screenshot(path=str(output / "failure.png"), timeout=5000)
            raise
        finally:
            browser.close()
    print("Chromium: Best 14 reviewed, confirmed, manually Saved and restored from SQLite")


if __name__ == "__main__":
    main()
