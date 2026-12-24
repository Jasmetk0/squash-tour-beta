"""Opt-in real managed Admin campaign acceptance."""

import json
import os
import subprocess

import pytest

from tests.api.test_gen2_managed_browser import PROJECT
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, route, serve_managed

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance"),
]


def browser(base, phase):
    result = subprocess.run(
        ["node", str(PROJECT / "web/scripts/gen2-managed-browser.mjs"), base, phase],
        check=True, stdout=subprocess.PIPE, text=True, timeout=360,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize(("phase", "weeks"), [("tour-campaign", (4, 8)), ("tour-calendar", (5, 10))])
def test_managed_campaign_explicit_entries_shared_slots_and_restart(tmp_path, phase, weeks):
    assert (PROJECT / "web/dist/index.html").is_file()
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, phase)
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        state = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert state["saved"] and state["state"]["week"]["week"] == weeks[-1] + 2
        assert state["saved_head_revision_id"] == created["saved"]
        published_points = {}
        for week in weeks:
            evidence = [state["edition_evidence"][f"synthetic-reviewed-w{week:02d}-{suffix}"] for suffix in ("a", "b")]
            assert all(len(item["matches"]) == 6 and item["results"] for item in evidence)
            fields = [
                {m[key] for m in item["matches"] for key in ("player_a_id", "player_b_id")}
                for item in evidence
            ]
            assert not fields[0] & fields[1]
            for item in evidence:
                assert all(row["rally_count"] for row in item["matches"])
                q_winner = next(row["winner_player_id"] for row in item["matches"] if row["slot"] == 2)
                opening_main = {row[key] for row in item["matches"] if row["slot"] == 3
                                for key in ("player_a_id", "player_b_id")}
                assert q_winner in opening_main
                for award in item["results"]:
                    pid = award["player_id"]
                    published_points[pid] = published_points.get(pid, 0) + award["qualification_points"] + award["main_points"]
        assert sum(published_points.values()) == 924
        assert {row["player_id"]: row["points"] for row in state["state"]["rankings"][-1]["rows"] if row["points"]} == {
            pid: points for pid, points in published_points.items() if points
        }
    with serve_managed(root, web=True) as (_, base, _):
        reopened = browser(base, phase + "-reopen")
    assert created == {**reopened, "writes": created["writes"]}
    assert created["writes"] and not reopened["writes"]
    (database,) = root.rglob("career.sqlite")
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == created["saved"]



def test_managed_automatic_entry_never_needs_manual_field_and_restarts(tmp_path):
    root = tmp_path / "managed"
    with serve_managed(root, web=True) as (client, base, _):
        deferred = browser(base, "tour-auto-entry-defer")
        (run,) = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        tour = route(run, "calendar-tour")
        opening = call(client, "GET", tour, 200).json()
        assert opening["saved"] and opening["saved_head_revision_id"] == deferred["saved"]
        assert opening["state"]["editions"] == []
        (idea,) = call(client, "GET", tour + "/edition-drafts", 200).json()["saved"]
        assert idea["draft"]["seed"] is None and idea["public_stage"] == "hidden"
    with serve_managed(root, web=True) as (client, base, _):
        created = browser(base, "tour-auto-entry")
        state = call(client, "GET", tour, 200).json()
        (repaired,) = call(client, "GET", tour + "/edition-drafts", 200).json()["saved"]
        assert repaired["draft"] == idea["draft"] | {"seed": 41}
        assert repaired["public_stage"] == "hidden" and "simulate" in repaired["blocked_operations"]
        assert "synthetic-future-tournament" not in state["edition_evidence"]
        assert state["saved"] and state["state"]["week"]["week"] == 8
        events = state["edition_evidence"]["synthetic-automatic-entry"]
        matches = events["matches"]
        assert len(matches) == 6 and all(match["rally_count"] for match in matches)
        qualifier = next(match["winner_player_id"] for match in matches if match["slot"] == 2)
        assert any(qualifier in {row["player_a_id"], row["player_b_id"]} for row in matches if row["slot"] == 3)
        expected = {row["player_id"]: row["qualification_points"] + row["main_points"] for row in events["results"]}
        ranked = state["state"]["rankings"][-1]
        assert all(row["points"] == expected.get(row["player_id"], 0) for row in ranked["rows"])
    with serve_managed(root, web=True) as (_, base, _):
        cold = browser(base, "tour-auto-entry-reopen")
    assert created == {**cold, "writes": created["writes"]}
    assert created["writes"] and not cold["writes"]
    (database,) = root.rglob("career.sqlite")
    audit = run_cli("audit", database, "--run", run["run_id"], "--branch", run["branch_id"])
    assert audit["anchor"] == "not-used" and audit["head"] == created["saved"]
