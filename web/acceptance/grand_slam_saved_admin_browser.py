"""Exercise ATP Earth setup and both Saved calendar previews in real Chromium and SQLite."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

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
    expect(page).to_have_url(url)
    runs = page.get_by_role("combobox", name="Target Run", exact=True)
    branches = page.get_by_role("combobox", name="Target Branch", exact=True)
    runs.select_option(run_id)
    branches.select_option(branch_id)


def create_earth_run(page, web):
    page.goto(web + "/admin/runs/new")
    page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
    page.get_by_label("Unique Run name").fill("ATP Earth Grand Slams 1990–1991")
    page.get_by_label("Choose calendar and range").check()
    page.get_by_role("combobox", name="Calendar preset").select_option("earth")
    page.get_by_label("Start year", exact=True).fill("1990")
    page.get_by_label("Number of seasons", exact=True).fill("3")
    page.get_by_role("button", name="Review calendar", exact=True).click()
    with page.expect_response(
        lambda response: urlsplit(response.url).path == "/run-containers"
        and response.request.method == "POST"
    ) as created:
        page.get_by_role("button", name="Create isolated Run", exact=True).click()
    assert created.value.status == 201, created.value.text()
    run = created.value.json()
    assert run["metadata_json"]["run_calendar"] == {
        "schema_version": "run_calendar.v1", "start_year": 1990, "weeks_per_year": 52,
        "season_start_year_week": 1, "season_count": 3,
    }
    return run


def apply_package(page, draft_url, previous_head, approval, saved_notice):
    reviewed = page.get_by_label(approval, exact=True)
    expect(reviewed).to_be_enabled()
    reviewed.check()
    page.get_by_role("button", name="Confirm into Working Draft", exact=True).click()
    save = page.get_by_role("button", name="Save revision", exact=True)
    expect(save).to_be_enabled()
    staged = request("GET", draft_url, 200)
    assert staged["status"] == "dirty"
    assert staged["base_saved_revision_id"] == previous_head
    save.click()
    expect(page.get_by_text(saved_notice, exact=True)).to_be_visible()
    saved = request("GET", draft_url, 200)
    assert saved["status"] == "clean"
    assert saved["base_saved_revision_id"] != previous_head
    return saved["base_saved_revision_id"]


def check_saved_atp_weeks(page, packages, saved_head):
    section = page.locator("section.package-apply-step").filter(has=page.get_by_role(
        "heading", name="ATP calendar in Run weeks (W52)", exact=True,
    ))
    preview_path = urlsplit(packages + "/saved-source-atp-reference-calendar/run-week-preview").path
    reports = {}
    for year, count in [(1990, 75), (1991, 76)]:
        section.get_by_role("combobox", name="ATP season for this Run", exact=True).select_option(str(year))
        with page.expect_response(
            lambda response: urlsplit(response.url).path == preview_path
            and parse_qs(urlsplit(response.url).query).get("year") == [str(year)]
        ) as mapped:
            section.get_by_role("button", name="Preview weeks from the Saved ATP Package").click()
        assert mapped.value.status == 200, mapped.value.text()
        report = mapped.value.json()
        assert report["saved_head_revision_id"] == saved_head
        assert report["saved_package_source_verified"] is True
        assert len(report["events"]) == count and report["outside_horizon"] == []
        expect(section.locator("tbody tr")).to_have_count(count)
        reports[str(year)] = report

    by_identity = {event["source_identity"]: event for event in reports["1991"]["events"]}
    for series in ("brisbane", "wellington_1992"):
        event = by_identity[f"atp_1991_{series}"]
        assert event["source_start_date"] == "1990-12-31"
        assert [
            (week["season_index"], week["season_week"]) for week in event["run_weeks"]
        ] == [(1, 1)]
    return {year: len(report["events"]) for year, report in reports.items()}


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
    expect.set_options(timeout=120_000)

    with sync_playwright() as driver, serve(
        frontend, artifacts / "vite.log", web, env={**os.environ, "VITE_API_BASE_URL": api}
    ):
        browser = driver.chromium.launch(
            executable_path=shutil.which("google-chrome"),
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        with serve(backend, artifacts / "api.log", api + "/health"):
            context = browser.new_context()
            page = context.new_page()
            page.set_default_timeout(120_000)
            run = create_earth_run(page, web)
            run_id, branch_id = run["run_id"], run["viewer_branch_id"]
            target = f"/{quote(run_id, safe='')}/branches/{quote(branch_id, safe='')}"
            packages = api + "/admin/runs" + target + "/packages"
            draft_url = api + "/run-containers" + target + "/working-draft"
            preview_url = packages + "/saved-source-grand-slam-calendar/run-week-preview"
            initial = request("GET", draft_url, 200)
            assert initial["status"] == "clean"
            select_target(page, web + "/admin/packages/world/atp_earth/apply", run_id, branch_id)
            countries = page.locator("details.package-apply-group").filter(
                has=page.locator("summary").filter(has_text=re.compile(r"^countries\b")),
            )
            countries.get_by_role("checkbox", name=re.compile(r"\bCZE\b", re.I)).check()
            world_head = apply_package(
                page, draft_url, initial["base_saved_revision_id"],
                "I reviewed the exact selection, changes and target Branch.",
                "New Saved Revision saved.",
            )
            # The World editor keeps its local selection after Save. Open the
            # next Admin tool in its own tab instead of bypassing its exit guard.
            page = context.new_page()
            page.set_default_timeout(120_000)
            select_target(page, admin, run_id, branch_id)
            expect(page.get_by_role("heading", name="Preview and conflicts", exact=False)).to_be_visible()
            tour_head = apply_package(
                page, draft_url, world_head,
                "I reviewed the changes and confirm both historical reference packages.",
                "A new Saved Revision has been saved.",
            )
            document = _grand_slam_reference_fixture()
            importer = page.get_by_role("region", name="Grand Slam source import")
            picker = importer.get_by_label("Grand Slam Setup file (JSON)")
            add_source = importer.get_by_role("button", name="Preview Grand Slam import", exact=True)
            expect(add_source).to_be_disabled()
            picker.set_input_files({
                "name": "unrelated.json", "mimeType": "application/json",
                "buffer": b'{"package_type":"World"}',
            })
            expect(importer.get_by_role("alert")).to_have_text(
                "Choose a Grand Slam Setup with Category, Series and Calendar."
            )
            expect(add_source).to_be_disabled()
            incompatible = _grand_slam_reference_fixture()
            calendar = next(child for child in incompatible["children"] if child["package_type"] == "Calendar")
            occurrence = calendar["entities"][0]
            occurrence["source_entity_id"] = "atp_1995_grand_slam_australian_open"
            occurrence["payload"].update(
                reference_year=1995, start_date="1995-01-16", end_date="1995-01-29",
            )
            clean_before = request("GET", draft_url, 200)
            picker.set_input_files({
                "name": "grand-slam-outside-run.json", "mimeType": "application/json",
                "buffer": json.dumps(incompatible).encode("utf-8"),
            })
            with page.expect_response(
                lambda response: response.url == packages + "/grand-slam-reference/preview"
                and response.request.method == "POST"
            ) as invalid_preview:
                add_source.click()
            assert invalid_preview.value.status == 409, invalid_preview.value.text()
            expect(importer.get_by_role("alert")).to_contain_text("outside Run horizon")
            assert request("GET", draft_url, 200) == clean_before
            picker.set_input_files({
                "name": "grand-slam-1990-1991-test.json", "mimeType": "application/json",
                "buffer": json.dumps(document).encode("utf-8"),
            })
            with page.expect_response(
                lambda response: response.url == packages + "/grand-slam-reference/preview"
                and response.request.method == "POST"
            ) as previewed:
                add_source.click()
            assert previewed.value.status == 200, previewed.value.text()
            assert previewed.value.request.post_data_json["document"] == document
            reviewed = previewed.value.json()
            assert reviewed["saved_head_revision_id"] == tour_head
            assert reviewed["source_reference_only"] is True
            expect(importer.get_by_text("Validated main-draw windows: 8", exact=True)).to_be_visible()
            rows = importer.locator("tbody tr")
            expect(rows).to_have_count(8)
            titles = ["Australian Open", "Roland Garros", "Wimbledon", "US Open"] * 2
            for index, (year, _, start, end, week) in enumerate(GRAND_SLAM_MAIN_WINDOWS):
                season = year - 1989
                expect(rows.nth(index).get_by_role("cell")).to_have_text([
                    str(year), titles[index], f"{start} – {end}",
                    f"S{season}/W{week:02d}, S{season}/W{week + 1:02d}",
                ])
            assert request("GET", draft_url, 200) == clean_before
            rejected_confirm = request("POST", packages + "/grand-slam-reference/confirm", 409, {
                "document": incompatible,
                "command_id": "grand-slam-incompatible-calendar",
                "expected_head_revision_id": reviewed["saved_head_revision_id"],
                "expected_draft_version": reviewed["draft_version"],
                "expected_state_fingerprint": reviewed["current_state_fingerprint"],
                "expected_preview_fingerprint": reviewed["preview_fingerprint"],
            })
            assert "outside Run horizon" in rejected_confirm["detail"]
            assert request("GET", draft_url, 200) == clean_before
            approve = importer.get_by_label("I reviewed and approve the Grand Slam import.")
            confirm_source = importer.get_by_role(
                "button", name="Confirm Grand Slams into Working Draft", exact=True,
            )
            expect(confirm_source).to_be_disabled()
            approve.check()

            # A second operator stages a different package while this review is
            # displayed. Both the intervening Draft and the subsequent Saved
            # revision must survive an attempted stale Grand Slam confirmation.
            other_document = {
                "package_type": "Category", "package_id": "concurrent-review-control",
                "source_version": 1, "explicit_scope": ["test-category"],
                "entities": [{
                    "source_entity_id": "unrelated-category", "entity_kind": "category",
                    "scope": "test-category", "payload": {"name": "Concurrent review control"},
                }],
            }
            other_review = request("POST", packages + "/preview", 200, {"document": other_document})
            assert not (other_review["invalid"] or other_review["conflicts"] or other_review["unresolved"])
            other_staged = request("POST", packages + "/confirm", 200, {
                "document": other_document,
                "command_id": "concurrent-review-control",
                "expected_head_revision_id": other_review["saved_head_revision_id"],
                "expected_draft_version": other_review["draft_version"],
                "expected_state_fingerprint": other_review["current_state_fingerprint"],
                "expected_preview_fingerprint": other_review["preview_fingerprint"],
            })
            unrelated_draft = request("GET", draft_url, 200)
            assert unrelated_draft["status"] == "dirty"
            assert unrelated_draft["draft_version"] > reviewed["draft_version"]
            stale_draft = request("POST", packages + "/grand-slam-reference/confirm", 409, {
                "document": document,
                "command_id": "grand-slam-stale-draft",
                "expected_head_revision_id": reviewed["saved_head_revision_id"],
                "expected_draft_version": reviewed["draft_version"],
                "expected_state_fingerprint": reviewed["current_state_fingerprint"],
                "expected_preview_fingerprint": reviewed["preview_fingerprint"],
            })
            assert "stale" in stale_draft["detail"]
            assert request("GET", draft_url, 200) == unrelated_draft
            other_saved = request("POST", draft_url + "/save", 201, {
                "expected_draft_version": other_staged["draft_version"],
            })
            new_head = other_saved["saved_revision"]["revision_id"]
            assert new_head != tour_head
            unrelated_saved = request("GET", draft_url, 200)
            with page.expect_response(
                lambda response: response.url == packages + "/grand-slam-reference/confirm"
                and response.request.method == "POST"
            ) as stale_response:
                confirm_source.click()
            assert stale_response.value.status == 409, stale_response.value.text()
            assert "review is stale" in stale_response.value.json()["detail"]
            assert request("GET", draft_url, 200) == unrelated_saved
            expect(importer.get_by_text("The review is stale.", exact=False)).to_be_visible()
            expect(confirm_source).to_have_count(0)

            with page.expect_response(
                lambda response: response.url == packages + "/grand-slam-reference/preview"
                and response.request.method == "POST"
            ) as fresh:
                add_source.click()
            assert fresh.value.status == 200, fresh.value.text()
            reviewed = fresh.value.json()
            assert reviewed["saved_head_revision_id"] == new_head
            expect(approve).not_to_be_checked()
            expect(confirm_source).to_be_disabled()
            approve.check()
            with page.expect_response(
                lambda response: response.url == packages + "/grand-slam-reference/confirm"
                and response.request.method == "POST"
            ) as confirmed:
                confirm_source.click()
            assert confirmed.value.status == 200, confirmed.value.text()
            assert confirmed.value.request.post_data_json["document"] == document
            assert confirmed.value.request.post_data_json["expected_preview_fingerprint"] == reviewed["preview_fingerprint"]
            staged = confirmed.value.json()
            assert request("GET", draft_url, 200)["base_saved_revision_id"] == new_head
            page.get_by_role("combobox", name="Language / Jazyk").select_option("cs")
            panel = page.get_by_role("region", name="Grand Slamy v týdnech Runu (W52)")
            with page.expect_response(lambda response: response.url == preview_url) as pending:
                panel.get_by_role("button", name="Načíst uložené termíny Grand Slamů").click()
            assert pending.value.status == 409, pending.value.text()
            assert pending.value.json()["detail"]["message"] == (
                "Grand Slam Calendar Package is not in the Saved Revision"
            )
            expect(panel.get_by_role("alert")).to_be_visible()
            expect(panel.get_by_role("table")).to_have_count(0)
            page.screenshot(path=str(artifacts / "before-save.png"))
            importer = page.get_by_role("region", name="Import zdroje Grand Slamů")
            with page.expect_response(
                lambda response: response.url == draft_url + "/save"
                and response.request.method == "POST"
            ) as saved:
                importer.get_by_role("button", name="Uložit revizi Grand Slamů", exact=True).click()
            assert saved.value.status == 201, saved.value.text()
            assert saved.value.request.post_data_json["expected_draft_version"] == staged["draft_version"]
            saved_head = saved.value.json()["saved_revision"]["revision_id"]
            assert saved_head != new_head
            expect(importer.get_by_text("Zdroj Grand Slamů je uložený.", exact=False)).to_be_visible()
            context.close()

        with serve(backend, artifacts / "api.log", api + "/health"):
            draft_before = request("GET", draft_url, 200)
            assert draft_before["base_saved_revision_id"] == saved_head
            assert draft_before["status"] == "clean"
            page = browser.new_page()
            page.set_default_timeout(120_000)
            page.add_init_script("localStorage.setItem('squash-engine-language-v1', 'en')")
            select_target(page, admin, run_id, branch_id)
            panel = page.get_by_role("region", name="Grand Slams in Run weeks (W52)")
            with page.expect_response(lambda response: response.url == preview_url) as pending:
                panel.get_by_role("button", name="Preview Saved Grand Slam dates").click()
            response = pending.value
            assert response.status == 200, response.text()
            result = response.json()
            assert result["events"] == reviewed["reference_windows"]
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
            atp_counts = check_saved_atp_weeks(page, packages, saved_head)
            assert request("GET", draft_url, 200) == draft_before
            page.screenshot(path=str(artifacts / "after-restart.png"))
            (artifacts / "evidence.json").write_text(json.dumps({
                "before_save_http_status": 409, "after_restart": result,
                "rendered_rows": rows.count(), "working_draft_unchanged": True,
                "review_windows_match_saved_windows": True,
                "stale_draft_and_saved_head_rejected": True,
                "concurrent_saved_head": new_head,
                "atp_tour_rendered_rows_by_year": atp_counts,
                "world_saved_head": world_head, "world_selection": ["CZE"],
                "tour_saved_head": tour_head,
                "grand_slam_imported_and_saved_in_admin": True,
                "commit": os.environ.get("GITHUB_SHA"),
            }, indent=2), encoding="utf-8")
            browser.close()
    print("Chromium: ATP Earth, Tour and Grand Slams saved in Admin; 151 Tour and eight Grand Slam windows restored")


if __name__ == "__main__":
    main()
