"""Replay a private FAX slot window or emit a disposable native parity witness."""

import argparse
import cProfile
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

from beta_engine.experiment_gen2.internal import configure_internal_runtime
from tools.gen2_benchmark_memory import peak_rss_kib


def measure(source, profile=None):
    configure_internal_runtime()
    from beta_engine.experiment_gen2 import closing_rule
    from tools.gen2_fax_w7 import BRANCH, RUN, L5Runtime, L5Store, lineage, sha

    with TemporaryDirectory() as directory:
        db = Path(directory) / "copy.db"
        copyfile(source, db)
        if sha(db) != "c4b251085ad4ef7f1122a7a9282cbcb941501e181037676784f542998d4bbfb3":
            raise ValueError("Expected the standalone W7 verification seed")
        with closing(L5Store(db, run_id=RUN)) as store, closing(L5Runtime(store, RUN, BRANCH)) as rt:
            chain = lineage(store, RUN, BRANCH)
            rt._replay = True
            rt._load_head(semantic=False, head=chain[10])
            rid, root = chain[11]
            header = store.read_header(RUN, rid, root)
            rt._activate_k27 = store.get_json(header["summary"])["closing_policy"] in closing_rule.K27_POLICIES
            requests = [store.get_json(key) for key in header["steps"]]
            if len(requests) != 8 or any(r["command"]["action"] != "next-slot" for r in requests):
                raise ValueError("Unexpected replay window")
            timings = []
            matches = rallies = 0
            for index, request in enumerate(requests):
                profiler = cProfile.Profile() if profile else None
                start, cpu = perf_counter(), process_time()
                if profiler:
                    profiler.enable()
                rt.execute(request, journal=False)
                if profiler:
                    profiler.disable()
                timings.append((perf_counter() - start, process_time() - cpu))
                if profiler:
                    profiler.dump_stats(f"{profile}-{index}.prof")
                played = rt.cp.events[-1].accepted
                matches += len(played)
                rallies += sum(len(m.result.rally_log.events) for m in played)
            rt.replay_check(header, root)
            if (matches, rallies) != (86, 4795) or store.branch_head(RUN, BRANCH) != chain[-1]:
                raise ValueError("Unexpected sporting counts or branch movement")
            return dict(players=len(rt.cp.players), matches=matches, rallies=rallies,
                        wall_s=sum(w for w, _ in timings), cpu_s=sum(c for _, c in timings),
                        peak_rss_kib=peak_rss_kib(), native_writer=rt._native_writer is not None,
                        slots_wall_cpu_s=timings, profiled=bool(profile), exact_replay=True)


def two_finals():
    """Same clock/package substitutions as test_bench_fax_v03_native_runner."""
    from tools import bench_fax_v03_full_season as bench
    from tests.experiment_gen2.test_native_finals_reservation import two_finals_document

    clock = bench.RunCalendar(52, 1, 2030, 2)
    document = two_finals_document(clock)
    with TemporaryDirectory() as directory:
        db = Path(directory) / "career.sqlite"
        with (
            patch.object(bench.RunCalendar, "fax_default", return_value=clock),
            patch.object(bench, "load_fax_v03_design", return_value={}),
            patch.object(bench, "build_fax_v03_multi_season_portfolio_document", return_value=document),
        ):
            result = bench.run_benchmark(players=72, seed=802, db_path=db, verbose=False,
                                         planned_seasons=2, target_ordinal=67)
        integrity = result["integrity"]
        restore = integrity["restore_check"]
        if not restore or result["sporting_counts"]["persisted_matches_played"] != 48:
            raise ValueError("Incomplete native two-Finals run")
        for key in ("restore_s", "copy_s"):
            restore.pop(key)
        with closing(sqlite3.connect(db)) as connection:
            revisions = connection.execute(
                "SELECT revision_id, root FROM l5_revisions ORDER BY branch_id, sequence"
            ).fetchall()
            blobs = connection.execute("SELECT digest FROM l5_blobs ORDER BY digest").fetchall()
        return dict(integrity=integrity, revisions=len(revisions), blobs=len(blobs),
                    lineage_digest=bench.canonical_hash(revisions), blob_digest=bench.canonical_hash(blobs),
                    sporting_counts=result["sporting_counts"], saved_state_digest=result["saved_state_digest"],
                    reservations_digest=bench.canonical_hash(result["finals_reservations"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source", type=Path)
    mode.add_argument("--two-finals", action="store_true")
    parser.add_argument("--profile", help="Local output prefix for per-slot cProfile files")
    args = parser.parse_args()
    os.environ["BETA_ENGINE_MATCH_WORKERS"] = "0"
    os.environ["SQUASH_GEN2_SLOT_WORKERS"] = "1"
    if args.two_finals and args.profile:
        parser.error("--profile requires --source")
    print(json.dumps(two_finals() if args.two_finals else measure(args.source, args.profile), sort_keys=True))
