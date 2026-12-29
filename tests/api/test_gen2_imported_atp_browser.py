"""Opt-in Full import, cold adoption, completion and standings through the real Admin."""
import json
import os
from pathlib import Path
import subprocess

import pytest

from tests.support.atp_template_archive import write
from tests.support.gen2_http import invoke
from tests.support.gen2_managed import call, played_evidence, route, serve_managed

SCRIPT = Path(__file__).resolve().parents[2] / "web/scripts/atp-template-browser.mjs"
PHASES = {"draft": (1, 0), "opening": (1, 2), "play": (3, 10), "cutoff": (11, 8), "finals": (12, 9), "cold": (12, 0)}
LIVE_PHASES = {**PHASES, "opening": (2, 3), "play": (4, 10), "cutoff": (11, 7)}
pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance"),
]


def _browser(root, archive, phase, opening="prestart"):
    assert opening in ("live", "prestart")
    week, actions = (LIVE_PHASES if opening == "live" else PHASES)[phase]
    with serve_managed(root, web=True) as (client, base, _):
        process = subprocess.run(
            ["node", str(SCRIPT), base, phase, str(archive), opening], check=True,
            stdout=subprocess.PIPE, text=True, timeout=1800,
        )
        report = json.loads(process.stdout)
        assert report["opening"] == opening
        assert report["phase"] == phase and report["actions"] == actions
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert (report["run"], report["branch"]) == (run["run_id"], run["branch_id"])
        url = route(run, "calendar-tour")
        view = call(client, "GET", url, 200).json()
        assert view["saved"] is (phase != "draft")
        assert view["saved_head_revision_id"] == report["head"]
        assert view["imported_w52"]["profile_id"] == f"synthetic-w52-atp-{opening}-finals-v1"
        assert view["state"]["week"]["week"] == week
        if phase == "draft":
            assert [row["edition"]["edition_id"] for row in view["state"]["editions"]] == ["synthetic-finals"]
            assert view["pending_auto_entry"]["stage"] == "schedule"
        if phase == "opening":
            assert len(view["next_slot"]["matches"]) == 8
        if phase == "cutoff":
            assert view["pending_auto_entry"]["stage"] == "finals-admission"
        if phase in ("finals", "cold"):
            totals = {}
            for name, count, players in (("synthetic-template-open", 39, 40), ("synthetic-finals", 15, 8)):
                proof = played_evidence(client, url, view, name)
                assert len(proof["matches"]) == count and len(proof["results"]) == players
                assert len({m["match_id"] for m in proof["matches"]}) == count
                assert all(row["rally_count"] > 0 for row in proof["matches"])
                for row in proof["results"]:
                    pid = row["player_id"]
                    totals[pid] = totals.get(pid, 0) + row["main_points"] + row["qualification_points"]
            ranking = view["state"]["rankings"][-1]
            assert ranking["week"] == {"season_index": 0, "week": 12}
            assert {r["player_id"]: r["points"] for r in ranking["rows"] if r["points"]} == {
                pid: amount for pid, amount in totals.items() if amount
            }
        print("Browser confirmed", report, flush=True)
        return report


def _audit(root, final):
    db, = root.rglob("career.sqlite")
    result = subprocess.run(
        invoke("audit", db, "--run", final["run"], "--branch", final["branch"]),
        check=True, stdout=subprocess.PIPE, text=True, timeout=1200,
    )
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["head"] == final["head"]
    expected = LIVE_PHASES if final["opening"] == "live" else PHASES
    assert audit["steps"] == audit["revisions"] == sum(n for _, n in expected.values()) == 29
    print("Original-root browser Replay", audit["steps"], flush=True)


@pytest.mark.parametrize("opening", ["prestart", "live"])
def test_import_play_main_and_finals_across_browser_restarts(tmp_path, opening):
    archive = tmp_path / f"{opening}.sqg2"
    root = tmp_path / "managed"
    write(opening, archive)
    results = [_browser(root, archive, phase, opening) for phase in PHASES]
    assert results[0]["head"] != results[1]["head"]
    assert results[-2]["head"] == results[-1]["head"]
    _audit(root, results[-1])
