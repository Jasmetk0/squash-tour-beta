"""Measure expanded native sporting density in a shared week, on generated fixtures only."""

from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
import tempfile
import time
from contextlib import nullcontext
from functools import partial
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native_qmain import (
    PaddedPairCase,
    complete_match_hashes,
    players_in,
)
from tools.gen2_controlled_bench.native_scale import (
    ROOT,
    Measurement,
    elapsed_cpu,
    json_sha,
    require,
    stored_rows,
)
from tools.gen2_controlled_bench.native_worker_abba import (
    digest_file,
    sampling,
    summarise_rss,
)
from tools.gen2_controlled_bench.native_year import YearTour, jsonl, proc_io


def available_mib():
    with Path("/proc/meminfo").open(encoding="utf-8") as source:
        for line in source:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    raise RuntimeError("The local host memory guard cannot read MemAvailable")


def run(directory, players, play_week, min_mib):
    def guard(stage):
        available = available_mib()
        require(available >= min_mib, f"Stopped before {stage}: host has {available} MiB available (<{min_mib})")

    def saved(stage, view):
        bench.files(stage)
        details = {"stage": stage, "head": view["saved_head_revision_id"],
                   "week": [view["state"]["week"]["season_index"], view["state"]["week"]["week"]],
                   "host_available_mib": available_mib(), **bench.storage[-1]}
        with (directory / "checkpoints.jsonl").open("a", encoding="utf-8") as output:
            print(json.dumps(details), file=output)
        print(json.dumps(details), file=sys.stderr, flush=True)

    cat = PaddedPairCase("synthetic-native-year-padded-load", population=players, play_week=play_week)
    bench = Measurement(directory / "career.sqlite")
    bench.env["SQUASH_GEN2_MAX_READERS"] = "1"
    guard("create")
    career = bench.perform("create_review_and_save", lambda: cat.create(directory))
    require(career.database == bench.path, "Fixture did not create its own isolated native store")
    owner, route = career.owner(), career.route()
    stages = {}
    publish_at = (1, 1) if play_week == 52 else (0, play_week + 1)

    def launch(phase, port):
        return [sys.executable, "-m", "tools.gen2_controlled_bench.native_year_trace", "serve",
                str(bench.path), str(port), career.run, career.source, phase]

    def scanned(phase, pid, before_io, samples):
        after_io = proc_io(pid)
        stages[phase] = {"io_at_ready": before_io, "io_at_end": after_io,
                         "io_after_ready": {k: after_io[k] - before_io[k] for k in before_io},
                         **summarise_rss(samples, ())}

    with bench.server(owner, "calendar-build") as (base, pid), sampling(pid) as observations:
        ready_io = proc_io(pid)
        tour = YearTour(bench, base + route, pid, phase="calendar-build")
        review = _advance_to(tour, 0, play_week - 2)
        scanned("calendar-build", pid, ready_io, observations)
    saved("review_week_saved", review)
    guard("shared qualifying")
    with bench.server(owner, "padded-qualifying", launch=partial(launch, "padded-qualifying")) as (base, pid), sampling(pid) as observations:
        ready_io = proc_io(pid)
        tour = YearTour(bench, base + route, pid, phase="padded-qualifying")
        require(tour.view() == {**review, "draft_version": 0}, "Review week changed across cold restart")
        fields = cat.approve(tour)
        require(len({p for ids in fields.values() for p in ids}) == 42, "Overlapping or missing field")
        _advance_to(tour, 0, play_week)
        q = cat.play(tour, last_slot=2)
        qualified = tour.save()
        scanned("padded-qualifying", pid, ready_io, observations)
    saved("qualification_saved", qualified)
    guard("shared Main")
    with bench.server(owner, "padded-main", launch=partial(launch, "padded-main")) as (base, pid), sampling(pid) as observations:
        ready_io = proc_io(pid)
        tour = YearTour(bench, base + route, pid, phase="padded-main")
        require(tour.view() == {**qualified, "draft_version": 0}, "Saved Qualifying changed after restart")
        slots = {**q, **cat.play(tour, first_slot=3)}
        finished = tour.save()
        schedule = tuple(len(rows) for rows in slots.values())
        require(schedule == (8, 8, 10, 8, 4, 2), "Actual slot density differs")
        match_ids = [r["match_id"] for rows in slots.values() for r in rows]
        for eid, entrants in fields.items():
            evidence = {m["match_id"]: m for m in finished["edition_evidence"][eid]["matches"]}
            require(len(evidence) == 20 and all(m["rally_count"] for m in evidence.values()),
                    "Lost a full played 20-match Edition")
            q_rows = [evidence[r["match_id"]] for rows in q.values() for r in rows if r["edition_id"] == eid]
            winners = {m["winner_player_id"] for m in q_rows[4:]}
            main_rows = [evidence[r["match_id"]] for sid, rows in slots.items() if sid > 2
                         for r in rows if r["edition_id"] == eid]
            require(len(winners) == 4 and players_in(main_rows) == set(entrants) - (players_in(q_rows)-winners),
                    "Main did not receive the exact four Qualified players")
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        result = _advance_to(tour, *publish_at)
        require(result["saved_completed_seasons"] == ([0] if play_week == 52 else []),
                "Unexpected completed seasons for the measured case")
        points = _points(result)
        require(set(points) == {(pid, eid) for eid, players in fields.items() for pid in players}
                and all(r["completed_week"]["week"] == play_week
                        and (r["first_publication_week"]["season_index"],
                             r["first_publication_week"]["week"]) == publish_at
                        for r in points.values()), "Ranking publication did not bind the played results")
        scanned("padded-main", pid, ready_io, observations)
    saved("main_ranked_saved", result)
    guard("cold resolved ranking and lineage")
    saved_sha = digest_file(bench.path)
    with bench.server(owner, "padded-restart", launch=partial(launch, "padded-restart")) as (base, pid), sampling(pid) as observations:
        ready_io = proc_io(pid)
        tour = YearTour(bench, base + route, pid, phase="padded-restart")
        require(tour.view() == {**result, "draft_version": 0}, "Main and ranking changed after restart")
        warm = tour.http.request("inspect", "GET", "", 200, phase="warm")
        require(warm == tour.view(), "First and warm Saved views differ")
        history = tour.http.request("saved_history", "GET", "/saved-revisions?limit=200", 200)
        require(history["native_root_revision_id"] == career.root and history["next_before_revision_id"] is None
                and history["total_count"] == len(history["saved_revisions"]), "Incomplete native history")
        scanned("padded-restart", pid, ready_io, observations)
    guard("independent anchor-free replay")
    audit = bench.cli("anchor_free_replay", "audit", bench.path, *owner, timeout=600)
    require(audit == {"started_at": career.root, "head": result["saved_head_revision_id"], "anchor": "not-used",
                      "steps": sum(o["operation"] == "execute" for o in bench.operations),
                      "revisions": history["total_count"]-1}, "Independent replay did not cover all persisted commands")
    saved("anchor_free_replay_verified", result)
    guard("independent full match details")
    records = bench.perform("independent_full_match_detail", lambda: complete_match_hashes(
        career, result["saved_head_revision_id"], match_ids,
    ))
    require(len(records) == 40 and all(len({records[m["match_id"]]["slot_checkpoint"] for m in group}) == 1
                                      for group in slots.values()), "Full match records lost original shared input identity")
    rows = stored_rows(bench.path)
    require(rows["revisions"] == history["total_count"] and digest_file(bench.path) == saved_sha,
            "Independent reads changed SQLite data or revision count")
    return {"case": {"generated_players": players, "played_editions": 2, "played_matches": len(match_ids),
                     "rallies": sum(m["rally_count"] for e in result["edition_evidence"].values() for m in e["matches"]),
                     "slots": schedule, "playing_week": play_week, "published_position": publish_at,
                     "memory_guard_min_available_mib": min_mib,
                     "full_records_sha256": json_sha(records), "projection_sha256": json_sha(warm),
                     "source_canonical_json_sha256": json_sha(cat.category()), "saved_sqlite_sha256": saved_sha},
            "audit": audit, "operations": bench.operations, "storage": bench.storage, "stored_rows": rows,
            "server_processes": bench.servers, "resources": stages,
            "profile": {phase: jsonl(directory / f"year-trace-{phase}.jsonl") for phase in stages
                        if phase.startswith("padded-")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=128)
    parser.add_argument("--play-week", type=int, choices=(4, 52), default=52)
    parser.add_argument("--min-available-mib", type=int, default=1300)
    parser.add_argument("--retain-generated", action="store_true",
                        help="retain isolated generated files on local scratch for verification; never publishes files")
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__ or not 80 <= args.players <= 1000 or args.min_available_mib < 1024:
        parser.error("Require Linux /proc, assertions enabled, 80–1000 generated players, and guard ≥1024 MiB")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    started = time.perf_counter()
    cpu = sum(elapsed_cpu(k) for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    prefix = "gen2-native-year-padded-"
    scratch = (nullcontext(tempfile.mkdtemp(prefix=prefix)) if args.retain_generated
               else tempfile.TemporaryDirectory(prefix=prefix))
    with scratch as temp:
        if args.retain_generated:
            print(f"Retaining generated benchmark contents at {temp}", file=sys.stderr, flush=True)
        report = run(Path(temp), args.players, args.play_week, args.min_available_mib)
    cpu = sum(elapsed_cpu(k) for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) - cpu
    require(commit == subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "Source changed during the measured run")
    print(json.dumps({"schema": "gen2.native-padded-year-load.v1", "source_commit": commit,
                      "total_wall_s": time.perf_counter()-started, "total_cpu_s": cpu, **report}, indent=2))


if __name__ == "__main__":
    main()
