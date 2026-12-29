"""Play and publish two simultaneous templates from a Full transfer after two LL offers."""
import json
import os
from pathlib import Path
import subprocess

import pytest

from tests.api.test_gen2_concurrent_template_seats import SHORT, _published
from tests.api.test_gen2_imported_dense_atp import PROFILE
from tests.api.test_gen2_rolling_w52_publications import FIRST
from tests.support.atp_dense_archive import build
from tests.support.gen2_http import invoke
from tests.support.gen2_managed import call, played_evidence, route, serve_managed

SCRIPT = Path(__file__).resolve().parents[2] / "web/scripts/atp-template-browser.mjs"
FOLLOW = {"q": (2, 2), "entry": (2, 2), "main": (3, 8), "cold": (3, 0)}
PHASES = {"repair": (1, 0), **FOLLOW}
OFFERS = {"offers": (1, 0), "save-offers": (1, 1), **FOLLOW}
FRESH = {"birth": (1, 2), "join": (1, 5), **FOLLOW}
pytestmark = [
    pytest.mark.smoke,
    pytest.mark.skipif(os.environ.get("SQUASH_MANAGED_BROWSER") != "1", reason="Explicit local Chromium acceptance"),
]


def _publication(client, url, view, bindings):
    evidence = {k: played_evidence(client, url, view, k) for k in FIRST}
    seats = bindings[0].get("main_repair", {}).get("seats", [])
    assert [len(row["results"]) for row in evidence.values()] == [39 if seats else 40, 60]
    slots = {1: [[], [], []], 2: [[], [], [], [], []]}
    for event in evidence.values():
        for match in event["matches"]:
            week, slot = match["week"], match["slot"]
            assert week["season_index"] == 0 and slot > 0
            slots[week["week"]][slot-1].append(match["match_id"])
    q, main = slots[1], slots[2]
    assert [len(g) for g in q + main] == [24, 12, 4, 28, 16, 8, 4, 2]
    _published({**view, "edition_evidence": evidence}, bindings, q, main, SHORT)
    feature = evidence[next(iter(FIRST))]
    for seat in seats:
        match, = (m for m in feature["matches"] if m["match_id"] == seat["elimination_match_id"])
        assert {match["player_a_id"], match["player_b_id"]} == {match["winner_player_id"], seat["replacement"]}
        assert match["winner_player_id"] != seat["replacement"] and seat["elimination_match_id"] in q[1]
        assert sum(r["player_id"] == seat["replacement"] for r in feature["results"]) == 1
    assert view["state"]["rankings"][-1]["week"] == {"season_index": 0, "week": 3}


def _reviewed_bindings(root, phase, view, original):
    """Keep the original Draw as the control through Draft recovery and publication."""
    record = root.parent / "offer-bindings.json"
    if phase != "offers":
        return json.loads(record.read_bytes())
    editions = {e["edition"]["edition_id"]: e for e in view["state"]["editions"]}
    bindings = [editions[k]["canonical_binding"] for k in FIRST]
    assert [b["draw_input"] for b in bindings] == [original[k]["draw_input"] for k in FIRST]
    centre, side = (editions[k]["draw"] for k in FIRST)
    assert side == original["synthetic-side"]["draw"] and not bindings[1].get("main_repair")
    repair = bindings[0]["main_repair"]
    assert repair["revision_id"] == view["saved_head_revision_id"]
    assert [s["previous"]["slot_index"] for s in repair["seats"]] == [1, 5]
    before = original["synthetic-centre"]["draw"]
    assert centre["qualification_sections"] == before["qualification_sections"]
    for old, new in zip(before["main"]["slots"], centre["main"]["slots"], strict=True):
        if old["slot_index"] not in (1, 5):
            assert new == old
            continue
        i = 0 if old["slot_index"] == 1 else 1
        place = repair["seats"][i]
        assert place["previous"] == old and new["player_id"] == place["replacement"]
        assert new["seed_number"] is None and not new["is_seed_protected"]
        assert new["lucky_loser_placeholder_id"] == f"LL{i+1}"
    receipt = view["state"]["receipts"][-1]
    assert receipt["result"]["template_seats"] == repair
    assert receipt["request"]["explicit_confirmation"] is True
    answers = receipt["request"]["command"]["data"]["window"]["responses"]
    assert [r["status"] for r in answers] == ["declined", "unavailable"] + ["available"] * 10
    assert [s["replacement"] for s in repair["seats"]] == [r["player_id"] for r in answers[2:4]]
    with record.open("x") as stream:
        json.dump(bindings, stream)
    return bindings


def _browser(root, archive, phase):
    fresh = archive.name == "dense.sqg2"
    manual = archive.name == "dense-offers.sqg2"
    opening = "dense-offers" if manual else "dense-start" if fresh else "dense"
    if fresh or manual:
        original = json.loads(archive.with_name("opening.json").read_bytes())["prestart_draws"]
        bindings = [original[k] for k in FIRST]
    else:
        source = json.loads(archive.with_name("saved.json").read_bytes())
        original = {e["edition"]["edition_id"]: e for e in source["state"]["editions"]}
        bindings = [original[k]["canonical_binding"] for k in FIRST]
        assert len(bindings[0]["main_repair"]["seats"]) == 2 and not bindings[1].get("main_repair")
    week, actions = (OFFERS if manual else FRESH if fresh else PHASES)[phase]
    with serve_managed(root, web=True) as (client, base, _):
        result = subprocess.run(
            ["node", str(SCRIPT), base, phase, str(archive), opening], check=True,
            stdout=subprocess.PIPE, text=True, timeout=1800,
        )
        report = json.loads(result.stdout)
        assert report["opening"] == opening and report["phase"] == phase and report["actions"] == actions
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert (report["run"], report["branch"]) == (run["run_id"], run["branch_id"])
        url = route(run, "calendar-tour")
        view = call(client, "GET", url, 200).json()
        assert view["saved"] == (phase != "offers") and view["saved_head_revision_id"] == report["head"]
        assert view["imported_w52"]["profile_id"] == PROFILE and view["imported_w52"]["status"] == "ready"
        assert view["state"]["week"]["week"] == week
        if manual:
            bindings = _reviewed_bindings(root, phase, view, original)
            if phase == "save-offers":
                assert bindings[0]["main_repair"]["revision_id"] != view["saved_head_revision_id"]
        if phase == "repair":
            assert view["saved_head_revision_id"] == source["saved_head_revision_id"]
            assert view["tour_fingerprint"] == source["tour_fingerprint"]
            assert view["next_slot"]["remaining"] == 4 and len(view["state"]["editions"]) == 137
        if phase == "birth":
            assert view["pending_auto_entry"]["edition_id"] == "synthetic-side"
            assert view["next_slot"]["remaining"] == 8
        if phase == "join":
            assert view["next_slot"]["remaining"] == 4 and len(view["state"]["editions"]) == 137
        if week < 3:
            current = {e["edition"]["edition_id"]: e for e in view["state"]["editions"]}
            if fresh:
                for k in FIRST:
                    if phase == "birth" and k == "synthetic-side":
                        assert k not in current
                        continue
                    assert current[k]["canonical_binding"]["draw_input"] == original[k]["draw_input"]
                    assert current[k]["draw"] == original[k]["draw"]
            else:
                assert [current[k]["canonical_binding"] for k in FIRST] == bindings
        if phase == "q":
            assert view["pending_auto_entry"]["stage"] == "decide" and view["entry_portfolio"]["saved_slot"] == [0, 2]
        if phase == "entry":
            assert not view.get("pending_auto_entry") and view["entry_portfolio"]["saved_slot"] == [1, 2]
            assert view["next_slot"]["remaining"] == 28
        if week == 3:
            _publication(client, url, view, bindings)
        print("Browser confirmed", report, flush=True)
        return report


def _audit(root, final):
    database, = root.rglob("career.sqlite")
    result = subprocess.run(
        invoke("audit", database, "--run", final["run"], "--branch", final["branch"]),
        check=True, stdout=subprocess.PIPE, text=True, timeout=1800,
    )
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["head"] == final["head"]
    expected = 19 if final["opening"] == "dense-start" else 20
    assert audit["steps"] == audit["revisions"] == expected
    print("Original-root browser Replay", audit["steps"], flush=True)


@pytest.mark.parametrize("fresh", [True, False], ids=["two-adoptions", "two-replacements"])
def test_play_two_openings_from_a_full_dense_transfer(tmp_path, fresh):
    fixture, root = tmp_path / "fixture", tmp_path / "managed"
    build(fixture, opening_only=fresh)
    archive = fixture / ("dense.sqg2" if fresh else "dense-repaired.sqg2")
    results = [_browser(root, archive, phase) for phase in (FRESH if fresh else PHASES)]
    assert results[-2]["head"] == results[-1]["head"]
    _audit(root, results[-1])


def test_confirm_offers_after_q_in_admin_then_recover_and_continue(tmp_path):
    fixture, root = tmp_path / "fixture", tmp_path / "managed"
    build(fixture, offers_only=True)
    results = [_browser(root, fixture / "dense-offers.sqg2", phase) for phase in OFFERS]
    assert results[-2]["head"] == results[-1]["head"]
    _audit(root, results[-1])
