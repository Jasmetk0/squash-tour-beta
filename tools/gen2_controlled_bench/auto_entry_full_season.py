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


def full_season_projection(view, proof, plans, *, expected_public=None):
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    retained_awards = {(award["player_id"], eid): (award["qualification_points"], award["main_points"])
                       for eid, value in view["edition_evidence"].items() for award in value["results"]}
    exact_contributions = {(pid, award["edition_id"]): (award["qualification_points"], award["main_points"])
                           for pid, contributions in view["contributions"].items() for award in contributions}
    assert exact_contributions == retained_awards
    active = live_rows(view)
    expected_excluded = {key for key in retained_awards if key[0] in retired}
    assert set(retained_awards) - active == expected_excluded
    options = {"expected_public": expected_public} if expected_public is not None else {}
    return {**proof.sporting_evidence(view, plans, retired=retired, **options), "retired_players": len(retired),
            "historic_awards_excluded_for_retirees": len(expected_excluded)}


class ConcreteCutoffProof(Proof):
    """Observe restrictive concrete policy without asking for forecasting."""

    def __init__(self, plans, *, reuse_saved_view=False, season_index=0, week_offset=0,
                 first_retry_stage="schedule"):
        super().__init__(reuse_saved_view=reuse_saved_view, season_index=season_index,
                         first_retry_stage=first_retry_stage)
        self.week_offset = week_offset
        self.plans = {case.edition_id: case for case in plans}
        self.cutoffs = {}
        self.final_fields = {}
        self.final_q_candidates = 0
        self.reviewed_deadline_slots = set()

    def observe_signed_entry(self, entry):
        assert entry.get("forecast") is None
        if entry["stage"] == "draw":
            assert entry["commitment_review"] == []
        if "cutoff_attention" in entry:
            assert entry["stage"] == "decide" and entry["cutoff_attention"] == []
            self.reviewed_deadline_slots.add((entry["week"], entry["ordinal"]))
        for eid, cut in entry.get("main_cutoff", {}).items():
            case = self.plans[eid]
            position = (self.week_offset + case.main_open, 2)
            assert eid not in self.cutoffs and tuple(cut["position"]) == position
            assert position == (entry["week"], entry["ordinal"])
            assert cut["ranking"] == self.rankings[eid]
            selected = set(cut["selected_main"])
            assert len(selected) == len(cut["selected_main"])
            assert len(selected) <= case.main_entrants - case.qualifiers
            assert all(self.latest_applications[pid, eid]["origin"] == "main" for pid in selected)
            self.cutoffs[eid] = position
        for eid, cut in entry.get("final_commitment_fields", {}).items():
            case = self.plans[eid]
            position = (self.week_offset + case.main_open + 1, 2)
            assert eid not in self.final_fields and tuple(cut["position"]) == position
            assert position == (entry["week"], entry["ordinal"])
            assert cut["ranking"] == self.rankings[eid]
            main = set(cut["selected_main"])
            qualification = set(cut["selected_qualification"])
            assert not main & qualification
            assert len(main) == len(cut["selected_main"]) <= case.main_entrants - case.qualifiers
            assert len(qualification) == len(cut["selected_qualification"]) <= 4
            assert all(self.latest_applications[pid, eid]["status"] == "confirmed"
                       for pid in main | qualification)
            self.final_q_candidates += len(qualification)
            self.final_fields[eid] = position

    def observe_saved_entry(self, view, entry):
        assert view.get("entry_commitment_attention", []) == []
        assert "entry_commitment_attention" not in view.get("entry_portfolio", {})

    def verify_complete(self, expected_editions=None):
        expected = set(self.plans) if expected_editions is None else set(expected_editions)
        assert expected <= self.plans.keys()
        deadlines = {(self.week_offset + self.plans[eid].main_open + offset, 2) for eid in expected for offset in (0, 1)}
        assert self.cutoffs.keys() == self.final_fields.keys() == expected
        assert self.reviewed_deadline_slots == deadlines
        return {"exact_main_cutoffs": len(self.cutoffs), "exact_final_commitment_fields": len(self.final_fields),
                "final_qualification_candidates": self.final_q_candidates, "head_bound_deadline_slots": len(deadlines),
                "forecast": "not-enabled", "cutoff_attention": 0}


def full_season(directory, population, emit, *, concrete=False, reuse_saved_view=False, stop_at=None):
    plans = cases()
    policy = "concrete-same-venue-slots.v1" if concrete else None
    career = create_portfolio(directory, population, plans, availability_policy=policy)
    emit("created", population=population, editions=len(plans), availability_policy=policy, **checkpoint(career))
    proof = (ConcreteCutoffProof(plans, reuse_saved_view=reuse_saved_view) if concrete
             else Proof(reuse_saved_view=reuse_saved_view))
    for target in ((5, 10) if stop_at else (5, 10, 24, 38, 52)):
        with career.serve() as tour:
            last = proof.drive(tour, target)
        emit("week_saved", year=1, week=target, actions=dict(proof.actions), **checkpoint(career))
    if stop_at:
        assert stop_at == 10 and concrete
        return verify_w10(career, proof, plans, last, emit)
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
        proof.step(tour, before, "season-transition", "automatic-s1-w52-to-s2-w1")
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
    if concrete:
        evidence.update(proof.verify_complete())
    emit("s2w1_exact_cold", **stored, **evidence, cold_wall_s=round(time.monotonic() - cold_started, 3),
         retained_players=population, final_week_ranking_awards=sum(eid in final_edition_ids for _, eid in live_rows(cold)))
    emit("independent_replay", **replay(career, stored))


def verify_w10(career, proof, plans, before, emit):
    """Stop only at clean, actually published S1 W10; no inferred Season Transition."""
    expected = tuple(case for case in plans if case.play_week < 10)
    ids = {case.edition_id for case in expected}
    all_ids = {case.edition_id for case in plans}
    assert ids and ids < all_ids
    stored = checkpoint(career)
    cold_started = time.monotonic()
    with career.serve() as tour:
        cold = tour.view()
        position = cold["state"]["week"]
        assert (position["season_index"], position["week"]) == (0, 10)
        assert cold["saved"] and cold["saved_head_revision_id"] == stored["head"] == before["saved_head_revision_id"]
        assert cold["saved_completed_seasons"] == []
        same_sporting_state(cold, before)
        evidence = full_season_projection(cold, proof, expected, expected_public=all_ids)
    evidence.update(proof.verify_complete(expected_editions=ids))
    assert checkpoint(career) == stored
    emit("s1w10_exact_cold_bounded", **stored, **evidence,
         completed_seasons=[], later_installed_editions_not_played=len(all_ids - ids),
         cold_wall_s=round(time.monotonic() - cold_started, 3))
    emit("independent_replay", **replay(career, stored))
    return stored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(128, 256, 512, 1000), default=128)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--concrete-availability", action="store_true")
    parser.add_argument("--reuse-saved-view", action="store_true")
    parser.add_argument("--stop-at-s1-week", type=int, choices=(10,))
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions")
    if args.stop_at_s1_week and not args.concrete_availability:
        parser.error("The bounded W10 witness requires --concrete-availability")
    started = time.monotonic()
    directory = Path(tempfile.mkdtemp(prefix="generated-auto-full-season-", dir="/tmp"))
    print(directory, flush=True)
    with args.progress.open("x", encoding="utf-8") as output:
        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3), **fields}),
                  file=output, flush=True)

        source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        emit("workspace_generated", population=args.players, source=source, reuse_saved_view=args.reuse_saved_view,
             stop_at_s1_week=args.stop_at_s1_week)
        with observe(directory / "career.sqlite") as peaks:
            full_season(directory, args.players, emit, concrete=args.concrete_availability,
                        reuse_saved_view=args.reuse_saved_view, stop_at=args.stop_at_s1_week)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))


if __name__ == "__main__":
    main()
