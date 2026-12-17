"""Compare existing Gen II reader caps using byte-identical compacted Saved copies."""

from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace


def compact(path, run, branch):
    """Benchmark-private subprocess: use the real, root-neutral L5 compactor."""
    from beta_engine.experiment_gen2.internal import check_store, configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    if (path.is_symlink() or path.name != "synthetic.sqlite"
            or not path.parent.name.startswith("gen2-native-scale-w")
            or not path.parent.parent.name.startswith("gen2-native-scale-worker-")):
        raise ValueError("This benchmark requires an owned synthetic snapshot")
    check_store(path, run, branch)
    with closing(L5Store(path, run_id=run)) as store:
        expected = store.branch_head(run, branch)
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as engine:
            if engine.pending or (engine.head_id, engine.head_root) != expected:
                raise RuntimeError("The benchmark snapshot does not own the clean Saved position")
            events = engine.closed["cp.events"].element_digests(engine.sink)
            editions = engine.closed["tour.editions"].element_digests(engine.sink)
            selected = set((*events, *editions))
        # Existing lossless encoding, on the fixture only; not a new policy.
        result = store.compact_cold(selected, preset=3)
        if store.branch_head(run, branch) != expected or store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise RuntimeError("Compaction moved the Saved head or left a busy WAL")
    print(json.dumps({**result, "events": len(events), "editions": len(editions), "head": expected[0]}))


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def proc_ticks(pid):
    tail = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return int(tail[11]) + int(tail[12]), int(tail[13]) + int(tail[14])


def rss_tree(root):
    """Sample concurrent VmRSS, preserving main/descendants separately."""
    seen, amounts = set(), {}
    pids = [root]
    while pids:
        pid = pids.pop()
        if pid in seen:
            continue
        seen.add(pid)
        try:
            status = Path(f"/proc/{pid}/status").read_text().splitlines()
            rss = next(line for line in status if line.startswith("VmRSS:"))
            amounts[pid] = int(rss.split()[1])
            for task in Path(f"/proc/{pid}/task").iterdir():
                try:
                    children = (task / "children").read_text()
                except (FileNotFoundError, ProcessLookupError):
                    continue
                pids.extend(int(n) for n in children.split())
        except (FileNotFoundError, ProcessLookupError, StopIteration):
            continue  # Short-lived workers may exit between the two reads.
    return amounts.get(root, 0), sum(amounts.values()), sum(pid != root for pid in amounts)


@contextmanager
def sampling(pid):
    stop = threading.Event()
    results = []

    def sample():
        while not stop.is_set():
            results.append(rss_tree(pid))
            stop.wait(0.02)

    worker = threading.Thread(target=sample, name="native-reader-rss", daemon=True)
    worker.start()
    try:
        yield results
    finally:
        stop.set()
        worker.join()


def summarise_rss(observations, workers):
    main = max(v[0] for v in observations)
    tree = max(v[1] for v in observations)
    strict_observed = max(v[2] for v in observations)
    completed_workers = max((item["actual"] for item in workers), default=0)
    # Some process namespaces do not expose spawned workers in /proc's
    # children lists. Do not silently return main RSS as concurrent tree RSS
    # when the actual production scan completed tasks in unseen processes.
    incomplete = strict_observed < completed_workers
    return dict(sampled_main_rss_kib=main, sampled_tree_rss_kib=None if incomplete else tree,
                observed_live_descendants=None if incomplete else strict_observed, rss_samples=len(observations),
                rss_coverage="worker-observation-incomplete" if incomplete else "sampled")


def log_profile(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def read_trial(snapshot, identity, expected, scope, cap, parent):
    from tools.gen2_controlled_bench.native_scale import (
        Measurement, TICKS, call, json_sha, require,
    )

    owner, route = scope
    with tempfile.TemporaryDirectory(prefix="gen2-native-scale-read-", dir=parent) as scratch:
        directory = Path(scratch)
        database = directory / "synthetic.sqlite"
        shutil.copyfile(snapshot, database)
        require(digest_file(database) == identity, "Trial did not begin with the exact source bytes")
        bench = Measurement(database, profile_ledger=True)
        bench.env["SQUASH_GEN2_MAX_READERS"] = str(cap)
        with bench.server(owner, "restart") as (base, pid):
            before = proc_ticks(pid)
            with sampling(pid) as observations:
                cold = bench.perform("cold", lambda: call("GET", base + route, 200), pid=pid)
            after = proc_ticks(pid)
            warm = bench.perform("warm", lambda: call("GET", base + route, 200), pid=pid)
        proof = log_profile(directory / "ledger-profile.jsonl")
        require([row["operation"] for row in proof] == ["server_startup", "inspect", "inspect"],
                "Unexpected ordinary HTTP profiler operation order")
        require(cold == warm, "First and warm HTTP projections differ")
        # A fresh process resets this transient API field; every other field
        # must reproduce the exact captured Saved snapshot's projection.
        cold_expected = {**expected, "draft_version": 0}
        differing = sorted(k for k in set(cold) | set(cold_expected) if cold.get(k) != cold_expected.get(k))
        require(cold == cold_expected, f"Fresh Saved projection differs in: {differing}")
        require(digest_file(snapshot) == digest_file(database) == identity,
                "The HTTP reads wrote to the snapshot or trial file")
        require(observations and all(value >= 0 for value in proof[1]["counters"].values()),
                "Missing memory observations or decreasing store counters")
        ready, cold_read, warm_read = bench.operations
        return dict(
            cap=cap, fixture_sha256=identity, projection_sha256=json_sha(cold),
            ready_wall_s=ready["wall_s"], cold_wall_s=cold_read["wall_s"],
            warm_wall_s=warm_read["wall_s"], cold_client_cpu_s=cold_read["client_cpu_s"],
            cold_main_cpu_s=round((after[0] - before[0]) / TICKS, 6),
            cold_reaped_children_cpu_s=round((after[1] - before[1]) / TICKS, 6),
            **summarise_rss(observations, proof[1]["worker_runs"]),
            workers=proof[1]["worker_runs"], projection=proof[1]["closed_projection"],
            parent_ledger_counters=proof[1]["counters"],
        )


def run_probe(directory):
    from tools.gen2_controlled_bench.native_scale import (
        Measurement, ROOT, json_sha, prepare_saved, require,
    )

    depths = 0, 24
    work = Measurement(directory / "synthetic.sqlite")
    snapshots = {}

    def capture(depth, view):
        if depth not in depths:
            return
        target = directory / f"gen2-native-scale-w{depth + 4}" / "synthetic.sqlite"
        target.parent.mkdir()
        # The source has a live SQLite process. A read-only backup copies the
        # exact committed Saved prefix including WAL, never raw live file bytes.
        with (closing(sqlite3.connect(work.path.as_uri() + "?mode=ro", uri=True)) as source,
              closing(sqlite3.connect(target)) as output):
            source.backup(output)
        snapshots[depth] = target, view

    args = SimpleNamespace(players=32, draw=8, width=52, seasons=2, seed=802, weeks_after=max(depths))
    opening, owner, route, _, matches, rankings, package, _ = prepare_saved(args, directory, work, capture=capture)
    require(set(snapshots) == set(depths), "The generated Saved fixture missed a requested depth")
    cases = []
    for depth in depths:
        snapshot, expected = snapshots[depth]
        compaction = subprocess.run(
            [sys.executable, "-m", "tools.gen2_controlled_bench.native_worker_abba", "--compact",
             str(snapshot), owner[1], owner[3]], env=work.env, cwd=ROOT, timeout=120,
            capture_output=True, text=True, check=True,
        )
        physical = json.loads(compaction.stdout)
        require(physical["recompressed"] > 0 and physical["bytes_after"] < physical["bytes_before"]
                and physical["head"] == expected["saved_head_revision_id"], "No root-neutral compression observed")
        digest = digest_file(snapshot)
        audit = work.cli("audit_fixture", "audit", snapshot, *owner)
        require(audit == dict(started_at=opening["revision_id"], head=physical["head"], anchor="not-used",
                              steps=11+depth, revisions=9+depth),
                "Fixture failed complete anchor-free replay after compaction")
        wal = snapshot.with_name("synthetic.sqlite-wal")
        require((not wal.exists() or wal.stat().st_size == 0) and digest_file(snapshot) == digest,
                "Audit left WAL bytes or changed the fixture")
        arms = [read_trial(snapshot, digest, expected, (owner, route), cap, directory) for cap in (1, 4, 4, 1)]
        require(all(arm["projection"] == {"editions": 1, "events": physical["events"], "rows": 1} for arm in arms),
                "HTTP reader did not materialize the full expected synthetic closed projection")
        require(not any(arm["workers"] for arm in arms if arm["cap"] == 1),
                "The serial cap unexpectedly used a parallel reader")
        require(all(worker["complete"] for arm in arms for worker in arm["workers"]),
                "An attempted worker projection failed complete exact materialization")
        cases.append(dict(depth=depth, elapsed_week=expected["state"]["week"]["week"],
                          size_bytes=snapshot.stat().st_size, fixture=physical, audit=audit, trials=arms))
    return dict(schema="gen2.native-worker-abba.v1", cases=cases, matches=len(matches),
                rallies=sum(m["rally_count"] for m in matches), generated_players=args.players,
                edition_package_sha256=json_sha(package), published_match_summaries_sha256=json_sha(matches),
                published_ranking_points_sha256=json_sha(sorted((r["player_id"], r["points"]) for r in rankings)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compact", nargs=3, metavar=("PATH", "RUN", "BRANCH"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.compact:
        path, run, branch = args.compact
        compact(Path(path), run, branch)
        return
    if sys.platform != "linux" or not __debug__:
        parser.error("Use Linux /proc process accounting and a non-optimized Python interpreter")
    with tempfile.TemporaryDirectory(prefix="gen2-native-scale-worker-") as directory:
        report = run_probe(Path(directory))
    report["source_commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
