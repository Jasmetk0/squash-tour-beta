"""Read-only, aggregate-only balance sheet for isolated I1 L5 laboratory snapshots."""

from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import re
import shutil
import sqlite3
import struct
import tempfile
import zlib
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from pathlib import Path

from beta_engine.experiment_gen2 import l5_storage_health_graph as graph
from beta_engine.experiment_gen2 import l5store as stock
from beta_engine.experiment_gen2.l2 import CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5_blocks import decoded_blocks
from beta_engine.experiment_gen2.l5_storage_health_types import REQUIRED_TABLES

MIB = 1 << 20
MAX_RAW = 128 * MIB
MAX_PACKED = 64 * MIB
MAX_META = 16 * MIB
COMPONENTS = {
    "initial_world",
    "run_package_state",
    "tournament_application_submissions",
    "player_tour_entry_triggers",
    "calendar_match_evidence",
    "season_closure",
    "run_prospect_source",
    "ranking_policy",
    "calendar_player_match_evidence",
}


class Incomplete(ValueError):
    """Fixed diagnostic codes only. No private fields, record IDs or paths."""


def require(ok, code):
    if not ok:
        raise Incomplete(code)


def decode(digest: str, body: bytes, limit: int = MAX_RAW) -> bytes:
    """Bound allocation, require one complete member, stock digest and UTF-8."""
    require(type(limit) is int and 0 < limit <= MAX_RAW, "invalid_limit")
    require(type(body) is bytes and 0 < len(body) <= MAX_PACKED, "packed_size")
    if body.startswith(stock.XZ_MAGIC):
        # The stock XZ decoder has no dictionary limit. Preflight *before*
        # invoking it, including all stream and block headers.
        reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * MIB)
        size = len(reader.decompress(body, limit + 1))
        require(size <= limit and reader.eof and not reader.unused_data, "xz_frame_or_limit")
        del reader
        raw = stock._authenticated_bytes(digest, body)
    else:
        view = memoryview(body)
        chunks = (view[i : i + 65536] for i in range(0, len(view), 65536))
        data = bytearray()
        for block in decoded_blocks(chunks, is_xz=False):
            require(len(data) + len(block) <= limit, "decoded_limit")
            data.extend(block)
        raw = stock._check_digest(digest, bytes(data))
    if not raw.isascii():
        raw.decode("utf-8")
    return raw


def _fingerprint(path):
    with path.open("rb") as stream:
        return path.stat().st_size, hashlib.file_digest(stream, "sha256").hexdigest()


def _inventory(path):
    return {
        suffix: _fingerprint(source)
        for suffix in ("", "-wal", "-shm", "-journal")
        if (source := Path(str(path) + suffix)).exists()
    }


def _reader(path, immutable=True):
    uri = path.as_uri() + "?mode=ro" + ("&immutable=1" if immutable else "")
    db = sqlite3.connect(uri, uri=True, isolation_level=None)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_PACKED + 4096)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    return db


def _pages(db):
    kinds = dict(db.execute("SELECT name,type FROM sqlite_schema"))
    rows = []
    for name, size, payload, unused, overflow in db.execute("""
        SELECT name, sum(pgsize), sum(payload), sum(unused),
               sum(CASE WHEN pagetype='overflow' THEN pgsize ELSE 0 END)
          FROM dbstat GROUP BY name ORDER BY name
    """):
        # Unknown object names can themselves contain personal information.
        known = (
            name == "sqlite_schema"
            or name in REQUIRED_TABLES
            or any(
                name.startswith(f"sqlite_autoindex_{table}_")
                and name.rsplit("_", 1)[-1].isdigit()
                and name.count("_") == 4
                for table in REQUIRED_TABLES
            )
        )
        rows.append(
            {
                "name": name if known else f"other_{len(rows)}",
                "kind": kinds.get(name, "table"),
                "bytes": size,
                "payload_bytes": payload,
                "unused_bytes": unused,
                "overflow_bytes": overflow,
                "overhead_bytes": size - payload - unused,
            }
        )
    return rows


def _physical(path, inventory):
    with closing(_reader(path)) as db:
        page_size = db.execute("PRAGMA page_size").fetchone()[0]
        free = db.execute("PRAGMA freelist_count").fetchone()[0] * page_size
        tables = _pages(db)
    sizes = {
        key: inventory.get(suffix, (0,))[0]
        for key, suffix in (
            ("main_bytes", ""),
            ("wal_bytes", "-wal"),
            ("shm_bytes", "-shm"),
            ("journal_bytes", "-journal"),
        )
    }
    return dict(
        **sizes,
        total_bytes=sum(sizes.values()),
        page_size=page_size,
        tables=tables,
        freelist_bytes=free,
        remainder_bytes=sizes["main_bytes"] - free - sum(t["bytes"] for t in tables),
    )


def _wal_check(path, page_size):
    """SQLite file format §4. Reject torn or ambiguous logs instead of
    silently measuring an older commit. Require one clean generation.
    """
    with Path(str(path) + "-wal").open("rb") as stream:
        header = stream.read(32)
        magic, version, page = struct.unpack(">III", header[:12])
        require(magic in (0x377F0682, 0x377F0683) and version == 3007000 and page == page_size, "wal_header")
        words = ">II" if magic & 1 else "<II"

        def checksum(data, state):
            a, b = state
            for x, y in struct.iter_unpack(words, data):
                a = (a + x + b) & 0xFFFFFFFF
                b = (b + y + a) & 0xFFFFFFFF
            return a, b

        state = checksum(header[:24], (0, 0))
        require(state == struct.unpack(">II", header[24:]), "wal_header_checksum")
        committed = 0
        while frame := stream.read(24):
            require(frame[8:16] == header[16:24], "wal_multiple_generations")
            number, committed = struct.unpack(">II", frame[:8])
            payload = stream.read(page_size)
            require(number > 0 and len(payload) == page_size, "wal_frame")
            state = checksum(payload, checksum(frame[:8], state))
            require(state == struct.unpack(">II", frame[16:]), "wal_frame_checksum")
        require(committed > 0, "wal_uncommitted")


@contextmanager
def _snapshot(path, physical):
    """Never allow SQLite to create SHM or checkpoint the supplied file."""
    require(not physical["journal_bytes"], "rollback_journal_present")
    if not physical["wal_bytes"]:
        yield path, True
        return
    size = physical["wal_bytes"]
    require(size >= 32 and (size - 32) % (24 + physical["page_size"]) == 0, "partial_wal")
    with tempfile.TemporaryDirectory(prefix="u-account-") as directory:
        copy = Path(directory) / "snapshot.sqlite"
        for suffix in ("", "-wal"):
            shutil.copyfile(str(path) + suffix, str(copy) + suffix)
        _wal_check(copy, physical["page_size"])
        yield copy, False


def _varint(value):
    return max(1, (value.bit_length() + 6) // 7)


def _record_bytes(body, page_size):
    # Stock UTF-8 rowid table, serial types TEXT(64), BLOB(n).
    # SQLite file format §1.6, §2.1, with zero reserved bytes.
    payload = 1 + 2 + _varint(12 + 2 * body) + 64 + body
    if payload <= page_size - 35:
        return payload, 0
    minimum = (page_size - 12) * 32 // 255 - 23
    local = minimum + (payload - minimum) % (page_size - 4)
    if local > page_size - 35:
        local = minimum
    return payload, ((payload - local + page_size - 5) // (page_size - 4)) * page_size


def _stats(values):
    values.sort()
    n = len(values)
    return {
        "mean": sum(values) / n,
        "p50": values[(n - 1) // 2],
        "max": values[-1],
        "p95": values[(95 * n - 1) // 100] if n >= 20 else None,
    }


class References:
    """Count each (revision, digest) pair once, even across a fork or repeated role."""

    def __init__(self, store):
        self.store = store
        self.names = {}
        self.refs = Counter()
        self.current = set()

    def add(self, digest, name):
        require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "invalid_ref")
        if self.names.setdefault(digest, name) != name:
            self.names[digest] = "multiple_roles"
        self.current.add(digest)

    def metadata(self, digest, name):
        self.add(digest, name)
        body = self.store._read_blob_body(digest)
        raw = decode(digest, body, MAX_META)
        doc = json.loads(raw.decode("utf-8"))
        require(isinstance(doc, dict) and stock.u_text(doc).encode() == raw, "metadata_format")
        return doc

    def closed(self, name, data):
        seq = stock.ClosedSeq(name, data["base"], data["pages"], data["tail"])
        segments = []
        for digest in seq.pages:
            page = self.metadata(digest, "page")
            require((page["kind"], page["seq"]) == ("g2.l5.page.v1", name), "page_identity")
            segments.extend(page["segments"])
        total = 0
        for digest in segments + seq.tail:
            segment = self.metadata(digest, "segment")
            seq._check_segment(segment)
            require(segment["start"] == total and type(segment["elements"]) is list, "segment_offset")
            for child in segment["elements"]:
                self.add(child, name)
            total += len(segment["elements"])
        require(type(seq.base) is int and seq.base == total, "segment_count")
        return seq

    def revision(self, header):
        from beta_engine.experiment_gen2 import runtime_l5 as runtime

        self.current.clear()
        for digest in header["top"].values():
            if digest is not None:
                self.add(digest, "top")
        for digest in header["steps"]:
            self.add(digest, "command")
        summary = self.metadata(header["summary"], "summary")
        policy = runtime.k27.POLICY if "k27" in summary else runtime.CLOSING_POLICY
        require(summary["closing_policy"] == policy, "summary_policy")
        require(
            summary["kind"] == "g2.l5.summary.v1"
            and set(summary["closed"]) == set(runtime.SEQ_NAMES + runtime.CLOSED_ONLY),
            "summary_schema",
        )
        closed = {name: self.closed(name, data) for name, data in summary["closed"].items()}
        manifests = {
            TOUR_KEY: (runtime.FP_DOMAIN["tour"], "root_tour", {f"tour.{k}" for k in runtime.TOUR_SEQS}),
            CP_KEY: (runtime.FP_DOMAIN["cp"], "root_cp", {"cp.events"}),
            HEALTH_KEY: ("g2.l5.list.health.states.v1", None, {"health.states"}),
            LIFECYCLE_KEY: ("g2.l5.list.lifecycle.states.v1", None, {"lifecycle.states"}),
        }
        require(manifests.keys() <= header["components"].keys(), "missing_manifest")
        for key, digest in header["components"].items():
            if key not in manifests:
                self.add(digest, "component." + (key if key in COMPONENTS else "other"))
                continue
            kind, root, names = manifests[key]
            doc = self.metadata(digest, "manifest." + key)
            require(doc["kind"] == kind and set(doc["seqs"]) == names, "manifest_schema")
            if root:
                self.add(doc[root], root)
            for name, part in doc["seqs"].items():
                window = part["window"]
                seq = closed[name]
                require(
                    seq.base == part["base"]
                    and seq.root == part["closed_root"]
                    and type(window) is list
                    and seq.base + len(window) == part["count"]
                    and runtime.acc_fold(part["closed_acc"], window) == part["acc"],
                    "manifest_window",
                )
                for child in window:
                    self.add(child, name)
        self.refs.update(self.current)


def _event(raw, counts):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import history_lookup, runtime_l5

    with history_lookup._own_memos():
        event = history_lookup.decode_checkpoint_event(raw, runtime_l5._event_model)
        if not isinstance(event, GlobalSlot):
            return "cp.events"
        counts["slots"] += 1
        counts["matches"] += len(event.accepted)
        for match in event.accepted:
            counts["rallies"] += len(match.result.rally_log.events)
        return "cp.slot"


def _class_row(name, rows):
    sizes = [r[0] for r in rows]
    raw = [r[1] for r in rows]
    return {
        "name": name,
        "count": len(rows),
        "stored_bytes": sum(sizes),
        "raw_bytes": sum(raw),
        "factor": sum(raw) / sum(sizes),
        "stored": _stats(sizes),
        "raw": _stats(raw),
        "shared_count": sum(r[2] > 1 for r in rows),
        "reference_bytes": sum(r[0] * r[2] for r in rows),
        "payload_bytes": sum(r[3] for r in rows),
        "overflow_bytes": sum(r[4] for r in rows),
    }


def _classes(store, refs):
    db = store.db
    page_size = db.execute("PRAGMA page_size").fetchone()[0]
    groups = defaultdict(list)
    codecs = Counter()
    sport = {"slots": 0, "matches": 0, "rallies": 0}
    missing = set(refs.names)
    for digest, body in db.execute("SELECT digest,body FROM l5_blobs"):
        raw = decode(digest, body)
        missing.discard(digest)
        codecs["xz" if body.startswith(stock.XZ_MAGIC) else "zlib"] += 1
        name = refs.names.get(digest, "unclassified")
        if name == "cp.events":
            name = _event(raw, sport)
        record, overflow = _record_bytes(len(body), page_size)
        groups[name].append((len(body), len(raw), refs.refs[digest], record, overflow))
    require(not missing, "missing_blob")
    rows = [_class_row(name, values) for name, values in groups.items()]
    actual = next(row for row in _pages(db) if row["name"] == "l5_blobs")
    for field in ("payload_bytes", "overflow_bytes"):
        require(sum(row[field] for row in rows) == actual[field], "physical_model_mismatch")
    totals = {key: sum(row[key] for row in rows) for key in ("stored_bytes", "raw_bytes", "reference_bytes")}
    return dict(
        **totals,
        **sport,
        blobs=sum(codecs.values()),
        codecs=dict(codecs),
        classes=sorted(rows, key=lambda row: (-row["stored_bytes"], row["name"])),
    )


def _logical(path, immutable):
    errors = []
    with closing(_reader(path, immutable)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_check")
        meta, supported = graph.check_meta_and_schema(db, None, errors)
        require(supported, "unsupported_schema")
        require(meta["format"] == stock.FORMAT_L5, "unsupported_version")
        require(meta["ok"], "missing_metadata")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        require(tables == set(REQUIRED_TABLES), "unknown_table")
        with closing(sqlite3.connect(":memory:")) as expected:
            expected.executescript(stock.SCHEMA_L5)
            for table in REQUIRED_TABLES:
                query = f"PRAGMA table_xinfo({table})"
                require(
                    db.execute(query).fetchall() == expected.execute(query).fetchall(), "unsupported_layout"
                )
        require(db.execute("PRAGMA encoding").fetchone()[0] == "UTF-8", "unsupported_encoding")
        for table, field in (("l5_revisions", "header"), ("l5_drafts", "body")):
            largest = db.execute(f"SELECT max(length(cast({field} AS blob))) FROM {table}").fetchone()[0]
            require(not largest or largest <= MAX_META, "metadata_limit")
        branches, revisions, refs = graph.check_branches_and_revisions(db, meta["run_id"], errors)
        drafts = graph.check_drafts(db, meta["run_id"], refs.branch_heads, errors)
        locator = graph.check_locator_index(db, errors)
        if errors:
            raise Incomplete(errors[0]["code"])
        require(branches["count"] and revisions["total_rows"], "no_saved_history")
        require(revisions["verified_reachable"] == revisions["total_rows"], "unverified_revision")
    stat = path.stat()
    with closing(
        stock.L5Store.inspection_reader(
            str(path), meta["run_id"], (stat.st_dev, stat.st_ino), immutable=immutable
        )
    ) as store:
        store.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_PACKED + 4096)
        store.db.execute("PRAGMA trusted_schema=OFF")
        store.db.execute("PRAGMA query_only=ON")
        counts = References(store)
        for rid, root in store.db.execute("SELECT revision_id,root FROM l5_revisions"):
            counts.revision(store.read_header(store.run_id, rid, root))
        return dict(
            format=meta["format"],
            revisions=revisions["total_rows"],
            branches=branches["count"],
            drafts=drafts["total_rows"],
            locator_rows=locator["total_rows"],
            **_classes(store, counts),
        )


def report(path, **normalizers):
    result = {"schema": "phase2_u.account.v1", "complete": False, "errors": []}
    try:
        path = Path(path).resolve(strict=True)
        require(path.is_file(), "not_file")
        before = _inventory(path)
        result["main_sha256"] = before[""][1]
        try:
            physical = result["physical"] = _physical(path, before)
            require(physical["remainder_bytes"] >= 0, "negative_balance")
            with _snapshot(path, physical) as (source, immutable):
                logical = result["logical"] = _logical(source, immutable)
        finally:
            result["unchanged"] = before == _inventory(path)
            require(result["unchanged"], "source_changed")
        require(
            set(normalizers) <= {"weeks", "players", "matches", "rallies"}
            and all(type(n) is int and n > 0 for n in normalizers.values()),
            "invalid_normalizer",
        )
        counts = {key: logical[key] for key in ("matches", "rallies", "revisions") if logical[key]}
        result["normalizers"] = {**counts, **normalizers}
        result["bytes_per"] = {key: physical["total_bytes"] / n for key, n in result["normalizers"].items()}
        result["complete"] = True
    except Incomplete as exc:
        result["errors"].append(str(exc))
    except (
        OSError,
        sqlite3.Error,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        RecursionError,
        RuntimeError,
        StopIteration,
        struct.error,
        lzma.LZMAError,
        zlib.error,
    ) as exc:
        result["errors"].append(type(exc).__name__)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    for key in ("matches", "rallies", "weeks", "players"):
        parser.add_argument("--" + key, type=int, default=argparse.SUPPRESS)
    options = vars(parser.parse_args())
    result = report(options.pop("database"), **options)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
