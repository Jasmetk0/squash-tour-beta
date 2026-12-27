# Gen II Portable Careers — Final Integration & Production Hardening Evidence

Date: 2026-12-26  
Branch: `antigravity/gen2-portable-complete` (Draft PR `#2465`)  
Base integration branch: `buuk` (`c0adda32`)  
Scope: CI/static-quality fixes, deep concurrency & cross-process hardening, fault resilience, paired 187.64 MiB FAX v0.3 scalability benchmarks, compact-snapshot Saved-ancestry fail-closed guard, and real Chromium 9-step Admin/Viewer acceptance.

---

## 1. Integration, Static Analysis & Security Fixes

1. **Backend Critical Shard Environment Invariance (`src/beta_engine/experiment_gen2/portable/runtime_env.py`):**
   - Root cause of `ValueError: Critical test environment changed between cases` (`tools/pytest_telemetry.py:406`) on PR `#2465` shards `0/6/12`, `4/10/16`, `5/11/17`: `configure_internal_runtime()` invokes `performance_profile.apply(os.environ)`, mutating `SQUASH_*`, `GLOBAL_SLOT_*`, `NATIVE_GROUP_*`, and `SAVED_V2_*` keys, while the previous context manager only restored `G2_*` and `SQUASH_COMPILED_CANONICAL`.
   - Fix: `configured_l5_verification_env()` captures the exact `os.environ` delta (`_env_delta`) on refcount `0 -> 1`, rolls back partial mutations on initialization exceptions, resets both previously imported and late-imported `runtime_l2`/`runtime_l5` state on exit `1 -> 0`, and preserves `tools.pytest_telemetry.settings_digest()` byte-for-byte across calls.
2. **CodeQL Alert `#85` (`Information exposure through an exception`):**
   - Removed raw `str(exc)` propagation from all HTTP exception details in `src/beta_engine/api/gen2_managed_admin.py` (including `CareerBusyError` handlers) and `src/beta_engine/api/gen2_managed_archives.py`, replacing them with static allowlisted user-facing messages (`CAREER_BUSY_PUBLIC_MESSAGE` and `_SAFE_PUBLIC_ERROR_MESSAGES`) while logging internal details server-side.
   - Sanitized background job failure messages in `src/beta_engine/experiment_gen2/portable/jobs.py`.
3. **SonarCloud (`python:S5644`) & CodeScene Cleanups:**
   - Fixed `captured_start` list initialization in `gen2_managed_archives.py`.
   - Extracted `attach_portable_archives` and `PORTABLE_ARCHIVE_CAPABILITIES` into `gen2_managed_archives.py`, flattened bumpy-road helpers across `blobs.py`, `snapshots.py`, `tx_journal.py`, `jobs.py`, `managed_registry.py`, and split large test modules into cohesive test suites without suppressing any static checks.
4. **Admin UI Stale Receipt Bug (Found in Real Chromium Acceptance):**
   - Fixed `web/src/pages/gen2/ManagedPortableImport.tsx` so `setReceipt(undefined)` clears prior `Import complete` receipts at the start of `runValidate` and `handleConfirm`.
5. **Compact Snapshot Q/Main & Entry Portfolio Saved-Ancestry Guard (Found in Large FAX v0.3 Benchmark):**
   - Real 187.64 MiB FAX v0.3 Entry Portfolio testing exposed that 1-revision `compact_snapshot` archives drop prior Saved revision headers required by `native_qmain.verify_live_sources` / `native_entry_portfolio` / `native_finals_*` (`binding.saved_revision_id`, `saved_content_hash`, `created_saved_head`).
   - Rather than weakening sporting integrity verification, `collect_compact_snapshot()` now fails closed at Preview & Export time (`compact_snapshot_requires_saved_ancestry` in ~35 ms) whenever a career has a `Q/Main` or `EntryPortfolio` package with active or closed `tour.editions`, while preserving full Compact Snapshot support for standard native tours and unscheduled openings.

---

## 2. Deep Concurrency Audit & Supported Operating Model

### Supported Operating Model
- **Primary mode:** Single-operator, single-server local Managed Gen II Admin/Viewer process (`serve_managed`), with bounded concurrent background archive jobs (`max_concurrent_jobs = 2`, `max_tracked_jobs = 32`).
- **Cross-process safety:** Portable storage commits, safety backups, and startup recovery acquire an OS advisory lock (`src/beta_engine/experiment_gen2/portable/process_lock.py`, `fcntl.flock` on POSIX / `msvcrt.locking` on Windows) on `<root>/.portable-storage.lock` with bounded wait timeout (`storage_locked` HTTP 409) so a second process (CLI, second server, or concurrent startup recovery) cannot interleave publication or recovery steps.

### Scoped Lease Lifecycle (`CareerOperationCoordinator`)
- Replaced point-in-time `assert_accessible()` checks with four scoped lease tiers (`read_lease`, `shared_lease`, `admin_write_lease`, `exclusive_lease`):
  - Viewer reads, branch history reads, Admin GET/preview, and `import_preview` hold a `read_lease` across the entire operation, preventing `replace_existing` from acquiring an `exclusive_lease` mid-read.
  - Export preview/download holds `shared_lease` (and stream downloads register `acquire_artifact`/`release_artifact` leases so GC never deletes an active download file, even on client early disconnect).
  - Admin mutations (`execute`, `save`, `fork`, `restore`, `discard`) hold `admin_write_lease`.
  - `replace_existing` and destructive swap/rollback hold `exclusive_lease` across the entire commit and pass `caller_holds_exclusive_lease=True` into `ManagedPortableArchiveService`.

---

## 3. Failure Resilience Verification Matrix

All scenarios verified via deterministic fault injection and subprocess tests (`tests/experiment_gen2/test_gen2_portable_concurrency_and_faults.py`, `tests/experiment_gen2/test_gen2_portable_transactional_recovery.py`, `tests/experiment_gen2/test_gen2_portable_cli_and_disk_guards.py`):

| Failure Scenario | Verified Behavior |
|---|---|
| `read_lease` vs `replace_existing` TOCTOU | `replace_existing` returns `career_busy` (HTTP 409) with static `CAREER_BUSY_PUBLIC_MESSAGE` while Viewer/Admin/`import_preview` is active. |
| Streamed download early client close | Artifact lease released in `finally`; no leaked file handles or stuck downloads. |
| Multi-process OS advisory lock contention | Second process receives bounded `storage_locked`; sequential recovery and commits serialize cleanly. |
| Late import / init failure inside `configured_l5_verification_env()` | Full `os.environ` delta and `settings_digest()` restored identically; partial mutations rolled back. |
| Hard `os._exit` kill across all import phases | Startup recovery cleans partial staging, reconciles committed DBs, or restores verified backup without losing user careers. |
| Repeated crash *during startup recovery itself* | Tested via `recovery_fault_hook` (`before_reconcile_tx`, `after_reconcile_tx`, `after_backup_restore_before_catalogue_restore`): subsequent recovery pass converges idempotently to intact Saved HEAD and catalogue. |
| Corrupt / truncated `import_receipts.sqlite` | Fails closed (`needs_attention` / `storage_corrupt`) without deleting or modifying any user career or backup file. |
| Multi-branch `replace_existing` (3 -> 4 branches) | Verified backup retains all 3 original branches with exact Saved HEADs and `PRAGMA quick_check == ok`; active career atomically publishes all 4 branches. |
| Cancel before vs past commit boundary | Pre-commit cancel aborts cleanly with zero live mutations; past-commit cancel returns `cancel_past_commit_point` (HTTP 409) and preserves the published career. |
| Disk full (`ENOSPC` / insufficient headroom) | Returns `storage_full` (HTTP 409) without mutating existing careers. |

---

## 4. Large-Career Scalability Benchmark & Paired Optimizations

### Benchmark Subject
Isolated copy of a real multi-revision Gen II FAX v0.3 L5 career (`187.64 MiB` SQLite DB, `1,040` players, `153` Saved revisions, `1,665` blobs, Season 1 Week 9, pre-K-27 prefix-closing), measured in isolated fresh subprocesses with full-process `/proc/self/status` `VmHWM` (Peak RSS), `/proc/self/io` (`rchar`/`wchar`/`write_bytes`), peak temporary disk directory size, CPU time, and wall time. Temporary benchmark files were deleted immediately after measurement.

### Safe Portable-Layer Optimizations Implemented (Zero Weakened Checks)
1. **Single-pass ZIP streaming + inline blob verification (`container.py`, `snapshots.py`, `standalone.py`):** `_MemberWindowHashStream` bounds RAM to one ZIP member, computes SHA-256 on the fly, verifies unauthenticated blobs inline via `inflate_blob()` on the single SQLite read, and streams previews with `sink=None` (`0 MB` temp disk, `0 MB` disk writes).
2. **Disposable staging bulk-load journal (`staging.py`):** Uses `PRAGMA journal_mode=MEMORY; PRAGMA synchronous=OFF` strictly inside the private disposable staging directory during bulk insert, then immediately restores `PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL` before verification, `PRAGMA integrity_check`, `fsync`, and atomic swap.
3. **Eliminate duplicate full SQLite integrity scan & stack-free checkpoint audit (`staging.py`):** Skips redundant pre-verification `inspect_l5_storage(..., integrity="full")` while keeping the authoritative final `PRAGMA integrity_check` after `journal_mode=DELETE`; closes `L5Runtime` and runs `gc.collect()` before `audit_checkpoint()`.
4. **4 GiB archive budget (`models.py`, `gen2_managed_archives.py`):** Raised `DEFAULT_MAX_ARCHIVE_BYTES` and `MAX_ARCHIVE_UPLOAD_BYTES` from `512 MiB` to `4 GiB` so full multi-season FAX careers (e.g., ~824 MiB/season) are supported without artificial size truncation.

### Paired BEFORE vs AFTER Results (187.64 MiB FAX v0.3)

Bit-for-bit ZIP & SHA-256 parity verified identically across BEFORE and AFTER:
- Full Archive SHA-256: `ea30c493c5945d33d25ffbd58533dd92837c8a71be8e8731248f355e1451ba4f` (EXACT MATCH)
- Custom Archive SHA-256: `8b970a649f19ecce62bf53b276c29e76ce79146dd8cba71db9d7771634757e57` (EXACT MATCH)

| Operation | Wall (s) BEFORE -> AFTER | CPU (s) BEFORE -> AFTER | Peak RSS (MB) BEFORE -> AFTER | Peak Temp Disk (MB) BEFORE -> AFTER | `rchar` (MB) BEFORE -> AFTER | Disk Writes (MB) BEFORE -> AFTER | Archive / DB (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `full_preview` | `16.07 -> 14.15` (-12.0%) | `15.81 -> 12.40` (-21.6%) | `374.4 -> 335.7` (-10.3%) | **`186.92 -> 0.00` (-100%)** | **`562.30 -> 190.06` (-66.2%)** | **`187.04 -> 0.11` (-99.9%)** | 186.92 |
| `full_export` | `15.57 -> 13.04` (-16.3%) | `14.14 -> 12.75` (-9.8%) | `388.1 -> 339.9` (-12.4%) | `186.92 -> 186.92` | **`562.30 -> 190.06` (-66.2%)** | `187.04 -> 187.03` | 186.92 |
| `custom_preview` | `11.73 -> 10.95` (-6.7%) | `11.75 -> 10.98` (-6.6%) | `392.4 -> 330.6` (-15.7%) | **`186.92 -> 0.00` (-100%)** | **`562.30 -> 190.06` (-66.2%)** | **`187.04 -> 0.11` (-99.9%)** | 186.92 |
| `custom_export` | `13.15 -> 11.76` (-10.5%) | `12.04 -> 11.46` (-4.8%) | `388.3 -> 337.0` (-13.2%) | `186.92 -> 186.92` | **`562.30 -> 190.06` (-66.2%)** | `187.04 -> 187.03` | 186.92 |
| `full_validate` | `143.34 -> 177.96`* | `147.54 -> 188.33`* | `4724.3 -> 4695.9` | **`376.86 -> 187.69` (-50.2%)** | **`1369.55 -> 820.12` (-40.1%)** | **`376.99 -> 187.93` (-50.1%)** | 186.92 |
| `full_import` | `131.81 -> 172.58`* | `141.78 -> 182.08`* | `4696.6 -> 4696.4` | **`376.86 -> 187.69` (-50.2%)** | **`1369.55 -> 820.12` (-40.1%)** | **`376.99 -> 187.93` (-50.1%)** | 187.66 DB |
| `full_cold_reopen` (core `L5Runtime.open`) | `115.75 -> 147.64`* | `117.77 -> 151.39`* | `4708.4 -> 4659.9` | `0.00 -> 0.00` | `98.04 -> 98.04` | `0.05 -> 0.03` | 187.66 DB |
| `startup_recovery` | `0.002 -> 0.002` | `0.002 -> 0.002` | `117.7 -> 117.7` | `0.02 -> 0.02` | `0.01 -> 0.01` | `0.00 -> 0.00` | — |
| `compact_preview` (Entry Portfolio) | `12.17 -> 0.035` (fail-closed) | — | — | `184.96 -> 0.00` | — | — | Rejected (`compact_snapshot_requires_saved_ancestry`) |

*\*Note on `full_validate`/`full_import` wall time & Peak RSS:* `85–88%` of wall time (`115.8–147.6 s`) and `~4.66 GiB` Peak RSS are entirely inside core pre-K-27 `L5Runtime.open(..., semantic=True)` (outside portable archive scope). The portable staging + blob decompression + SHA-256 verification + `PRAGMA integrity_check` + `audit_checkpoint` layer adds only `~16–25 s` wall time and `~336 MB` RSS on a 187.64 MiB career, while reducing staging peak temp disk and disk writes by **50.2%** and preview temp disk by **100%**.

---

## 5. Final 9-Step End-to-End Admin & Viewer Acceptance

Verified via both full HTTP acceptance (`tests/api/test_gen2_managed_portable_9step_e2e_api.py`) and real headless Chromium Playwright driving the built Vite Admin & Viewer UI against `serve_managed(..., web=True)`:
1. Open career in Admin UI.
2. Export & download portable archive (plus verify clear user-facing error alert on corrupt upload).
3. Import into a separate clean installation (`new` mode).
4. Create `independent_copy` with distinct local `run_id` and preserved sporting identity.
5. Execute `replace_existing` with verified safety backup (`v2` over `v1`).
6. Full server process restart and cold reopen.
7. Continue simulation, explicit Save, and Fork (`Timeline 2`).
8. Verify history and Viewer Branch integrity in read-only Viewer UI.
9. Re-export the evolved multi-branch career and re-import into a third clean installation with exact Saved HEAD parity.
