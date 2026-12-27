# Gen II Long-Career Resilience Phase II — Technical Audit & Contract Compatibility Report

> **Status:** `Draft · HOLD` — Separates verified contract compatibility fixes (implemented on this branch) from audited sporting/scalability proposals requiring Product Owner approval (reproduced only, not self-approved or enabled by default).
>
> **Related items:** PR `#2471` (`e58230ca`, v2 WC reserve authority), Issue `#2454`, PR `#2456`, Issue `#2469` (horizon extension proposal — referenced for coordination, not implemented here).

---

## 1. PR `#2471` Final Closure (`e58230cadc415890d3933dd73429f54d79fd4e76`)

- Resolved both remaining test/helper CodeScene findings without suppressing rules or lowering thresholds:
  - `tests/support/wc_reserve_authority_support.py`: grouped career setup arguments into `NativeCareerConfig` (`create_native_career` reduced to `<= 4` arguments).
  - `tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_lifecycle.py`: split the multi-scenario lifecycle test into three focused functions (`test_v2_pre_q_withdrawal_rwc_then_q_promotion_on_exhaustion`, `test_v2_post_q_lucky_loser_and_bye_fallback_on_exhaustion`, `test_v2_post_draw_rwc_repair_v13_and_zero_backfill_audit_boundaries`).
- Confirmed via explicit regression tests (`test_v1_historical_parsing_validation_and_fingerprints_unchanged` and `test_v1_historical_successful_career_replay_and_audit_unchanged`) that introducing opt-in `reviewed_initial_wc_field_positions.v2` leaves historical `v1` parsing, validation, fingerprints, Replay, and Audit byte-for-byte unchanged.
- **GitHub CI on `e58230ca`:** **25/25 active checks PASSED** (0 failed, 0 pending), including `CodeScene Code Health Review (buuk)`, `SonarCloud Code Analysis`, `CodeQL` (4/4), `Fast CI Final`, `Backend PR critical`, all 6 `Backend critical shards`, all 3 `verify` jobs, Chromium E2E, and both Windows checks.

---

## 2. Implemented Contract Compatibility Fix — `tournament_draw_input_authority.v13` Post-Draw Repair (`v14`)

### 2.1 Root Cause Audit

Prior to this branch, any tournament draw committed with Qualification Wild Cards (`tournament_draw_input_authority.v13`) failed closed on **every** post-draw withdrawal repair path, even when all approved sporting semantics (Main RWC, Q-resident RWC promotion, pre-Q promotion, post-Q Lucky Loser fill, external reserve fallback, and BYE fallback) were already decided:

1. **Schema whitelist rejection across all 5 repair builders:**
   - `TournamentDrawInputAuthorityBuilder` rejected `v13` in `build_post_draw_wild_card_repair`, `build_source_bound_pre_q_promotion`, `build_lucky_loser_vacancy`, `build_lucky_loser_fill`, and `build_frozen_ordinary_fallback`.
   - `TournamentPostDrawWildCardRepairAuthorityBuilder` rejected `v13` and only read `released_wild_card_slot_ordinals` from `v9`.
   - `TournamentDrawRevisionAuthorityBuilder` only accepted `v9` for released WC slot ordinals during Lucky Loser vacancy and ordinary fallback repairs.
2. **Displaced below-cut backfill pool bug on Q-WC draws:**
   - On a `v13` draw, `QualificationWildCardAuthority` promotes Q-WC nominees from below the initial qualification cut into Q and displaces the lowest-ranked ordinary Q entrants into **`qualification_wild_card_authority.below_cut_player_ids`**.
   - Reading `base_wild_card_authority.adjusted_below_qualification_cut_player_ids` on a `v13` draw skipped those displaced higher-ranked ordinary players, violating approved sporting priority and falsely hitting zero-backfill failure earlier than warranted.
3. **Missing SQLite persistence and Save/Restore coverage for Q-WC authority:**
   - No persisted `TournamentQualificationWildCardAuthorityModel` table or `TournamentQualificationWildCardAuthorityStore` existed to replay `v13`/`v14` draw inputs, replacement sources, or draw revisions across cold reopen and `Restore`.

### 2.2 Versioned Solution (`tournament_draw_input_authority.v14`)

Preserving `v1..v13` 100% immutable:

- **Domain (`draw_input_authority.py`, `draw_authority.py`, `post_draw_wild_card_repair.py`, `draw_revision_authority.py`):**
  - Introduced `tournament_draw_input_authority.v14` strictly for post-draw repaired Q-WC draws (fails closed if constructed without post-draw repair lineage or without Q-WC authority linkage).
  - Carried `qualification_wild_card_authority_fingerprint`, `qualification_wild_card_slot_count`, and active `qualification_wild_card_player_ids` through all 5 post-draw repair builders (automatically removing a Q-WC player from `qualification_wild_card_player_ids` if promoted out of Q into Main).
  - Updated `TournamentPostDrawWildCardRepairAuthorityBuilder` to require a fingerprint-matched `QualificationWildCardAuthority` on `v13`/`v14` (and forbid it on `v3..v9`), using `qualification_wild_card_authority.below_cut_player_ids` as the authoritative Q-RWC backfill pool and honoring `released_wild_card_slot_ordinals` on both `v9` and `v14`.
  - Allowed `v14` under `idealized_seed_tiers.v2` in `TournamentDrawAuthorityBuilder` and in `TournamentDrawRevisionAuthorityBuilder` WC-release checks.
- **Persistence, HTTP, & Save/Restore (`models.py`, `tournament_qualification_wild_card_authority.py`, `tournament_draw_input_authority.py`, `tournament_replacement_source_authority.py`, `tournament_draw_revision.py`, `saved_revision_restore_coverage.py`, `simulation_slot_state.py`, `repositories.py`):**
  - Added `TournamentQualificationWildCardAuthorityModel` (`tournament_qualification_wild_card_authorities`) and `TournamentQualificationWildCardAuthorityStore` with full source-verification replay on read.
  - Wired `TournamentReplacementSourceAuthorityStore` to draw `external_reserves` from `q_wc.below_cut_player_ids` on Q-WC draws while keeping non-Q-WC draws unchanged.
  - Wired `TournamentDrawInputAuthorityStore` and `TournamentDrawRevisionStore` to verify and pass `QualificationWildCardAuthority` on `v13`/`v14` (omitting the key from request fingerprints when absent so all historical non-Q-WC fingerprints remain byte-for-byte identical).
  - Wired `TournamentQualificationWildCardAuthorityModel` into `saved_revision_restore_coverage.py`, `simulation_slot_state.py`, and `repositories.py` with `include_qualification_wild_card_authorities=bool(...)`, guaranteeing atomic Save, Cold Reopen, Replay, and Restore without mutating any existing non-Q-WC saved snapshot hashes.

### 2.3 Real Verification Coverage

- Domain tests (`tests/domain/test_v13_draw_repair_compatibility.py`): external RWC, Q-resident RWC across Q phases using displaced `q_wc.below_cut_player_ids`, Q-WC holder promotion, zero-backfill fail-closed guard on RWC, v14 missing-lineage/missing-Q-WC guards, and non-Q-WC `v3 -> v4` immutability.
- Real HTTP/SQLite E2E tests (`tests/api/test_v13_draw_repair_http_e2e.py`):
  1. `v13` commit & generate -> Save -> external RWC + idempotent retry + stale 409 -> Q-resident RWC with displaced backfill (`P13`) -> Save -> cold OS reopen -> Replay -> real HTTP Restore to pre-withdrawal revision -> second cold reopen.
  2. Reserve exhaustion -> WC slot release -> pre-Q promotion with displaced backfill -> below-cut exhaustion -> second pre-Q promotion with clean Q BYE -> cold reopen -> Replay.
  3. Post-Q completed Qualification -> RWC exhaustion -> atomic Lucky Loser vacancy + LL fill on `v14` -> LL exhaustion -> external reserve from `q_wc.below_cut_player_ids` -> full exhaustion -> Main BYE fallback -> Replay.

---

## 3. Underfilled Tournaments & Finals Audit (Reproduced Only — Product Owner Decision Required)

No production sporting rules were altered. All failure modes below are reproduced against the real Gen II L5 HTTP/SQLite engine in `tests/api/test_gen2_underfilled_tournaments_finals_audit.py`.

### 3.1 Defect A — `_complete(spec, field)` vs Main WC Promotion Cliff

- **Code location:** `src/beta_engine/experiment_gen2/native_entry_portfolio.py:1256-1258` (`_complete`) and `1054-1057`.
- **Root cause:** `_complete(spec, field)` checks only `len(field.direct_main_player_ids) == field.capacity.direct_main_slots and len(field.qualification_player_ids) == spec.shape.qualification_entrants` (total `dm + Q`), ignoring that reviewed Main WC allocation may promote up to `mw` nominees out of Qualification into Main, requiring up to `mw` below-cut players to refill Q (`dm + mw + Q` total applicants).
- **Affected applicant window:** `dm + Q <= T < dm + mw + Q` (e.g. `288..295` on FAX WC `dm=96, mw=8, Q=192`; `34..35` on FAX Bronze/Q16 `dm=18, mw=2, Q=16`).
- **Observed failure:** `_complete` returns `True`, bypassing `insufficient_applications`; `TournamentWildCardAuthorityBuilder.build` shrinks `len(adjusted_qualification_player_ids)` to `T - dm - mw < Q`, and `initial_wild_cards(...)` raises `ValueError("Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred")` -> **HTTP 409 permanent stall** on draw week (while `T = dm + Q - 1` cleanly records `insufficient_applications`).

### 3.2 Defect B — `insufficient_applications` Permanently Deadlocks Finals Admission & Season Transition

- **Code locations:**
  - `src/beta_engine/experiment_gen2/native_entry_portfolio.py:1054-1056` (writes `outcome="insufficient_applications"`, removes edition from `state.editions`, writes no `completed_editions` entry).
  - `src/beta_engine/experiment_gen2/native_entry_portfolio.py:1425,1462` (`_chronological_authorities` explicitly accepts `outcome="insufficient_applications"` as a valid terminal cancelled edition).
  - `src/beta_engine/experiment_gen2/native_finals_admission.py:87-98, 251-255` (`_terminal_receipts` requires **every** edition in `eligible_sources(pilot, spec=spec)` to appear in `completed_editions`).
  - `src/beta_engine/experiment_gen2/native_entry_portfolio.py:1530-1535` (`finals_admission_blocker` blocks `transition` until `finals-admission` and `finals-draw` succeed).
- **Observed failure (reproduced over real HTTP/SQLite):**
  - If **any single** Finals-eligible ordinary tournament ends in `insufficient_applications`, W10/W55 `finals-admission` fails closed with HTTP 409 (`Missing Finals source completions: [...]`).
  - `transition` past the cutoff week is permanently blocked (`native_finals_admission_required`), preventing **Season Transition** into `S+1 W1` forever — even though the career ledger remains valid and auditable.
- **Additional sporting edge case (Defect C):** When the cancelled edition is listed in `spec.direct_entry_event_ids` (e.g. a World Championship / Diamond direct-entry Finals source), `native_finals_admission.py:276-284` (`championship_reference` / `checked_champions`) also requires a confirmed champion for every direct-entry event.

### 3.3 Recommended Versioned Options for Product Owner Decision (`HOLD`)

| Decision Area | Option A (Recommended Baseline) | Option B | Option C |
| :--- | :--- | :--- | :--- |
| **A. `_complete` vs Main WC promotion (`dm+Q <= T < dm+mw+Q`)** | **Versioned `entry_completeness.v2`**: evaluate completeness against effective post-promotion draw requirement (`dm + mw_promoted_from_Q + Q`, or exact `initial_wild_cards` feasibility dry-run) so unfillable draws resolve cleanly to `insufficient_applications` instead of HTTP 409 stall. | Allow reduced Qualification draw with BYEs when `dm + Q <= T < dm + mw + Q` (requires new Q-BYE initial draw sporting rule). | Keep HTTP 409 hard stop and require manual Admin WC override before draw. |
| **B. Non-direct-entry `insufficient_applications` vs Finals Admission** | **Versioned `native_finals_admission.v2`**: authenticate `outcome="insufficient_applications"` receipts via history proofs (matching `_chronological_authorities`) and exclude verified cancelled ordinary sources from required `completed_editions` so Finals & Season Transition proceed normally with 0 points from cancelled events. | Require minimum completed-source quorum (e.g. `>= K` events or `>= X%`) before admitting Finals, otherwise cancel Finals. | Hard-stop career for explicit Admin intervention. |
| **C. Cancelled `direct_entry_event_ids` Championship** | **Option C1 (Reallocate to Race):** verified cancelled direct-entry championship releases its automatic berth to the next highest Race qualifier (maintaining full 8-player Finals). | **Option C2 (Cancel Finals):** if a mandatory direct-entry championship was not played, record an authenticated `finals_cancelled` receipt so Season Transition into `S+1 W1` is unblocked. | **Option C3 (Admin Hold):** block Finals admission pending explicit Admin decision. |

---

## 4. Long-Term Scalability Audit — Fixed 50-Season Limits & Alignment with `#2469`

All boundaries below are reproduced deterministically in `tests/experiment_gen2/test_gen2_season_scalability_audit.py` without implementing `#2469` or modifying production limits.

### 4.1 Complete Layer-by-Layer Limit Inventory (`35+` Call Sites)

| Layer | Exact Locations | Hardcoded Limit | Concrete Impact |
| :--- | :--- | :--- | :--- |
| **Core Ranking & Finals Domain** | `domain/rankings/official.py:47,286`; `domain/finals/{race,race_configuration,participant_selection,race_replacement}.py` | `season_index / target_season_index: le=49` | `RankingWeek(season_index=50, week=1)` and all Finals v1 Race/Selection models reject season `50+`. |
| **Core Tournament Domain** | `domain/tournaments/{entry_field.py:177, draw_input_authority.py:248, format_authority.py:38,99,149}`; `configured_qmain.py:209`; `native_canonical_knockout.py:224` | `le=49` / `season_index >= 50` | Blocks configured Q/Main publication, canonical knockout awards, and Finals-linked formats at season `50+`. |
| **Gen II FAX Packages & Runtime** | `experiment_gen2/native_fax_v03_season.py:138,356`; `native_entry_portfolio.py:331,363`; `native_finals_admission.py:248` | `1 <= season_index < 50`; `min(clock.season_count, 50)`; regex `^FAX-V03-[A-Z0-9]{2,16}$` | **Even the Master-referenced 50-playable-season FAX career (`season_index=0` preseason + seasons `1..50`) fails at `season_index=50`!** At `season_index >= 100`, `S{idx}X{suffix}` overflows `{2,16}` for 12-char template suffixes (current FAX v0.3 suffixes are shorter, but the 12-char invariant in `_native_edition_id:143` breaks). |
| **SQLite Schema CHECK Constraints** | `infrastructure/db/models.py:61,76,80,97,113` | `season_index < 50`, `week_ordinal < 3050`, `effective_ordinal < 3050` (`50 * 61`) | Any SQLite write at `season_index >= 50` or `week_ordinal >= 3050` triggers `IntegrityError` (`ck_season_closing_ranking_season`, `ck_official_candidate_week`, etc.). |
| **Legacy DB Stores & Guards** | `infrastructure/db/{tournament_ranking_snapshot_authority.py:109, full_simulation_execution_guard.py:218,223, tournament_group_rules_policy.py:93,113, tournament_format_authority.py:121}`; `application/run_calendar_read_authority.py:169,201` | `season_count != 50` / `le=49` / `< 3050` | Legacy full-sim guard rejects any horizon other than 50 (`season_count=51` rejected). |
| **Application Read Models & API Routers** | `application/{run_saved_tour_read_model, viewer_official_ranking_read_model, viewer_finals_race_read_model, run_home_activity_read_model, saved_player_match_history, country_saved_match_records, country_match_record_highlights, run_saved_tour_match_schedule, finals_race_replacement, canonical_tournament_preparation, pre_alpha_fax_current_week_ranking_snapshots, player_test_lab_service, hybrid_tournament_closure}.py`; `api/routers/{admin_ranking_candidates, admin_tournament_formats, prospects, admin_run_home, admin_country_match_records}.py` | `le=49` / `< 50 * 61` | FastAPI validation (`422`) and read models reject season `50+` queries even if L5 storage allowed them. |

### 4.2 Coordination with Horizon Extension Proposal `#2469`

Issue `#2469` proposes extending a Run's `season_count` across all Branches via an immutable calendar epoch chain without copying historical L5 logs. Any horizon extension crossing `season_index >= 50` (including extending a 25-season pre-alpha FAX career to 50 playable seasons + preseason = `season_count=51`) immediately collides with all layers above.

**Safe Versioned Remediation Blueprint (post-`#2469` approval, not implemented here):**
1. **Calendar-bound `season_index` (`v2` schemas):** introduce versioned `RankingWeekV2` / `WorldTourFinalsRaceV2` / `NativeFinalsAdmissionV2` validated against the Run's authoritative `RunCalendar` (`0 <= season_index < calendar.season_count`, `1 <= week <= calendar.weeks_per_year`) rather than constant `49` / `3050`. Keep `v1` models and hashes byte-for-byte unchanged for historical seasons `0..49`.
2. **Versioned Edition ID grammar (`fax_v03_season_index_edition_id.v2`):** widen edition ID regex (e.g. `^FAX-V03-S[0-9]{2,4}X[A-Z0-9]{2,12}$` or unpadded `S{season_index}X` for `>= 100`) strictly opt-in for `season_index >= 50` (or new packages), keeping `v1` IDs (`S01X..S49X`) immutable.
3. **Database migration:** replace static `< 50` / `< 3050` SQLite `CHECK` constraints with non-negative checks (`>= 0`) enforced dynamically against the Run's persisted `RunCalendar` in the application/repository write guard (preserving read compatibility with older SQLite files).
4. **API & Read Models:** derive upper `season_index` / `week_ordinal` bounds from the Run's persisted calendar instead of static FastAPI `le=49` query/path validators.

---

## 5. Remaining Risks & HOLD Gates

1. **Product Owner approvals pending (NOT merged or flipped):**
   - PR `#2471`: approve `reviewed_initial_wc_field_positions.v2` (`HOLD`).
   - This PR: approve `tournament_draw_input_authority.v14` compatibility fix + triage Section 3 PO options (A/B/C) + coordinate Section 4 blueprint with `#2469`.
2. **Post-draw RWC zero-backfill boundary on `v14`:** preserving the already-decided rule (`TournamentPostDrawWildCardRepairAuthorityBuilder` fails closed if a Q-resident RWC promotion has 0 below-cut players; whereas ordinary pre-Q promotion places a Q BYE). Whether Q-RWC promotion should also support Q BYE on zero below-cut remains an explicit Product Owner decision.
3. **Native L5 portfolio post-draw withdrawals:** this PR restores full `v13 -> v14` draw-repair compatibility across the canonical domain/SQLite/HTTP draw-authority stack (`admin_tournament_draw_authority.py` + Save/Restore/Replay). Wiring post-draw withdrawals inside the Gen II native L5 calendar-tour runner itself remains separate future scope.
