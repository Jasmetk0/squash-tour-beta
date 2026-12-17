"""Local-only native automatic Q/Main proof for two completed W52 seasons."""

from __future__ import annotations

import argparse
import json
import resource
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from tests.support.gen2_native_qmain import same_sporting_state

from .auto_entry_full_season import ConcreteCutoffProof, live_rows
from .auto_entry_portfolio_fixture import EditionCase, signed_outcomes
from .auto_entry_portfolio_scale import create_portfolio
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, replay

WIDTH = 52
HORIZON = 3
CONCRETE = "concrete-same-venue-slots.v1"


def cases():
    return tuple(
        EditionCase(f"synthetic-two-seasons-{season + 1}-{week:02d}-{side}", main, week,
                    seed=891 + season * 4 + index * 2 + side, first_slot=1 + side * 4,
                    main_open=week - 6 + side, draw_week=week - 2 + side, season_index=season)
        for season in range(2)
        for index, week in enumerate((9, 52))
        for side, main in enumerate((8, 4) if index == 0 else (4, 8))
    )


def position(view):
    week = view["state"]["week"]
    return week["season_index"], week["week"]


def only_editions(plans, week=None):
    return {case.edition_id for case in plans if week is None or case.play_week == week}


def tournament_projection(view, plans, proof):
    ids = only_editions(plans)
    assert proof.retry_checked and proof.public == ids and proof.adopted.keys() == ids
    evidence = {eid: view["edition_evidence"][eid] for eid in ids}
    awards = {(row["player_id"], eid): (row["qualification_points"], row["main_points"])
              for eid, edition in evidence.items() for row in edition["results"]}
    signed_contributions = {
        (pid, item["edition_id"]): (item["qualification_points"], item["main_points"])
        for pid, items in view["contributions"].items() for item in items if item["edition_id"] in ids
    }
    assert signed_contributions == awards
    for eid, edition in evidence.items():
        assert {row["player_id"] for row in edition["results"]} == proof.adopted[eid]
    live = {(row["player_id"], item["edition_id"]): (item["qualification_points"], item["main_points"])
            for row in view["state"]["rankings"][-1]["rows"] for item in row["counted_results"]
            if item["edition_id"] in ids}
    retired = {p["player_id"] for p in view["players"] if p["status"] == "retired"}
    return {**signed_outcomes(plans, evidence, live, retired=retired), **proof.verify_complete(),
            "retired": len(retired), "active_awards": len(live),
            "historical_awards_excluded_for_retirees": len(awards) - len(live)}


def prove(directory, players, emit):
    plans = cases()
    career = create_portfolio(directory, players, plans, availability_policy=CONCRETE, seasons=HORIZON)
    emit("created", players=players, installed_editions=len(plans), horizon=HORIZON, **checkpoint(career))
    all_ids = set()
    first_sport = None
    previously = ()
    for season in range(2):
        owned = tuple(case for case in plans if case.season_index == season)
        finals = only_editions(owned, WIDTH)
        proof = ConcreteCutoffProof(owned, reuse_saved_view=True, season_index=season,
                                    week_offset=season * WIDTH,
                                    first_retry_stage="schedule" if not season else "decide")
        for target in (5, 10, 35, WIDTH):
            with career.serve() as tour:
                arrived = proof.drive(tour, target)
                assert position(arrived) == (season, target)
                if season == 1 and target == 10:
                    first_w9 = only_editions(previously, 9)
                    first_w52 = only_editions(previously, WIDTH)
                    counted = {x[1] for x in live_rows(arrived)}
                    assert not (first_w9 & counted) and first_w52 <= counted
                    assert first_w9 <= arrived["edition_evidence"].keys()
                    assert only_editions(owned, 9) <= counted
                    emit("previous_w9_expired_w52_still_counted", season=2, week=10,
                         expired=len(first_w9), retained_later=len(first_w52))
            emit("week_saved", season=season + 1, week=target, actions=dict(proof.actions),
                 **checkpoint(career))
        with career.serve() as tour:
            ready = proof.drive(tour, WIDTH, close_target=True)
            assert position(ready) == (season, WIDTH) and ready["saved"]
            assert ready["saved_completed_seasons"] == list(range(season))
            assert not ready["next_slot"] and not ready["season_transition_blockers"]
            copy = {eid: ready["edition_evidence"][eid] for eid in finals}
            assert sum(len(x["matches"]) for x in copy.values()) == 15
            assert not finals & {x[1] for x in live_rows(ready)}
        stored = checkpoint(career)
        emit("w52_played_saved", season=season + 1, final_matches=15, **stored)
        with career.serve() as tour:
            before = tour.view()
            assert before["saved_head_revision_id"] == stored["head"]
            same_sporting_state(before, ready)
            proof.step(tour, before, "season-transition", f"two-completed-seasons-close-s{season + 1}")
            after = tour.save()
            assert position(after) == (season + 1, 1)
            assert after["saved_completed_seasons"] == list(range(season + 1))
            assert set(p["player_id"] for p in after["players"]) == set(p["player_id"] for p in before["players"])
            assert len(after["players"]) == players and all(after["edition_evidence"][eid] == copy[eid] for eid in finals)
            assert finals <= {x[1] for x in live_rows(after)}
        start = time.monotonic()
        with career.serve() as tour:
            cold = tour.view()
            assert cold["saved"] and cold["saved_head_revision_id"] == after["saved_head_revision_id"]
            assert cold["saved_completed_seasons"] == list(range(season + 1))
            same_sporting_state(cold, after)
        all_ids |= only_editions(owned)
        assert cold["edition_evidence"].keys() == all_ids
        if season == 0:
            first_sport = cold["edition_evidence"]
            previously = owned
        else:
            assert {eid: cold["edition_evidence"][eid] for eid in first_sport} == first_sport
            assert not all_ids.difference(only_editions(owned)) & {x[1] for x in live_rows(cold)}
        emit("next_season_exact_cold", closed_seasons=cold["saved_completed_seasons"],
             season=season + 2, week=1, cold_wall_s=round(time.monotonic() - start, 3),
             current_season_sport=tournament_projection(cold, owned, proof), **checkpoint(career))
    emit("independent_replay", **replay(career, checkpoint(career)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(128, 256), default=128)
    parser.add_argument("--progress", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions")
    with args.progress.open("x", encoding="utf-8") as output:
        directory = Path(tempfile.mkdtemp(prefix="generated-auto-two-complete-seasons-"))
        print(directory, flush=True)
        started = time.monotonic()

        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3),
                              **fields}, sort_keys=True), file=output, flush=True)

        emit("workspace_generated", source=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
        with observe(directory / "career.sqlite") as peaks:
            prove(directory, args.players, emit)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))


if __name__ == "__main__":
    main()
