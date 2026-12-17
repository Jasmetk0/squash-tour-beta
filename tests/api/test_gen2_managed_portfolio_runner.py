"""Generated managed portfolio admissions, actual CLI play and anchor-free replay."""

from tests.api.test_gen2_managed_auto_runner import invoke
from tests.support.gen2_http import run_cli
from tests.support.gen2_managed import call, create, route, serve_managed

PROFILE = "synthetic-w52-entry-portfolio-v1"


def test_managed_cli_can_play_two_owned_portfolio_editions(tmp_path):
    root = tmp_path / "owned"
    flags = ("--execute-reviewed", "--confirm-results")
    with serve_managed(root) as (client, base, _):
        capability = call(client, "GET", f"/admin/gen2/profiles/{PROFILE}", 200).json()
        assert capability["entry_portfolio"] is True and capability["cli_only"] is True
        assert capability["edition_portfolio"] == [
            {"edition_id": "synthetic-portfolio-a", "label": "Generated native portfolio A"},
            {"edition_id": "synthetic-portfolio-b", "label": "Generated native portfolio B"},
        ]
        ordinary = call(client, "GET", "/admin/gen2/capabilities", 200).json()["profiles"]
        assert PROFILE not in {profile["id"] for profile in ordinary}
        career = create(client, "Two signed automatic Editions", PROFILE, "bounded-managed-portfolio")
        url = route(career, "calendar-tour")
        birth = call(client, "GET", url, 200).json()
        editions = ("synthetic-portfolio-a", "synthetic-portfolio-b")
        first = invoke(base, career, birth["saved_head_revision_id"], budget=2, target=9, flags=flags)
        assert first["reason"] == "step_budget" and first["ordinal"] == 1
        assert first["steps"][0]["command_id"] == "native-portfolio:schedule:0:1"
        announced = call(client, "GET", url, 200).json()
        assert announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == list(editions)
        report = invoke(base, career, first["saved_head"], budget=9, target=9, flags=flags)
        assert report["reason"] == "step_budget" and report["ordinal"] < 9
    with serve_managed(root) as (client, base, _):
        finale = invoke(base, career, report["saved_head"], budget=30, target=9, flags=flags)
        assert finale["reason"] == "target_reached"
        view = call(client, "GET", url, 200).json()
        assert view["saved"] and view["saved_head_revision_id"] == finale["saved_head"]
        for edition in editions:
            evidence = view["edition_evidence"][edition]
            assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
            assert len(evidence["results"]) == 7
    (database,) = root.rglob("career.sqlite")
    replay = run_cli("audit", database, "--run", career["run_id"], "--branch", career["branch_id"])
    steps = first["steps"] + report["steps"] + finale["steps"]
    assert sum(step["action"] == "next-slot" for step in steps) == 8
    assert replay["anchor"] == "not-used" and replay["steps"] == len(steps)
    assert replay["head"] == finale["saved_head"]
