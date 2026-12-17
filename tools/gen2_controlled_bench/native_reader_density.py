"""Run paired 1/4-reader cold Admin measurements on two generated W52 histories."""

from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS, _advance_to, _approve_pair, _campaign_root, _check_award_set, _play_and_confirm_pair,
)
from tests.support.gen2_native import NativeTour
from tools.gen2_controlled_bench.native_scale import Measurement, ROOT, json_sha, prepare_saved, require, stored_rows
from tools.gen2_controlled_bench.native_worker_abba import digest_file, read_trial


def generated_sources(directory):
    sparse = directory / "sparse-play"
    sparse.mkdir()
    work = Measurement(sparse / "synthetic.sqlite")
    args = SimpleNamespace(players=32, draw=8, width=52, seasons=3, seed=802, weeks_after=54)
    opening, owner, route, _, matches, _, _, view = prepare_saved(args, sparse, work)
    yield "sparse", work.path, opening, owner, route, view, len(matches), 65

    dense = directory / "dense-play"
    dense.mkdir()
    career = _campaign_root(dense)
    # Keep server logs out of stdout: stdout is the machine-readable report.
    # Reuse the same browserless HTTP fixture methods and SQLite lifecycle.
    with Measurement(career.database).server(career.owner(), "play", return_process=True) as (base, child):
        tour = NativeTour(base + career.route(), child)
        fields = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields)
        _check_award_set(_advance_to(tour, 0, 5), fields)
        fields = _approve_pair(tour, 1, _advance_to(tour, 1, 3))
        _advance_to(tour, 1, 5)
        _play_and_confirm_pair(tour, fields)
        view = _advance_to(tour, 1, 6)
        _check_award_set(view, fields)
    require(set(view["edition_evidence"]) == {event for group in GROUPS for event in group},
            "Dense case did not materialize all four real Editions")
    yield "denser", career.database, career.opening, career.owner(), career.route(), view, 24, 73


def freeze(directory, material):
    name, path, opening, owner, route, view, match_count, steps = material
    evidence = view["edition_evidence"]
    matches = [match for rows in evidence.values() for match in rows["matches"]]
    require(len(matches) == len({row["match_id"] for row in matches}) == match_count
            and all(row["rally_count"] > 0 for row in matches), "Missing played match evidence")
    week = view["state"]["week"]
    require((week["season_index"], week["week"]) == (1, 6)
            and len(view["players"]) == 32 and view["saved"], "Mismatched fixture depth/roster")
    snapshot = directory / f"gen2-native-scale-w{week['week']}-{name}" / "synthetic.sqlite"
    snapshot.parent.mkdir()
    with (closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as src,
          closing(sqlite3.connect(snapshot)) as dst):
        src.backup(dst)
    before_bytes = snapshot.stat().st_size
    bench = Measurement(snapshot)
    completed = subprocess.run(
        [sys.executable, "-m", "tools.gen2_controlled_bench.native_worker_abba", "--compact",
         str(snapshot), owner[1], owner[3]],
        env=bench.env, cwd=ROOT, timeout=120, capture_output=True, text=True, check=True,
    )
    physical = json.loads(completed.stdout)
    require(physical["recompressed"] > 0 and physical["bytes_after"] < physical["bytes_before"]
            and physical["head"] == view["saved_head_revision_id"], "No root-neutral compression observed")
    digest = digest_file(snapshot)
    audit = bench.cli("audit_fixture", "audit", snapshot, *owner)
    rows = stored_rows(snapshot)
    require(audit == dict(started_at=opening["revision_id"], head=physical["head"], anchor="not-used",
                          steps=steps, revisions=rows["revisions"] - 1),
            "Fixture failed complete anchor-free replay after compaction")
    wal = snapshot.with_name("synthetic.sqlite-wal")
    require((not wal.exists() or wal.stat().st_size == 0) and digest_file(snapshot) == digest,
            "Audit left WAL bytes or changed the fixture")
    report = dict(name=name, week=week, fixture=physical, audit=audit, matches=len(matches),
                  rallies=sum(m["rally_count"] for m in matches), editions=len(evidence),
                  completed_seasons=view["saved_completed_seasons"],
                  sqlite_bytes_before_compaction=before_bytes, sqlite_bytes=snapshot.stat().st_size,
                  match_evidence_sha256=json_sha(matches), ranking_rows_sha256=json_sha(view["state"]["rankings"]),
                  sqlite_sha256=digest, l5=rows)
    return report, snapshot, digest, view, owner, route


def measure(directory, case):
    report, path, digest, expected, owner, route = case
    arms = [read_trial(path, digest, expected, (owner, route), cap, directory) for cap in (1, 4, 4, 1)]
    require(len({arm["projection_sha256"] for arm in arms}) == 1
            and all(arm["projection"] == {"editions": report["editions"], "events": report["fixture"]["events"],
                                          "rows": report["editions"]} for arm in arms),
            "HTTP reader did not materialize the full expected synthetic closed projection")
    require(not any(arm["workers"] for arm in arms if arm["cap"] == 1),
            "The serial cap unexpectedly used a parallel reader")
    require(all(worker["complete"] for arm in arms for worker in arm["workers"]),
            "An attempted worker returned an incomplete exact projection")
    return {**report, "trials": arms}


def run_probe(directory, gate):
    cases = [freeze(directory, source) for source in generated_sources(directory)]
    print("Both exact fixture backups prepared and independently audited.", file=sys.stderr, flush=True)
    if gate is not None:
        # Optional local scheduling aid, not a way to control specimen input.
        deadline = time.monotonic() + 1800
        while not gate.exists():
            if time.monotonic() > deadline:
                raise TimeoutError("Local timing gate was not opened")
            time.sleep(.25)
    return dict(schema="gen2.native-reader-density.v1", generated_players=32,
                cases=[measure(directory, case) for case in cases])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-for-file", type=Path, help="Local coordination only; wait before timing startup/reads")
    args = parser.parse_args()
    if sys.platform != "linux" or not __debug__:
        parser.error("Use Linux /proc process accounting and a non-optimized Python interpreter")
    with tempfile.TemporaryDirectory(prefix="gen2-native-scale-worker-") as directory:
        report = run_probe(Path(directory), args.wait_for_file)
    report["source_commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
