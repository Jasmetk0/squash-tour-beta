"""Real Chromium + canonical Saved Product Run + SQLite exact-player comparison.

Uses a generated 64-player pool, reviewed initial-world and ranking Saves,
actual revision-bound public HTTP roster, exact IDs beyond the discovery
sample, real stale/missing source errors, CS/EN and read-only evidence.
This is the existing canonical Product Run store, not native L5 acceptance.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
API_PORT, WEB_PORT = 8024, 5173


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--chromium-executable", type=Path, help="optional system Chromium for local verification")
    args = parser.parse_args()
    work = Path(__file__).resolve().parents[2] / "work"
    root = args.root.resolve()
    if root.parent != work.resolve() or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", root.name
    ):
        raise ValueError("Acceptance fixture must be inside a fresh work/<case> directory")
    if args.serve:
        import uvicorn
        from beta_engine.main import create_app
        uvicorn.run(
            create_app(database_url=f"sqlite:///{root / 'viewer-exact.sqlite'}"),
            host="127.0.0.1", port=API_PORT, log_level="warning",
        )
        return

    from playwright.sync_api import expect, sync_playwright
    from scripts.native_tour_browser_acceptance import stop_process, wait_http
    from tests.api.test_initial_world_ranking_integration import _create_saved_world
    from tests.api.test_saved_revision_history_api import ApiServer, _request
    from tests.api.test_player_generation_calendar_gate import _dump
    from beta_engine.infrastructure.db.player_sporting_state import load_saved_sporting

    work.mkdir(exist_ok=True)
    root.mkdir(exist_ok=False)
    db = root / "viewer-exact.sqlite"
    database_url = f"sqlite:///{db}"
    private_fields = (
        "current_ovr", "potential_ovr", "current_form",
        "match_sharpness", "long_term_fatigue",
    )
    with ApiServer(database_url=database_url) as source:
        run_id, branch_id, revision, _ = _create_saved_world(
            source, root, suffix="exact-comparison-browser",
            with_ranking=True, population_size=64,
        )
        viewer = f"/viewer/runs/{quote(run_id, safe='')}"
        endpoint = viewer + "/public-comparison-players"
        status, saved_context = _request("GET", source.base_url + viewer + "/official-context")
        assert status == 200 and saved_context["resolution_version"] == "viewer_saved_revision_v2"
        assert saved_context["official_branch_id"] == branch_id
        assert saved_context["saved_head_revision_id"] == revision
        year, week = saved_context["current_season"], saved_context["current_week"]
        assert isinstance(year, int) and isinstance(week, int)
        assert 1 <= week <= 61
        query = urlencode({"expected_saved_revision_id": revision})
        status, roster = _request("GET", source.base_url + endpoint + "?" + query)
        assert status == 200 and roster["player_count"] == 64, (status, roster)
        assert roster["product_run_id"] == run_id and roster["viewer_branch_id"] == branch_id
        assert roster["week"] == week
        assert all(player[key] is None for player in roster["players"] for key in private_fields)
        assert _request("GET", source.base_url + viewer + "/players")[1] == roster
        a, b = roster["players"][0], roster["players"][50]
        assert a["player_id"] != b["player_id"]
        # Proof that private ratings exist in the Saved source, not a fixture
        # that simply never had any sensitive fields to begin with.
        history_url = (
            source.base_url + "/run-containers/" + quote(run_id, safe="")
            + "/branches/" + quote(branch_id, safe="") + "/saved-revisions"
        )
        status, history = _request("GET", history_url)
        assert status == 200
        revisions = [row["revision_id"] for row in history["saved_revisions"]]
        assert revisions[-1] == revision and len(revisions) >= 3
        status, latest = _request("GET", history_url + "/" + revision)
        assert status == 200
        sporting = load_saved_sporting(latest["payload"], run_id=run_id, branch_id=branch_id)
        assert sporting and len(sporting[-1].players) == 64
        assert all(row.ovr > 0 for row in sporting[-1].players)
        # Exact source errors are real HTTP responses, not Playwright mocks.
        stale_query = urlencode({"expected_saved_revision_id": revisions[-2]})
        assert _request("GET", source.base_url + endpoint + "?" + stale_query)[0] == 409
        assert _request("GET", source.base_url + "/viewer/runs/absent-run/public-comparison-players?" + query)[0] == 404
        (root / "published-roster.json").write_text(json.dumps(roster, indent=2))
    before = _dump(db)

    api = f"http://127.0.0.1:{API_PORT}"
    frontend = f"http://127.0.0.1:{WEB_PORT}"
    backend_log = (root / "backend.log").open("w")
    frontend_log = (root / "frontend.log").open("w")
    server = subprocess.Popen(
        [sys.executable, __file__, "--serve", "--root", str(root)],
        stdout=backend_log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    vite = subprocess.Popen(
        ["npm", "--prefix", "web", "run", "dev", "--",
         "--host", "127.0.0.1", "--port", str(WEB_PORT), "--strictPort"],
        env={**os.environ, "VITE_API_BASE_URL": api},
        stdout=frontend_log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    requests: list[tuple[str, str]] = []
    blocked: list[str] = []
    errors: list[str] = []
    try:
        wait_http(api + "/health", server)
        wait_http(frontend, vite)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=args.chromium_executable)
            context = browser.new_context(viewport={"width": 1400, "height": 1100})

            def local_only(route):
                parsed = urlsplit(route.request.url)
                if (parsed.scheme == "http" and parsed.hostname == "127.0.0.1"
                    and parsed.port in {API_PORT, WEB_PORT}):
                    route.continue_()
                else:
                    blocked.append(route.request.url)
                    route.abort()

            context.route("**/*", local_only)
            context.add_init_script(
                "localStorage.setItem('beta_engine:viewer_active_product_run_id', "
                + json.dumps(run_id) + ");"
                + "localStorage.setItem('beta_engine:viewer_context', "
                + json.dumps(json.dumps({
                    "selectedSeason": f"{year:04d}/{(year + 1) % 100:02d}", "selectedWeek": week,
                })) + ");"
                + "if (!localStorage.getItem('squash-engine-language-v1')) "
                + "localStorage.setItem('squash-engine-language-v1', 'en');"
            )
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda req: requests.append((req.method, req.url))
                    if req.url.startswith(api) else None)
            compare = frontend + "/viewer/players/compare"
            page.goto(compare)
            sample = page.get_by_role("list", name="Sample public players")
            expect(sample.get_by_role("listitem")).to_have_count(50, timeout=30000)
            expect(sample.get_by_role("link", name=b["player_id"], exact=True)).to_have_count(0)
            expect(sample.get_by_role("link", name=a["player_id"], exact=True)).to_be_visible()

            def exact_comparison():
                left = page.get_by_label("Player A", exact=True)
                right = page.get_by_label("Player B", exact=True)
                expect(left).to_be_visible(timeout=30000)
                expect(right).to_be_visible()
                expect(left).to_contain_text(a["player_id"])
                expect(left).to_contain_text(a["name"])
                expect(right).to_contain_text(b["player_id"])
                expect(right).to_contain_text(b["name"])
                expect(page.get_by_role("heading", name="Comparison Summary")).to_be_visible()
                diff = a["age"] - b["age"]
                expect(page.get_by_label("Comparison Summary differences")).to_contain_text(
                    f"{diff:+d}" if diff > 0 else str(diff)
                )
                expect(page.get_by_text(
                    "Detailed abilities and internal ratings are unavailable in this public view."
                )).to_be_visible()
                assert _dump(db) == before, "Viewer comparison wrote to SQLite"

            page.get_by_label("First player ID").fill(a["player_id"])
            page.get_by_label("Second player ID").fill(b["player_id"])
            page.get_by_role("button", name="Compare players").click()
            exact_comparison()
            # Exact bookmarked IDs must work independently of the discovery sample.
            pair = urlencode({"playerA": a["player_id"], "playerB": b["player_id"]})
            page.goto(compare + "?" + pair)
            exact_comparison()
            assert any(
                method == "GET" and urlsplit(url).path == endpoint
                and parse_qs(urlsplit(url).query) == {"expected_saved_revision_id": [revision]}
                for method, url in requests
            ), requests
            page.screenshot(path=str(root / "exact-comparison-en.png"), full_page=True)

            # A missing ID is absent from the actual full bound roster. Since
            # this contract now fetches a roster (not per-player legacy GETs),
            # the correct outcome is no partial comparison, not a fabricated 404.
            bogus = "definitely-not-a-real-player"
            assert not any(row["player_id"] == bogus for row in roster["players"])
            page.get_by_label("Second player ID").fill(bogus)
            page.get_by_role("button", name="Compare players").click()
            expect(page.get_by_role("alert")).to_contain_text(
                "One or both player IDs are absent from this Saved roster. No comparison is shown."
            )
            expect(page.get_by_label("Player A", exact=True)).to_have_count(0)
            expect(page.get_by_label("Player B", exact=True)).to_have_count(0)
            expect(page.get_by_role("heading", name="Comparison Summary")).to_have_count(0)
            assert _dump(db) == before
            page.screenshot(path=str(root / "missing-player-en.png"), full_page=True)
            page.get_by_label("Second player ID").fill(b["player_id"])
            page.get_by_role("button", name="Compare players").click()
            exact_comparison()

            page.evaluate("localStorage.setItem('squash-engine-language-v1', 'cs')")
            page.reload()
            expect(page.get_by_role("heading", name="Souhrn porovnání")).to_be_visible()
            expect(page.get_by_label("Hráč A", exact=True)).to_contain_text(a["player_id"])
            expect(page.get_by_label("Hráč B", exact=True)).to_contain_text(b["player_id"])
            expect(page.get_by_text(
                "Detailní schopnosti a interní hodnocení nejsou ve veřejném pohledu dostupné."
            )).to_be_visible()
            assert _dump(db) == before
            assert not errors, errors
            assert not blocked, blocked
            assert all(method == "GET" for method, _ in requests), requests
            assert not any(urlsplit(url).path.startswith("/runs/") and "/players" in urlsplit(url).path
                           for _, url in requests), requests
            page.screenshot(path=str(root / "exact-comparison-cs.png"), full_page=True)
            (root / "evidence.json").write_text(json.dumps({
                "source": "canonical Saved Product Run + persisted SQLite, not native L5",
                "run_id": run_id, "viewer_branch_id": branch_id, "revision_id": revision,
                "total_players": roster["player_count"], "discovery_sample": 50,
                "a": a["player_id"], "b_beyond_first_50": b["player_id"],
                "revision_bound_get": True, "missing_id_no_partial_pair": True,
                "stale_revision_http_409": True, "unknown_run_http_404": True,
                "private_ratings_redacted": True, "languages": ["en", "cs"],
                "sqlite_unchanged": True, "no_mutations": True,
                "legacy_player_fallback": False, "browser_errors": errors,
                "untrusted_external_requests": blocked,
            }, indent=2))
            browser.close()
    finally:
        stop_process(vite)
        stop_process(server)
        frontend_log.close()
        backend_log.close()


if __name__ == "__main__":
    main()
