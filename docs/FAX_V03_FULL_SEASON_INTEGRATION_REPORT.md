# Squash Engine — Gen II Native FAX v0.3 Full-Season Integration & Benchmark Report

Branch: `antigravity/fax-full-season-integration`  
Target base: `buuk` (`fa4cd02dc5227768f75b3d12d3501a40ded30a68`)

## 1. Integrated Source Commits (Exact SHAs)

Built on top of the latest native Gen II + FAX v0.3 candidate (**PR #2294**, which already includes Phase 12 Gen II runtime **#2270**, the complete FAX v0.3 76-edition reference contracts **#2272–#2279**, and native Gen II Entry Portfolio **#2280–#2294**), merged cleanly with zero Git conflicts and verified functionally:

| Source | Branch / Scope | Exact Commit SHA |
| --- | --- | --- |
| `buuk` | Repository baseline | `fa4cd02dc5227768f75b3d12d3501a40ded30a68` |
| PR #2294 | `work/gen2-native-portfolio-reviewed-q-wild-cards` (Gen II Phase 12 + FAX v0.3 + Portfolio v7 Q WC) | `b3e1f0e49ec9f6d30bd6f35646afe13a44c11fca` |
| PR #2295 | `antigravity/track-a-calendar-import-2107` (Calendar import compatibility) | `beb7bc67f71580aaa2f7a82bbfef6c8d4c19c603` |
| PR #2296 | `antigravity/track-b-native-diagnostics-2255` (ASan/UBSan, fuzz, Memray/tracemalloc profiler) | `33dc58ac7accd4f05269ee3ef10bd904c38bcb73` |
| PR #2297 | `antigravity/track-c-gen2-l5-resilience` (L5 read-only storage health & fault-injection) | `45f9cb6dcb9b6389c0dbb910eca5fb1a20aee68e` |
| PR #2298 | `antigravity/gen2-l5-resilience-phase2` (L5 rollback-safe guards & resilience tests) | `41c0a68a6253ba99d32ef5a215eacebfe6d7ed25` |
| PR #2300 | `antigravity/match-engine-hot-loop-perf` (`MatchEngine` deterministic hot-loop optimization) | `964cf2ad95df9b941609ffbd8be00501469a6c4d` |
| PR #2301 | `antigravity/claude/gen2-intern-and-canonical-perf` (`StreamShare`, `canonical_records`, C++17 `_g2_canonical`) | `44738cc0df2191c8d136aa09d6565fb597833fba` |
| PR #2302 | `antigravity/claude/sporting-and-ranking-1k-perf` (1,000+ player sporting & Official Ranking) | `2a4e9fe84d393f35d24e83a1445ec09c446710b` |
| PR #2303 | `antigravity/claude/rng-derive-hot-path-perf` (`DeterministicRng.derive` prefix hasher cache) | `76f381bfaf762df3a64096338e3ee0ae66a2e7ed` |
| PR #2304 | `antigravity/claude/gen2-scale-benchmark-harness` (1,040-player synthetic L5 pipeline harness) | `2254db06d52af04ade8db2c9b294fa12ae5cb9db` |

> **Excluded:** PR #2299 (`antigravity/security-hardening-2250`, `7577c49365`) was intentionally omitted per instructions (repeated backend critical shard 4 failure; not required for native FAX simulation).

## 2. Functional Blockers Identified & Implemented

1. **Canonical FAX v0.3 Ordinary Edition Schema (`native_entry_portfolio_edition.v8`)**
   - `ReviewedQualificationWildCardPortfolioEdition` (`v7`) restricted `edition_id` to `^synthetic-` and hard-coded `category = "CONFIGURED_GEN2_QMAIN"`.
   - Added opt-in [`ReviewedFaxV03PortfolioEdition`](../src/beta_engine/experiment_gen2/native_entry_portfolio.py) (`v8`) accepting canonical `FAX-V03-*` IDs and explicit World Tour categories (`BRONZE`, `SILVER`, `GOLD`, `PLATINUM`, `EMERALD`, `DIAMOND`, `WORLD_CHAMPIONSHIP`), registered in [`native_creation.py`](../src/beta_engine/experiment_gen2/native_creation.py) and validated in [`fax_reference_bracket_topology.py`](../src/beta_engine/domain/tournaments/fax_reference_bracket_topology.py). Existing `v1–v7` contracts remain untouched.
2. **Concurrent-Week Commitment Resolution (Provisional Policy for `v8`)**
   - In FAX v0.3, up to 4 concurrent tournaments share play weeks (e.g., SW03: `G01`, `S01`, `B01`, `B02`). Previously, `native_entry_portfolio._check_pair` failed closed with `Unresolved player commitments` when players applied to multiple overlapping editions.
   - Implemented opt-in `v8` prestige-order draw commitment resolution: same-week draws execute in descending `(-champion_points, edition_id)` order, and `_build_field` excludes players already committed to an overlapping drawn edition. This preserves genuine `EntryEngine` multi-application behavior, yields realistic tier stratification, and guarantees zero double-bookings across all 75 ordinary editions.
3. **76th Tournament — FAX v0.3 Finals (`FAX-V03-WTF`) Bridge**
   - Implemented [`native_fax_v03_season.py`](../src/beta_engine/experiment_gen2/native_fax_v03_season.py) binding all 75 confirmed Season 1 ordinary editions, the SW55 Official Ranking, and the SW55 Lifecycle from `L5Runtime` into the canonical `calculate_world_tour_finals_race`, `FaxV03FinalsPlan.select_initial_field` (direct winners of `WC`, `D01`, `D02`, `D03` + top Race), `FaxV03FinalsPlan.prepare_initial_draw` (2×4 BO3 groups + BO5 Semifinals A1–B2 / B1–A2 + BO5 Final), real `MatchEngine` + `DeterministicRng`, and `project_normal_ranking_awards` (350/group win + 0/900/1650/2450 terminal KO).
4. **Full-Season Native Runner & Telemetry Harness**
   - Added [`tools/bench_fax_v03_full_season.py`](../tools/bench_fax_v03_full_season.py) supporting 1,040 players, W=61/offset=37 (Season 0 preseason + complete Season 1 SW01–SW61 + Finals), per-week and per-phase timers, SQLite/WAL sizes, cold reopen, `audit_checkpoint`, and `Restore` verification.

## 3. Real-Season Bottlenecks Found & Targeted Optimizations

Real full-season profiling (1,040 players, 75+1 editions in `L5Runtime` + `L5Store`) uncovered five major bottlenecks not visible in the synthetic 5-week PR #2304 harness:

1. **Duplicate `preview()` → `execute()` computation (`runtime_l2.py`):** Every confirmed command ran `_preview_general` / `_preview_slot` twice. Added a single-use `_preview_cache` keyed on exact `(head_id, draft_version, tour_fingerprint, cp_fp, action, command_json)` (bypassed during replay / Finals execution; consumed once).
2. **`develop_and_recover` inner loop (`calendar_sporting_week.py`):** 59,280 `blake2b` calls + 2,080 `model_copy` calls per transition. Added per-player `blake2b` prefix hasher + pre-encoded attribute names + skip no-op `model_copy` (preserving `_roll` monkeypatch test compatibility).
3. **N×1,040 duplicate self-perception projections (`native_entry_portfolio.py`, `native_auto_entry.py`):** Multi-edition entry weeks re-ran `_projection` and `_countries` for every open edition and hashed `observed` twice. Caching per `(player_id, seed, perception)` and hoisting countries cut preseason entry weeks **2.84×–3.88×** (e.g., S0 W59: **33.11 s → 8.53 s**).
4. **O(N²) confirmed-edition re-verification on every Week Transition (`calendar_native_tour_week.py`):** `_native_confirmed_results` re-verified every previously confirmed edition on every week transition (`t = 7.05 s` at W03 → `19.79 s` at W04 → `27.23 s` at W05; projected >300 s/week by W55). Added bounded thread-safe `_edition_results_cached` keyed on immutable edition/event/clock fingerprints, reducing transition verification to **O(1)**.
5. **Simultaneous Match Slot Parallelism (`calendar_global_slots.py`):** Added opt-in `SQUASH_GEN2_SLOT_WORKERS` (default `1`; Linux `fork` pool when `> 1` and `len(playable) >= 4`) executing independent simultaneous `MatchEngine` matches across CPU cores with 100% bit-for-bit identical `GlobalSlot` outputs.

## 4. Synthetic vs. Real Full-Season Benchmark Results

### 4.1 Synthetic Harness (PR #2304 baseline, `bench_gen2_scale_pipeline.py`)
- 1,040 players, 5 weeks, 8 BO5 matches/week (40 total), no EntryPortfolio / no L5Runtime transitions / no 75-edition draw verification: **75.73 s** (43.85 MiB `tracemalloc` peak).

### 4.2 Real Native Gen II FAX v0.3 Smoke (S0 W01–W61 + S1 W01–W05, 1,040 players, 1 worker)
- **Create (1,040 players, 75 v8 editions):** `10.92 s`
- **Preseason S0 W57–W60 entry weeks (before → after optimizations):**
  - S0 W57: `17.20 s → 6.05 s` (**2.84×**)
  - S0 W58: `25.37 s → 6.96 s` (**3.65×**)
  - S0 W59: `33.11 s → 8.53 s` (**3.88×**)
  - S0 W60: `19.30 s → 6.73 s` (**2.87×**)
- **S1 W03–W05 real match play (8 editions confirmed, 426 BO5 matches, 0 insufficient, 0 collisions):**
  - Total S1 W03–W05 wall: `350.50 s` (`next-slot`: `201.98 s`, `transition` pre-O(1) fix: `54.06 s`, `confirm-result`: `43.93 s`, `resolve-live-entry`: `25.08 s`, `save`: `9.00 s`)
  - Serialization (`_g2_canonical` C++17): `198,984` calls, `2.215 GB` canonical bytes
  - SQLite after `PRAGMA wal_checkpoint(TRUNCATE)`: `142.93 MB` (`wal = 0 B`, `wal_checkpoint_s = 0.019 s`)
  - Cold reopen (`L5Runtime.open(semantic=True)` at rev 115): **`150.67 s`**, Peak RSS **`4,936.46 MB`** (key scaling finding: full-window decode + `verify_live_sources` across 75 editions)
  - `audit_checkpoint`: `9.93 s` (PASSED)

### 4.3 Full 61-Week, 76-Tournament Season Results (S1 W01–W61 + Finals)
- *Pending completion of live full-season run (`task-527`, `SQUASH_GEN2_SLOT_WORKERS=4`, `SQUASH_GEN2_CPP_CANONICAL=on`); will be populated with exact measured numbers upon completion.*

## 5. Provisional / Open Product Decisions (Not Invented)

- **Multi-entry concurrent-week commitment & withdrawal policy:** `v8` uses provisional prestige-order draw commitment (`provisional_prestige_order_draw_commitment.v1`). Final product rules for multi-entry priority, late withdrawals, lucky losers, and sanctions remain an owner decision.
- **Wild Card selection policy:** `v8` uses deterministic ordinal review (`reviewed_initial_wc_field_positions.v1`). Tournament AI WC nominations remain open.
- **Entry prestige calibration:** Uses provisional relative champion-point prestige (`provisional_champion_points_relative_prestige`).
- **Finals group seed placement & tie-break fallback:** Uses standard serpentine placement `((1,1,1), (2,2,1), (3,1,2), (4,2,2))` and explicit recorded Race-rank fallback if an unresolved multi-way group tie occurs.
- **Finals native L5 ledger persistence (`calendar_tournament_edition.v3`):** Currently `execute_fax_v03_finals_from_runtime` executes the full canonical Race + Selection + 2×4 BO3 Groups + BO5 KO + Hybrid Points against real Season 1 L5 state; persisting `FAX-V03-WTF` as a first-class `calendar_tournament_edition.v3` inside `L5Runtime` with SW56 Official Ranking write-back is the next vertical slice.
- **External release compliance:** Per `docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md`, no proprietary FAX career data or SQLite checkpoints are published to public artifacts.
