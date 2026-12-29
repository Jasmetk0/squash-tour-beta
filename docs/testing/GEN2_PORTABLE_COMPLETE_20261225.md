# Gen II Complete Portable Career System — Consolidated Integration Evidence

- **Date:** 2026-12-25
- **Integration Base:** `buuk` (`c0adda32e6f395b9d2a374657316fba438ca16db`)
- **Consolidated Branch:** `antigravity/gen2-portable-complete` (supersedes Draft PRs `#2460`, `#2461`, `#2464`)
- **Master Authority:** §24 (Portable Careers, Export & Import) and §31.41 (First Pre-Alpha Scope)
- **Status:** Consolidated integration candidate (`[Draft · HOLD]`, not merged)

---

## 1. Consolidation & Quality (P0)

### 1.1 Modular `portable/` Package Decomposition

The earlier 2,479-line monolithic `portable_archive.py` was decomposed into single-responsibility modules under `src/beta_engine/experiment_gen2/portable/`, preserving `src/beta_engine/experiment_gen2/portable_archive.py` as a thin compatibility façade (~70 lines) for existing imports:

| Module | Responsibility |
| --- | --- |
| `portable/models.py` | Format constants (`gen2_l5_full_archive.v1`, `gen2_l5_custom_archive.v1`, `gen2_l5_compact_snapshot.v1`), `IndependentCopyProvenance` (`gen2_l5_independent_copy.v1`), Pydantic manifest models, `ProgressCallback`, `CancelCheck`, cooperative cancellation helpers. |
| `portable/fs_utils.py` | Strict JSON parsing (`allow_nan=False`), canonical serialization, chunked 64 KiB SHA-256 streaming, atomic temp-file fsync, disk headroom checks. |
| `portable/runtime_env.py` | `sync_loaded_runtime_flags()` and `configured_l5_verification_env()` context manager to synchronize `runtime_l2.SHARE/INCR/CHECK` and cleanly restore prior flags on exit. |
| `portable/identity.py` | `local_run_id` vs `sporting_run_id` resolution (`read_store_identity`), deterministic collision-free `allocate_independent_copy_run_id`, provenance construction, `same_run_id` branch diff (`compare_same_run`), profile key resolution. |
| `portable/blobs.py` | Merkle DAG reachability, batched `verify_source_blobs` with progress & cancellation hooks, branch metadata / Package provenance / RNG contract extraction. |
| `portable/snapshots.py` | Full Run, Custom Branches (transitive fork-ancestor dependency closure), and Compact Snapshot (`COMPACT_SNAPSHOT_BASE`) collectors. |
| `portable/container.py` | Deterministic ZIP streaming writer (`write_archive_stream` in 256-blob batches), bounded chunked ZIP reader with single-pass SHA-256 (`read_bounded_member`), strict manifest parser. |
| `portable/staging.py` | Archive verification & L5 SQLite staging (`verify_and_stage_l5`) under `configured_l5_verification_env()`, plus `attach_independent_copy_to_staged_db()`. |
| `portable/backups.py` | Pre-replace verified safety backup creation (`create_verified_safety_backup`) and idempotent `ImportReceiptStore`. |
| `portable/standalone.py` | Standalone preview/export/validate/import APIs (`mode="new" | "independent_copy"`) with progress/cancel hooks. |
| `portable/managed.py` | `ManagedPortableArchiveService` (streaming `export_to_file`, `export_bytes`, `new` / `independent_copy` / `replace_existing`, idempotency). |
| `portable/jobs.py` | `PortableArchiveJobManager` (background export/import preview/import confirm jobs, percent/stage reporting, cooperative cancellation, automatic temp cleanup). |
| `portable/cli.py` | Archive CLI subcommand dispatch extracted from `internal.py`. |

### 1.2 Fast CI L5 Runtime Configuration Fix

- **Root Cause:** `runtime_l2.py` evaluates `SHARE`, `INCR`, and `CHECK` as module-level booleans on import. In shared Fast CI pytest shards, if an earlier L2 test imported `runtime_l2` without `G2_INCR=1` (or with `G2_CHECK=1`), later `configure_internal_runtime()` calls updated `os.environ` without refreshing the already-imported module flags, raising `G2Unsupported: Gen II-L5 needs G2_INCR=1 and not G2_CHECK` inside `L5Runtime.__init__`.
- **Fix:**
  - `configure_internal_runtime()` in `src/beta_engine/experiment_gen2/internal.py` now invokes `sync_loaded_runtime_flags()`.
  - Archive staging verification (`staging.py`) runs inside `configured_l5_verification_env()`, which sets `G2_SHARE=1`, `G2_INCR=1`, removes `G2_CHECK`, synchronizes `runtime_l2`, and restores prior env + module flags on exit so portable archive operations never leak global runtime flags into unrelated tests.
  - Direct test-side `replay_audit` calls run via `tests/support/gen2_portable_support.py::run_replay_audit` inside `configured_l5_verification_env()`, making all portable tests shard-order independent.
- **Regression Test:** `test_l5_archive_verification_succeeds_even_when_runtime_l2_imported_without_incr` explicitly forces `runtime_l2.INCR=False`, `runtime_l2.CHECK=True`, runs `validate_archive_file` + `import_standalone_archive`, and confirms both succeed and prior flags are restored.

### 1.3 CodeScene & SonarCloud Remediation

- **CodeScene `portable_archive.py` monolith & `Brain Method`:** Eliminated via 13-module `portable/` decomposition.
- **CodeScene `Low Cohesion` in `gen2_managed_admin.py`:** All portable HTTP routes, streaming upload/download handlers, job endpoints, and ASGI local-envelope projection extracted into dedicated `src/beta_engine/api/gen2_managed_archives.py`.
- **CodeScene `Deep Nested Complexity` in `internal.py`:** Inline ~80-line archive CLI dispatch replaced by `dispatch_archive_cli(args, parser)` in `portable/cli.py`.
- **CodeScene `Bumpy Road Ahead` in `managed_registry.py` and `native_creation.py`:** Extracted `_prepare_staged_import` / `_publish_imported_file` in `managed_registry.py` and `_check_root_origin` in `native_creation.py`.
- **SonarCloud Duplication (`4.0%` > `3.0%` limit on new code):** Consolidated repeated HTTP upload/download, SQLite backup, registry init, CLI invocation, and cold-reopen helpers into `tests/support/gen2_portable_support.py`.
- **Lint:** `ruff check` across all new and touched portable modules, API routers, test support, tests, and benchmark tool: **0 warnings/errors (`All checks passed!`)**.

---

## 2. Versioned `independent_copy` Architecture (P0 — Master §24.2)

### 2.1 Contract (`gen2_l5_independent_copy.v1`)

Creating an independent copy of an imported career MUST NOT silently rewrite historical revision hashes or silently reseed RNG streams (which in Gen II derive from technical identities and would either break anchor-free `replay_audit` or silently diverge sporting outcomes).

The versioned contract separates local ownership from immutable sporting history cleanly:

| Dimension | Representation | Guarantees |
| --- | --- | --- |
| **Original Sporting Identity** | `l5_meta["run_id"]` (unchanged) | All historical `l5_revisions`, Merkle blob digests, checkpoint roots, and `replay_audit(from_anchor=False)` remain 100% untouched (0 rewritten hashes). |
| **Local Career Identity** | `l5_meta["local_run_id"]` = `run-copy-<sha256[:24]>` | Deterministic per `(source_run_id, archive_digest, command_id, target_display_name)`, guaranteed distinct from `sporting_run_id` and all existing catalogue IDs. Owns isolated storage directory, unique catalogue `display_name`, and Admin/Viewer URLs. |
| **Branch Ownership** | `l5_branches` inside the copy's isolated SQLite file | Separate file-level ownership; advancing, forking, or restoring branches on the copy never touches the original career's SQLite file. |
| **Authenticated Provenance** | `l5_meta["independent_copy_provenance"]` (`schema_version="gen2_l5_independent_copy.v1"`) | Records `source_run_id`, `sporting_run_id`, `source_archive_digest`, `source_archive_format`, `source_scope`, `imported_branch_ids`, `imported_branch_heads`, `rng_identity_policy="preserve_sporting_run_id_no_implicit_reseed"`, `created_at_utc`. Carried through manifest on re-export. |
| **Package Provenance & RNG** | Untouched in sporting history blobs + manifest | Zero implicit reseed; identical next command on original and copy produces identical sporting/RNG fingerprints, while divergent commands evolve independently. RNG v3 is completely untouched. |
| **Catalogue Compatibility** | `ManagedIdentity.sporting_run_id` / `ManagedOpen.sporting_run_id` | Zero migration of `catalogue.sqlite` schema v2 (`ManagedOpen` derives `sporting_run_id` from verified `l5_meta` via `inspect_identity`). |
| **HTTP Envelope Projection** | `gen2_managed_archives.py::project_local_run_envelope` | Child ASGI apps read/write L5 using `opened.sporting_run_id`; HTTP routing envelope fields (`run_id`, `saved_revision.run_id`, `saved_projection.run_id`, `selected.run_id`) project to `local_run_id` with additive `"sporting_run_id"`, leaving `state` and all signed fingerprints untouched. |

### 2.2 Verified Lifecycle Properties

Verified end-to-end in `tests/experiment_gen2/test_gen2_portable_independent_copy_and_resilience.py`:
- Supported across **Full Run**, **Custom Branches**, and **Compact Snapshot** (both standalone `import_standalone_archive(..., mode="independent_copy")` and Managed Admin HTTP/service).
- **Zero hash rewrites:** anchor-free `replay_audit(from_anchor=False)` and `audit_checkpoint` pass on every imported branch using `sporting_run_id`.
- **RNG parity (no implicit reseed):** executing the exact same weekly transition on both Original and Independent Copy via Managed Admin HTTP yields identical `tour_fingerprint` and `cp_fp`.
- **Complete isolation:** advancing Copy further, executing HTTP **Fork**, and executing HTTP **Restore** leave Original's SQLite SHA-256 unchanged (100% byte-identical) and Viewer/Admin responses cleanly isolated.
- **Re-export & fresh re-import:** exporting an Independent Copy via streaming Export Job preserves `run_id == copy_run_id`, `sporting_run_id == orig_run_id`, and `independent_copy_provenance`, and re-imports cleanly into an isolated target.

---

## 3. Complete Gen II Admin UI (P1)

Wired into the native Gen II Admin React application (`web/src/pages/gen2/`), gated on backend capability `portable_archives`:

- **API Client (`web/src/api/gen2ManagedArchives.ts`, `web/src/api/gen2Managed.ts`):**
  - Typed helpers for sync & background-job export/import (`previewManagedExport`, `startManagedExportJob`, `downloadManagedExportJob`, `previewManagedImport`, `startManagedImportPreviewJob`, `startManagedImportConfirmJob`, `getPortableArchiveJob`, `cancelPortableArchiveJob`).
  - `importedProfileFor(profileId)` allows opening `imported-native-v1` and `imported-manual-v1` careers directly from the Gen II catalog.
- **Export Panel (`web/src/pages/gen2/ManagedPortableExport.tsx`):**
  - Scope selector: Full Run, Custom Branches (multi-branch checkbox selection), Compact Snapshot (single branch selector; honestly disabled for manual runs where compact is unsupported).
  - Live preview with exact archive SHA-256, size estimate (`formatArchiveBytes`), branch/revision/blob counts, and explicit omitted branches/areas disclosure.
  - Background job progress bar (`<progress>` + stage label), safe cooperative Cancel button, and browser file download (`.sqg2`).
- **Import Panel (`web/src/pages/gen2/ManagedPortableImport.tsx`):**
  - Local `.sqg2` file picker with validation preview and structured error reporting.
  - Display-name conflict handling (suggested non-conflicting name + editable input).
  - `same_run_id` read-only per-branch comparison table (existing vs archive HEAD revision, root, relation) with explicit choice between **Independent Copy** (default safe option) and **Backup & Replace Existing** (requires explicit confirmation checkbox).
  - Progress bar, cooperative Cancel button, and completion receipt with direct open link, `independent_copy` provenance summary, or verified pre-replace backup ID.
- **Verification:** `ManagedPortableArchives.test.tsx` (3 tests), `ManagedGen2Pages.test.tsx` (11 tests), `ManagedTourCareer.test.tsx` (31 tests) — **45/45 Vitest tests passed**, plus `npm run build` (`checkPortableModuleNames`, `tsc -b`, `vite build`) clean.

---

## 4. Failure Resilience Matrix (P0)

| Failure Mode | Mechanism | Verification |
| --- | --- | --- |
| **Mid-export cancellation** | Cooperative `CancelCheck` checked across blob verification batches & ZIP packaging batches; partial temp files removed cleanly. | `test_cooperative_cancellation_and_concurrent_import_resilience` (source DB SHA-256 unchanged, zero leftover `.tmp` files). |
| **Mid-import cancellation** | Cooperative `CancelCheck` checked during blob staging & runtime verification; staged temp dir cleaned; target registry untouched. | `test_cooperative_cancellation_and_concurrent_import_resilience` (catalog unchanged, zero leftover temp dirs). |
| **Concurrent HTTP imports** | Registry-level lock + unique name/run_id constraints; second conflicting import rejected cleanly (`409 Conflict`). | `test_cooperative_cancellation_and_concurrent_import_resilience` (two parallel uploads -> sorted status `[201, 409]`, catalog coherent). |
| **Disk exhaustion (`RLIMIT_FSIZE`)** | Pre-flight disk headroom check + atomic temp-write + rollback on `ENOSPC`/`EFBIG`. | `test_disk_exhaustion_fails_cleanly_and_preserves_existing_data` (existing target DB preserved bit-for-bit). |
| **Corrupt / hostile archives** | Path traversal (`../`), symlinks, duplicate ZIP members, undeclared extra files, missing blobs, bit-flipped blobs, manifest SHA-256 tamper, unsupported future format version, format/scope mismatch, oversized decompressed bomb guard. | `test_hostile_and_corrupt_archives_fail_closed`, `test_compact_snapshot_...` (all fail closed with structured `PortableArchiveError`). |
| **Unsaved Draft / stale Preview** | Active `l5_drafts` blocks export (`unsaved_changes`); Saved HEAD drift between preview and confirm blocks export (`stale_export_preview`). | `test_unsaved_draft_and_stale_head_block_export`. |
| **Replace existing & crash rollback** | Mandatory verified safety backup written & SHA-256 verified before swap; failed replace leaves existing career untouched. | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback`. |
| **Idempotent confirmation retry** | Persistent `ImportReceiptStore` keyed by `(command_id, archive_digest, mode, target_display_name)` returns exact original receipt on safe replay and rejects mismatched reuse (`409`). | `test_managed_import_conflicts_...` & HTTP API tests. |

---

## 5. Performance, Streaming & Scalability (P1)

### 5.1 Multi-Scale Scaling Benchmark (`S4` vs `S8`)

Measured on real multi-season, multi-branch Gen II careers (`4 branches`: primary + 3 forks, `6 weeks/season`, played matches, seasonal rollovers, sealed rankings/archives):

- **S4:** 4 seasons, 24 players — source SQLite `2,326,528 B` (2.22 MiB), `43` revisions, `539` blobs, `4` branches.
- **S8:** 8 seasons, 32 players — source SQLite `4,558,848 B` (4.35 MiB, **1.96×** S4), `67` revisions, `971` blobs, `4` branches.

| Career & Scope | Archive Size | Ratio vs SQLite | Revs / Blobs | Export | Validate | Import | Cold Open | Export Heap Peak | Import Heap Peak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **S4 — Full Run** | 2,182,315 B | 0.938× | 43 / 537 | 208.0 ms | 1,752.1 ms | 1,755.6 ms | 3,383.9 ms | 10,927 KiB | 15,879 KiB |
| **S4 — Custom (3/4 br)** | 1,122,510 B | 0.482× | 17 / 202 | 119.6 ms | 2,047.5 ms | 2,070.2 ms | 3,332.9 ms | 10,100 KiB | 42,356 KiB |
| **S4 — Compact (1 br)** | 1,781,581 B | 0.766× | 1 / 323 | 164.4 ms | 634.6 ms | 648.7 ms | 3,387.8 ms | 10,788 KiB | 14,268 KiB |
| **S8 — Full Run** | 4,262,847 B | 0.935× | 67 / 969 | 366.0 ms | 2,137.9 ms | 2,114.1 ms | 3,518.6 ms | 10,470 KiB | 20,583 KiB |
| **S8 — Custom (3/4 br)** | 1,214,909 B | 0.266× | 17 / 202 | 178.2 ms | 2,442.7 ms | 2,279.7 ms | 3,368.1 ms | 9,728 KiB | 45,332 KiB |
| **S8 — Compact (1 br)** | 3,458,739 B | 0.759× | 1 / 611 | 269.0 ms | 1,089.7 ms | 916.1 ms | 3,479.7 ms | 10,731 KiB | 18,822 KiB |

### 5.2 Paired Streaming vs Buffered Container Heap Measurement (S8 Full Archive = 4.26 MB)

Direct paired `tracemalloc` comparison isolating the archive container layer (all validation/SHA-256 checks identical):

| Operation (S8, 4,262,847 B) | Disk-Backed Streaming (`Path`) | In-Memory Buffered (`BytesIO` / `bytes`) | Peak Heap Delta |
| --- | ---: | ---: | ---: |
| **ZIP Packaging (`write_archive_stream`)** | **3,078.5 KiB** | 6,857.7 KiB | **-55.1%** (-3,779 KiB) |
| **Open & Manifest Parse (`open_and_parse_manifest`)** | **5,168.3 KiB** | 7,406.8 KiB | **-30.2%** (-2,239 KiB) |

### 5.3 Bottleneck & Scalability Analysis

1. **Container & HTTP I/O scales in bounded RAM (`O(batch_size)`):** HTTP upload (`gen2_managed_archives.py`) streams request chunks directly to a bounded temp file; HTTP download streams `FileResponse`/`StreamingResponse` chunks from disk; ZIP export streams 256-blob batches directly from read-only SQLite to disk without double-compressing already-packed zlib/xz L5 blobs (`ZIP_STORED`). As a result, `Full Run` export peak heap stayed flat (`10.9 MiB` on S4 -> `10.5 MiB` on S8 despite `1.96×` archive size).
2. **Real remaining hotspots (from `cProfile`):**
   - **Export (`366 ms` on S8):** ~41% is mandatory pre-export `verify_source_blobs` -> `inflate_blob` integrity check across all reachable blobs (preserved intentionally so corrupt source stores fail closed before packaging).
   - **Import (`2,114 ms` on S8):** **~71% (`1,509 ms`)** is mandatory `_verify_staged_runtime` -> `L5Runtime.open()` / `_decode()` across all 4 branches (opening every branch head proves genuine bootability before atomic publication).
   - **Cold Open (`3.4–3.5 s`):** Essentially constant across S4 and S8 — dominated by cold Python/Pydantic/FastAPI startup rather than archive size.
   - **Custom Import Heap Peak (`42–45 MiB`):** Driven by L5 runtime loading full state across 3 branches sequentially in `staging._verify_staged_runtime` (all branches verified before commit; `gc.collect()` between branches is a safe future optimization if careers grow to 10+ simultaneous branches).

---

## 6. Executed Verification Summary (Final Head)

| Suite | Result |
| --- | --- |
| `ruff check` (all portable backend, API routers, test support, tests, benchmark tool) | **All checks passed (0 errors)** |
| `pytest` portable full + custom/compact + E2E + `independent_copy`/resilience + HTTP API suites (6 files) | **15 passed, 0 failed** (`496.77s`) |
| `pytest` existing Gen II managed/L5/Fork/Recovery/Viewer/Corruption regression suites (9 files) | **54 passed, 2 skipped, 0 failed** |
| Frontend `vitest` (`ManagedPortableArchives`, `ManagedGen2Pages`, `ManagedTourCareer`) | **45 passed (3 files)** |
| Frontend production build (`checkPortableModuleNames`, `tsc -b`, `vite build`) | **Built cleanly in 12.89s** |

---

## 7. Known Limitations & Product Owner Decisions Needed

Status labels strictly follow Master conventions (`[DECIDED]`, `[PROVISIONAL]`, `[TARGET]`, `[OPEN]`, `[DEFERRED]`):

1. **`[OPEN]` / `[PROVISIONAL]` Product confirmation of `gen2_l5_independent_copy.v1` RNG identity policy:**
   - Implemented candidate preserves immutable `sporting_run_id` (`preserve_sporting_run_id_no_implicit_reseed`) while assigning a new `local_run_id` + authenticated `independent_copy_provenance`. This guarantees 0 rewritten historical hashes, intact anchor-free `replay_audit`, and zero silent RNG divergence.
   - **Owner decision needed:** Confirm this policy as canonical for pre-alpha `independent_copy`, and confirm whether an optional future explicit post-copy reseed mode remains `[DEFERRED]` until after RNG v3 stabilizes.
2. **`[TARGET]` Archived-branch Admin lifecycle command:**
   - The portable archive manifest and branch metadata already carry and preserve branch `status` (`active` / `archived`). A dedicated Gen II Admin UI/API command to archive/unarchive branches is not yet implemented in the Gen II managed runtime.
3. **`[DEFERRED]` Multi-process/external browser E2E test for Export/Import UI:**
   - Frontend panels are verified with Vitest (`ManagedPortableArchives.test.tsx`), and real backend HTTP/streaming/jobs are verified via loopback Uvicorn (`test_gen2_managed_portable_archive_api.py`, `test_gen2_managed_custom_compact_api.py`, `test_gen2_portable_independent_copy_and_resilience.py`). A full Playwright/Chromium UI E2E spec can be added as a follow-up if desired.
4. **Consolidation housekeeping:**
   - Once this consolidated `[Draft · HOLD]` PR is reviewed and accepted, predecessor Draft PRs `#2460`, `#2461`, and `#2464` can be closed as superseded.
