# Gen II-L5 Resilience Phase 1 — Diagnostics & Fault-Injection Report

**Status:** Phase 1 complete (isolated vertical slice; no changes to `l5store.py`, `runtime_l5.py`, or Gen I `storage_health.py`).  
**Base commit:** `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`  
**Branch:** `antigravity/track-c-gen2-l5-resilience`

## 1. Phase 1 Scope & Collision Guards

This slice delivers read-only offline diagnostics and real fault-injection tests for Gen II-L5 (`g2.ledger.l5.v1`) stores without colliding with active PRs (`#2261`, `#2262`, `#2270`, `#2294`):

- **Created:**
  - `src/beta_engine/experiment_gen2/l5_storage_health.py` — pure stdlib + `beta_engine.experiment_gen2` (`l2`, `l5store`, `ledger`), zero `sqlalchemy` imports.
  - `tests/experiment_gen2/test_gen2_l5_resilience.py` — real `L5Store`, real SQLite WAL, real `ClosedSeq` / `Bloom`, and real OS child subprocess fault-injection suite.
  - `docs/GEN2_L5_RESILIENCE_DIAGNOSTICS.md` — this document.
- **Minimally updated:**
  - `src/beta_engine/storage_check.py` — adds opt-in `--gen2-l5`, `--verify-blobs` / `--no-verify-blobs`, and `--run-id`. Default Gen I behavior and `storage_check.inspect_storage` monkeypatch compatibility are preserved.

Unmodified files include `l5store.py`, `runtime_l5.py`, `native_*.py`, `saved_seasons.py`, and `src/beta_engine/infrastructure/db/storage_health.py`.

## 2. CLI Usage & Exit Codes

Dedicated Gen II-L5 entrypoint:

```bash
python -m beta_engine.experiment_gen2.l5_storage_health DATABASE \
    [--integrity none|quick|full] \
    [--verify-blobs | --no-verify-blobs] \
    [--run-id RUN_ID] \
    [--budget-seconds FLOAT]
```

Unified `storage_check` entrypoint (opt-in flag):

```bash
python -m beta_engine.storage_check DATABASE \
    --gen2-l5 \
    [--integrity none|quick|full] \
    [--verify-blobs | --no-verify-blobs] \
    [--run-id RUN_ID]
```

| Exit code | Meaning |
| --- | --- |
| `0` | `ok` — no warnings or critical faults detected |
| `1` | `warning` — non-fatal warning(s) (e.g., low free space, non-WAL journal, stale/orphan draft, dangling `l5_index` locator cache, integrity check budget exceeded) |
| `2` | `critical` — missing/corrupt/unreadable/locked DB, schema/format/run_id mismatch, broken Merkle/branch/parent lineage, corrupt/missing blob, closed-sequence error, corrupt/invalid draft chain |
| `3` | Invalid CLI invocation (e.g., non-positive `--budget-seconds`) |

All reads open SQLite with `sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=5)`. The tool never writes, checkpoints, vacuums, migrates, repairs, or deletes store data. (Note: do **not** switch to `immutable=1`, because that silently ignores committed frames in an uncheckpointed `-wal` file.)

## 3. Report Schema (`gen2_l5_storage_health.v1`)

```json
{
  "schema_version": "gen2_l5_storage_health.v1",
  "database": {
    "path": "/abs/path/store.gen2.sqlite",
    "exists": true,
    "database_bytes": 123456,
    "wal_bytes": 0,
    "shared_memory_present": false
  },
  "volume": {
    "free_bytes": 0,
    "total_bytes": 0
  },
  "sqlite": {
    "library_version": "3.x.y",
    "page_size": 4096,
    "page_count": 30,
    "freelist_count": 0,
    "journal_mode": "wal"
  },
  "integrity": {
    "mode": "full",
    "ok": true,
    "messages": ["ok"]
  },
  "thresholds": {
    "critical_free_bytes": 536870912,
    "warning_free_bytes": 2147483648,
    "provisional": true
  },
  "l5_schema": {
    "ok": true,
    "format": "g2.ledger.l5.v1",
    "run_id": "run-id",
    "expected_run_id": "run-id",
    "present_tables": ["l5_meta", "l5_blobs", "l5_revisions", "l5_branches", "l5_drafts", "l5_index"],
    "missing_tables": []
  },
  "branches": {
    "count": 1,
    "ok": true,
    "items": [
      {
        "branch_id": "timeline-1",
        "head_revision_id": "rev-0002",
        "head_root": "...",
        "ok": true,
        "reachable_revisions": 2,
        "errors": []
      }
    ]
  },
  "revisions": {
    "total_rows": 2,
    "verified_reachable": 2,
    "corrupt_count": 0,
    "missing_parents": 0,
    "cycles": 0,
    "errors": []
  },
  "blobs": {
    "checked": true,
    "total_blobs": 18,
    "verified_blobs": 18,
    "zlib_blobs": 12,
    "xz_blobs": 6,
    "column_blobs": 0,
    "referenced_blobs": 18,
    "unreferenced_blobs": 0,
    "corrupt_count": 0,
    "corrupt_blobs": [],
    "missing_ref_count": 0,
    "missing_refs": [],
    "closed_sequence_errors": []
  },
  "drafts": {
    "total_rows": 2,
    "ok": true,
    "branches": [
      {
        "branch_id": "timeline-1",
        "entries": 2,
        "ok": true,
        "chain_ok": true,
        "stale": false,
        "orphan_branch": false,
        "base_root": "...",
        "errors": []
      }
    ]
  },
  "locator_index": {
    "total_rows": 6,
    "distinct_segments": 2,
    "dangling_rows": 0,
    "dangling_segments": 0,
    "authenticated": false,
    "sample_dangling": []
  },
  "reasons": [],
  "status": "ok"
}
```

### Bilingual Reason Codes (`reasons[]`)

Each entry contains `{"code", "severity", "message", "message_cs"}`:

- **Storage / SQLite:** `database_missing` (critical), `database_unreadable` (critical), `database_busy` (critical), `integrity_failed` (critical), `integrity_check_incomplete` (warning), `journal_mode_not_wal` (warning), `free_space_critical` (critical), `free_space_low` (warning).
- **Schema / identity:** `l5_schema_missing` (critical), `l5_format_invalid` (critical), `l5_run_id_missing` (critical), `l5_run_id_mismatch` (critical).
- **Branches & Merkle lineage:** `branch_head_missing` (critical), `branch_head_mismatch` (critical), `revision_header_corrupt` (critical), `revision_parent_missing` (critical), `revision_parent_mismatch` (critical), `revision_cycle_detected` (critical).
- **Blobs & closed sequences:** `blob_corrupt` (critical), `blob_missing_ref` (critical), `closed_sequence_invalid` (critical).
- **Drafts (`l5_drafts`):** `draft_chain_invalid` (critical), `draft_corrupt_body` (critical), `draft_stale_base_root` (warning), `draft_orphan_branch` (warning).
- **Locator cache (`l5_index`):** `dangling_locator_index` (warning — explicitly states that `l5_index` is an unauthenticated locator cache and never affects authenticity).

Thresholds match Gen I `storage_health.py` (provisional operational defaults, not product rules).

## 4. Fault-Injection & Corruption Matrix (Observed Results)

All tests in `tests/experiment_gen2/test_gen2_l5_resilience.py` run offline against real `L5Store`, SQLite WAL, `ClosedSeq`/`Bloom`, and real OS child subprocesses:

| Category | Scenario | Observed Outcome |
| --- | --- | --- |
| `SQLITE_FULL` | `G2_L5_MAX_PAGES` hit during `put_blob`, `BEGIN IMMEDIATE` `put_revision`+`move_branch`, and `compact_cold` | Raises real `sqlite3.OperationalError` (`database or disk is full`); rollback + reopen preserves prior committed HEAD; `inspect_l5_storage` returns `ok` |
| `SQLITE_BUSY` | Child subprocess holds `BEGIN EXCLUSIVE` in WAL mode | Writer with `busy_timeout=50` raises `OperationalError` (`database is locked`); read-only `inspect_l5_storage` reads committed snapshot cleanly (exit `0`, uncommitted row invisible, bytes unchanged) |
| `SQLITE_BUSY` | Child subprocess holds `BEGIN EXCLUSIVE` in rollback (`DELETE`) mode | `l5_storage_health` CLI exits `2` with `status: "critical"`, `database_busy`, DB bytes unchanged |
| Process crash | Uncommitted WAL transaction killed via `os._exit(137)` | Reopen preserves prior committed HEAD; uncommitted revision absent; `inspect_l5_storage` returns `ok` |
| Process crash | Uncommitted WAL transaction killed via `SIGKILL` | Reopen preserves prior committed HEAD; uncommitted revision absent; `inspect_l5_storage` returns `ok` |
| Drafts | Valid `l5_drafts` chain matching `runtime_l5.py` (`GENESIS`, `draft_link_of`, JSON `{"request", "components"}`) | `ok`, `drafts.ok == true` |
| Drafts | Broken `parent_link`, non-contiguous `seq` (`1, 3`) | `critical`, `draft_chain_invalid` |
| Drafts | Stale `base_root` (valid hash chain built on older revision) | `warning`, `draft_stale_base_root`, `chain_ok == true`, `stale == true` |
| Drafts | Orphan `branch_id` not in `l5_branches` | `warning`, `draft_orphan_branch` |
| Drafts | Corrupt body (invalid JSON, invalid UTF-8) | `critical`, `draft_corrupt_body` |
| Blobs | Tampered zlib payload bytes | `critical`, `blob_corrupt`; `L5Store.get_blob` raises `G2IntegrityError` |
| Blobs | Tampered xz payload bytes (post real `compact_cold` with `CHECK_NONE`) | `critical`, `blob_corrupt`; `L5Store.get_blob` raises `G2IntegrityError` |
| Blobs | Trailing garbage appended to valid zlib & xz blobs | `critical`, `blob_corrupt` (count `2`); `L5Store.get_blob` raises `G2IntegrityError` |
| Blobs | Truncated zlib & xz blobs | `critical`, `blob_corrupt` (count `2`) |
| Blobs | Valid zlib payload with forged SHA-256 digest mismatch | `critical`, `blob_corrupt` |
| Blobs | Invalid bytes starting with `XZ_MAGIC` | `critical`, `blob_corrupt` |
| Blobs | Missing referenced cold segment element blob deleted from `l5_blobs` | `critical`, `blob_missing_ref`; `L5Store.get_blob` raises `G2IntegrityError` |
| Revisions | Tampered header bytes, mismatched `root`, foreign `run_id` | `critical`, `revision_header_corrupt` |
| Branches | `--run-id` mismatch | `critical`, `l5_run_id_mismatch` |
| Branches | Dangling `head_revision_id` / mismatched `head_root` | `critical`, `branch_head_missing` / `branch_head_mismatch` |
| Lineage | Missing parent revision / cycle (`rev-0001 -> rev-0001`) | `critical`, `revision_parent_missing` / `revision_cycle_detected` |
| Forks | Two branches sharing `rev-0001` ancestor | `ok`, `branches.count == 2`, `revisions.verified_reachable == 3` |
| `l5_index` | Deleted real keys, corrupted `position`, bogus dangling segment digest | `warning`, `dangling_locator_index`, `authenticated == false`; `ClosedSeq.contains` remains 100% truthful |
| File identity | Store file replaced (`os.replace`) or unlinked underneath open `L5Store` | `L5Store.assert_same_file()` raises `G2ConflictError` |
| Physical file | Corrupted/truncated SQLite header, non-L5 SQLite DB, missing file | `critical`, exit `2`, corrupted file bytes untouched |
| Read-only proof | SHA-256 before/after `inspect_l5_storage` & `storage_check --gen2-l5` on healthy (active & checkpointed WAL) and corrupt stores | `.sqlite` main file and active `-wal` stay 100% byte-for-byte identical (and `-shm` stays identical on repeated reads of checkpointed stores) |

### Notable Runtime Observations

1. **SQLite WAL `mode=ro` on a cleanly checkpointed store:** When `L5Store.close()` cleanly checkpoints and deletes `-wal` / `-shm`, the first `?mode=ro` connection causes SQLite to initialize an empty 0-byte `-wal` and a 32,768-byte `-shm` WAL-index header file while leaving the main `.sqlite` database file byte-for-byte identical. Subsequent reads and reads against an active non-empty WAL writer leave both the `.sqlite` file and `-wal` byte-for-byte identical (`-shm` holds volatile WAL read-mark slots).
2. **`xz` compression fixture:** `compact_cold` only replaces a zlib blob when `len(xz) < len(zlib)`. Test payloads repeat a ~39.7 KB deterministic block across zlib's 32 KB sliding window so `xz` (larger dictionary window) strictly beats `zlib` and all 6 cold blobs genuinely recompress to `xz` (`CHECK_NONE`).
3. **Environment note (`sqlalchemy`):** `beta_engine.infrastructure.db.__init__` imports `sqlalchemy` unconditionally, so invoking default Gen I `python -m beta_engine.storage_check DB` without `--gen2-l5` raises `ModuleNotFoundError: No module named 'sqlalchemy'` in environments without `sqlalchemy`. Both `l5_storage_health` and `storage_check --gen2-l5` run with zero `sqlalchemy` dependency.

## 5. Phase 2 Hardening Recommendations (for PR #2262 / #2270 Coordination)

These items live in `l5store.py` / `runtime_l5.py` and were intentionally **not** edited in Phase 1:

1. **Wrap `L5Store.compact_cold` batch writes in `try/except: ROLLBACK`** (`src/beta_engine/experiment_gen2/l5store.py:217-221`): currently `BEGIN IMMEDIATE`, `executemany`, `COMMIT` has no rollback handler. If `SQLITE_FULL` or `SQLITE_IOERR` occurs mid-batch, `self.db.in_transaction` stays `True` until the connection is manually rolled back or closed.
2. **Add explicit `busy_timeout` configuration on `L5Store` and `_reader`** (`l5store.py:89, 150`): allow callers/services to bound writer lock waits explicitly instead of relying on SQLite's implicit default.
3. **Integrate storage fault classification into `L5Store` / `L5Runtime` error translation**: distinguish `SQLITE_FULL`, `SQLITE_BUSY`, `SQLITE_IOERR`, and `SQLITE_CORRUPT` from `G2IntegrityError` / `G2ConflictError` so a full disk is never misreported as integrity corruption.
4. **Structured draft rejection codes in `L5Runtime._recover_draft`** (`runtime_l5.py:1255-1277`): distinguish `stale_base_root` (head moved) from `chain_invalid` and `corrupt_body` so recovery UX can guide operators accurately.
5. **Read-only filesystem / media note for diagnostics**: opening a checkpointed WAL DB with `?mode=ro` fails with `SQLITE_READONLY_DIRECTORY` if SQLite cannot create `-shm` on strictly read-only media. Consider a future opt-in read-only-media check that only permits `immutable=1` when the operator explicitly guarantees no `-wal` file exists (and fails closed if a non-empty `-wal` is present).
6. **Optional `l5_index` rebuild/prune maintenance command**: since `l5_index` is an unauthenticated locator cache, Phase 2 can add an offline maintenance command to drop dangling `l5_index` rows (when `dangling_locator_index` warns) without touching authenticated segments or roots.
7. **Extended `l5_storage_health` checks (if needed at scale)**: add optional `--budget-seconds` support to the blob-verification loop (currently bounds SQLite `integrity_check`) and optional `--check-unreferenced` reporting details for orphaned blobs left by aborted writes prior to compaction/GC.
