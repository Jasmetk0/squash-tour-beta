"""Actual signed portfolio Draws, real qualification and no withdrawal write."""

from urllib.parse import urlencode

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.support.gen2_http import call

EDITION = "synthetic-portfolio-a"


def review_url(tour, view, slot, **changed):
    row = next(item for item in view["state"]["editions"] if item["edition"]["edition_id"] == EDITION)
    options = {
        "expected_revision_id": view["saved_head_revision_id"], "edition_id": EDITION,
        "physical_slot_index": slot, "expected_draw_fingerprint": canonical_hash(row["draw"]),
    }
    return tour.url + "/post-draw-withdrawal-review?" + urlencode({**options, **changed})


def test_exact_saved_main_slot_review_is_read_only_through_real_q_and_main(tmp_path):
    career = entry_career(tmp_path)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        initial = tour.view()
        first = next(item for item in initial["state"]["editions"] if item["edition"]["edition_id"] == EDITION)
        pair = first["draw"]["main"]["slots"]
        direct = next(row["slot_index"] for row in pair if row["player_id"] is not None)
        qualifier = next(row["slot_index"] for row in pair if row["entrant_kind"] == "qualifier_placeholder")
        unavailable_url = review_url(tour, initial, direct)
        unavailable = call("GET", unavailable_url, 200)
        assert not unavailable["can_execute"]
        assert unavailable["qualification_status"] == "qualification_not_started"
        assert unavailable["disposition"] == "replacement_review_blocked"
        assert unavailable["lucky_loser_order"] is None
        assert call("GET", f"{unavailable_url}&physical_slot_index={direct}", 422)
        assert call("GET", review_url(tour, initial, direct, expected_draw_fingerprint="0" * 64), 409)
        assert call("GET", review_url(tour, initial, direct, edition_id="other-edition"), 409)
        assert call("GET", review_url(tour, initial, 999), 409)
        assert tour.view() == initial

        tour.step("next-slot", "qualification-r1")
        call("GET", unavailable_url, 409)  # cannot mistake unsaved Qualification for frozen order
        partial = tour.save()
        call("GET", unavailable_url, 409)
        partial_review = call("GET", review_url(tour, partial, direct), 200)
        assert partial_review["qualification_status"] == "qualification_in_progress"

        tour.step("next-slot", "qualification-r2")
        qualified = tour.save()
        tested_url = review_url(tour, qualified, direct)
        body = call("GET", tested_url, 200)
        assert body["saved_revision_id"] == qualified["saved_head_revision_id"]
        assert body["qualification_status"] == "qualification_order_bound", body
        assert body["disposition"] == "availability_and_policy_required"
        assert body["lucky_loser_order"]["candidates"]
        candidates = body["lucky_loser_order"]["candidates"]
        assert [row["qualification_round_reached"] for row in candidates] == [2, 1, 1]
        assert candidates[1]["tournament_ranking"] < candidates[2]["tournament_ranking"]
        assert not body["draw_freeze_inferred"] and not body["availability_evaluated"]
        assert body["replacement_cutoff"]["played_matches"] == []
        assert body["review_fingerprint"] == canonical_hash({k: v for k, v in body.items() if k != "review_fingerprint"})
        qualified_body = call("GET", review_url(tour, qualified, qualifier), 200)
        assert qualified_body["physical_main_slot"]["player_id"]
        assert qualified_body["replacement_cutoff"]["played_matches"] == []  # Q alone never closes Main cutoff
        assert qualified_body["disposition"] == "availability_and_policy_required"
        assert qualified_body["review_fingerprint"] != body["review_fingerprint"]
        assert tour.view() == qualified

    with career.serve() as tour:
        assert call("GET", review_url(tour, qualified, direct), 200) == body
        tour.step("next-slot", "main-r1")
        played = tour.save()
        call("GET", review_url(tour, qualified, direct), 409)
        played_review = call("GET", review_url(tour, played, direct), 200)
        assert played_review["disposition"] in {"walkover_required", "already_eliminated"}
        assert len(played_review["replacement_cutoff"]["played_matches"]) == 1
        assert played_review["lucky_loser_order"] is None and not played_review["can_execute"]
        assert tour.view() == played
    audit = career.audit()
    assert audit["head"] == played["saved_head_revision_id"] and audit["steps"] == 22


def test_managed_route_resolves_ranked_review_without_write_surface(tmp_path):
    from types import SimpleNamespace

    from tests.api.test_gen2_managed_auto_runner import invoke
    from tests.support import gen2_managed as managed

    root = tmp_path / "owned"
    with managed.serve_managed(root) as (client, base, _):
        run = managed.create(client, "Read-only post-Draw review", "synthetic-w52-entry-portfolio-v1", "post-draw-review")
        route = managed.route(run, "calendar-tour")
        birth = managed.call(client, "GET", route, 200).json()
        invoke(base, run, birth["saved_head_revision_id"], budget=21, target=9, flags=("--execute-reviewed",))
        before = managed.call(client, "GET", route, 200)
        saved = before.json()
        row = next(item for item in saved["state"]["editions"] if item["edition"]["edition_id"] == EDITION)
        direct = next(item["slot_index"] for item in row["draw"]["main"]["slots"] if item["player_id"] is not None)
        url = review_url(SimpleNamespace(url=route), saved, direct)
        response = managed.call(client, "GET", url, 200)
        assert response.headers["X-Gen2-Managed-Snapshot"] == before.headers["X-Gen2-Managed-Snapshot"]
        assert response.json()["qualification_status"] == "qualification_order_bound"
        assert not response.json()["can_execute"]
        managed.call(client, "POST", url, 404, data={}, snapshot=before.headers["X-Gen2-Managed-Snapshot"])
        assert managed.call(client, "GET", route, 200).json() == saved


def test_managed_browser_read_only_candidates_from_saved_qualification(tmp_path):
    import os
    import subprocess

    import pytest

    from tests.api.test_gen2_managed_auto_runner import invoke
    from tests.api.test_gen2_managed_browser import PROJECT
    from tests.support import gen2_managed as managed

    if os.environ.get("SQUASH_MANAGED_BROWSER") != "1":
        pytest.skip("Explicit local Chromium acceptance")
    assert (PROJECT / "web/dist/index.html").is_file()
    with managed.serve_managed(tmp_path / "owned", web=True) as (client, base, _):
        run = managed.create(client, "Browser portfolio review", "synthetic-w52-entry-portfolio-v1", "browser-review")
        route = managed.route(run, "calendar-tour")
        birth = managed.call(client, "GET", route, 200).json()
        invoke(base, run, birth["saved_head_revision_id"], budget=21, target=9, flags=("--execute-reviewed",))
        response = managed.call(client, "GET", route, 200)
        saved = response.json()
        row = next(item for item in saved["state"]["editions"] if item["edition"]["edition_id"] == EDITION)
        direct = next(item["slot_index"] for item in row["draw"]["main"]["slots"] if item["player_id"] is not None)
        assert saved["post_draw_withdrawal_review"]["editions"][EDITION]["draw_fingerprint"] == canonical_hash(row["draw"])
        subprocess.run(["node", str(PROJECT / "web/scripts/gen2-managed-post-draw-browser.mjs"), base, run["run_id"],
                        run["branch_id"], str(direct)], check=True, timeout=100)
        fresh = managed.call(client, "GET", route, 200)
        assert fresh.json() == saved and fresh.headers["X-Gen2-Managed-Snapshot"] == response.headers["X-Gen2-Managed-Snapshot"]
