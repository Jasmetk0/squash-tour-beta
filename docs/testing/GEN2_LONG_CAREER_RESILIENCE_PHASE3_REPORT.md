# Gen II Long-Career Resilience — Phase III Report (Draft / HOLD)

**Date:** 2026-12-27  
**Branch:** `antigravity/gen2-long-career-resilience-phase3` (consolidated over `origin/buuk` `c0adda32`, PR `#2471` `e58230ca`, and PR `#2473` `52dd182f`)  
**Related Issues / PRs:** `#2454`, `#2456`, `#2471`, `#2473`, `#2467` / `#2474` (ATP), `#2469` (horizon extension)

---

## 1. Product Owner Approved Sporting Decisions Implemented

All five Product Owner sporting decisions approved for Phase III are now implemented in production code, verified over real Gen II L5 HTTP/SQLite runs, and kept strictly non-breaking for historical contracts:

1. **Underfilled Draws After Main WC / Q-WC Promotion (`[DECIDED]`):**
   - `native_initial_wild_cards.py` introduces typed `InsufficientDrawApplicantsError(ValueError)` raised solely when valid WC/Q-WC nominations cannot fill the complete initial Draw due to applicant shortage after Main WC promotions (e.g. `dm + Q <= T < dm + mw + Q`, respecting each package's existing BYE policy).
   - `native_entry_portfolio.py` (`_resolve_draw_entrants`) evaluates true draw feasibility after Main WC and Q-WC resolution for both primary draws and simultaneous-draw overlap checks, recording authenticated `outcome="insufficient_applications"` and removing the unplayable edition from `state.editions` instead of stalling with HTTP 409.
   - Invalid/duplicate/foreign/unavailable WC configuration errors and historical `v1` tail-reserve rejections remain fail-closed (`ValueError` / HTTP 409).

2. **Cancelled Ordinary Tournaments vs Finals & Season Transition (`[DECIDED]`):**
   - `native_finals_admission.py` (`_is_verified_cancelled_draw_receipt`, `_verified_cancelled_editions`, `_terminal_outcomes`, `_archive_batch`) allows Finals admission and Season Transition when one or more eligible source editions ended in `insufficient_applications`, **provided** an authenticated, explicitly confirmed Saved Draw receipt proves `outcome == "insufficient_applications"` for that exact portfolio fingerprint, edition, and draw week, AND the edition has zero active/historical played authorities and zero published ranking contributions.
   - Missing, unconfirmed, wrong-owner, or tampered cancellation receipts still fail closed (`ValueError` / `G2IntegrityError`).
   - `NativeFinalsAdmission` records `cancelled_source_event_ids` and `cancelled_direct_entry_event_ids` with `exclude_if=lambda value: not value`, keeping every non-cancelled historical Finals admission hash 100% byte-identical.

3. **Cancelled Direct-Entry Finals Championship -> Race Reallocation (`[DECIDED]`):**
   - `select_world_tour_finals_participants` (`participant_selection.py`) accepts optional `cancelled_direct_entry_event_ids: tuple[str, ...] = ()` (strictly disjoint from `direct_entry_winners`, union equal to `configuration.direct_entry_event_ids`).
   - Any vacated direct-entry berth automatically passes to the next eligible player in the frozen Race (including the boundary where all ordinary source editions in a season were cancelled).

4. **Post-Draw RWC Q-BYE on Exhausted Backfill (`[DECIDED]`):**
   - `TournamentPostDrawWildCardRepairAuthority` introduces `tournament_post_draw_wild_card_repair.v4` strictly for Q-resident RWC promotions when below-cut reserves are exhausted (`qualification_backfill_player_id=None`, `qualification_backfill_ordinal=None`). Historical `v1`/`v2`/`v3` schemas remain 100% unchanged whenever backfill exists.
   - `draw_input_authority.py` and `draw_revision_authority.py` support Q-BYE across all three Qualification process phases:
     - `full_redraw`: shrinks Q field by 1 and redraws with canonical highest-idealized-slot BYE and recalculated Q seed count;
     - `seed_cascade`: cascades Q seeds via `_repair_bracket_family` and places BYE cleanly;
     - `draw_frozen`: places `entrant_kind="bye"` directly into the exact vacated physical Q slot with `qualification_repair_action="frozen_rwc_q_bye"` (Master §15.4, no redraw of frozen draw).
   - Verified Master §15.4 ranking-point invariant: advancing via Q-BYE and losing the first real Q match does not unlock higher-round ranking points.

5. **Opt-In Dynamic Reserves (`reviewed_initial_wc_field_positions.v2`) (`[DECIDED / OPT-IN]`):**
   - Consolidated from `#2471` for both Main and Qualification lanes with draw-time frozen `ReviewedInitialWildCardReserveEvidence`.
   - Historical `reviewed_initial_wc_field_positions.v1` stays 100% unchanged and remains the current default (default flip intentionally withheld pending separate Product Owner approval).

---

## 2. Integration & Compatibility

### 2.1 Resolution of `tournament_draw_input_authority.v14` Collision with ATP `#2467` / `#2474`
- ATP Earth (`#2467` / `#2474`) owns `TEMPLATE_DRAW = "tournament_draw_input_authority.v14"`.
- Our Q-WC post-draw repair Draw Input schema has been renamed across all domain, infrastructure, and test modules to the provably non-colliding identifier:
  - **`tournament_draw_input_authority.q_wc_repair.v1`** (`Q_WC_REPAIR_DRAW_INPUT_SCHEMA`).
- Zero references to `tournament_draw_input_authority.v14` remain in this branch; `v1..v13` contracts are untouched.

### 2.2 Real Native Gen II L5 Calendar-Tour Runner Post-Draw Repair Integration
- New modular integration modules `src/beta_engine/experiment_gen2/native_post_draw_repair.py` and `src/beta_engine/experiment_gen2/native_post_draw_repair_verify.py` wired into `PortfolioEntryService` and `verify_draw` (`native_entry_portfolio.py`), `FaxReferencePlayerDraw` (`fax_reference_player_draw.py`), `NativeCanonicalDrawBinding` (`native_canonical_knockout.py`), `native_cross_week.py`, and `native_canonical_ranked_awards.py`:
  - Exposed through real `/calendar-tour/{preview,execute,save}` HTTP endpoints (`schema_version="native_entry_portfolio_post_draw_repair.v1"`, `stage="post-draw-withdrawal"`).
  - Derives real replacement cutoffs (`TournamentPlayerReplacementCutoffAuthority`), draw-start evidence (`TournamentDrawStartEvidence`), and post-Q Lucky Loser order (`TournamentLuckyLoserOrderAuthority`) directly from accepted L5 `GlobalSlot` match records — zero mocks or duplicated sporting rules.
  - Supports external RWC, Q-resident RWC (with backfill and with Q-BYE `v4`), RWC exhaustion -> WC slot release -> pre-Q promotion (backfill or Q-BYE), post-Q atomic Lucky Loser (`lucky_loser_vacancy` + `lucky_loser_fill`), external reserve, and late Main BYE (`frozen_source_bye`), including multiple sequential withdrawals within the same process window and classic brackets carrying initial Main BYEs (`capacity.bye_slots`).
  - Preserves earlier played Q `GlobalSlot` compatibility across post-Q Main repairs (`_compatible_slot_authority` requires strict revision-prefix lineage and identical Q brackets).
  - Full cryptographic chain verification (`verify_repaired_draw`) runs on cold reopen, Restore, Fork, Replay from root, and L5 `audit`.

---

## 3. Proactive Long-Career Stall Audit (Remaining Non-Approved Boundaries)

Proactive review of remaining stall paths outside the approved Phase III rule set:

1. **Finals Population Below Capacity (`< 8` Eligible Active Professionals):**
   - `select_world_tour_finals_participants` fails closed if fewer than `participant_capacity` (8) eligible active professionals exist at Finals cutoff. Cancelling or shrinking World Tour Finals is not an approved sporting rule and stays fail-closed pending any future PO decision.
2. **FAX Multi-Season 49/50-Season Indexing Bounds:**
   - Tracked in `#2469` (horizon extension) and untouched here per coordination guardrails.
3. **Reference FAX Default Still `v1` Static 32 Reserves:**
   - By PO instruction, default mode remains `v1`; reference FAX careers will only gain bounded dynamic reserves once the PO explicitly approves flipping FAX v0.3 to `v2`.

---

## 4. Future Population Growth Policy — Diagnostic Research (NOT Implemented)

> **Status:** `[DECIDED DIRECTION / CALIBRATION DEFERRED]` — Product Owner requires FAX to exhibit mild long-term growth of the active professional population even at a constant Squash Level. Exact growth percentages, demographic model, and calibration are explicitly deferred to the upcoming player-generation, attributes, development, and retirement testing phase. **No population-model code was changed in Phase III and no new long 20–25-season simulations were run.**

### 4.1 Observed Population Trajectory & Decline Causes (Existing Evidence from `#2454`)
- Both long-run reference FAX careers (`Career A` run `51681204020/159756816937` and `Career B` run `51681204020/159756816768`, seeded with `PLAYERS=1040` in `tools/measure_gen2_integration.py:41`) completed 18 full seasons and stopped in **Season 19 Week 46** (`ordinal=1204`, `FAX-V03-S19XWC`, Main 128 + Q192).
- **W47 Peak Overlap Demand:** `FAX-V03` schedules `P06` (88 committed entrants) overlapping `WC` (296 entrants = 96 DM + 8 Main WC + 192 Q) in Week 47 -> **384 distinct committed entrants** (`416` required under `v1` static 32 reserves).
- **Structural Drivers of Net Roster Decline:**
  1. **Cohort Age & Mandatory Retirement Wave:** Initial 1,040-player rosters age uniformly toward `automatic_retirement_age=46` (`native_creation.py:87`, `calendar_lifecycle.py:232`), creating sustained mid-to-late career retirements across seasons 10–20.
  2. **Intake vs Turn-Pro Conversion Lag:** Although `IntakeVolumePolicy` defines `base_annual_intake_target=200` and `season_growth_rate=0.015` (`intake_volume_policy.py:14-15`), actual active professional inflow under `turn_pro.v87` depends on the 15-year-old cohort birth volume, multi-year development delay before Turn Pro, rare non-pro career endings, and annual retirements. When annual retirements exceed effective Turn Pro inflow for several seasons, active tour population drifts downward from ~1,040 toward ~400–450 by S19, pushing the non-`P06` applicant pool for `WC` into the `192..223` reserve-shortfall cliff (and eventually threatening the `288..295` Main WC promotion cliff).
  3. **Constant Squash Level Assumption:** Under current uncalibrated defaults, keeping country Squash Level constant does not guarantee positive net active-pro growth over 25–50 seasons.

### 4.2 Diagnostic Gaps in `tools/measure_gen2_long_career.py`
Inspection of [`tools/measure_gen2_long_career.py`](file:///home/antigravity/Jasmetk0/squash-tour-beta/tools/measure_gen2_long_career.py#L170-L198) reveals concrete observability blind spots that should be addressed when the population calibration phase begins:
- `finish()` records only infrastructure metrics (`wall_s`, `cpu_s`, `phases`, `tree_peak_mib`, `db_bytes`, `tables`) — **zero per-season demographic counters** (active professionals, pre-Turn-Pro prospects, annual 15yo births, new Turn Pro conversions, retirements, age distribution).
- No per-season sporting availability telemetry: count of `insufficient_applications` editions, minimum adjusted Q/reserve pool at peak overlap weeks (especially W47 `P06 + WC`), or reserve-shortfall counts under `v2`.
- Failure logging in `play_child` omits structured context (`edition_id`, `command_id`, frozen applicant count before/after WC promotion), forcing post-mortem reconstruction from SQLite dumps.

---

## 5. Verification Summary & Guardrails Preserved

- **All Phase III Test Suites:** domain Q-BYE across all 3 Q phases + Master §15.4 points, `v13 -> q_wc_repair.v1` compatibility & HTTP E2E, `v2` reserve boundaries/lifecycle/E2E, underfilled post-Main-WC cliff E2E, cancelled ordinary/direct-entry/all-cancelled Finals + Season Transition E2E, tampered cancellation fail-closed checks, and native Gen II L5 post-draw repair E2E (RWC Q-BYE, WC-release pre-Q Q-BYE, post-Q atomic Lucky Loser, late Main BYE, multi-withdrawal in one window, Fork, Restore, cold reopen, Replay/audit, closed-cutoff and stale-head guards).
- **Guardrails Preserved:** No changes to RNG v3, ATP Earth (`#2467`/`#2474`), Portable Careers (`#2465`), Master split (`#2466`), `#2472`, or future population growth implementation; `v1` default unchanged; no manual expensive GitHub Actions or long 20–25-season runs; no merges.
