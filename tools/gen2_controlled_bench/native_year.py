"""Play an admitted six-Edition, full W52 generated L5 season through real HTTP (Linux)."""

from __future__ import annotations

import argparse
import json
import platform
import resource
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections import Counter
from functools import partial
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_mixed_campaign import (
    GROUPS,
    Q_WEEKS,
    _approve,
    _create,
    _play,
)
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native_qmain import complete_match_hashes, same_sporting_state
from tools.gen2_controlled_bench.native_scale import (
    ROOT,
    Measurement,
    Tour,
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


class YearTour:
    """Use the shared fixture's sporting assertions with measured real HTTP."""

    def __init__(self, bench, url, pid, *, phase):
        self.http = Tour(bench, url, pid)
        self.phase = phase
        self.saves = 0

    def view(self):
        return self.http.view

    def step(self, action, name, *, edition_id=None, data=None):
        return self.http.advance(action, name, edition_id=edition_id, data=data)

    def save(self):
        self.saves += 1
        return self.http.save(f"{self.phase}-{self.saves}")


def proc_io(pid):
    with Path(f"/proc/{pid}/io").open(encoding="utf-8") as source:
        return {key: int(count) for key, count in (line.split(":") for line in source)}


def jsonl(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def run(args, directory, progress):
    bench = Measurement(directory / "synthetic.sqlite")
    # W52 geometry is fixed by the signed generated Category, not edited by this tool.
    # A serial reader gives attributable process stages; this is not a production default.
    bench.env["SQUASH_GEN2_MAX_READERS"] = "1"

    def create_cli(*command):
        return bench.cli("create" if "--confirm" in command else "create_review", *command)

    career = _create(directory, population=args.players, database_name=bench.path.name, cli=create_cli)
    progress("created", run=career.run, population=args.players)
    owner, route = career.owner(), career.route()
    stages = {}
    fields, match_ids = {}, []

    def launch(phase, port):
        return [sys.executable, "-m", "tools.gen2_controlled_bench.native_year_trace", "serve",
                str(bench.path), str(port), career.run, career.source, phase]

    def server(phase):
        return bench.server(owner, phase, launch=partial(launch, phase) if args.trace else None)

    def process(phase, pid, before_io, samples):
        after_io = proc_io(pid)
        stages[phase] = dict(io_at_ready=before_io, io_at_end=after_io,
                             io_after_ready={k: after_io[k] - before_io[k] for k in before_io},
                             **summarise_rss(samples, ()))

    bench.files("created")
    cohorts = tuple(zip(Q_WEEKS, GROUPS, strict=True))
    segmented = getattr(args, "segmented", False)
    plan = (((cohorts[0],), (0, 11)), ((cohorts[1],), (0, 21)), ((), (0, 31)),
            ((), (0, 41)), ((cohorts[2],), (1, 1))) if segmented else ((cohorts, (1, 1)),)
    terminal = None
    for n, (groups, through) in enumerate(plan, 1):
        phase = f"play-{n}" if segmented else "play"
        with server(phase) as (base, pid), sampling(pid) as samples:
            before_io = proc_io(pid)
            tour = YearTour(bench, base + route, pid, phase=phase)
            require(len(tour.view()["players"]) == args.players or terminal is not None,
                    "Wrong generated roster size")
            if terminal is None:
                require(tour.view()["saved_head_revision_id"] == career.root, "Missing native root")
            else:
                require(tour.view() == {**terminal, "draft_version": 0}, "Segment reopening changed Saved state")
            for week, pair in groups:
                roster = _approve(tour, week, pair, _advance_to(tour, 0, week - 2))
                fields.update(roster)
                played = _play(tour, week, pair, roster)
                match_ids.extend(mid for edition in pair for mid in played[edition])
                progress("completed_cohort", qualification_week=week, played_matches=len(match_ids),
                         checkpoint_revision=tour.view()["saved_head_revision_id"])
            terminal = _advance_to(tour, *through)
            process(phase, pid, before_io, samples)
        if not segmented:
            progress("play_resources_observed", resources=stages[phase],
                     owner_exit_observation=bench.servers[-1])
        if segmented:
            bench.files(f"{phase}-after-shutdown")
            progress("year_segment_saved", position=through, checkpoint_revision=terminal["saved_head_revision_id"],
                     sqlite_bytes=bench.storage[-1]["sqlite_file_bytes"], resources=stages[phase])
    require(terminal["saved_completed_seasons"] == [0], "Missing actual season closure")
    evidence = terminal["edition_evidence"]
    matches = [match for edition in evidence.values() for match in edition["matches"]]
    require(len(matches) == len(match_ids) == 36 and {m["match_id"] for m in matches} == set(match_ids),
            "A played match is missing or repeated")
    require(all(match["rally_count"] > 0 for match in matches), "Match completed without rallies")
    results = {eid: len(evidence[eid]["matches"]) for pair in GROUPS for eid in pair}
    require(results == {eid: 6 for pair in GROUPS for eid in pair}, "Incomplete Edition evidence")
    ranking = terminal["state"]["rankings"][-1]["rows"]
    points = _points(terminal)
    require(set(points) == {(pid, eid) for eid, entrants in fields.items() for pid in entrants},
            "Published ranking did not credit every entrant from each finished Edition")
    last_edition = GROUPS[-1][1]
    require(all(r["completed_week"]["week"] == 52
                and r["first_publication_week"]["season_index"] == r["first_publication_week"]["week"] == 1
                for (_, eid), r in points.items() if eid == last_edition),
            "Final Main must complete in W52 and publish first in S2 W1")
    bench.files("after_play_shutdown")
    old_hash = digest_file(bench.path)
    progress("season_saved", played_matches=len(matches), rallies=sum(m["rally_count"] for m in matches),
             checkpoint_revision=terminal["saved_head_revision_id"], sqlite_sha256=old_hash)
    with server("restart") as (base, pid), sampling(pid) as samples:
        before_io = proc_io(pid)
        tour = YearTour(bench, base + route, pid, phase="restart")
        same_sporting_state(tour.view(), terminal)
        require(tour.view() == {**terminal, "draft_version": 0}, "Cold projection changed across restart")
        warm = tour.http.request("inspect", "GET", "", 200, phase="warm")
        require(warm == tour.view(), "Warm and cold full projections differ")
        history = tour.http.request("saved_history", "GET", "/saved-revisions?limit=200", 200)
        chain = history["saved_revisions"]
        require(history["native_root_revision_id"] == career.root and history["next_before_revision_id"] is None
                and len(chain) == history["total_count"] and chain[0]["revision_id"] == career.root
                and chain[-1]["revision_id"] == terminal["saved_head_revision_id"],
                "Saved History was incomplete or wrong")
        process("restart", pid, before_io, samples)
    bench.files("after_restart_shutdown")
    require(digest_file(bench.path) == old_hash, "Read-only restart changed Saved SQLite bytes")
    progress("restart_verified", revisions=len(chain), checkpoint_revision=terminal["saved_head_revision_id"])
    audit = bench.cli("anchor_free_replay", "audit", bench.path, *owner, timeout=600)
    require(audit == {"started_at": career.root, "head": terminal["saved_head_revision_id"], "anchor": "not-used",
                          "steps": sum(o["operation"] == "execute" for o in bench.operations), "revisions": len(chain)-1},
            "Independent replay did not cover all persisted commands and revisions")
    progress("anchor_free_replay", **audit)
    details = bench.perform("independent_full_match_detail", lambda: complete_match_hashes(
        career, terminal["saved_head_revision_id"], match_ids,
    ))
    require(set(details) == set(match_ids), "A full persisted match detail was not reproduced")
    storage = stored_rows(bench.path)
    require(storage["revisions"] == len(chain) and digest_file(bench.path) == old_hash,
            "Independent reads changed SQLite data or revision count")
    bench.files("verified")
    return {"case": {"population": args.players, "calendar": "W52", "finished_at": [1, 1], "editions": results,
                          "segmented": segmented,
                          "played_matches": len(matches), "rallies": sum(m["rally_count"] for m in matches),
                          "source_sha256": digest_file(directory / "source.json"), "saved_sqlite_sha256": old_hash,
                          "exact_projection_sha256": json_sha(warm),
                          "full_match_records_sha256": json_sha(details), "ranked_snapshot_sha256": json_sha(ranking)},
                "audit": audit, "operations": bench.operations, "storage": bench.storage, "stored_rows": storage,
                "operation_counts": Counter(o["operation"] for o in bench.operations),
                "server_processes": bench.servers, "server_resource_observations": stages,
                "profile": {phase: jsonl(directory / f"year-trace-{phase}.jsonl") for phase in stages}
                if args.trace else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, required=True)
    parser.add_argument("--trace", action="store_true", help="attribute selected work in the same real server")
    parser.add_argument("--segmented", action="store_true", help="reopen the exact Saved state every 10–12 weeks")
    parser.add_argument("--progress", type=Path, help="write flushed JSONL of completed real checkpoints here")
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__ or not 32 <= args.players <= 1000:
        parser.error("Require Linux /proc, assertions enabled, and 32–1000 generated players")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    commit, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    changes = bool(git("status", "--short", "-uno"))
    harness_sha = digest_file(Path(__file__))
    started = time.perf_counter()
    cpu = sum(elapsed_cpu(k) for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))

    def progress(label, **details):
        row = dict(stage=label, elapsed_seconds=round(time.perf_counter()-started, 3), **details)
        print(json.dumps(row), file=sys.stderr, flush=True)
        if args.progress is not None:
            with args.progress.open("a", encoding="utf-8") as output:
                print(json.dumps(row), file=output)

    if args.progress is not None:
        with args.progress.open("x", encoding="utf-8"):
            pass
    with __import__("contextlib").nullcontext(tempfile.mkdtemp(prefix="gen2-native-year-")) as temp:
        directory = Path(temp)
        progress("workspace_retained", directory=temp)
        try:
            report = run(args, directory, progress)
        except Exception as exc:
            diagnostics = {}
            for trace in directory.glob("year-trace-*.jsonl"):
                rows = jsonl(trace)
                stages = Counter()
                for row in rows:
                    stages.update({key: value["exclusive_thread_cpu_ns"]
                                   for key, value in row["exclusive_stages"].items()})
                diagnostics[trace.stem] = {"requests": len(rows), "last_request": rows[-1] if rows else None,
                                           "stage_thread_cpu_ns": stages}
            paths = [p for p in directory.glob("synthetic.sqlite*") if p.is_file()]
            progress("measurement_failed", error=str(exc), trace=diagnostics,
                     sqlite_path_sizes={p.name: p.stat().st_size for p in paths})
            raise
    cpu = sum(elapsed_cpu(k) for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) - cpu
    require(commit == git("rev-parse", "HEAD") and harness_sha == digest_file(Path(__file__)),
            "Source changed during the measured run")
    report.update(schema="gen2.native-year.v1", source_commit=commit, source_tree=tree,
                  tracked_changes=changes, harness_sha256=harness_sha,
                  environment={"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                                   "machine": platform.machine(), "kernel": platform.release()},
                  total_wall_s=round(time.perf_counter()-started, 6), total_cpu_s=round(cpu, 6),
                  runner_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  largest_reaped_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
