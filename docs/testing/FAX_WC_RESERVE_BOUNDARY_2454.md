# FAX S19 W46 World Championship Q192 Reserve Boundary — Diagnostic Report (#2454)

**Status:** Draft / HOLD — reproduction, regression tests, and versioned proposal only. No production code (`src/`), sporting rules, ATP data, RNG, calendar, CI, or feature flags were modified. No 20- or 25-season simulation was run.

- **Base branch / SHA:** `buuk` @ `c0adda32e6f395b9d2a374657316fba438ca16db`
- **Working branch:** `antigravity/fax-2454-wc-reserves`
- **Issue:** `#2454` (Gen II FAX S19 W46 – World Championship Q192 requires 32 extra WC reserves even after filling the field)
- **Added files (exact allowed scope):**
  - `tests/api/test_gen2_fax_wc_reserve_boundary.py`
  - `tests/support/fax_wc_reserve_boundary.py`
  - `docs/testing/FAX_WC_RESERVE_BOUNDARY_2454.md`

---

## 1. Independent verification of FAX v0.3 W46 WC geometry and Main WC shift

Verified directly against `src/beta_engine/experiment_gen2/fax_reference_season_v03.json` (fingerprint-checked via `load_fax_v03_design()`), `build_fax_v03_ordinary_portfolio_document()`, `_read_edition_document()`, `build_configured_qmain_topology()`, and `TournamentWildCardAuthorityBuilder`:

- **W46 exclusivity & S19 reconstruction:**
  - Out of 75 ordinary FAX v0.3 editions, `FAX-V03-WC` is the **only** edition drawn at W46 (`entry_weeks.draw == 46`).
  - Independent counts match issue #2454 exactly: 68 draws before W46; W45 draws are `FAX-V03-P06` and `FAX-V03-S17`; 66 editions ending by day 315 total 4,448 matches; `19 * 61 + 45 = 1204`; season-qualified S19 identity is `FAX-V03-S19XWC`.
- **WC draw geometry:**
  - **Main Draw (128):** `96` direct slots + `8` Main WC slots + `24` qualifier spots (`0` BYEs, `32` seeds).
  - **Qualification Draw (192):** `188` direct Q slots + `4` Q WC slots (`24` binary sections × `8` entrants).
  - **Default `reserve_depth = 32` (`reviewed_initial_wc_field_positions.v1`):**
    - Main WC: `nominees = (97..104)` (8), `reserve_order = (105..136)` (32).
    - Q WC: `nominees = (189..192)` (4), `reserve_order = (193..224)` (32).
- **8-player Main WC promotion shift:**
  - Before Main WC resolution, `TournamentEntryFieldResolver.build_initial` assigns `96` direct Main players, up to `192` Q players, and the remainder to `below_qualification_cut_player_ids`.
  - `initial_wild_cards()` promotes positions `97..104` (the top 8 players in `field.qualification_player_ids`) into `active_wild_card_player_ids` and backfills Q from `below_qualification_cut_player_ids`.
  - Consequently, the pool passed to `initial_qualification_wild_cards()` has exact length:
    $$Q_{\text{adj}} = T - 96 - 8 = T - 104$$
    where $T$ is the count of eligible frozen applicants. All table rows below count sizes **after** Main WC assignment.
- **Evidence boundary (overnight logs vs synthetic fixtures):**
  - The overnight Career A/B logs prove only that the post-Main-WC adjusted Q + below-cut pool lay in **`192..223`** (Main WC succeeded with a full 192-player adjusted Q, then `initial_qualification_wild_cards` failed at `materialize` line 90). The synthetic pool lengths `191, 192, 193, 223, 224, 225` tested here reproduce the exact code boundaries and are **not** claimed to be the unknown exact pool size in Career A/B.

---

## 2. Expectations vs observations (real production resolvers)

### 2.1 Parametrized FAX WC Q192 boundary (`reserve_depth = 32`, counted after Main WC)

| Post-Main-WC $Q_{\text{adj}}$ | Total eligible $T$ | Main (direct + WC) | Q direct (`188`) | Q WC nominees (`4`) | Q WC reserves available / required (`32`) | `_complete` | Expected outcome | Observed outcome & first failing layer |
|---:|---:|---:|---:|---:|---:|:---:|---|---|
| **191** | 295 | 96 + 8 | 188 | 3 of 4 | 0 / 32 (32 missing) | PASS (`96 + 192`) | Fail before Q WC (adjusted Q < 192) | **FAIL** at `initial_wild_cards` (`native_initial_wild_cards.py:163`): `Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred` (8 Main WCs promoted, adjusted Q shrunk to 191; Q WC never reached) |
| **192** | 296 | 96 + 8 | 188 | **4 of 4** (full Q192) | **0 / 32** (32 missing) | PASS | Main WC PASS; Q WC FAIL on missing reserves | **FAIL** at `initial_qualification_wild_cards` → `materialize` (`native_initial_wild_cards.py:90`): `Reviewed WC field position is outside the actual frozen field` |
| **193** | 297 | 96 + 8 | 188 | **4 of 4** (full Q192) | **1 / 32** (31 missing) | PASS | Main WC PASS; Q WC FAIL on missing reserves | **FAIL** at `initial_qualification_wild_cards` → `materialize` (`native_initial_wild_cards.py:90`): `Reviewed WC field position is outside the actual frozen field` |
| **223** | 327 | 96 + 8 | 188 | **4 of 4** (full Q192) | **31 / 32** (1 missing) | PASS | Main WC PASS; Q WC FAIL on 1 missing reserve | **FAIL** at `initial_qualification_wild_cards` → `materialize` (`native_initial_wild_cards.py:90`): `Reviewed WC field position is outside the actual frozen field` |
| **224** | 328 | 96 + 8 | 188 | **4 of 4** | **32 / 32** (exact) | PASS | PASS; exact order & uniqueness | **PASS** — exact `direct_qualification = pool[:188]`, `active_wc = pool[188:192]`, `reserves = pool[192:224]`, `below_cut = pool[192:224]`; disjointness, `verify_sources`, and full Q192/Main128 draw binding pass |
| **225** | 329 | 96 + 8 | 188 | **4 of 4** | **32 / 32** (+1 extra below cut) | PASS | PASS; exact order, uniqueness, 225th preserved | **PASS** — exact 32 reserves (`pool[192:224]`), `below_cut` retains all 33 players (`pool[192:225]`) with no hidden mutation or reordering; full Q192/Main128 draw binding pass |

### 2.2 Negative controls, input-authored shorter reserves, and real Gen II SQLite persistence

| Scenario | Scope / geometry | Expected | Observed |
|---|---|---|---|
| Duplicate player at sufficient length (`225`) | FAX Q192 (`materialize`, `TournamentEntryField`, `build_qualification_wild_cards`, `ReviewedInitialQualificationWildCards`) | Fail closed at every layer | **PASS (all rejected)** — `materialize` rejects duplicate in 225-element pool; `TournamentEntryField`, domain builder, and reviewed model each reject duplicate identities |
| Invalid position / ordering inputs | FAX Q192 (`ReviewedInitialWildCardFieldPositions` & resolvers) | Fail closed | **PASS (all rejected)** — duplicate ordinals (in nominees, in reserves, or overlapping), `0`, `-1`, `True`, empty nominees, `>128` reserves, unavailable outside selected, out-of-bounds `226` on 225 pool, unfilled direct-Q nominees without reserves, and Main WC `explicitly_unavailable` all rejected |
| Input-authored shorter `reserve_order` in v1 (`reserve_depth = 0, 1, 31`) | FAX Q192 via `build_fax_v03_ordinary_portfolio_document(..., reserve_depth=k)` and explicit-ID `reserve_order=()` | Accepted when authored in input and `len(pool) >= 192 + k`; still fails closed at `192 + k - 1` (never auto-clipped) | **PASS** — `k=0` passes at `192` (fails at `191` in Main WC); `k=1` passes at `193` (fails closed at `192`); `k=31` passes at `223` (fails closed at `222`). Confirms v1 already supports a static shorter reserve list authored in the package input, but never clips a frozen list |
| Real Gen II HTTP/SQLite — rejected draw (`q_reserve_order = 17..80` on 64-player Run) | **Smaller analogous Q16 (`24/16/4`, 2 Main WCs, 4 Q WCs)** — explicitly distinct from Q192 | HTTP 409 on `/preview` and `/execute` from the same `materialize` guard; Saved HEAD/root, Working Draft, `l5_revisions`, and all `l5_blobs` digests & contents unchanged across cold OS reopen and anchor-free `audit` | **PASS** — both `/preview` and direct `/execute` return HTTP 409 with exact `Reviewed WC field position is outside the actual frozen field`; live view, lineage, SQLite (`l5_branches`, `l5_revisions` + header hashes, empty `l5_drafts`, and all `l5_blobs` `(digest, sha256(body))` pairs), cold OS reopen, and separate-process `audit` are all byte-identical to pre-attempt state |
| Real Gen II HTTP/SQLite — successful analogous draw (`q_reserve_order = 17..20` on 64-player Run) | **Smaller analogous Q16 (`24/16/4`, 2 Main WCs, 4 Q WCs)** | Draw succeeds (`outcome == "drawn"`), Save persists, cold OS reopen & `audit` match exact WC bindings | **PASS** — 2 Main WCs + 12 direct Q + 4 Q WCs + 4 Q reserves drawn, Saved, cold-reopened with identical `head_root` and `canonical_binding.draw_input` (`qualification_wild_card_player_ids` and fingerprints), and verified via anchor-free `audit` |

**Coverage boundary note for SQLite/HTTP check:** The real SQLite/HTTP test uses the smaller analogous Q16 (`24/16/4`, 64 players) geometry to stay fast and deterministic while traversing the exact same `L5Runtime` → FastAPI `/preview` & `/execute` → `native_entry_portfolio` → `initial_wild_cards` → `initial_qualification_wild_cards` → `ReviewedInitialWildCardFieldPositions.materialize` code path. It does **not** claim a 19-season or full 1,000-player FAX endurance pass.

---

## 3. Commands and measured timings

Executed locally on `buuk` base `c0adda32e6f395b9d2a374657316fba438ca16db` (branch `antigravity/fax-2454-wc-reserves`), Python 3.12.16, pytest 9.2.0:

```bash
python3 -m pytest tests/api/test_gen2_fax_wc_reserve_boundary.py -v --durations=0
ruff check tests/api/test_gen2_fax_wc_reserve_boundary.py tests/support/fax_wc_reserve_boundary.py
```

- **Result:** `12 passed in 75.62s (0:01:15)` and `ruff check`: `All checks passed!`
- **Per-test durations (`--durations=0`):**
  - `test_real_gen2_sqlite_rejected_q_wc_reserve_preserves_state_and_success_reopens`: `67.99s` (two real 64-player HTTP/SQLite careers through W1–W8, four cold server startups, two anchor-free CLI audits)
  - `test_fax_v03_wc_w46_geometry_and_main_wc_promotion_shift`: `0.78s`
  - `test_fax_wc_q192_adjusted_pool_boundary[225-pass]`: `0.50s`
  - `test_explicitly_authored_shorter_reserve_order_vs_frozen_no_clipping[1-193-192]`: `0.49s`
  - `test_explicitly_authored_shorter_reserve_order_vs_frozen_no_clipping[0-192-191]`: `0.49s`
  - `test_fax_wc_q192_adjusted_pool_boundary[192-q_wc_short_reserves]`: `0.48s`
  - `test_fax_wc_q192_adjusted_pool_boundary[223-q_wc_short_reserves]`: `0.48s`
  - `test_explicitly_authored_shorter_reserve_order_vs_frozen_no_clipping[31-223-222]`: `0.34s`
  - `test_fax_wc_q192_adjusted_pool_boundary[224-pass]`: `0.34s`
  - `test_fax_wc_q192_adjusted_pool_boundary[191-main_wc_short_adjusted_q]`: `0.30s`
  - `test_fax_wc_duplicate_and_invalid_position_negative_controls`: `0.29s`
  - `test_fax_wc_q192_adjusted_pool_boundary[193-q_wc_short_reserves]`: `0.29s`

---

## 4. Versioned solution proposal for new careers (owner decision required)

### Non-negotiable constraints
1. **Historical `reviewed_initial_wc_field_positions.v1` stays strictly unchanged:** any frozen v1 package or historical Saved revision continues to reject `max(selected) > len(pool)` and duplicate/invalid positions with zero automatic clipping.
2. **No sporting entrant-count change:** WC remains Main 128 (`96` direct + `8` Main WC + `24` qualifiers) and Q 192 (`188` direct + `4` Q WC). Unfilled WC slots are never silently converted into ordinary admissions.
3. **Master §15.1 preservation:** RWC order remains explicit and auditable; reserves remain `Available` until used/withdrawn/ineligible; direct acceptance releases WC to the next available RWC; ordinary phase replacement applies only after exhausting available RWC reserves.

### Root cause
`build_fax_v03_ordinary_portfolio_document` currently hard-authors a static `reserve_order = range(193, 225)` (`reserve_depth = 32`) at package-creation time, seasons before W46. When late-season active population shrinks so `Q_adj` is in `192..223`, all 188 direct Q slots and all 4 Q WC nominees are present (full Q192), yet strict v1 materialization aborts solely because static tail reserve ordinals `193..224` exceed `len(pool)`.

### Recommended versioned design for new careers (Option A)
Introduce a new opt-in schema/policy for **new** packages and careers only (e.g., `reviewed_initial_wc_field_positions.v2` paired with policy `explicit-reviewed-frozen-field-positions.v2`):

1. **Strict mandatory nominees:** `nominees` retains exact v1 strictness — every nominee ordinal must be unique, positive, and `<= len(pool)`, and all WC slots must resolve (`len(active) == slot_count`). Anything below `Q_adj = 192` still fails closed (`initial_wild_cards` rejects `< 192` adjusted Q; missing/unfilled nominees still fail).
2. **Draw-time bounded reserve authoring:** instead of requiring all 32 pre-authored tail ordinals to exist regardless of pool length, v2 authors the explicit reserve order at Draw time from an explicit configured cap/window (e.g. `max_reserve_depth: int` or explicit ordered `candidate_reserve_positions` where only positions `<= len(pool)` are materialized in exact declared order).
3. **Frozen post-materialization immutability:** once materialized at Draw time into `QualificationWildCardAuthority.reserve_player_ids` (length `0..32`, exact unique identities in order), the signed authority is frozen and hashed into `draw_input`. Reopen and replay verify the exact frozen `reserve_player_ids` strictly (never re-clipping a persisted authority).
4. **Clear diagnostic separation:**
   - Invalid/duplicate positions or pools → hard validation error.
   - Insufficient entrants for Main (`< 104`) or Q (`Q_adj < 192`) or unfilled WC nominees → hard rejection (distinct from reserve depth).
   - Full Q192 with `0 <= materialized_reserves < configured_reserve_cap` → valid Draw with explicit non-blocking audit metadata recording `(configured_reserve_cap, materialized_reserve_count)`.

### Comparison with non-sufficient alternatives
- **Option B (static `reserve_depth < 32` under v1):** already works today (`reserve_depth=0, 1, 31` verified above), but is static across all 75 editions and all seasons — setting `0` discards RWC depth even when players are abundant, while any fixed `k > 0` still fails whenever a season dips to `192 + k - 1`. Suitable for bounded fixtures, not as the sole long-career rule.
- **Option C (population/intake tuning only):** reduces frequency of shrinking pools across 25/50 seasons, but does not fix the correctness gap when a valid career naturally lands in `Q_adj = 192..223`.

### Owner decisions needed before any `src/` PR
1. Approve `reviewed_initial_wc_field_positions.v2` (Option A) for new careers while keeping v1 frozen and strict.
2. Confirm whether v2 applies symmetrically to both Q WC reserves and Main WC reserves (using the same strict-nominees + draw-time bounded-reserves contract).
3. Confirm whether `materialized_reserve_count < configured_reserve_cap` should record advisory audit metadata in the Draw receipt/entry info.
