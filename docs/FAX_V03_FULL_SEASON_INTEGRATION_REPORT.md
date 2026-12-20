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
6. **K-27 Chronological Prefix-Closing (`native_entry_portfolio.py`):** For `v8`, `stage == "schedule"` orders planned editions chronologically by `(spec.week.ordinal, spec.edition_id)` and `stage == "draw"` replaces `adopted` in-place in `state.editions`. Previously, alphabetical ordering + appending prevented K-27 from closing confirmed editions (`n_ed = 0`), leaving all 75 editions and all `cp.events` permanently open. Enabling K-27 prefix-closing dropped S1 W06 `transition` from **26.64 s → 2.82 s (9.45× faster, O(1))**.
7. **K-27 Cross-Week Overlap Guard (`runtime_l5.py`, `7452f06`):** Real-season execution at S1 W10 uncovered a production K-27 bug when two multi-week editions overlap (`FAX-V03-P01` in W8–W9 confirmed before W10 while `FAX-V03-G03` in W9–W10 kept W9 open): `_close_events` closed W8 while keeping W9's `P01` Main slots open, causing `completed_tournaments` to raise `ValueError: Main cannot start before the complete Qualification`. Fixed `_close_events` with a fixed-point pull-back over all `GlobalSlot.authorities` in `events[start:]` so no edition is ever split across closed/open `cp.events` (max window bounded at 11 weeks across the full 61-week FAX calendar; regression test added in `tests/experiment_gen2/test_gen2_native_fax_v03_season.py`).
8. **Active-Edition Scoping via `GlobalCompetitionCheckpoint.tournaments_for` (`calendar_global_slots.py`, `calendar_global_slot_service.py`, `calendar_tour_service.py`, `831b83b`):** Live `cProfile` of `execute(next-slot)` during the 10-week W8–W18 overlap chain showed `successor.tournaments` re-validating all ~20 editions in `cp.events` on every single slot (`4.83 s` out of `10.65 s` single-threaded, >70% with 4 workers) and on every `confirm-result`. Added `tournaments_for(edition_ids)` and scoped `apply_global_slot`, `confirm-result`, and `tour_view` to active editions only — slashing S1 W17 (10-week open window) from **~165–200 s → 60.53 s (~3× faster)** and `confirm-result` from **~9.2 s → ~4.4 s**.

## 4. Synthetic vs. Real Full-Season Benchmark Results

### 4.1 Synthetic Harness (PR #2304 baseline, `bench_gen2_scale_pipeline.py`)
- 1,040 players, 5 weeks, 8 BO5 matches/week (40 total), no EntryPortfolio / no L5Runtime transitions / no 75-edition draw verification: **75.73 s** (43.85 MiB `tracemalloc` peak).
- **Important distinction:** The synthetic harness does not exercise `EntryEngine` across 75 concurrent editions, K-27 segment closing across multi-week overlaps, `GlobalSlot` feeder validation, `confirm-result`, or cold SQLite reopen/restore. Real full-season bottlenecks (#1–#8 above) only manifested under the full 76-tournament workload.

### 4.2 Preseason & Smoke Comparison (S0 W01–W61 + S1 W01–W05, 1,040 players)
- **Create (1,040 players, 75 v8 editions):** `10.92 s`
- **Preseason S0 W57–W60 entry weeks (before → after optimizations):**
  - S0 W57: `17.20 s → 6.05 s` (**2.84×**)
  - S0 W58: `25.37 s → 6.96 s` (**3.65×**)
  - S0 W59: `33.11 s → 8.53 s` (**3.88×**)
  - S0 W60: `19.30 s → 6.73 s` (**2.87×**)
- **S1 W06 `transition` (before → after K-27 prefix-closing):** `26.64 s → 2.82 s` (**9.45×**)
- **S1 W17 active week under 10-week overlap chain (before → after `tournaments_for`):** `~165–200 s → 60.53 s` (**~3×**)

### 4.3 Complete 61-Week, 76-Tournament Native Gen II FAX v0.3 Season (Verified End-to-End)

Executed end-to-end on `fax_v03_k27_clean.sqlite` (`SQUASH_GEN2_SLOT_WORKERS=4`, `SQUASH_GEN2_CPP_CANONICAL=on`, `PYTHONHASHSEED=0`, `players=1040`, `seed=2030001`, `W=61 / offset=37`, native Gen II without Gen I migration, resumed in multi-week legs against the same persistent L5 SQLite database):

| Metric | Verified Result |
| --- | --- |
| Players (native `official_fax_world`) | **1,040** |
| Calendar | **61 weeks** (`S0 W01–W61` preseason + `S1 W01–W61`, `W=61 / SW1=YW37`) |
| Ordinary Q/Main Editions Confirmed | **75 / 75** (`tour.editions: closed=75, open=0`), **0 insufficient fields**, **0 double-bookings** |
| Ordinary Matches Played (BO5, rally-by-rally) | **5,243 / 5,243** (`closed_played=5243`, exact match to FAX v0.3 topology) |
| 76th Tournament — FAX Finals (`FAX-V03-WTF`, SW55) | **Completed in 23.50 s** (Best-15 Race + 4 direct winners `WC/D01/D02/D03` + 12 BO3 group + 3 BO5 KO = **15 matches**, 0 tie-break overrides; Champion `P-2030-BOG-0055` 3,150 pts, Finalist `P-2030-GER-0565` 2,700 pts) |
| **Total Season Tournaments / Matches** | **76 / 76 tournaments**, **5,258 / 5,258 matches** |
| Typical Active Week Wall Time (post-`tournaments_for`) | **50–125 s/week** (pause weeks W23–W25: **8.8–10.2 s**, post-season W56–W60: **3.0–3.3 s**) |
| Final Revision & State (`S1 W61`) | `rev-000623`, root `d8b788fa2107fe98...`, final ranking fp `75acd9b44a5df052...` (`625` total revisions incl. restore, `4,604` blobs) |
| SQLite DB Size (after WAL checkpoint) | **823.73 MB** (`WAL: 4.58 MB → 0 B` in **1.5 ms**) |
| Cold Reopen (`L5Runtime.open` at `rev-000623`) | **80.50 s** (peak RSS **2,448.87 MB**; peak RSS across 11-week overlap leg `rev-000518`: **9,170.53 MB**) |
| Full Integrity `audit_checkpoint` (61 weeks + closed segments) | **57.81 s** (**PASSED**, 0 integrity errors) |
| Full `Restore` Round-Trip (`rev-000623` → `rev-000617` → `rev-restore-000624`) | **171.75 s** (**PASSED**, exact root `823564387a7f1f7e...`) |

### 4.4 CI Verification Status (Draft PR #2305)
- All **13 / 13 Backend critical shards (0–12, including shard 4)** PASSED (zero test failures).
- All Gen II native/integration/cross-platform jobs (`integration`, `Focused native and deterministic contracts`, `verify` Linux/ARM64/Windows, `Four real Editions`, `Two genuine simultaneous Editions`, `Two real knockout Editions`, `All 80 original FAX source Editions`) PASSED.
- Non-blocking pre-existing/external checks observed on PR #2305: `Backend PR critical` aggregator flagged one pre-existing unplanned skip (`test_calendar_import_gap.py::...full_unresolved`), `Chromium / export-compact-browser` hit an unrelated 5 s Playwright UI timeout (API export tests passed), plus `CodeScene` / `SonarCloud` / `Same-SHA Windows baseline`.

## 5. Provisional / Open Product Decisions (Not Invented)

- **Multi-entry concurrent-week commitment & withdrawal policy:** `v8` uses provisional prestige-order draw commitment (`provisional_prestige_order_draw_commitment.v1`). Final product rules for multi-entry priority, late withdrawals, lucky losers, and sanctions remain an owner decision.
- **Wild Card selection policy:** `v8` uses deterministic ordinal review (`reviewed_initial_wc_field_positions.v1`). Tournament AI WC nominations remain open.
- **Entry prestige calibration:** Uses provisional relative champion-point prestige (`provisional_champion_points_relative_prestige`).
- **Finals group seed placement & tie-break fallback:** Uses standard serpentine placement `((1,1,1), (2,2,1), (3,1,2), (4,2,2))` and explicit recorded Race-rank fallback if an unresolved multi-way group tie occurs.
- **Finals native L5 ledger persistence (`calendar_tournament_edition.v3`):** Currently `execute_fax_v03_finals_from_runtime` executes the full canonical Race + Selection + 2×4 BO3 Groups + BO5 KO + Hybrid Points (`preview_normal_point_components`) against real Season 1 L5 state; persisting `FAX-V03-WTF` as a first-class `calendar_tournament_edition.v3` inside `L5Runtime` with SW56 Official Ranking write-back is the next vertical slice.
- **External release compliance:** Per `docs/PRODUCT_RELEASE_COMPLIANCE_GATE.md`, no proprietary FAX career data or SQLite checkpoints are published to public artifacts.
