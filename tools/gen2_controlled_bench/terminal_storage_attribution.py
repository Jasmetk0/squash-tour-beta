"""Attribute stored compressed bytes on an exact synthetic Saved snapshot.

Only closed element entries in the terminal root's authenticated sequences
are attributed. Other roots, active objects, directories, and SQLite overhead
are left separate. This does not read or measure physical I/O throughput.
"""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from beta_engine.experiment_gen2.l5store import ClosedSeq, Counters, L5Store
from tools.gen2_controlled_bench.cold_saved_inspect import (
    ID,
    SHA256,
    check_source,
    exact_checkpoint,
)


def compressed_bytes(connection, digests):
    ordered = sorted(set(digests))
    total = 0
    for i in range(0, len(ordered), 250):
        part = ordered[i:i + 250]
        placeholders = ",".join("?" * len(part))
        count, nbytes = connection.execute(
            f"SELECT count(*),sum(length(body)) FROM l5_blobs WHERE digest IN ({placeholders})", part,
        ).fetchone()
        if count != len(part):
            raise ValueError("A terminal closed element is missing")
        total += nbytes
    return total


def terminal_blob_summary(source, *, sha, run, branch, head, root):
    check_source(source, sha)
    source = source.absolute()
    revisions = exact_checkpoint(source, run, branch, head, root)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        # Use the same signed header and closed sequence reader without
        # opening a mutable database or changing its WAL/journal mode.
        reader = object.__new__(L5Store)
        reader.db, reader.counters, reader.run_id = db, Counters(), run
        reader._require_format()
        manifest = reader.get_json(reader.read_header(run, head, root)["summary"])
        categories = {}
        union = set()
        for name, value in manifest["closed"].items():
            seq = ClosedSeq(name, value["base"], value["pages"], value["tail"])
            digests = set(seq.element_digests(reader))
            if digests:
                categories[name] = {"unique_objects": len(digests), "compressed_bytes": compressed_bytes(db, digests)}
                union.update(digests)
        count, total = db.execute("SELECT count(*),sum(length(body)) FROM l5_blobs").fetchone()
        unique_closed = compressed_bytes(db, union)
    check_source(source, sha)
    return {
        "schema_version": "synthetic_terminal_storage_attribution.v1",
        "source_sha256": sha, "revisions": revisions, "sqlite_bytes": source.stat().st_size,
        "blob_count": count, "stored_compressed_blob_bytes": total,
        "unique_terminal_closed_blob_bytes": unique_closed,
        "other_store_blob_bytes": total - unique_closed, "terminal_closed_categories": categories,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", type=Path, required=True, help="Closed synthetic Saved SQLite only")
    for option in ("sha256", "run-id", "branch-id", "saved-head", "saved-root"):
        parser.add_argument(f"--{option}", required=True)
    args = parser.parse_args()
    if (any(not ID.fullmatch(key) for key in (args.run_id, args.branch_id, args.saved_head))
            or any(not SHA256.fullmatch(key) for key in (args.sha256, args.saved_root))):
        parser.error("Provide the exact known synthetic Saved identities and digests")
    value = terminal_blob_summary(
        args.synthetic, sha=args.sha256, run=args.run_id, branch=args.branch_id,
        head=args.saved_head, root=args.saved_root,
    )
    print(json.dumps(value, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
