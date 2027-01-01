"""Deterministic, private U2 codec inputs. No sporting model or random state."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import zlib
from contextlib import closing
from pathlib import Path

MIB = 1 << 20
I1 = "836e2281ea38ac667b2d9be35febacff4c8d0d9d"
U = Path(__file__).resolve().parents[2] / "phase2_u_lossless_footprint"
MAX_BODY = 16 * MIB
MAX_SOURCE = 256 * MIB
MAX_COUNT = 100_000
MAX_RAW = 1024 * MIB
# Start with three different slot sizes for the independent read probes.
# Straddle 1 and 4 MiB on subsequent records. Include high-entropy metadata.
LADDER = (
    ("slot", 64 * 1024), ("slot", 256 * 1024), ("slot", 512 * 1024),
    ("summary", 193), ("manifest", 16384), ("opaque", 128 * 1024),
    ("slot", MIB - 1), ("checkpoint", MIB + 1), ("opaque", 8192),
    ("slot", 4 * MIB - 1), ("checkpoint", 4 * MIB), ("slot", 4 * MIB + 1),
    ("summary", 1024), ("manifest", 32768), ("slot", 8 * MIB + 257),
)
# All spellings survive as literal data. These are artificial JSON documents.
ROW = (
    b'{"away":false,"id_hash":"%s","load":-0.00,"note":"\\u010d",'
    b'"other_hash":"%s","player":%d,"score":%d,"time":1.02e-3,"x":null}'
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def source_check(path, receipt):
    require(path.is_file() and not path.is_symlink(), "regular fixture required")
    require(0 < path.stat().st_size <= MAX_SOURCE, "source limit")
    for suffix in ("-wal", "-journal", "-shm"):
        require(not os.path.lexists(str(path) + suffix), "closed fixtures only")
    require(file_digest(path) == receipt, "source receipt mismatch")


def pinned_u():
    sys.path.insert(0, str(U))
    import capsule

    require(Path(capsule.__file__).resolve() == U / "capsule.py", "wrong capsule")
    return capsule


def preflight(path, receipt, weeks):
    """Run once in a separate worker. Only the two original short X fixtures."""
    source_check(path, receipt)
    sys.path.insert(0, str(U.parent / "phase2_u2_native_streaming"))
    from pin import check_engine
    require(check_engine() == I1, "wrong engine")
    capsule = pinned_u()
    expected = {52: (48, 2522, 3), 61: (7, 328, 1)}[weeks]
    # Reject oversized inputs before delegating the full domain read to U.
    raw_bytes = 0
    with closing(capsule.connect(path)) as db:
        capsule.schema(db, packed=False)
        capsule.keys(db, "l5_blobs")
        for key, body in db.execute("SELECT digest,body FROM l5_blobs"):
            raw_bytes += len(capsule.account.decode(key, body, MAX_BODY))
            require(raw_bytes <= MAX_RAW, "preflight total limit")
        inventory = capsule.inventory(db)
    report = capsule.account.report(path)
    require(report["complete"] and report["main_sha256"] == receipt, "U preflight")
    counts = report["logical"]
    require(not counts["drafts"], "pending draft")
    shape = {52: (7, 155, 21, 45884414), 61: (3, 114, 10, 6090792)}[weeks]
    require(tuple(counts[x] for x in ("slots", "blobs", "revisions", "raw_bytes")) == shape,
            "wrong generated shape")
    known = json.loads((U / "evidence" / f"w{weeks}.json").read_text())["main_sha256"]
    fields = ("matches", "rallies", "branches")
    require(tuple(counts[x] for x in fields) == expected, "wrong fixture")
    require(counts["raw_bytes"] == raw_bytes, "U size mismatch")
    source_check(path, receipt)
    stat = path.stat()
    return {
        "kind": "pinned-I1-X" if receipt == known else "regenerated-I1-X-shape",
        "cp005_sha256": known, "expected_engine": I1, "weeks_per_year": weeks,
        "sha256": receipt, "typed_inventory": inventory, "raw_bytes": raw_bytes,
        "closed_source_bytes": stat.st_size, "allocated_source_bytes": stat.st_blocks * 512,
        "wal_bytes": 0, "shm_bytes": 0, "journal_bytes": 0,
        **{x: counts[x] for x in fields + ("revisions",)},
    }


def real(path, receipt, timed):
    """Recheck receipt in every worker, retain at most one stock record here."""
    source_check(path, receipt)
    capsule = pinned_u()
    with closing(capsule.connect(path)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA cache_size=-2048")
        curs = db.execute("SELECT digest FROM l5_blobs ORDER BY digest LIMIT ?", (MAX_COUNT + 1,))
        for index, (key,) in enumerate(curs):
            require(index < MAX_COUNT, "count limit")
            body = timed("lookup", capsule.body, db, "l5_blobs", key)
            raw = timed("input_auth", capsule.account.decode, key, body, MAX_BODY)
            kind = "slot" if raw.startswith(b'{"accepted":[') else "other"
            yield kind, key, raw, body
    source_check(path, receipt)


def artificial(partition, index, kind, size):
    """Index and split bind each record independently, including repeated shapes."""
    prefix = b'{"branch":%d,"cohort":"%s","id":%d,"kind":"%s","rows":[' % (
        index % 4, partition.encode("ascii"), index, kind.encode("ascii"),
    )
    separator = b'],"tail":"'
    end = b'"}'
    room = size - len(prefix) - len(separator) - len(end)
    require(room >= 0, "record too short")
    out = bytearray(prefix)
    seed = hashlib.sha256(prefix)
    if kind in ("slot", "checkpoint", "manifest"):
        ordinal = 0
        while room >= 240:
            h = seed.copy()
            h.update(ordinal.to_bytes(4, "big"))
            values = h.hexdigest().encode("ascii")
            row = ROW % (values[:32], values[32:], ordinal % 251, ordinal % 17)
            if ordinal:
                out.append(44)
                room -= 1
            out.extend(row)
            room -= len(row)
            ordinal += 1
    out.extend(separator)
    out.extend(hashlib.shake_256(prefix).hexdigest((room + 1) // 2).encode("ascii")[:room])
    out.extend(end)
    require(len(out) == size, "artificial record length")
    return bytes(out)


def synthetic(partition, target):
    require(partition in ("train", "heldout"), "unknown partition")
    require(MIB <= target <= MAX_RAW, "synthetic limit")
    index = 0
    while target:
        kind, nominal = LADDER[index % len(LADDER)]
        size = min(nominal, target)
        if 0 < target - size < 128:
            size = target
        raw = artificial(partition, index, kind, size)
        # One deliberately incompatible zlib envelope per cycle.
        body = zlib.compress(raw, 1 if index % len(LADDER) == 4 else 6)
        yield kind, digest(raw), raw, body
        index += 1
        target -= size
