# Gen II Portable Careers — Transactional Reliability, Concurrency & Crash Recovery Protocol

- **Date:** 2026-12-26
- **Branch:** `antigravity/gen2-portable-complete` (updating consolidated Draft PR `#2465`, `[Draft · HOLD]`)
- **Base Commit:** `2e644099d0066d9907176e9964aaad289dae4876` (over `buuk` `c0adda32`)
- **Master Authority:** §24 (Portable Careers, Export & Import) & §31.41 (First Pre-Alpha Scope)

---

## 1. Integration Regression & Quality Fixes (P0)

### 1.1 Viewer `sporting_run_id` Isolation Regression
- **Root Cause:** `tests/api/test_gen2_saved_reader.py::test_a_viewer_page_uses_the_open_career_only_for_its_own_saved_head` builds minimal `SimpleNamespace(run=SimpleNamespace(run_id=..., branch_id=...), career=...)` test doubles without a `sporting_run_id` attribute. Accessing `opened.sporting_run_id` directly in `gen2_managed_viewer.py` raised `AttributeError` on both Linux (`integration`) and Windows (`Saved Admin and Viewer reads on Windows`).
- **Fix:** Introduced `_sporting_run_id(opened) -> getattr(opened, "sporting_run_id", None) or opened.run.run_id` in `gen2_managed_viewer.py`, `gen2_managed_fork.py`, and `gen2_manual_admin.py`. Preserves 100% of career isolation checks and `independent_copy` sporting identity separation while remaining compatible with standard and minimal `opened` handles.

### 1.2 SonarCloud & CodeScene Resolution
- **SonarCloud Reliability (`python:S7493` — sole issue on PR `#2465`):** Replaced synchronous `Path.open("wb")` in async `_stream_upload_to_file` (`src/beta_engine/api/gen2_managed_archives.py`) with `await anyio.Path(target_path).open("wb")`.
- **CodeScene Critical Rules:** Flattened `_walk_closed_sequence` (`portable/blobs.py`), `_compute_dependency_closure` (`portable/snapshots.py`), `allocate_independent_copy_run_id` (`portable/identity.py`), `_evaluate_conflicts` (`portable/managed.py`), `forward_child_app` + split sync/job route registration (`api/gen2_managed_archives.py`), and deduplicated query-param construction (`web/src/api/gen2ManagedArchives.ts`).

---

## 2. Versioned Transactional Import Protocol (`gen2_portable_import_tx.v1`)

Stored in the private sibling SQLite database `import_receipts.sqlite` (in-place migrated from schema `v1` → `v2` with `PRAGMA synchronous = FULL`, preserving `catalogue.sqlite` schema v2 untouched).

### 2.1 State Machine

| State | Meaning | Recovery Action on Startup |
| --- | --- | --- |
| `committing` | Durable WAL journal row written before filesystem swap (`staged_sha256`, `target_storage_id`, `previous_sha256`, `safety_backup_json`, `planned_receipt_json`). | Inspect actual `runs/<storage_id>/career.sqlite` SHA-256 and reconcile deterministically (see §2.2). |
| `committed` | Atomically finalized in ONE SQLite transaction together with `managed_import_receipt`. | Idempotent no-op; retry of same `command_id` returns persisted receipt. |
| `rolled_back` | Aborted before swap; original career untouched; unpublished `creating` reservation cancelled. | Idempotent no-op. |
| `recovered_from_backup` | Torn/corrupt target during `replace_existing` automatically restored from SHA-256 + `PRAGMA integrity_check` verified safety backup. | Idempotent no-op; verified backup retained for audit. |
| `needs_attention` | Unexpected digest with no verified backup; zero destructive action taken. | Preserved untouched and surfaced in startup recovery report. |

### 2.2 Deterministic Crash Recovery Matrix (`recover_portable_storage`)

Executed automatically in `create_managed_admin_app` lifespan BEFORE `registry.recover()`, and also triggered lazily if `import_confirm` retries a pending `command_id` after an unclean exit:

1. **Crash BEFORE journal/swap (`new`, `independent_copy`, `replace_existing`):**
   - `new` / `independent_copy`: `runs/<storage_id>/career.sqlite` absent → cancels unpublished `creating` reservation, cleans tx's ephemeral staging dir, marks tx `rolled_back`.
   - `replace_existing`: `career.sqlite` still matches `previous_sha256` → ensures catalogue matches previous metadata, preserves verified safety backup, cleans staging dir, marks tx `rolled_back`.
2. **Crash AFTER `os.replace(staged, dest)` and BEFORE `catalogue.sqlite` COMMIT:**
   - `dest` matches `tx.staged_sha256` → **reconciles forward**: promotes `new`/`independent_copy` reservation to `ready` (`publish_reserved_import`) OR aligns `replace_existing` catalogue metadata (`reconcile_replaced_metadata`), atomically writes `managed_import_receipt` + marks tx `committed`.
   - A durably swapped career is **never** lost or falsely marked cancelled, and retrying the same `command_id` after restart returns the exact idempotent receipt.
3. **Crash AFTER `catalogue.sqlite` COMMIT and BEFORE receipt write:**
   - `dest` matches `tx.staged_sha256` and catalogue is already `ready` → writes missing `managed_import_receipt` atomically and marks tx `committed`.
4. **Torn/corrupted `career.sqlite` during `replace_existing`:**
   - `dest` matches neither `staged_sha256` nor `previous_sha256`, and verified `safety_backup` exists → `restore_verified_safety_backup()` verifies backup SHA-256 + SQLite `PRAGMA integrity_check`, atomically swaps backup into place, reconciles catalogue to previous metadata, marks tx `recovered_from_backup`.
5. **Conservative Ephemeral Cleanup & Storage Audit:**
   - Removes **only** explicitly ephemeral portable staging directories (`.gen2-imp-confirm-*`, `.gen2-http-imp-*`, `.gen2-http-exp-*`, `.gen2-job-up-*`, `backups/.backup-*`, stale `.archive-jobs/*` not in `active_job_dirs`).
   - **Never** deletes any `runs/*/career.sqlite` or `backups/pre-import-*`.
   - Runs read-only `registry.audit_storage_consistency()` to flag `missing_databases` and `untracked_run_dirs` without destructive guesswork.
   - 100% idempotent across repeated executions.

---

## 3. Concurrency, Commit-Point Cancel Boundary & Runtime Safety (P0)

- **Thread-safe `configured_l5_verification_env()` (`portable/runtime_env.py`):** Protected by re-entrant `_ENV_LOCK` + reference counter `_ACTIVE_COUNT`. First entrant captures baseline `os.environ` + `runtime_l2`/`runtime_l5` flags; only the final concurrent exit restores baseline.
- **Deadlock-free `CareerOperationCoordinator` (`portable/coordinator.py`):** Non-blocking per-run leases shared across Admin HTTP routes, Viewer routes, and background archive jobs:
  - Exclusive lease (`replace_existing`): acquired before closing active runtime and held until job completion; blocks Admin opens/reads/writes, Viewer reads, exports, and second replacements with HTTP `409 career_busy`.
  - Shared read lease (`export`): blocks mutating Admin writes (`/execute`, `/save`, `/restore`, `/fork/execute`) and `replace_existing` (`409 career_busy`) while permitting read-only Viewer reads (`200`).
  - Admin write lease: prevents starting a concurrent export or replace during an active Admin write.
- **Irreversible Commit Boundary (`portable/jobs.py` + `ManagedPortableImport.tsx`):**
  - `import_confirm` calls `JobContext.enter_commit()` atomically under `PortableArchiveJobManager._lock` before touching the transaction journal or catalogue.
  - Before `enter_commit()`: `cancel(job_id)` succeeds cleanly and aborts before commit.
  - Past `enter_commit()`: `cancellable` becomes `false`, `commit_entered` becomes `true`, `POST /jobs/{id}/cancel` returns `409 cancel_past_commit_point`, and worker completion **never** overwrites a committed result as `cancelled`.
  - Admin UI disables the Cancel button at commit boundary, displays an explicit integrity notice, and if a late click races into `409 cancel_past_commit_point`, continues polling until the committed receipt is shown.
- **Download Refcounting, Bounded Job Queue & Graceful Shutdown (`portable/jobs.py`):**
  - `open_download_stream()` opens the file handle and increments `active_downloads` atomically under `_lock`; pruning and shutdown defer directory deletion until `active_downloads == 0`.
  - Bounded limits (`max_concurrent=2`, `max_queued=4`) reject overflow with HTTP `429 too_many_archive_jobs`.
  - `close(timeout=10.0)` cancels only non-committed jobs and joins in-commit workers before cleaning temp dirs.

---

## 4. Long-Career Resilience & Overhead Benchmark (`S12`)

Measured on a 12-season, 48-player, 4-branch Gen II career (`91` saved revisions, `1,407` blobs, source SQLite `7,806,976 B` = 7.45 MiB, Full archive `7,657,955 B` = 7.30 MiB):

| Metric | Measured Value |
| --- | ---: |
| **Full Export time / heap peak** | `2,245.5 ms` / `10,740.5 KiB` (10.5 MiB — flat vs S4/S8!) |
| **Full Import (with tx journal) time / heap peak** | `5,852.9 ms` / `22,719.2 KiB` (22.2 MiB) |
| **Replace Existing (with verified backup + tx journal)** | `3,016.2 ms` |
| **Startup Recovery after mid-swap crash (S12)** | **`162.9 ms`** |
| **Clean Idempotent Startup Recovery (no-op)** | **`1.3 ms`** |
| **Cold Reopen + 85-rev anchor-free `replay_audit` + Continue + Save** | `27,060.5 ms` (0 audit errors) |
| **Save latency: without vs with `CareerOperationCoordinator`** | `31.53 ms` vs `26.86 ms` avg (micro-measured lease overhead: **`3.82 µs`**) |
| **Process Peak RSS** | `207,792 KiB` (~203 MiB) |
| **Temp disk peak: Import vs Replace Existing** | `7.45 MiB` (1× DB) vs `14.87 MiB` (staged + verified backup) |

---

## 5. Verification Summary

- `ruff check` on all portable, registry, API, and test modules: **All checks passed (0 errors)**
- Frontend `vitest` (`ManagedPortableArchives`, `ManagedGen2Pages`, `ManagedTourCareer`, 3 files): **46 passed** (including commit-boundary cancel lock + `409` race recovery) + `npm run build` (`tsc -b && vite build`) cleanly in `11.15s`.
- Backend combined 11-suite `pytest` verification (including `test_gen2_saved_reader.py`, `test_managed_registry.py`, `test_gen2_portable_transactional_recovery.py` with real `os._exit(99)` crash recovery, all portable archive/E2E/independent_copy/API suites, and managed Admin/Fork suites): verified green on final head.
