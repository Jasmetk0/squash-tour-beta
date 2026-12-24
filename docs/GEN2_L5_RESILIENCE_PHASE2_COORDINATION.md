# Gen II-L5 Resilience Phase 2 — Coordination & Integration Handoff

**Branch:** `antigravity/gen2-l5-resilience-phase2` (base `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`)  
**Collision guards respected:** No edits to `l5store.py`, `runtime_l5.py`, `storage_check.py`, `native_*.py`, `saved_seasons.py`, or `.github/` (avoiding conflicts with PR `#2262` and PR `#2270`).

## Deliverables

- `src/beta_engine/experiment_gen2/l5_resilience_guard.py` (346 lines, pure stdlib + `l5store`/`ledger`, zero `sqlalchemy`, zero `random`):
  - `L5StorageFault`, `L5StorageFaultError`, `classify_l5_sqlite_error` (`storage_full`, `storage_busy`, `storage_io`, `storage_corrupt`, `storage_other` via `sqlite_errorcode & 0xFF`, `sqlite_errorname` prefix, and lowercase message fallback).
  - `L5RetryPolicy`, `configure_l5_busy_timeout`, `busy_retry_delay_seconds`, `run_with_busy_retry` (deterministic capped exponential backoff, retries `storage_busy` only).
  - `CompactOptions`, `compact_cold_safe` (atomic `BEGIN IMMEDIATE ... COMMIT` batches with `began` flag and active-transaction `ROLLBACK` guard).
  - `commit_revision_atomic_safe` (atomic `put_revision` + `move_branch` with guaranteed `ROLLBACK` on `sqlite3.Error`, `G2ConflictError`, and `BaseException`).
  - `DraftRecoveryAssessment`, `preflight_draft_recovery` (read-only `"empty" | "recoverable" | "stale" | "corrupt"` check matching `runtime_l5.py` `l5_drafts` hash-chain semantics).
- `tests/experiment_gen2/test_gen2_l5_resilience_phase2.py` (372 lines, real SQLite WAL + real `L5Store` + real child OS subprocesses).

## Empirical Findings (Python 3.12.16 / SQLite 3.45.1)

1. **`L5Store.compact_cold` missing `try/except: ROLLBACK` (`l5store.py:218-220`):**
   - Under a real `BEFORE UPDATE ... RAISE(ABORT, ...)` trigger mid-batch, `L5Store.compact_cold` leaves `store.db.in_transaction is True`, causing subsequent `BEGIN IMMEDIATE` calls on the same connection to fail with `cannot start a transaction within a transaction`.
   - `compact_cold_safe` rolls back cleanly (`in_transaction is False`), raises `L5StorageFaultError`, preserves valid blobs, and allows follow-up writes immediately.
2. **`PRAGMA max_page_count` `SQLITE_FULL` (errorcode `13`):**
   - Real `SQLITE_FULL` was triggered on both `L5Store.compact_cold` and `compact_cold_safe` using xz-compressible blobs exceeding `max_page_count`.
   - On SQLite 3.45.1 (verified across `WAL`, `DELETE`, `TRUNCATE`, `cache_size=2000`, `cache_size=-10000`, and `wal_autocheckpoint=0`), SQLite auto-rolls back the transaction on `SQLITE_FULL` (`in_transaction is False`). `compact_cold_safe` still explicitly guards rollback for all exception paths and classifies errorcode `13` as recoverable `storage_full`.
3. **Cross-process `SQLITE_BUSY` & crash recovery:**
   - Verified child-subprocess `BEGIN IMMEDIATE` contention fails without retry, succeeds deterministically with `configure_l5_busy_timeout` + `run_with_busy_retry` once the lock releases within budget, and raises classified `L5StorageFaultError(kind="storage_busy", recoverable=True)` without mutation when exhausted.
   - Verified `os._exit(137)` immediately before `COMMIT` inside both `compact_cold_safe` and `commit_revision_atomic_safe` leaves all blobs valid (matching SHA-256) and branch HEAD unchanged on reopen.

## Proposed Minimal Patch After PR `#2262` and PR `#2270` Land

### 1. `src/beta_engine/experiment_gen2/l5store.py`

In `L5Store.__init__` (right after `PRAGMA journal_mode=WAL`, lines 94–95):

```python
self.db.execute("PRAGMA busy_timeout=5000")
```

In `L5Store.compact_cold` (replacing lines 217–221):

```python
if updates:
    began = False
    try:
        self.db.execute("BEGIN IMMEDIATE")
        began = True
        self.db.executemany("UPDATE l5_blobs SET body=? WHERE digest=?", updates)
        self.db.execute("COMMIT")
    except BaseException:
        if began and self.db.in_transaction:
            self.db.execute("ROLLBACK")
        raise
    done += len(updates)
```

*(Alternatively, delegate directly to `compact_cold_safe(self, digests, CompactOptions(preset=preset, batch=batch))` if callers are ready to catch `L5StorageFaultError`.)*

### 2. `src/beta_engine/experiment_gen2/runtime_l5.py`

In `L5Runtime._journal`, `fork`, and `restore` (`except BaseException:` rollback blocks, lines 1250–1252, 1427–1429, 1471–1473), guard `ROLLBACK` with `if db.in_transaction:` to avoid masking `SQLITE_FULL` / auto-rollback errors with `cannot rollback - no transaction is active`:

```python
except BaseException:
    if db.in_transaction:
        db.execute("ROLLBACK")
    raise
```

In `L5Runtime._recover_draft` (line 1255), optionally invoke `preflight_draft_recovery(self.store, self.pointer_id)` before replaying requests so `"stale"` vs `"corrupt"` journals are surfaced distinctly without replaying partial state.

## Quality & Verification Status

- `pytest tests/experiment_gen2/test_gen2_l5_resilience_phase2.py -v`: run cleanly after final edits (20 passed).
- `ruff check` and `py_compile`: clean on both new Python files.
- AST complexity gates: `l5_resilience_guard.py` (346 lines, mean CC 3.48, max CC 7, 0 violations); `test_gen2_l5_resilience_phase2.py` (372 lines, mean CC 2.50, max CC 6, 0 violations).
