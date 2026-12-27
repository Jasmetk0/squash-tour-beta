"""A reviewed, synthetic W52 package through the managed Admin, not a local file import."""
import os

import pytest

from tests.api.test_gen2_managed_auto_runner import invoke
from tests.api.test_gen2_managed_campaign_browser import browser
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed

KEY = "synthetic-w52-atp-two-seasons-v1"
DIGEST = "6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77"


@pytest.mark.pr_critical
def test_managed_recipe_matches_two_season_acceptance():
    from beta_engine.experiment_gen2 import managed_profiles, managed_w52_campaign
    from tests.support.ordinary_campaign_stage import _campaign

    profile = managed_profiles.resolve_profile(KEY)
    assert managed_w52_campaign.selection(profile.clock) == _campaign()
    assert (profile.population, profile.seed, profile.clock.season_count) == (592, 802, 3)
    assert managed_profiles.package(profile).source_fingerprint == DIGEST
    assert managed_profiles.package(profile) is not managed_profiles.package(profile)
    with pytest.raises(ValueError):
        managed_profiles.resolve_profile(KEY+"-other")


@pytest.mark.pr_critical
def test_managed_w52_entry_review_uses_the_run_calendar():
    from beta_engine.experiment_gen2 import managed_profiles

    profile = managed_profiles.resolve_profile(KEY).capability()
    events = {item["edition_id"]: item["w52_review"] for item in profile["edition_portfolio"]}
    rules = {item["edition_id"]: item["w52_rules"] for item in profile["edition_portfolio"]}
    assert rules["synthetic-large-0-1"] == {
        "main_seeds": 32, "main_byes": 0, "main_wc": 8, "qualification_wc": 8,
        "decision_slots": 2, "champion_points": 100,
    }
    assert rules["synthetic-padded-1"] == {
        "main_seeds": 2, "main_byes": 2, "main_wc": 0, "qualification_wc": 0,
        "decision_slots": 2, "champion_points": 100,
    }
    assert rules["synthetic-large-1-4"]["champion_points"] == 111
    assert len(events) == 10
    assert events["synthetic-large-1-1"] == {
        "main_open": 50, "main_close": 51, "ranking": 51, "qualification_close": 52,
        "draw": 54, "qualification": 55, "main_start": 56, "main_end": 56,
        "qualification_size": 128, "qualifier_spots": 16, "main_size": 128,
    }
    assert events["synthetic-padded-0"]["qualification_size"] == 6
    last = events["synthetic-large-1-4"]
    assert (last["qualification_size"], last["qualifier_spots"]) == (192, 24)
    assert (last["qualification"], last["main_start"], last["main_end"]) == (101, 102, 103)
    assert managed_profiles.resolve_profile(KEY).capability() == profile


def _review(client):
    capability = call(client, "GET", "/admin/gen2/capabilities", 200).json()
    profile = call(client, "GET", f"/admin/gen2/profiles/{KEY}", 200).json()
    assert KEY not in {item["id"] for item in capability["profiles"]}
    assert profile["source_fingerprint"] == DIGEST
    members = profile["edition_portfolio"]
    assert len({member["edition_id"] for member in members}) == 10
    assert members[1]["edition_id"] == "synthetic-padded-0"
    assert members[5]["edition_id"] == "synthetic-large-1-1"
    initial = {"display_name": "Synthetic native W52", "profile_id": KEY}
    for change in (dict(package_path="test.json"), dict(seed=123), dict(profile_id=KEY+"-other")):
        call(client, "POST", "/admin/gen2/runs/preview", 422, data={**initial, **change})
    stale = dict(initial, preview_fingerprint="e"*64, command_id="different-preview")
    call(client, "POST", "/admin/gen2/runs/confirm", 409, data=stale)
    assert call(client, "GET", "/admin/gen2/runs", 200).json()["runs"] == []
    return create(client, initial["display_name"], KEY, "two-season-review")


@pytest.mark.smoke
def test_managed_two_seasons_through_first_draw(tmp_path):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, base, _):
        run = _review(client)
        url = route(run, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        first = invoke(base, run, birth["saved_head_revision_id"], budget=64, target=8,
                       flags=("--execute-reviewed", "--confirm-results"))
        assert first["reason"] == "target_reached"
        saved = call(client, "GET", url, 200).json()
        assert first["saved_head"] == saved["saved_head_revision_id"] and saved["saved"]
        editions = saved["state"]["editions"]
        assert len(editions) == 10
        bound, = [e["canonical_binding"] for e in editions if e.get("canonical_binding")]
        assert bound["draw_input"]["event_id"] == "synthetic-large-0-1"
        assert len(bound["draw_input"]["qualification_player_ids"]) == 128
    with serve_managed(root) as (client, _, __):
        cold = call(client, "GET", url, 200).json()
        assert cold["tour_fingerprint"] == saved["tour_fingerprint"]
        assert cold["state"]["editions"] == editions
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert replay["anchor"] == "not-used" and replay["head"] == first["saved_head"]


@pytest.mark.smoke
@pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance")
def test_managed_atp_review_save_and_restart(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, "tour-atp-create")
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["profile_id"] == KEY
        before = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert before["saved"] and len(before["state"]["editions"]) == 10
    with serve_managed(root, web=True) as (client, base, _):
        after = browser(base, "tour-atp-reopen")
        assert after["saved"] == created["saved"] and after["writes"] == 0
        _check_saved_viewer(client, run, before)
        assert call(client, "GET", route(run, "calendar-tour"), 200).json()["tour_fingerprint"] == before["tour_fingerprint"]


def _check_saved_viewer(client, run, before):
    """The Admin can select the last S2 event. Public W2 readers cannot discover its entries."""
    viewer = f"/viewer/gen2/runs/{run['run_id']}"
    ranking = call(client, "GET", viewer + "/ranking", 200).json()
    assert ranking["revision_id"] == before["saved_head_revision_id"]
    assert ranking["viewer_branch_id"] == run["branch_id"]
    assert ranking["ranking_week"] == {"season_index": 0, "week": 2}
    history = viewer + "/entry-history?edition_id="
    future = "synthetic-large-1-4"
    hidden = call(client, "GET", history + future, 200).json()
    unknown = call(client, "GET", history + "unknown-edition", 200).json()
    assert hidden == {**unknown, "edition_id": future}
    assert hidden["rows"] == []
