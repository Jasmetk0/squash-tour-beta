"""Fresh native HTTP readers on the exact retained 1,000-player synthetic season.

This is the terminal synthetic scale fixture, not a Managed registry, FAX,
historical ATP or release check. Use one explicit read-only checkpoint. Four
sequential subprocesses reuse one verified 97.5 MB temporary copy; none share an
in-memory runtime or SQLite connection. OS file cache is intentionally not reset.
"""

import argparse
import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from tools.gen2_controlled_bench.cold_saved_inspect import (
    check_source,
    exact_checkpoint,
)
from tools.gen2_controlled_bench.native_scale import (
    TICKS,
    Measurement,
    call,
    json_sha,
    require,
)
from tools.gen2_controlled_bench.native_worker_abba import (
    log_profile,
    proc_ticks,
    sampling,
    summarise_rss,
)

# Pin the existing witness; there is no generic private-career loader.
RUN = "run-2dc031eb6510e1dcfbf60e460c26f708"
BRANCH = "branch-2dc031eb6510e1dcfbf60e460c26f708"
HEAD = "gen2-saved-58040fe6ffd74aefa633393edd165e14"
ROOT = "7f8cba35b7dff8422bbe4bea8ad7d95408c2da36cb263452ed56be386e74ffb4"
SHA = "f2d68bfd240b036f1162cedd655c4e50ab8440d9b7ff96ab4f2348aaf88d727f"
FINGERPRINTS = (
    "af7542540f189ec445fce36f9a87a73fea276bc0e4341aceda53237e8d00731b",
    "a9dbca0d47e355b93844b906fd5e6679677e24dcdf7dc86cc790c2172d6561c8",
)


def trial(database, cap):
    ledger = database.parent / "ledger-profile.jsonl"
    bench = Measurement(database, profile_ledger=True)
    bench.env["SQUASH_GEN2_MAX_READERS"] = str(cap)
    prefix = f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
    with bench.server(("--run", RUN, "--branch", BRANCH), "restart") as (base, pid):
        before = proc_ticks(pid)
        with sampling(pid) as observations:
            cold = bench.perform("cold", lambda: call("GET", base + prefix, 200), pid=pid)
        after = proc_ticks(pid)
        warm = bench.perform("warm", lambda: call("GET", base + prefix, 200), pid=pid)
    proof = log_profile(ledger)
    ledger.unlink()  # The next fresh process creates this owned temporary log itself.
    require([row["operation"] for row in proof] == ["server_startup", "inspect", "inspect"],
            "Unexpected HTTP sequence")
    require(cold == warm, "First cold and warm inspections differed")
    require((cold.get("run_id"), cold.get("branch_id"), cold.get("saved_head_revision_id"),
             cold.get("saved"), cold.get("draft_version")) == (RUN, BRANCH, HEAD, True, 0),
            "Read does not own the exact clean Saved position")
    require(tuple(cold.get(key) for key in ("checkpoint_fingerprint", "tour_fingerprint")) == FINGERPRINTS,
            "Sporting authority fingerprints changed")
    editions = cold["edition_evidence"]
    require(len(editions) == 8 and sum(len(value["matches"]) for value in editions.values()) == 60
            and len(cold["players"]) == 1000 and cold["saved_completed_seasons"] == [0],
            "Full synthetic projection has the wrong outcome scope")
    check_source(database, SHA)
    require(observations and all(value >= 0 for value in proof[1]["counters"].values()),
            "Missing resource observations or decreasing ledger counters")
    workers = proof[1]["worker_runs"]
    projection = proof[1]["closed_projection"]
    require(projection["rows"] == projection["editions"] == 8 and projection["events"] >= 24,
            "Did not verify the full closed projection")
    require(not workers if cap == 1 else all(row["requested"] <= cap for row in workers),
            "Worker logs violate the explicit reader cap")
    ready, cold_read, warm_read = bench.operations
    return {
        "requested_cap": cap,
        "workers": workers,
        "closed_projection": projection,
        "http_projection_sha256": json_sha(cold),
        "server_ready_wall_s": ready["wall_s"],
        "first_get_wall_s": cold_read["wall_s"],
        "first_get_main_cpu_s": round((after[0] - before[0]) / TICKS, 6),
        "first_get_reaped_child_cpu_s": round((after[1] - before[1]) / TICKS, 6),
        "first_get_tree_cpu_s": round((sum(after) - sum(before)) / TICKS, 6),
        "first_get_client_cpu_s": cold_read["client_cpu_s"],
        "warm_get_wall_s": warm_read["wall_s"],
        **summarise_rss(observations, workers),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tmp-dir", type=Path, help="Parent for the sole owned temporary copy")
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__:
        parser.error("Use Linux /proc process accounting and a non-optimized Python interpreter")
    original = args.checkpoint.absolute()
    check_source(original, SHA)
    require(original.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH) == 0,
            "Retained synthetic checkpoint must be read-only")
    require(exact_checkpoint(original, RUN, BRANCH, HEAD, ROOT) == 134,
            "Synthetic Saved fixture has the wrong revision count")

    # Reuse the same copy only while every preceding fresh reader proves it
    # left the SHA, sidecars and exact Saved HEAD physically unchanged.
    with TemporaryDirectory(prefix="gen2-native-scale-reader-terminal-", dir=args.tmp_dir) as scratch:
        disposable = Path(scratch) / "synthetic.sqlite"
        shutil.copyfile(original, disposable)
        check_source(disposable, SHA)
        arms = [trial(disposable, cap) for cap in (1, 2, 2, 1)]
        require(len({item["http_projection_sha256"] for item in arms}) == 1 and
                exact_checkpoint(disposable, RUN, BRANCH, HEAD, ROOT) == 134, "Reader arms differ")
    check_source(original, SHA)
    parallel = [max((entry["actual"] for entry in arm["workers"]), default=0) for arm in arms if arm["requested_cap"] == 2]
    print(json.dumps({
        "schema": "gen2.terminal-native-reader-abba.v1",
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "fixture_sha256": SHA,
        "fixture_head": HEAD,
        "fixture_root": ROOT,
        "trials": arms,
        "observed_two_workers_in_both_b_arms": parallel == [2, 2],
        "median_first_get_wall_s": {
            str(cap): median(arm["first_get_wall_s"] for arm in arms if arm["requested_cap"] == cap)
            for cap in (1, 2)
        },
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
