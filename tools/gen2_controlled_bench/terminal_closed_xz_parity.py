"""One exact generated W24 proof of compact_cold on a disposable cp.events-only copy."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from beta_engine.experiment_gen2.internal import configure_internal_runtime
from tests.support.gen2_native import NativeCareer
from tools.gen2_controlled_bench import terminal_closed_xz_attribution as attribution
from tools.gen2_controlled_bench.cold_saved_inspect import digest, exact_checkpoint

EXPECTED_OUTCOMES = "f0d78f00c1534f6486d8d7ea5078cdcb629f973e551f463ecd0548112bb7dcb7"
ORIGIN_HEAD = "saved-revision-38ef4174c84c9a72a780fe135639f833"
STORAGE_LABEL = "cp.events"
EXPECTED_PHYSICAL = {"blobs": 86, "recompressed": 86, "bytes_before": 15_621_398, "bytes_after": 9_823_484}


def event(name, **values):
    print(json.dumps({"stage": name, **values}, sort_keys=True), flush=True)


def capacity(path):
    line = next(line for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
    return {"available_ram_kib": int(line.split()[1]), "free_tmp_kib": shutil.disk_usage(path).free // 1024}


def guard(path, *, first=False):
    limits = (4 * 1024**2, 1024**2) if first else (3_565_159, 850 * 1024)
    for check in range(16):
        sample = capacity(path)
        if all(value >= limit for value, limit in zip(sample.values(), limits, strict=True)):
            return sample
        if first or check == 15:
            raise RuntimeError(f"Capacity gate stopped this proof before another leg: {sample}")
        if check == 0:
            event("paused-for-capacity", **sample)
        time.sleep(4)
    raise RuntimeError("Capacity guard did not finish")


def open_immutable(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)


def authenticated_reader(db):
    store = object.__new__(attribution.L5Store)
    store.db, store.counters, store.run_id = db, attribution.Counters(), attribution.RUN
    store._require_format()
    return store


def physical(path):
    with closing(open_immutable(path)) as db:
        page_size, = db.execute("PRAGMA page_size").fetchone()
        pages, = db.execute("PRAGMA page_count").fetchone()
        free, = db.execute("PRAGMA freelist_count").fetchone()
        blob_total, = db.execute("SELECT SUM(length(body)) FROM l5_blobs").fetchone()
    wal = Path(str(path) + "-wal")
    return {"file_bytes": path.stat().st_size, "wal_bytes": wal.stat().st_size if wal.exists() else 0,
            "page_bytes": page_size, "page_count": pages, "free_pages": free,
            "free_page_bytes": free * page_size, "allocated_nonfree_page_bytes": (pages - free) * page_size,
            "all_stored_blob_bytes": blob_total}


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def observe(path):
    start = time.perf_counter()
    career = NativeCareer(path, {"run_id": attribution.RUN, "branch_id": attribution.BRANCH})
    with career.serve() as tour:
        view = tour.view()
        attribution.need(view["saved"] and view["saved_head_revision_id"] == attribution.HEAD,
                         "Real Admin did not return the exact signed Saved state")
        week = view["state"]["week"]
        attribution.need((week["season_index"], week["week"]) == (0, 24), "Wrong cold week")
        editions = view["edition_evidence"]
        matches = sum(len(row["matches"]) for row in editions.values())
        rallies = sum(m["rally_count"] for row in editions.values() for m in row["matches"])
        awards = {(row["player_id"], eid): (row["qualification_points"], row["main_points"])
                  for eid, result in editions.items() for row in result["results"]}
        contributions = {(pid, row["edition_id"]): (row["qualification_points"], row["main_points"])
                         for pid, rows in view["contributions"].items() for row in rows}
        attribution.need((len(editions), matches, rallies, len(awards)) == (16, 120, 6194, 136)
                         and awards == contributions and canonical(editions) == EXPECTED_OUTCOMES,
                         "Cold sporting evidence differs from the original authority")
        return {"full_payload_sha256": canonical(view), "ranking_sha256": canonical(view["state"]["rankings"]),
                "signed_editions_sha256": canonical(editions), "matches": matches, "rallies": rallies,
                "awards": len(awards), "editions": len(editions), "saved_head": view["saved_head_revision_id"],
                "fresh_process_to_view_wall_s": round(time.perf_counter() - start, 6)}


def checkpoint(path):
    return exact_checkpoint(path, attribution.RUN, attribution.BRANCH, attribution.HEAD, attribution.SAVED_ROOT)


def check_owned_target(path, source):
    attribution.need(not path.is_symlink() and path.name == "candidate.sqlite"
                     and path.parent.name.startswith("gen2-local-w24-cp-xz-")
                     and path.stat().st_nlink == 1 and not path.samefile(source), "Wrong disposable target")
    attribution.need(checkpoint(path) == attribution.REVISIONS, "Wrong candidate Saved boundary")


def compact(path, source):
    check_owned_target(path, source)
    with closing(open_immutable(path)) as db:
        groups, _ = attribution.closed_targets(authenticated_reader(db))
    targets = groups[STORAGE_LABEL]
    start, cpu = time.perf_counter(), time.process_time()
    with closing(attribution.L5Store(path, run_id=attribution.RUN)) as store:
        report = store.compact_cold(targets, preset=attribution.CANDIDATE_PRESET)
        attribution.need(store.branch_head(attribution.RUN, attribution.BRANCH) == (
            attribution.HEAD, attribution.SAVED_ROOT), "Existing compactor moved the Saved Branch")
        attribution.need(store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0,
                         "Compaction left a busy WAL")
    elapsed = {"wall_s": round(time.perf_counter() - start, 6), "cpu_s": round(time.process_time() - cpu, 6)}
    attribution.need(report == EXPECTED_PHYSICAL, "On-copy compaction did not match streamed attribution")
    return set(targets), {**report, **elapsed}


def check_blob_parity(source, path, targets):
    with closing(open_immutable(source)) as left, closing(open_immutable(path)) as right:
        for query in (
            "SELECT * FROM l5_meta ORDER BY key",
            "SELECT * FROM l5_branches ORDER BY branch_id",
            "SELECT * FROM l5_revisions ORDER BY revision_id",
            "SELECT * FROM l5_index ORDER BY rowid",
        ):
            attribution.need(left.execute(query).fetchall() == right.execute(query).fetchall(),
                             "Non-body SQLite ledger rows changed")
        old, new = authenticated_reader(left), authenticated_reader(right)
        digests = [d for (d,) in left.execute("SELECT digest FROM l5_blobs ORDER BY digest")]
        attribution.need(digests == [d for (d,) in right.execute("SELECT digest FROM l5_blobs ORDER BY digest")],
                         "Stored blob identities changed")
        for digest_id in digests:
            a, b = old._read_blob_body(digest_id), new._read_blob_body(digest_id)
            if digest_id in targets:
                attribution.need(len(b) < len(a) and b.startswith(attribution.XZ_MAGIC)
                                 and old._inflate(digest_id, a) == new._inflate(digest_id, b),
                                 "A selected compacted body differs logically")
            else:
                attribution.need(a == b, "Existing compactor touched a body outside cp.events")
    return {"authenticated_changed_bodies": len(targets), "bit_identical_unselected_bodies": len(digests)-len(targets)}


def audit(path):
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "audit", str(path),
         "--run", attribution.RUN, "--branch", attribution.BRANCH],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True, timeout=300, check=True,
    )
    report = json.loads(result.stdout)
    attribution.need(report == {"revisions": 156, "steps": 156, "head": attribution.HEAD,
                                "started_at": ORIGIN_HEAD, "anchor": "not-used"},
                     "Compacted independent replay disagreed with the prior untouched control")
    return {"wall_s": round(time.perf_counter() - start, 6), "report": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.absolute()
    attribution.check_checkout()
    attribution.check_input(source)
    scratch = Path(gettempdir())
    event("capacity-start", **guard(scratch, first=True))
    configure_internal_runtime()
    with TemporaryDirectory(prefix="gen2-local-w24-cp-xz-") as work:
        path = Path(work) / "candidate.sqlite"
        shutil.copyfile(source, path)
        path.chmod(0o600)
        attribution.need(digest(path) == attribution.SOURCE_SHA, "Disposable copy bytes differ")
        original = physical(path)
        baseline = observe(path)
        attribution.need(digest(path) == attribution.SOURCE_SHA, "Baseline cold view mutated the synthetic copy")
        event("baseline-cold", **baseline, physical=original)
        event("capacity-before-compact", **guard(scratch))
        targets, packed = compact(path, source)
        parity = check_blob_parity(source, path, targets)
        after = physical(path)
        event("compact-and-parity", **packed, **parity, physical=after)
        event("capacity-before-after-cold", **guard(scratch))
        compacted_sha = digest(path)
        restored = observe(path)
        attribution.need({k: v for k, v in baseline.items() if not k.endswith("wall_s")}
                         == {k: v for k, v in restored.items() if not k.endswith("wall_s")},
                         "Whole cold HTTP payload, ranking or signed evidence changed after compaction")
        attribution.need(digest(path) == compacted_sha, "Compacted cold HTTP view mutated the snapshot")
        event("compacted-cold", **restored, compacted_sqlite_sha256=compacted_sha)
        event("capacity-before-compact-replay", **guard(scratch))
        replay = audit(path)
        attribution.need(digest(path) == compacted_sha and checkpoint(path) == attribution.REVISIONS,
                         "Compacted independent replay changed the Saved snapshot")
        event("compacted-anchor-free-replay", **replay)
    attribution.check_input(source)
    event("finished", source_unchanged=True, disposable_removed=True, no_vacuum=True,
          process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          waited_child_max_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    main()
