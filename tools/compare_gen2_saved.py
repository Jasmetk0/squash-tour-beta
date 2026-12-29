"""Compare two closed copies of a single-branch Gen II Tour benchmark.

Run outside the timers. Use the independent persisted_matches_played total from
the benchmark. Compare the SQLite schema and every value, including compressed
bytes, regardless of page layout. Authenticate the common lineage, stored
command requests and checkpoint logs. Check live command responses and run
semantic Replay separately. Only use trusted local snapshots with no writers.
"""

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from itertools import chain, zip_longest
from pathlib import Path

from tools.audit_gen2_fax_saved_pilot import _closed_digest
from tools.phase6_checkpoint_verify import Scope, _history, check_boundary
from tools.rng_v3.fax_logs import _checkpoint_window, _Inventory

# The review order is the full primary key of each table, including empty tables.
_QUERIES = {
    "l5_meta": "SELECT * FROM l5_meta ORDER BY key",
    "l5_branches": "SELECT * FROM l5_branches ORDER BY branch_id",
    "l5_drafts": "SELECT * FROM l5_drafts ORDER BY branch_id, seq",
    "l5_revisions": "SELECT * FROM l5_revisions ORDER BY revision_id",
    "l5_index": "SELECT * FROM l5_index ORDER BY kind, key, segment",
    "l5_blobs": "SELECT * FROM l5_blobs ORDER BY digest",
}
_TAGS = {int: b"i", str: b"s", bytes: b"b"}


@contextmanager
def _snapshot(path):
    from beta_engine.experiment_gen2.l5store import L5Store

    identity = path.stat()
    digest = _closed_digest(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        [(run,)] = db.execute("SELECT value FROM l5_meta WHERE key='run_id'")
    with closing(L5Store.inspection_reader(
        path, run, (identity.st_dev, identity.st_ino), immutable=True,
    )) as store:
        store.db.execute("PRAGMA trusted_schema=OFF")
        if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        yield store, digest
        if _closed_digest(path) != digest:
            raise ValueError("Snapshot changed during comparison")
        store.assert_same_file()


def _schema(db):
    ddl = db.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall()
    if {name for kind, name, *_ in ddl if kind == "table"} != set(_QUERIES):
        raise ValueError("Expected the six L5 tables")
    return ddl


def _add_row(state, row):
    # L5 uses only INTEGER, TEXT and BLOB. Prefix the SQLite type and byte
    # length so field boundaries are unambiguous without copying large bodies.
    for value in row:
        code = _TAGS.get(type(value))
        if code is None:
            raise ValueError("Unexpected L5 column type")
        raw = value if isinstance(value, bytes) else str(value).encode()
        state.update(code)
        state.update(len(raw).to_bytes(8, "big"))
        state.update(raw)


def _table(name, left, right):
    count = 0
    state = hashlib.sha256()
    for count, (a, b) in enumerate(zip_longest(left, right), 1):
        if a != b or tuple(map(type, a)) != tuple(map(type, b)):
            raise ValueError(f"{name} differs at row {count} in primary-key order")
        _add_row(state, a)
        del a, b
    return {"rows": count, "sha256": state.hexdigest()}


def _log_totals(store, run, report, expected_matches):
    """Reuse the physical log checks without fabricating a season or Finals report."""
    seq, part = _checkpoint_window(store, run, report)
    counts = _Inventory()
    for digest in chain(seq.element_digests(store), part["window"]):
        counts.add_event(store.get_utf8_bytes(digest))
    if not counts.events == report["checkpoint"]["events"] == part["count"]:
        raise ValueError("Saved event count differs from checkpoint")
    if len(counts.match_ids) != expected_matches:
        raise ValueError("Saved match logs differ from the portfolio")
    return {
        "matches": len(counts.match_ids),
        "rallies": counts.rallies,
        "timeline_events": counts.timeline_events,
        "stamina_transitions": counts.timeline_events,
    }


def _audit(store, matches):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    run = store.run_id
    heads = store.db.execute("SELECT branch_id, head_revision_id, head_root FROM l5_branches").fetchall()
    if len(heads) != 1:
        raise ValueError("Expected one Saved branch")
    branch, head, root = heads[0]
    scope = Scope(run, branch, head, root, native=False)
    check_boundary(store.db, scope)
    history = _history(store, scope)
    history["origin"] = history.pop("migration")
    report = {"head": head, "root": root, "checkpoint": audit_checkpoint(store, run, head, root)}
    logs = _log_totals(store, run, report, matches)
    return {"run": run, "branch": branch, "history": history, "logs": logs, **report}


def compare(left: Path, right: Path, *, matches: int) -> dict:
    """Authenticate one lineage only after exact equality of all stored rows."""
    if type(matches) is not int or matches < 0:
        raise ValueError("Expected a non-negative integer match count")
    left, right = left.resolve(strict=True), right.resolve(strict=True)
    if left.samefile(right):
        raise ValueError("Use two independent SQLite snapshots")
    with _snapshot(left) as (a, sha_a), _snapshot(right) as (b, sha_b):
        if _schema(a.db) != _schema(b.db):
            raise ValueError("SQLite schemas differ")
        tables = {name: _table(name, a.db.execute(query), b.db.execute(query)) for name, query in _QUERIES.items()}
        audit = _audit(a, matches)
    return {"schema": "gen2.saved-pair.v1", "files_sha256": [sha_a, sha_b], "tables": tables, **audit}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--matches", type=int, required=True, help="All matches under the current Saved head")
    args = parser.parse_args()
    print(json.dumps(compare(args.left, args.right, matches=args.matches), sort_keys=True))
