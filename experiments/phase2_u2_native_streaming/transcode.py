"""U2 offline Linux lab. Explicit receipts, new destinations and exclusive generated copies."""
import argparse
import fcntl
import json
import os
import resource
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing, contextmanager
from pathlib import Path

from codec import Codec, require
from pin import I1, check_engine
from storage import (
    EXTRA, FILE, FRAME, MIB, MODES, ORDER, PROFILE, audit_stock, budget, checksum,
    compare, digest, hex64, identity, layout, meta, physical, reader, roles, scan, schema,
    select, sidecars, statement, unpack_body,
)

# One 512 MiB stage, one rollback journal and conservative page/header overhead.
RESERVE = 2 * FILE + 64 * MIB
INDEX = 64 * MIB
BATCH = 16


def limits(seconds):
    require(sys.platform.startswith("linux") and 1 <= seconds <= 900, "Linux/time limit")
    for kind, bound in ((resource.RLIMIT_AS, 2048*MIB), (resource.RLIMIT_FSIZE, FILE),
                        (resource.RLIMIT_CPU, seconds), (resource.RLIMIT_CORE, 0)):
        soft, hard = resource.getrlimit(kind)
        cap = min(x for x in (soft, hard, bound) if x != resource.RLIM_INFINITY)
        resource.setrlimit(kind, (cap, cap))
    signal.alarm(seconds)
    os.umask(0o077)


def space(parent, allowed, reserve=RESERVE):
    free = shutil.disk_usage(parent).free
    require(reserve <= allowed <= RESERVE and free >= reserve + 64*MIB, "staging space")
    return free


def destination(path):
    sidecars(path)
    require(not os.path.lexists(path), "destination exists")


def publish(path, dest, source, receipt):
    # All checks, closed-file hashing and fsync precede the only publication.
    final = checksum(path)
    with path.open("rb") as f:
        os.fsync(f.fileno())
    identity(source, receipt)
    destination(dest)
    os.link(path, dest, follow_symlinks=False)
    return final


def configure(db, ceiling):
    db.execute("PRAGMA trusted_schema=OFF")
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, FRAME + 4096)
    require(db.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",), "journal")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA cache_size=-4096")
    db.execute("PRAGMA temp_store=MEMORY")
    page = db.execute("PRAGMA page_size").fetchone()[0]
    require(page == 4096, "lab stage requires 4096-byte pages")
    pages = ceiling // page
    require(db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0] == pages, "page budget")


@contextmanager
def staging(dest, binding, resume):
    work = dest.with_name("." + dest.name + ".stage")
    if not resume:
        work.mkdir(mode=0o700)
    require(not work.is_symlink() and work.is_dir() and work.stat().st_uid == os.getuid()
            and work.stat().st_mode & 0o077 == 0, "private stage required")
    fd = os.open(work, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        marker = work / "owner.json"
        path = work / ("copy" + dest.suffix)
        token = json.dumps(binding, sort_keys=True).encode()
        if resume:
            require(marker.is_file() and not marker.is_symlink() and
                    marker.stat().st_size == len(token) and marker.read_bytes() == token,
                    "resume identity")
        else:
            with marker.open("xb") as f:
                f.write(token)
                f.flush()
                os.fsync(f.fileno())
        for item in work.iterdir():
            require(item.name in (marker.name, path.name, path.name + "-journal")
                    and not item.is_symlink() and item.is_file()
                    and item.stat().st_nlink == 1 and item.stat().st_size <= FILE,
                    "unexpected staging file")
        yield path
        # The link is already visible. Never report a verification failure on cleanup.
        try:
            path.unlink()
            marker.unlink()
            work.rmdir()
        except OSError:
            print("verified output linked, private stage cleanup pending", file=sys.stderr)
    finally:
        os.close(fd)


def initialize(db, src, packed, info, receipt):
    # A single transaction before the first resumable batch. An interrupted
    # initialization is either absent or complete when SQLite reopens the stage.
    if db.execute("SELECT count(*) FROM sqlite_schema").fetchone()[0] == 0:
        db.executescript("BEGIN IMMEDIATE;\n" + schema(packed))
        for table in ORDER:
            if table == "l5_blobs":
                continue
            rows = src.execute(statement(table, not packed))
            fields = ",".join("?" for _ in rows.description)
            db.executemany(f"INSERT INTO {table} VALUES ({fields})", rows)
        if packed:
            db.executemany("INSERT INTO l5_meta VALUES (?,?)",
                           zip(EXTRA, (PROFILE + info["mode"], info["inventory"], receipt)))
        db.commit()
    layout(db, packed)
    meta(db, packed)
    require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "stage integrity")


def copy_rows(src, db, codec, packing, mode, known, *, stop_after=None):
    """Checkpoint in digest order. Existing rows must be an exact verified prefix."""
    target = physical("l5_blobs", packing)
    done, end = db.execute(f"SELECT count(*),max(digest) FROM {target}").fetchone()
    counts = Counter()
    meter = budget(src)
    probe = Codec()
    for key, body in src.execute(statement("l5_blobs", not packing)):
        raw, original = unpack_body(codec, key, body, "stock" if packing else mode)
        meter.charge(len(raw))
        if end is not None and key <= end:
            prior = db.execute(f"SELECT body FROM {target} WHERE digest=?", (key,)).fetchone()
            require(prior is not None, "checkpoint gap")
            prev, old = unpack_body(probe, key, prior[0], mode if packing else "stock")
            require(prev == raw and old == original, "checkpoint mismatch")
            if packing and key not in known:
                require(prior[0] == body, "unreferenced checkpoint envelope")
            counts["resumed"] += 1
            continue
        if packing and key not in known:
            value, reason = original, "unreferenced"
        elif packing:
            value, reason = select(codec, raw, original, mode)
        else:
            value, reason = original, "restored" if body.startswith(b"U") else "copied"
        db.execute(f"INSERT INTO {target} VALUES (?,?)", (key, value))
        counts[reason] += 1
        counts["new"] += 1
        counts["new_input_bytes"] += len(body)
        counts["new_output_bytes"] += len(value)
        if counts["new"] % BATCH == 0:
            db.commit()
        if stop_after is not None and counts["new"] == stop_after:
            raise InterruptedError("test interruption")
    require(counts["resumed"] == done, "checkpoint extra row")
    db.commit()
    return dict(counts)


def convert(source, dest, receipt, codec, *, mode=None, resume=False,
            disk=RESERVE, stop_after=None):
    """Pack when mode is explicit. Otherwise rebuild an independent stock database."""
    packing = mode is not None
    require(not packing or mode in MODES, "bad strategy")
    require(dest.suffix == (".u2" if packing else ".sqlite"), "bad destination")
    destination(dest)
    space(dest.parent, disk)
    identity(source, receipt)
    times = {}
    t = time.perf_counter_ns()
    with reader(source, not packing) as src:
        info = scan(src, not packing, codec)
        known = roles(source, src) if packing else None
        if packing:
            info["mode"] = mode
            audit = audit_stock(source, traversed=True)
            require(audit["raw_bytes"] == info["raw"], "raw totals")
        binding = dict(schema="u2.stage.1", source=receipt, mode=info["mode"],
                       pack=packing, inventory=info["inventory"], build=codec.version())
        times["preflight"] = time.perf_counter_ns() - t
        with staging(dest, binding, resume) as path:
            t = time.perf_counter_ns()
            with closing(sqlite3.connect(path)) as db:
                configure(db, FILE)
                initialize(db, src, packing, info, receipt)
                stats = copy_rows(src, db, codec, packing, info["mode"], known, stop_after=stop_after)
            times["staging"] = time.perf_counter_ns() - t
            t = time.perf_counter_ns()
            stock, archive = (source, path) if packing else (path, source)
            equality = compare(stock, archive, info["inventory"],
                               original_sha=receipt if packing else None)
            require(equality["mode"] == info["mode"], "profile mismatch")
            if not packing:
                audit = audit_stock(path)
                require(audit["raw_bytes"] == info["raw"], "raw totals")
            times["independent_verify"] = time.perf_counter_ns() - t
            t = time.perf_counter_ns()
            final = publish(path, dest, source, receipt)
            times["publish"] = time.perf_counter_ns() - t
    stat = dest.stat()
    return dict(info, sha256=final, source_sha256=receipt, bytes=stat.st_size,
                allocated=stat.st_blocks*512, wal=0, audit=audit, changes=stats,
                equality=equality, phase_wall_ns=times)


def manifest(source, receipt, dest, codec, disk):
    """Private, indexed per-object evidence. Never publish this database to Git."""
    packed = source.suffix == ".u2"
    require(dest.suffix == ".idx", "manifest extension")
    destination(dest)
    space(dest.parent, disk, 2 * INDEX + 16 * MIB)
    identity(source, receipt)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path = Path(tmp) / "manifest.idx"
        with reader(source, packed) as src, closing(sqlite3.connect(path)) as db:
            configure(db, INDEX)
            db.executescript("""
                CREATE TABLE origin(engine TEXT, file_sha TEXT, bytes INTEGER, inventory TEXT,
                                    profile TEXT, original_sha TEXT);
                CREATE TABLE objects(digest TEXT PRIMARY KEY, raw_bytes INTEGER,
                    envelope_sha TEXT, envelope_bytes INTEGER, frame_sha TEXT,
                    frame_bytes INTEGER, transformed INTEGER) WITHOUT ROWID;
            """)
            info = scan(src, packed, codec, lambda *r: db.execute(
                "INSERT INTO objects VALUES (?,?,?,?,?,?,?)", r))
            if not packed:
                audit_stock(source)
            original = meta(src, packed).get("u2.source", receipt)
            db.execute("INSERT INTO origin VALUES (?,?,?,?,?,?)",
                       (I1, receipt, source.stat().st_size, info["inventory"],
                        info["mode"], original))
            db.commit()
            require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "index")
        return dict(info, manifest_sha256=publish(path, dest, source, receipt))


def inspect(source, key, frame_sha, envelope_sha, codec):
    # Requires an independently recorded frame receipt and known digest from the
    # verified manifest. No full-file hash or scan on this one-object path.
    require(hex64(key) and hex64(frame_sha) and hex64(envelope_sha), "point receipts")
    packed = source.suffix == ".u2"
    with reader(source, packed, single=True) as db:
        table = physical("l5_blobs", packed)
        row = db.execute(f"SELECT body FROM {table} WHERE digest=?", (key,)).fetchone()
        require(row and digest(row[0]) == frame_sha, "point identity")
        mode = meta(db, packed).get("u2.profile", PROFILE+"stock")[len(PROFILE):]
        raw, original = unpack_body(codec, key, row[0], mode)
        require(digest(original) == envelope_sha, "point envelope")
        return dict(digest=key, raw_bytes=len(raw), frame_bytes=len(row[0]),
                    envelope_sha=digest(original), envelope_bytes=len(original),
                    transformed=row[0].startswith(b"U"), scope="one body only")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--library", type=Path)
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--disk-mib", type=int, default=RESERVE//MIB)
    choices = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "scan", "pack", "unpack", "inspect"):
        sub = choices.add_parser(action)
        sub.add_argument("source", type=Path)
        if action == "inspect":
            sub.add_argument("digest")
            sub.add_argument("frame_sha")
            sub.add_argument("envelope_sha")
        else:
            sub.add_argument("receipt")
        if action == "plan":
            sub.add_argument("--output-dir", type=Path, default=Path(tempfile.gettempdir()))
        if action in ("scan", "pack", "unpack"):
            sub.add_argument("dest", type=Path)
        if action in ("pack", "unpack"):
            sub.add_argument("--resume", action="store_true")
        if action == "pack":
            sub.add_argument("--mode", choices=MODES, required=True)
    a = parser.parse_args()
    limits(a.seconds)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    check_engine()
    codec = Codec(a.library)
    disk = a.disk_mib * MIB
    if a.action == "inspect":
        result = inspect(a.source, a.digest, a.frame_sha, a.envelope_sha, codec)
    elif a.action == "scan":
        result = manifest(a.source, a.receipt, a.dest, codec, disk)
    elif a.action == "plan":
        identity(a.source, a.receipt)
        packed = a.source.suffix == ".u2"
        with reader(a.source, packed) as db:
            result = scan(db, packed, codec)
        if not packed:
            result["audit"] = audit_stock(a.source)
        free = shutil.disk_usage(a.output_dir).free
        result.update(required_disk=RESERVE, source_bytes=a.source.stat().st_size,
                      disk_cap=disk, available_disk=free, cap_sufficient=disk == RESERVE,
                      free_sufficient=free >= RESERVE + 64*MIB,
                      address_cap=resource.getrlimit(resource.RLIMIT_AS)[0])
        identity(a.source, a.receipt)
    else:
        result = convert(a.source, a.dest, a.receipt, codec, mode=getattr(a, "mode", None),
                         resume=a.resume, disk=disk)
    result.update(action=a.action, engine=I1, version=codec.version(),
                  wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu,
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
