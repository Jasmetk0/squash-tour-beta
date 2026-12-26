# Generation II Portable Careers — Implementation, Acceptance & Benchmark Report (2026-12-25)

**Repository:** `Jasmetk0/squash-tour-beta`  
**Base integration branch:** `buuk` (`c0adda32e6f395b9d2a374657316fba438ca16db`)  
**Authority:** Master §24, §31.41, `AGENTS.md`, `PROJECT_CONSTITUTION_TECHNICAL_PLAN.md`

---

## 1. Architecture Separation: Legacy Stock Archives vs Native Gen II L5

Before implementing native Gen II portable archives, we audited the legacy archive code (`run_branch_archive_service.py`, `run_branch_archive_bundle.py`, and prior PRs `#2055`, `#2312`, `#2355`, `#2356`):

| Layer | Legacy Stock (`run_branch_archive_service.py`) | Native Gen II Managed L5 (`experiment_gen2/portable_archive.py`) |
|---|---|---|
| Storage model | Legacy `RunState` / `Branch` SQLAlchemy JSON tables | Native L5 content-addressed SQLite store (`l5_blobs`, `l5_revisions`, `l5_branches`, `l5_drafts`, `l5_meta`, `l5_index`) |
| Historical proofs | JSON snapshot serialization | Authenticated Merkle root DAG, `native_creation` origin proof, `GlobalCompetitionCheckpoint`, `replay_audit(from_anchor=False)` |
| Archive container | Legacy JSON bundle (`squash_engine_run_archive.v1`) | Deterministic ZIP (`ZIP_STORED` on already-compressed L5 blobs, `ZIP_DEFLATED` on JSON metadata) with strict versioned formats (`gen2_l5_*`) |
| Runtime independence | Requires stock service tables | Zero dependency on source SQLite, installation paths, cache files, or live source Packages |

Legacy archive code was left untouched; native Gen II L5 received its own clean, versioned implementation without duplicating stock adapters or falsely claiming cross-layer compatibility.

---

## 2. Versioned Contracts Delivered (PR Stack)

All deliverables are split into three logically separate **Draft PRs marked `[Draft · HOLD]`** (plus the independent `#2456` Part 0 refinement):

1. **PR A — Full Archive (`#2460`, `antigravity/gen2-portable-full-archive`):**
   - Format: `gen2_l5_full_archive.v1` (`scope="full_run"`).
   - Exports all active and archived branches (`l5_branches`), full reachable `l5_revisions` DAG, checkpoints, players, rankings, tournaments, draws, full rally-by-rally match logs, closed season pages, effective rules/calendar/policies, Package provenance, and RNG contracts (`bootstrap_seed` / `simulation_seed`), plus `l5_meta` (`revision_offset`) and `EMPTY_SCHEMA` (`ManualRosterState` including `manual_standalone.match_refs`).
   - Excludes dirty `l5_drafts` (hard reject on export), local verified-head caches, and unreferenced orphan blobs.
   - Managed Admin HTTP API (`/admin/gen2/archives/capabilities`, `/export/preview`, `/export/execute`, `/import/validate`, `/import/execute`), Managed Registry integration (`managed_registry.py`, `managed_profiles.py`), and CLI commands (`export-archive`, `validate-archive`, `import-archive`).
   - Safety mechanisms: two-phase preview + `expected_branch_heads` & `expected_archive_digest` confirmation; `same_run_id` conflict handling with read-only per-branch diff and verified pre-replace safety backup (`gen2_safety_backup.v1` under `<root>/backups/<backup_id>/`); idempotent duplicate import detection (`idempotency_key`); atomic staging + `fsync` + rollback; disk headroom check + real OS `RLIMIT_FSIZE` fail-closed handling.

2. **PR B — Custom Export & Continuable Compact Snapshot (`#2461`, `antigravity/gen2-portable-custom-compact`):**
   - **Custom Export (`gen2_l5_custom_archive.v1`, `scope="custom_branches"`):**
     - Validates branch selection (rejects empty/duplicate/unknown selections).
     - Computes exact transitive ancestor branch dependencies and pins non-selected dependency branches to their highest required fork-point ancestor revision — excluding unselected sibling branches and unselected future parent work while preserving shared ancestry and full `replay_audit` integrity.
   - **Continuable Compact Snapshot (`gen2_l5_compact_snapshot.v1`, `scope="compact_snapshot"`):**
     - Introduces versioned root kind `COMPACT_SNAPSHOT_BASE = "g2_l5_compact_snapshot_base"` in `l5store.py` (with explicit provenance `gen2_l5_compact_snapshot_origin.v1`) and validates it across `native_creation.py`, `managed_profiles.py`, `gen2_managed_fork.py`, and `runtime_l5.py` (including post-compact Managed Fork on compacted fork branches).
     - Prunes prior Saved revisions and all other branches while preserving the full current Saved state (all sealed closed-season pages, rankings, players, played match evidence, rules, Package provenance, RNG contracts) so the imported career continues with exact sporting parity.
     - Honestly rejects `EMPTY_SCHEMA` (`compact_snapshot_unsupported_schema`) rather than claiming unsupported combinations work.

3. **PR C — Multi-Season E2E Acceptance, Safe Optimizations & Paired Benchmarks (this branch `antigravity/gen2-portable-acceptance-benchmarks`):**
   - Disposable benchmark & hotspot profiler (`tools/bench_gen2_portable_archive.py`).
   - Full 8-step multi-season, multi-branch E2E acceptance test (`tests/experiment_gen2/test_gen2_portable_e2e_acceptance.py`).
   - Two zero-weakening performance optimizations in `src/beta_engine/experiment_gen2/portable_archive.py`.

---

## 3. Security, Conflict & Integrity Verification Matrix

All negative and integrity controls are exercised against real Gen II L5 stores and Managed Admin HTTP endpoints:

| Control | Expected Behavior | Verified By |
|---|---|---|
| Export with uncommitted Draft (`l5_drafts`) | Hard fail (`dirty_draft`) without writing file | `test_export_rejects_dirty_draft_and_stale_head_between_preview_and_confirm` |
| Saved HEAD change between Preview and Confirm | Hard fail (`stale_preview`) before write | `test_export_rejects_dirty_draft_and_stale_head_between_preview_and_confirm` |
| Corrupt ZIP / truncated file / invalid manifest / unsupported version / ZipSlip path traversal | Hard fail (`corrupt_archive`, `invalid_manifest`, `unsupported_archive_version`, `unsafe_archive_path`) | `test_hostile_corrupt_incomplete_and_future_version_archives_rejected` (10 hostile cases) |
| Tampered blob bytes / header / missing dependency / orphan blob / orphan revision / compact tampering | Hard fail (`hash_mismatch`, `missing_dependency`, `orphan_content`, `corrupt_archive`) | `test_hostile_corrupt_incomplete_and_future_version_archives_rejected`, `test_compact_snapshot_of_primary_and_fork_drops_history_and_continues_with_exact_parity` |
| Display name conflict / `same_run_id` conflict | Explicit conflict code + read-only per-branch diff; no silent overwrite | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback` |
| `same_run_id` `replace_existing` | Verified pre-replace safety backup (`gen2_safety_backup.v1`) created & integrity-checked before atomic swap | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback` |
| Interrupted import / fault during swap | Atomic rollback; existing career SQLite & registry bytes untouched | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback` |
| Repeated import request (`idempotency_key`) | Idempotent return without duplicating career or re-mutating state | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback` |
| Disk full during export or import | Pre-flight headroom guard + real OS `RLIMIT_FSIZE` fail-closed (`storage_full`), zero partial target corruption | `test_disk_full_during_export_and_import_fails_closed_without_corrupting_target` |
| `same_run_id` `independent_copy` | Honest fail (`independent_copy_remapping_unsupported`); no forged cryptographic IDs | `test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback` |
| Compact Snapshot on `EMPTY_SCHEMA` | Honest fail (`compact_snapshot_unsupported_schema`) | `test_compact_snapshot_honestly_rejects_manual_empty_schema` |

---

## 4. End-to-End 8-Step Acceptance Evidence

Executed via `tests/experiment_gen2/test_gen2_portable_e2e_acceptance.py` on a real synthetic multi-season, 4-branch Gen II career (2 completed closed seasons entering Season 3, played 8-player ranked cup with 7 rally-by-rally matches, official rankings, nested forks `primary -> fork-alt-a -> fork-alt-a2` and `fork-alt-b`, and a Restore checkpoint):

1. Simulated & explicitly Saved across multiple seasons and branches.
2. Exported Full Archive, Custom Archive (`fork-alt-a2`), and Compact Snapshot (`primary`).
3. Destroyed the entire source installation directory (`shutil.rmtree(src_dir)`).
4. Validated (`validate_archive_file == preview`) and imported each archive into its own empty installation.
5. Cold-reopened each imported target in a fresh OS subprocess (`subprocess.run([sys.executable, ...])`).
6. Passed independent `inspect_l5_storage(integrity="full", verify_blobs=True)` (0 corrupt, 0 missing, 0 orphans), `audit_checkpoint`, and anchor-free `replay_audit(..., from_anchor=False)` on every restored branch.
7. Continued simulation (`transition`) and Saved inside the fresh OS subprocess, then passed post-save anchor-free `replay_audit`.
8. Verified parity against independent uninterrupted reference copies:
   - **Full Archive (`primary`):** 100% bit-for-bit parity on `before_season_index` (`2`), `before_sealed_transitions > 0`, `before_sealed_rankings > 0`, `before_tour_fp`, `before_cp_fp`, `cp_audit_events`, post-continuation `saved_root`, `after_tour_fp`, `after_cp_fp`, `after_ranking_rows`, and `after_players`.
   - **Custom Archive (`fork-alt-a2`):** 100% bit-for-bit parity on `before_season_index` (`1`), sealed window bases, `before_tour_fp`, `before_cp_fp`, post-continuation `saved_root`, `after_tour_fp`, `after_cp_fp`, `after_ranking_rows`, and `after_players`.
   - **Compact Snapshot (`primary`):** Verified `COMPACT_SNAPSHOT_BASE` root, `dropped_revision_count >= 10`, exact pre-continuation `before_tour_fp`, `before_cp_fp`, `cp_audit_events`, sealed closed-season window bases, AND exact post-continuation sporting parity (`after_week`, `after_ranking_rows`, `after_players`) — with receipts honestly referencing the new `compact-base-...` revision ID.

---

## 5. Paired Performance Benchmarks & Safe Optimizations

### Workload
Generated deterministically via `PYTHONPATH=src:. python3 -m tools.bench_gen2_portable_archive --seasons 4 --weeks 6 --population 24`:
- **Source L5 SQLite:** `2,326,528 B` (2.22 MiB), **4 completed closed seasons**, **4 branches** (`primary`, `fork-alt-a`, `fork-alt-a2`, `fork-alt-b`), **43 Saved revisions**, **539 blobs** (2 unreferenced source blobs excluded cleanly on Full export → 537 archived blobs), 8-player ranked cup (7 full rally-by-rally matches), nested forks, and Restore checkpoint.
- Clean wall-clock timings are measured separately from `tracemalloc` heap peaks and `cProfile` hotspot captures; cold reopen runs in a fresh child OS subprocess measured with `tools.gen2_benchmark_memory.peak_rss_kib`.

### Safe Optimizations Applied (Zero Weakened Checks)
1. **Export (`_collect_reachable_blobs` + `_verify_source_blobs`):** Structural JSON blobs already decompressed and SHA-256 authenticated by `L5Store.get_json` during reachability traversal are tracked in `authenticated_digests`; `_verify_source_blobs` batch-loads remaining leaf blobs in chunks of 256 (`SELECT digest, body FROM l5_blobs WHERE digest IN (...)`) and runs `inflate_blob` on 100% of unverified leaf blobs. Cuts `inflate_blob` calls on Full export from **537 → 238 (-55.7%)** while still authenticating 100% of archived blobs.
2. **Import (`_verify_and_stage_l5`):** Eliminates redundant duplicate packed SHA-256 hashing (`entry.size`/`entry.sha256` already verified by `read_verified`) and avoids a second full-DB blob re-inflation pass inside `inspect_l5_storage(..., verify_blobs=False)` because 100% of blobs are inflated & SHA-256 verified during exclusive staging and exact 1-to-1 DAG reachability (`set(_collect_reachable_blobs(store, rev_headers)[0]) == set(blobs_by_digest)`) is proven explicitly before `L5Runtime.open(semantic=True)` + `audit_checkpoint`. Full SQLite `PRAGMA integrity_check`, schema/DAG verification, missing-ref checks, orphan-blob/orphan-revision checks, and closed page/segment checks remain 100% active.

### Archive Sizes & Bit-for-Bit Determinism (BEFORE == AFTER)

| Scope | Format | Archive Size | vs Source SQLite | Imported SQLite | Branches | Revisions | Blobs | SHA-256 Prefix (BEFORE == AFTER) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Full Archive | `gen2_l5_full_archive.v1` | 2,182,315 B (2.08 MiB) | `0.938×` | 2,342,912 B | 4 | 43 | 537 | `4eb01bec9452325f...` (exact match) |
| Custom Export (`fork-alt-a2`) | `gen2_l5_custom_archive.v1` | 1,122,510 B (1.07 MiB) | `0.482×` | 1,220,608 B | 3 | 17 | 202 | `3d7c1fefe979ccfb...` (exact match) |
| Compact Snapshot (`primary`) | `gen2_l5_compact_snapshot.v1` | 1,781,581 B (1.70 MiB) | `0.766×` | 1,851,392 B | 1 | 1 | 323 | `b37d986af2d54648...` (exact match) |

### Paired Wall-Clock, Memory & Temp Disk Comparison (BEFORE → AFTER)

| Scope | Metric | BEFORE | AFTER | Delta |
|---|---|---:|---:|---:|
| **Full Archive** | `preview_ms` | 198.40 ms | 203.88 ms | +2.8% (noise) |
| | `export_ms` | 230.46 ms | **208.38 ms** | **-9.6%** |
| | `validate_ms` | 1,782.29 ms | **1,607.02 ms** | **-9.8%** |
| | `import_ms` | 1,844.39 ms | **1,734.05 ms** | **-6.0%** |
| | `cold_open_ms` (child process) | 3,225.21 ms | 4,227.32 ms | VM startup variance (unmodified path) |
| | `export_heap_peak` (`tracemalloc`) | 9,524.4 KiB | 10,939.4 KiB | +1,415 KiB (256-blob read batch) |
| | `import_heap_peak` (`tracemalloc`) | 17,238.2 KiB | **16,988.9 KiB** | -1.4% |
| | `child_cold_open_peak_rss` | 210,188 KiB | 210,816 KiB | +0.3% |
| | Temp disk (export / import) | 2.08 MiB / 2.23 MiB | 2.08 MiB / 2.23 MiB | 0.0% |
| **Custom Export** (`fork-alt-a2`) | `preview_ms` | 99.93 ms | 105.13 ms | +5.2% (noise) |
| | `export_ms` | 157.77 ms | **123.84 ms** | **-21.5%** |
| | `validate_ms` | 2,229.71 ms | **2,080.46 ms** | **-6.7%** |
| | `import_ms` | 2,225.01 ms | **2,164.61 ms** | **-2.7%** |
| | `cold_open_ms` (child process) | 3,359.30 ms | 3,387.48 ms | +0.8% |
| | `export_heap_peak` / `import_heap_peak` | 9,452 / 44,847 KiB | 10,101 / 44,958 KiB | +6.9% / +0.2% |
| | Temp disk (export / import) | 1.07 MiB / 1.16 MiB | 1.07 MiB / 1.16 MiB | 0.0% |
| **Compact Snapshot** (`primary`) | `preview_ms` | 156.98 ms | **142.27 ms** | **-9.4%** |
| | `export_ms` | 165.37 ms | **156.94 ms** | **-5.1%** |
| | `validate_ms` | 652.91 ms | **633.39 ms** | **-3.0%** |
| | `import_ms` | 690.24 ms | **602.49 ms** | **-12.7%** |
| | `cold_open_ms` (child process) | 3,286.25 ms | 3,305.67 ms | +0.6% |
| | `export_heap_peak` / `import_heap_peak` | 9,479 / 14,477 KiB | 10,788 / 14,562 KiB | +13.8% / +0.6% |
| | Temp disk (export / import) | 1.70 MiB / 1.77 MiB | 1.70 MiB / 1.77 MiB | 0.0% |

### Hotspot Analysis (`cProfile` on Full Archive)
- **Export:** `_collect_full_snapshot` dropped `157.84 ms → 133.56 ms` (-15.4%) with `inflate_blob` calls reduced `537 → 238` (`89.84 ms → 75.63 ms`). Remaining cost is evenly split between leaf blob verification (`79.06 ms`) and deterministic ZIP serialization (`_write_archive_stream`: `97.44 ms`).
- **Import:** Total profiled `_verify_and_stage_l5` dropped `2,108.93 ms → 1,942.66 ms` (-7.9%); the non-`L5Runtime.open` staging/audit portion dropped **`777.01 ms → 634.20 ms` (-18.4%)**.
- **Dominant remaining import cost:** `L5Runtime.open(..., semantic=True)` across every imported branch (`1,308.46 ms` = **67.4%** of Full import, and ~`2,164 ms` / `44.9 MiB` heap on Custom import where pinned intermediate ancestor branch heads replay deltas from their checkpoint). Keeping this semantic check on import is an intentional security/integrity requirement and was not weakened.

---

## 6. Executed Verification Runs on Final PR C Head

- `python3 -m pytest tests/experiment_gen2/test_gen2_portable_e2e_acceptance.py -v --durations=0` → **1 passed** (79.37s)
- `python3 -m pytest tests/experiment_gen2/test_gen2_portable_full_archive.py tests/experiment_gen2/test_gen2_portable_custom_and_compact.py tests/api/test_gen2_managed_portable_archive_api.py tests/api/test_gen2_managed_custom_compact_api.py -v --durations=0` → **11 passed** (zero regressions after optimizations)
- `ruff check src/beta_engine/experiment_gen2/portable_archive.py tools/bench_gen2_portable_archive.py tests/experiment_gen2/test_gen2_portable_e2e_acceptance.py` → **All checks passed!**

---

## 7. Remaining Boundaries, Open Decisions & Recommended Integration Order

Status labels follow Master conventions and must not be collapsed:

1. **`same_run_id` `independent_copy` remapping (`[OPEN]` / `[DEFERRED]` — Master §24.2):**
   - Native Gen II L5 cryptographically binds `run_id` into `native_creation` (`_identities`), revision headers, `GlobalTourState`, `GlobalCompetitionCheckpoint`, and `run_package_state`. Remapping to a fresh `run_id` requires a dedicated versioned remapping contract (new origin-remapped root or explicit `source_run_id` provenance binding) so historical hashes are never silently forged. Currently honestly rejected (`independent_copy_remapping_unsupported`), while `replace_existing` with read-only diff + verified pre-replace safety backup is fully supported.
2. **Archived branch Admin lifecycle in Gen II (`[TARGET]` / separate Admin command):**
   - `portable_archive.py` manifest & reader preserve and carry `status` (`"active"` / `"archived"`) per branch. Gen II Managed Admin currently creates only active branches; adding an Admin archive/unarchive branch lifecycle command is separate scope.
3. **Web Frontend UI wiring (`[TARGET]`):**
   - Backend HTTP endpoints (`/admin/gen2/archives/*`) and `capabilities` discovery are complete and tested over real loopback HTTP; React UI buttons/modals in `web/src` are separate frontend work.
4. **Local `SQUASH_GEN2_VERIFIED_HEADS` caches:**
   - Intentionally excluded from all portable archives; cold import always executes full semantic & storage verification from scratch.

### Recommended Integration Order
1. **`#2456`** (independent — Issue `#2454` FAX S19 W46 WC reserve boundary tests & report; no production sporting rule change).
2. **`#2460` (PR A)** — Native Gen II Full Archive (`gen2_l5_full_archive.v1`), Managed Admin HTTP API, CLI, security & conflict/backup/rollback/disk-full suite.
3. **`#2461` (PR B)** — Custom Export (`gen2_l5_custom_archive.v1`) & Continuable Compact Snapshot (`gen2_l5_compact_snapshot.v1` + `COMPACT_SNAPSHOT_BASE`).
4. **PR C** (this branch) — Multi-season 8-step E2E acceptance, safe zero-weakening export/import optimizations, disposable benchmark tool & paired benchmark report.
