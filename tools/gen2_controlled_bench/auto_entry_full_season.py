"""Generated automatic Entry portfolio W1–W52 + exact signed S2 W1 and independent replay."""

import argparse
import json
import resource
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from tests.support.gen2_native_qmain import same_sporting_state

from .auto_entry_portfolio_fixture import EditionCase
from .auto_entry_portfolio_scale import Proof, create_portfolio
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, replay


def cases():
    return tuple(
        EditionCase(f"synthetic-scale-entry-{week:02d}-{side}", main, week,
                    seed=891 + index * 2 + side, first_slot=side * 4 + 1,
                    main_open=week - 6 + side, draw_week=week - 2 + side)
        for index, week in enumerate((9, 23, 37, 52))
        for side, main in enumerate((8, 4) if index % 2 == 0 else (4, 8))
    )


def live_rows(view):
    return {(r["player_id"], a["edition_id"]) for r in view["state"]["rankings"][-1]["rows"]
            for a in r["counted_results"]}


def full_season_projection(view, proof, plans):
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    retained_awards = {(award["player_id"], eid): (award["qualification_points"], award["main_points"])
                       for eid, value in view["edition_evidence"].items() for award in value["results"]}
    exact_contributions = {(pid, award["edition_id"]): (award["qualification_points"], award["main_points"])
                           for pid, contributions in view["contributions"].items() for award in contributions}
    assert exact_contributions == retained_awards
    active = live_rows(view)
    expected_excluded = {key for key in retained_awards if key[0] in retired}
    assert set(retained_awards) - active == expected_excluded
    return {**proof.sporting_evidence(view, plans, retired=retired), "retired_players": len(retired),
            "historic_awards_excluded_for_retirees": len(expected_excluded)}


def full_season(directory, population, emit):
    plans = cases()
    career = create_portfolio(directory, population, plans)
    emit("created", population=population, editions=len(plans), **checkpoint(career))
    proof = Proof()
    for target in (5, 10, 24, 38, 52):
        with career.serve() as tour:
            proof.drive(tour, target)
        emit("week_saved", year=1, week=target, actions=dict(proof.actions), **checkpoint(career))
    with career.serve() as tour:
        ready = proof.drive(tour, 52, close_target=True)
        assert ready["saved_completed_seasons"] == [] and not ready["season_transition_blockers"]
        assert not ready["next_slot"]
        final_edition_ids = {c.edition_id for c in plans if c.play_week == 52}
        assert final_edition_ids <= ready["edition_evidence"].keys()
        assert final_edition_ids.isdisjoint(eid for _, eid in live_rows(ready))
        report_before = {eid: ready["edition_evidence"][eid] for eid in final_edition_ids}
        assert sum(len(v["matches"]) for v in report_before.values()) == 15
    ready_row = checkpoint(career)
    emit("s1w52_played_saved", closed_editions=len(proof.adopted), actions=dict(proof.actions),
         played_last_week=15, **ready_row)
    with career.serve() as tour:
        before = tour.view()
        assert before["saved_head_revision_id"] == ready_row["head"]
        same_sporting_state(before, ready)
        tour.step("season-transition", "automatic-s1-w52-to-s2-w1")
        published = tour.save()
        position = published["state"]["week"]
        assert (position["season_index"], position["week"]) == (1, 1)
        assert published["saved_completed_seasons"] == [0]
        for eid in final_edition_ids:
            assert published["edition_evidence"][eid] == report_before[eid]
            assert eid in {owner for _, owner in live_rows(published)}
        before_players = {p["player_id"]: p for p in before["players"]}
        after_players = {p["player_id"]: p for p in published["players"]}
        assert before_players.keys() == after_players.keys() and len(after_players) == population
    cold_started = time.monotonic()
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == published["saved_head_revision_id"]
        assert cold["saved_completed_seasons"] == [0]
        same_sporting_state(cold, published)
        evidence = full_season_projection(cold, proof, plans)
    stored = checkpoint(career)
    emit("s2w1_exact_cold", **stored, **evidence, cold_wall_s=round(time.monotonic() - cold_started, 3),
         retained_players=population, final_week_ranking_awards=sum(eid in final_edition_ids for _, eid in live_rows(cold)))
    emit("independent_replay", **replay(career, stored))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(128, 256, 512, 1000), default=128)
    parser.add_argument("--progress", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions")
    started = time.monotonic()
    directory = Path(tempfile.mkdtemp(prefix="generated-auto-full-season-", dir="/tmp"))
    print(directory, flush=True)
    with args.progress.open("x", encoding="utf-8") as output:
        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3), **fields}),
                  file=output, flush=True)

        source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        emit("workspace_generated", population=args.players, source=source)
        with observe(directory / "career.sqlite") as peaks:
            full_season(directory, args.players, emit)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))


if __name__ == "__main__":
    main()
