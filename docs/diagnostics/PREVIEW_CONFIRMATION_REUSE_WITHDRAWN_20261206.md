# Preview → confirming writer reuse: withdrawn from #2024 (2026-12-06)

PR #2024 originally contained two changes:

1. `with_paused_cyclic_gc` for the review inputs (native Full Simulation
   Preview, task start, Season Transition review/approval).
2. A confirming writer (Tour Execute, native task start) took the Preview's
   authenticated context and prepared result instead of authenticating the
   database again, when a `PRAGMA data_version` commit token read before the
   Preview equalled one read under the writer's `BEGIN IMMEDIATE`
   (`sqlite_commit_observer.py`, `preview_confirmation_reuse.py`).

Change 2 is withdrawn. Change 1 stays (it carried the measured Preview gain:
cold native Preview 399 → 206 s in the original ABBA).

## Why: the token does not prove what the writer reads

Reproduction: `token_threats.py` (below) against the original head
`37f0651268062b86f596208d217d2b434aa9c788`, Python 3.11, SQLite via the
production engine settings.

| Scenario | Journal | Tokens equal | Consequence if reused |
|---|---|---|---|
| DB file replaced before the Preview; another connection then commits to the new file | rollback | **yes** | Preview read the old inode through a pooled connection; the writer would install a result computed from stale data |
| same | WAL | no | (miss, by accident of WAL/shm handling) |
| Bytes of the main file edited outside SQLite (after a checkpoint) | WAL and rollback | **yes** | the writer skips its pre-write authentication; the original path would decode and hash the changed rows and refuse |

Root causes:

* The observer connection, the path `stat` and the engine's pooled
  connections can refer to different inodes. `(st_dev, st_ino)` of the path at
  token time does not bind the connection the Preview or the writer actually
  used (the docstring claim "the device/inode pair rejects a replaced database
  file" is false when the replacement happens before the Preview).
* `data_version` counts commits through SQLite's locking protocol only. It is
  not a statement about bytes, so out-of-band physical changes are invisible.

The original full path re-reads and re-authenticates the exact rows inside the
writer transaction; Master's write-verification and physical-integrity
contracts are stated against that behaviour. Repairing the token (binding the
inode of every pooled connection, Linux-only `/proc/self/fd` inspection, …)
would still not cover out-of-band byte changes. Therefore the reuse is removed
rather than patched.

## Memory of a retained (never confirmed) Preview

`preview_mem.py` (below): real HTTP Preview of `next-slot` on the captured W16
clean state (1,040 players), RSS measured after `gc.collect()` +
`malloc_trim(0)`.

| | RSS |
|---|---|
| before Preview | 1,778 MiB |
| after Preview, offer retained | 2,761 MiB |
| after dropping the offer | 1,894 MiB |
| **held by one offer** | **≈ 867 MiB** |

The limit of two entries therefore allowed ≈ 1.7 GB to stay resident for as
long as the Preview was not confirmed. Withdrawn together with the reuse.

## What #2024 now changes

* `native_full_simulation.py`: `@with_paused_cyclic_gc` on `preview`,
  `prepare_full_simulation`, `review_season_transition`,
  `approve_season_transition` (the pause is reentrant, reference counted
  across threads and bounded by `MAX_CONTINUOUS_PAUSE_SECONDS`).
* `calendar_tour_service.py`: identical to `buuk` (the Tour Preview already
  had the decorator; the duplicate decorator is gone with the reuse).
* `tests/api/test_review_cyclic_gc_pause.py`: the pause is active in the
  native review, the task start re-plan and the Tour Preview; a Tour Execute
  after its identical Preview runs its own pre-write context and preparation;
  the native start re-plans inside its own writer transaction.

## A safe alternative (not implemented; candidate for later work)

The expensive part the writer repeats is the pure function *bytes → strict
model* of the Saved HEAD / live checkpoint. A reuse that keeps every check:

1. the writer reads the exact rows inside its `BEGIN IMMEDIATE` transaction
   (as today) and hashes the raw text (≈ 0.15 s for 200 MB with SHA-256);
2. it reuses a decoded model only if that model was decoded from text with the
   identical digest; every authentication, lineage hash, declared-fingerprint
   check and post-write verification still runs.

This is the pattern of the existing bounded `decoded_*_component` caches. The
obstacle is memory: a decoded W16 checkpoint is several hundred MiB, which is
why those caches refuse oversized checkpoints. It needs an explicit owner
decision on a memory budget and lifetime.

## Reproduction scripts

`token_threats.py` (run with `PYTHONPATH=<worktree of 37f065126>/src`):

```python
import os, sqlite3, tempfile
from pathlib import Path
from sqlalchemy import create_engine, text
from beta_engine.infrastructure.db.sqlite_commit_observer import commit_token

def make(path, value, journal):
    c = sqlite3.connect(path); c.execute(f"PRAGMA journal_mode={journal}")
    c.execute("CREATE TABLE IF NOT EXISTS t (k INTEGER PRIMARY KEY, v TEXT)")
    c.execute("INSERT OR REPLACE INTO t VALUES (1, ?)", (value,)); c.commit(); c.close()

def read(engine):
    with engine.connect() as conn:
        return conn.execute(text("SELECT v FROM t WHERE k=1")).scalar()

for journal in ("wal", "delete"):
    d = Path(tempfile.mkdtemp()); db = d / "db.sqlite"
    make(db, "original", journal); engine = create_engine(f"sqlite:///{db}")
    read(engine); commit_token(engine)                    # pool + observer on inode X
    make(d / "other.sqlite", "replacement", journal); os.replace(d / "other.sqlite", db)
    before = commit_token(engine); seen = read(engine)    # Preview: reads inode X
    c = sqlite3.connect(db); c.execute("UPDATE t SET v='changed' WHERE k=1"); c.commit(); c.close()
    print(journal, "replace-before-preview equal:", before == commit_token(engine), seen)
    d = Path(tempfile.mkdtemp()); db = d / "db.sqlite"; make(db, "original", journal)
    c = sqlite3.connect(db); c.execute("PRAGMA wal_checkpoint(TRUNCATE)"); c.close()
    e2 = create_engine(f"sqlite:///{db}"); before = commit_token(e2)
    raw = db.read_bytes(); i = raw.find(b"original")
    with open(db, "r+b") as f: f.seek(i); f.write(b"CORRUPTD")
    print(journal, "raw-byte-edit equal:", before == commit_token(e2), read(e2))
```

`preview_mem.py`: start the production server on a copy of the captured
state (`scripts/repro_w16_draw_save.start`), `GET` the Tour, `POST
.../calendar-tour/preview` with a `next-slot` command, then compare `VmRSS`
after `gc.collect(); malloc_trim(0)` with the offer in
`repository._preview_confirmation_values` retained and cleared.
