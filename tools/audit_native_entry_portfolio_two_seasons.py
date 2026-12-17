"""Optional local-only generated two-season native Entry/Draw/Match proof.

Run from repository root with PYTHONPATH=src:. and a 3.11 test interpreter.
This is a manual acceptance harness, not a default hosted test.
"""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import invoke, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def counted(view):
    return {result["edition_id"] for row in view["state"]["rankings"][-1]["rows"]
            for result in row["counted_results"]}


def editions(year):
    return {f"synthetic-portfolio-s{year}-a", f"synthetic-portfolio-s{year}-b"}


def generate(root):
    scenario = NativeScenario(population=72, seasons=2)
    raw = reviewed_package(RunCalendar.from_metadata(scenario.calendar)).model_dump(mode="json")
    members = []
    for season in range(2):
        for entity in raw["entities"]:
            e = json.loads(json.dumps(entity))
            payload = e["payload"]
            edition_id = payload["edition_id"].replace("portfolio-", f"portfolio-s{season + 1}-")
            payload.update(edition_id=edition_id, name=f"Generated {edition_id}")
            e["source_entity_id"] = edition_id
            for point in (payload["week"], payload["announcement_week"], payload["draw_week"],
                          payload["entry_timing"]["main_open"]):
                point["season_index"] = season
            members.append(e)
    source = root / "source.json"
    document = CanonicalPackageDocument.model_validate({**raw, "package_id": "generated-portfolio-two-seasons",
                                                        "entities": members})
    source.write_text(document.model_dump_json())
    path = root / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", 72, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    preview = run_cli(*args)
    return NativeCareer(path, run_cli(*args, "--confirm", preview["preview_fingerprint"]))


def campaign(tour, season, start, stop, aggregate):
    for week in range(start, stop + 1):
        view = tour.view()
        assert (view["state"]["week"]["season_index"], view["state"]["week"]["week"]) == (season, week)
        if week in (1, 3, 4, 5, 6, 7, 8):
            receipts = finish_due(tour, season * 52 + week)
            for receipt in receipts:
                stage = receipt["stage"]
                if stage == "decide":
                    aggregate["slots"][season] += 1
                elif stage == "draw":
                    aggregate["draws"][receipt["edition_id"]] = receipt["outcome"]
                    assert receipt["outcome"] == "drawn", receipt
        if week == 9:
            for slot in range(1, 9):
                assert tour.view()["next_slot"]["number"] == slot
                tour.step("next-slot", f"s{season}-play-{slot}")
                tour.save()
            for edition in sorted(editions(season + 1)):
                evidence = tour.view()["edition_evidence"][edition]
                assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
                aggregate["matches"][edition] = len(evidence["matches"])
                tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
                tour.save()
        if week == 10:
            assert editions(season + 1) <= counted(view)
            if season == 1:
                assert counted(view).isdisjoint(editions(1))
                print("Published S2 points; verified valid S1 points expired", flush=True)
        if week in (1, 4, 7, 10, 25, 45, 52):
            print(f"Verified S{season+1} W{week}, completed {view['saved_completed_seasons']}; {aggregate}", flush=True)
        if week != stop:
            tour.step("transition", f"advance-{season}-{week}")
            tour.save()
    return tour.view()



def terminal_check(career, before):
    """Continue the same exact Saved W10 state, without changing its horizon."""
    ages = {row["player_id"]: row["age"] for row in before["players"]}
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == before["saved_head_revision_id"]
        for week in range(10, 52):
            tour.step("transition", f"advance-1-{week}")
            after = tour.save()
            position = after["state"]["week"]
            assert (position["season_index"], position["week"]) == (1, week + 1)
        assert after["saved_completed_seasons"] == [0] and after["run_calendar"] == before["run_calendar"]
        assert counted(after) == editions(2)
        assert "season_transition_horizon_exhausted" in after["season_transition_blockers"]
        rejection = tour.review("season-transition", "no-third-season", expected=409)
        assert "season_transition_horizon_exhausted" in str(rejection)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == after["saved_head_revision_id"]
    return {
        "s2w10": before["saved_head_revision_id"], "s2w52": after["saved_head_revision_id"],
        "retired": sum(row["status"] == "retired" for row in after["players"]),
        "players_aged": sum(row["age"] > ages[row["player_id"]] for row in after["players"]
                            if row["player_id"] in ages),
        "oldest": max(row["age"] for row in after["players"]),
        "terminal_boundary": rejection, "closed_seasons": after["saved_completed_seasons"],
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", action="store_true", help="Continue the audited W10 Save to S2 W52")
    options = parser.parse_args()
    with TemporaryDirectory(prefix="gen2-portfolio-two-seasons-") as work:
        career = generate(Path(work))
        aggregate = {"slots": [0, 0], "draws": {}, "matches": {}}
        with career.serve() as tour:
            campaign(tour, 0, 1, 52, aggregate)
            tour.step("season-transition", "actual-s1-rollover")
            start_s2 = tour.save()
            assert start_s2["saved_completed_seasons"] == [0]
            assert editions(1) <= counted(start_s2)
        with career.serve() as tour:
            reopened = tour.view()
            assert reopened["saved_head_revision_id"] == start_s2["saved_head_revision_id"]
            final = campaign(tour, 1, 1, 10, aggregate)
        args = invoke("audit", career.database, *career.owner())
        report = json.loads(subprocess.run(args, check=True, stdout=subprocess.PIPE, text=True, timeout=360).stdout)
        assert report["started_at"] == career.root and report["anchor"] == "not-used"
        assert report["head"] == final["saved_head_revision_id"]
        assert aggregate["slots"] == [8, 8]
        aggregate["retirements"] = sum(player["status"] == "retired" for player in final["players"])
        print(json.dumps({"aggregate": aggregate, "root": career.root, "rollover": start_s2["saved_head_revision_id"],
                          "head": final["saved_head_revision_id"], "audit": report}, sort_keys=True), flush=True)
        if options.terminal:
            print(json.dumps(terminal_check(career, final), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
