"""Pack the stored history of a Gen II career denser, without changing any saved value.

    python tools/compact_gen2_history.py CAREER.sqlite [--columns] [--threads 3] [--vacuum]

Every large zlib body is read and checked against its digest, packed as xz (or
laid out by columns with ``--columns``, see ``column_body.py``), unpacked again,
compared, and only then replaced. Digests, roots, headers and the text of every
record stay the same, and the ordinary readers accept every body. An engine
older than ``column_body.py`` cannot read a career packed with ``--columns``,
and no tool turns it back, so keep a copy if you still need such an engine. Work is committed in small transactions and can be stopped and started
again at any time. The freed pages are reused by later Saves; ``--vacuum`` also
gives them back to the file system and needs the same amount of free space.

This is maintenance for a career that nobody has open: it takes the file for itself
and refuses when another connection is open. It prints aggregates only.
"""

import argparse
import json
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from beta_engine.experiment_gen2.column_body import SMALLEST as COLUMN_SMALLEST  # noqa: E402
from beta_engine.experiment_gen2.column_body import column_body, native_columns  # noqa: E402
from beta_engine.experiment_gen2.dense_archive import SMALLEST, dense_body  # noqa: E402
from beta_engine.experiment_gen2.l5store import L5Store, _authenticated_bytes  # noqa: E402

SHORTEST = 1 << 13  # a shorter zlib body cannot save much


def _packed(digest, body, native):
    raw = _authenticated_bytes(digest, body)
    if len(raw) < (SMALLEST if native is None else COLUMN_SMALLEST):
        return digest, body, None
    if native is None:
        dense = dense_body(raw, digest)
    elif (dense := column_body(native, raw)) is not None and _authenticated_bytes(digest, dense) != raw:
        dense = None
    return digest, body, dense if dense is not None and len(dense) < len(body) else None


def compact(career, *, threads=3, vacuum=False, columns=False):
    native = native_columns() if columns else None
    if columns and native is None:
        raise SystemExit("--columns needs the compiled module, see tools/build_gen2_canonical.py")
    career = Path(career).resolve(strict=True)
    with closing(sqlite3.connect(career.as_uri() + "?mode=ro", uri=True)) as probe:
        run_id = probe.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
    started, cpu = time.perf_counter(), time.process_time()
    before = after = replaced = 0
    with closing(L5Store(career, run_id=run_id)) as store, ThreadPoolExecutor(threads) as pool:
        # In WAL mode this lock is refused while any other connection has the career open.
        store.db.execute("PRAGMA locking_mode=EXCLUSIVE")
        try:
            store.db.execute("BEGIN IMMEDIATE")
            store.db.execute("COMMIT")
        except sqlite3.OperationalError as exc:
            raise SystemExit(f"The career is open elsewhere, close it first ({exc})") from exc
        # A zlib body starts with 0x78; what is already packed needs no second pass.
        rows = [row[0] for row in store.db.execute(
            "SELECT rowid FROM l5_blobs WHERE length(body) >= ? AND substr(body, 1, 1) = x'78' ORDER BY rowid",
            (SHORTEST,))]
        for start in range(0, len(rows), 2 * threads):
            part = rows[start:start + 2 * threads]
            marks = ",".join("?" * len(part))
            bodies = store.db.execute(f"SELECT digest, body FROM l5_blobs WHERE rowid IN ({marks})", part).fetchall()
            updates = []
            for digest, body, dense in pool.map(lambda row: _packed(*row, native), bodies):
                before += len(body)
                after += len(dense if dense is not None else body)
                if dense is not None:
                    updates.append((dense, digest, body))
            store.db.execute("BEGIN IMMEDIATE")
            try:
                store.assert_same_file()
                for update in updates:
                    replaced += store.db.execute(
                        "UPDATE l5_blobs SET body=? WHERE digest=? AND body=?", update).rowcount
                store.db.execute("COMMIT")
            except BaseException:
                if store.db.in_transaction:
                    store.db.execute("ROLLBACK")
                raise
        if vacuum:
            store.db.execute("VACUUM")
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return {"considered": len(rows), "replaced": replaced, "bytes_before": before, "bytes_after": after,
            "db_bytes": career.stat().st_size, "wall_s": round(time.perf_counter() - started, 1),
            "cpu_s": round(time.process_time() - cpu, 1), "threads": threads}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("career", type=Path)
    parser.add_argument("--columns", action="store_true", help="Lay texts out by columns instead of using xz. Older engines cannot read them.")
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--vacuum", action="store_true")
    options = parser.parse_args()
    if options.threads < 1:
        parser.error("--threads must be positive")
    print(json.dumps(compact(options.career, threads=options.threads, vacuum=options.vacuum,
                             columns=options.columns)))


if __name__ == "__main__":
    main()
