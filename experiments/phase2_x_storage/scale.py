"""Reduced physical sampling by synthetic year. No sporting simulation or extrapolation.

Each year has 76 distinct tiny edition records, one variable-size synthetic
roster and a sample container. The latter wraps one or two *unchanged* match
records in new synthetic IDs. Sampling cycles through the generated corpus.
The nested source IDs and all evidence remain original, not new played results.
"""

from collections import defaultdict
from pathlib import Path
import json
import shutil
import sqlite3
import tempfile
from time import perf_counter_ns, process_time_ns

from beta_engine.experiment_gen2.inspection_budget import _available
from tools.gen2_benchmark_memory import peak_rss_kib

from . import frames
from .store import EMPTY, Store, check, encode, sha

MIB = 1 << 20
RAM_FLOOR = 1024 * MIB
DISK_FLOOR = 1536 * MIB  # Includes room for the capped DB, WAL and scratch.
DB_CAP = 128 * MIB
MAX_BATCH = 8 * MIB
YEARS = (25, 50, 100)


class Pressure(RuntimeError):
    """Stop only this disposable scale run, preserving completed evidence."""


def _budget(ram, disk):
    if ram is None or ram < RAM_FLOOR:
        raise Pressure("available memory unknown or below 1 GiB")
    if disk < DISK_FLOOR:
        raise Pressure("free disk below 1.5 GiB")


def _sources(corpus, blobs, guard):
    """Index exact input spans without retaining another copy of the corpus."""
    planned = defaultdict(set)
    for view in corpus.views:
        for row in view["matches"]:
            planned[row["digest"]].add(row["mid"])
    sources = {}
    for key in sorted(planned):
        guard()
        raw = blobs[key]
        check(len(raw) <= 16 * MIB and sha(raw) == key, "unsupported source slot")
        entries = frames._directory(raw)
        check({mid for mid, *_ in entries} == planned[key], "source slot coverage")
        for mid, offset, size, digest in entries:
            check(size <= 2 * MIB, "sample exceeds small-scale limit")
            record = memoryview(raw)[offset:offset + size]
            check(sha(record) == digest, "sample differs from source")
            sources[digest] = record
    check(len(sources) >= 2, "need varying physical samples")
    return sorted(sources.items())


def _sample_indices(year, count):
    # Alternate 1 and 2, advancing the cursor by exactly that number.
    first = (year - 1) + (year - 1) // 2
    return [(first + i) % count for i in range(1 + (year % 2 == 0))]


def _year(year, sources):
    prefix = f"X-{year:03d}"
    records = {}
    for i in range(1, 77):
        eid = f"{prefix}-E{i:02d}"
        records[eid] = encode(dict(id=eid, kind="edition", year=year, sequence=i,
                                   label=sha(eid.encode())[:8 + i % 45]))
    roster = prefix + "-roster"
    records[roster] = encode(dict(
        id=roster, kind="synthetic-roster",
        players=[sha(f"{prefix}-{i}".encode()) for i in range(24 + (year * 37) % 161)]))
    samples = {}
    for i, index in enumerate(_sample_indices(year, len(sources)), 1):
        digest, raw = sources[index]
        mid = f"{prefix}-M{i}"
        # Only the outer wrapper is synthetic. Preserve unknown fields, Unicode
        # and the exact lexical representation of numbers in the source.
        samples[mid] = b"".join((b'{"match_id":', encode(mid), b',"original":', raw,
                                 b',"original_sha256":', encode(digest), b'}'))
    sid = prefix + "-sample"
    records[sid] = (b'{"accepted":[' + b",".join(samples.values()) + b'],"id":' +
                    encode(sid) + b',"kind":"synthetic-sample"}')
    return records, sid, samples


def _verify_ids(store, records, sid, samples, ids):
    for name, body in records.items():
        check(name not in ids, "repeated synthetic ID")
        raw = store.get(sha(body))
        check(raw == body and json.loads(raw)["id"] == name, "wrong synthetic blob")
        ids.add(name)
    for mid, expected in samples.items():
        check(mid not in ids, "repeated synthetic match ID")
        raw = store.detail(sha(records[sid]), mid)
        check(raw == expected and json.loads(raw)["match_id"] == mid, "wrong sample or original")
        ids.add(mid)


def _files(path):
    sizes = {}
    for name, suffix in (("db", ""), ("wal", "-wal"), ("shm", "-shm")):
        target = path / ("index.sqlite" + suffix)
        sizes[name] = target.stat().st_size if target.exists() else 0
    return sizes


def _batches(first, end, sources, guard):
    """Amortize full parent verification without buffering the whole history."""
    years, size = [], 0
    for year in range(first, end + 1):
        guard()
        item = _year(year, sources)
        added = sum(map(len, item[0].values()))
        check(added <= MAX_BATCH, "year exceeds batch limit")
        if years and (len(years) == 10 or size + added > MAX_BATCH):
            yield year - 1, years, size
            years, size = [], 0
        years.append(item)
        size += added
    if years:
        yield end, years, size


def _checkpoint(path, pin, years, totals, guard):
    guard()
    with Store(path) as reader:
        start, cpu = perf_counter_ns(), process_time_ns()
        check(reader.verify(pin) == 78 * years, "incomplete scale checkpoint")
        wall_ns, cpu_ns = perf_counter_ns() - start, process_time_ns() - cpu
        guard()
        packed, frames_count = reader.db.execute("SELECT SUM(length(body)), count(*) FROM frames").fetchone()
        manifests, = reader.db.execute("SELECT SUM(length(layout)) FROM manifests").fetchone()
        delta, = reader.db.execute("SELECT SUM(length(delta)) FROM commits").fetchone()
        check(packed <= DB_CAP, "packed body cap")
        return {
            **totals, "years": years, "edition_records": years * 76,
            "sampled_matches": years + years // 2, "blobs": len(reader.pins),
            "frames": frames_count, "packed_bytes": packed, "manifest_bytes": manifests,
            "commit_delta_bytes": delta, "files_at_reopen": _files(path), "receipt": pin,
            "verify_wall_ns": wall_ns, "verify_cpu_ns": cpu_ns,
            "process_lifetime_peak_rss_kib": peak_rss_kib(),
        }


def _write(path, sources, report, guard, milestones):
    pin, ids = EMPTY, set()
    totals = dict(raw_bytes=0, write_wall_ns=0, write_cpu_ns=0, peak_observed_wal_bytes=0,
                  peak_batch_raw_bytes=0, transactions=0)
    first = 1
    for end in milestones:
        with Store(path) as store:
            page_size, = store.db.execute("PRAGMA page_size").fetchone()
            limit, = store.db.execute(f"PRAGMA max_page_count={DB_CAP // page_size}").fetchone()
            check(limit * page_size <= DB_CAP, "SQLite cap unavailable")
            for year, items, size in _batches(first, end, sources, guard):
                guard()
                batch = {sha(raw): raw for records, _, _ in items for raw in records.values()}
                check(len(batch) == 78 * len(items), "collapsed synthetic blob")
                start, cpu = perf_counter_ns(), process_time_ns()
                pin = store.put(f"through-year-{year}", pin, batch)
                totals["write_wall_ns"] += perf_counter_ns() - start
                totals["write_cpu_ns"] += process_time_ns() - cpu
                totals["raw_bytes"] += size
                totals["peak_batch_raw_bytes"] = max(totals["peak_batch_raw_bytes"], size)
                totals["transactions"] += 1
                totals["peak_observed_wal_bytes"] = max(totals["peak_observed_wal_bytes"], _files(path)["wal"])
                for records, sid, samples in items:
                    guard()
                    _verify_ids(store, records, sid, samples, ids)
                totals["verified_unique_ids"] = len(ids)
                del records, batch, samples, items
            totals["files_before_close"] = _files(path)
        report["checkpoints"].append(_checkpoint(path, pin, end, totals, guard))
        first = end + 1


def run(corpus, blobs, directory: Path):
    """Cumulative 25/50/100-year reduced workload. The caller serializes benchmarks."""
    report = {
        "scope": "Reduced synthetic envelopes, no FAX volume, play, or acceptance claim",
        "distribution": "76 edition records, 24–184 roster tokens, 1 odd/2 even sampled matches per year",
        "sampling": "Cycle through distinct original records sorted by SHA-256, with replacement across years",
        "storage": "SQLite WAL, zlib, width 1. Up to 10 years / 8 MiB raw per commit amortize parent verification.",
        "timing": "Cumulative Store.put incl. readback. Separate full Store.verify at each reopen.",
        "rss": "Lifetime high-water mark of this process including source generation, no worker",
        "db_cap_bytes": DB_CAP, "disk_floor_bytes": DISK_FLOOR, "ram_floor_bytes": RAM_FLOOR,
        "checkpoints": [],
    }
    directory.mkdir(exist_ok=True, parents=True)

    def guard():
        memory, disk = _available(), shutil.disk_usage(directory).free
        report.setdefault("initial_ram_available_bytes", memory)
        report.setdefault("initial_disk_free_bytes", disk)
        report["min_disk_free_bytes"] = min(disk, report.get("min_disk_free_bytes", disk))
        if memory is not None:
            report["min_ram_available_bytes"] = min(memory, report.get("min_ram_available_bytes", memory))
        _budget(memory, disk)

    try:
        guard()
        sources = _sources(corpus, blobs, guard)
        report["source_records"] = len(sources)
        report["source_set_sha256"] = sha(encode([digest for digest, _ in sources]))
        report["planned_original_payload_bytes"] = sum(
            len(sources[i][1]) for y in range(1, YEARS[-1] + 1)
            for i in _sample_indices(y, len(sources)))
        with tempfile.TemporaryDirectory(dir=directory, prefix="scale-") as work:
            _write(Path(work), sources, report, guard, YEARS)
    except Pressure as exc:
        return dict(report, status="stopped", reason=str(exc))
    except sqlite3.OperationalError as exc:
        if getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_FULL:
            raise
        return dict(report, status="stopped", reason="SQLite database cap or disk full")
    return dict(report, status="complete")
