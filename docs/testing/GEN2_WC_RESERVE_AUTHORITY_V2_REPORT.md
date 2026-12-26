# Gen II Qualification & Main WC Reserve Authority v2 (`HOLD` Candidate)

**Related Issues / PRs:** `#2454` (FAX S19 W46 WC Q192 root-cause diagnosis), `#2456` (reproduction & Option A proposal).  
**Status:** `[HOLD]` — Opt-in implementation candidate only. Historical `reviewed_initial_wc_field_positions.v1` and all default builders remain unchanged; no existing career is migrated and no final sporting policy is self-approved.

---

## 1. Versioned Contract: `v1` vs `v2` Compatibility Matrix

| Dimension | `reviewed_initial_wc_field_positions.v1` (Historical / Default) | `reviewed_initial_wc_field_positions.v2` (Opt-in Candidate) |
|---|---|---|
| **Default in FAX v0.3 builders** | **Yes** (`wc_field_position_version="v1"`, byte-identical hashes & provenance) | **No** (strict opt-in: `wc_field_position_version="v2"`) |
| **Mandatory nominees & full Draw** | All nominee ordinals must be unique, positive, `<= len(pool)`; full Draw (`direct + WC`) required | **Identical strictness** — every nominee ordinal must exist (`<= len(pool)`), all WC slots & full Draw must resolve; zero fallback inference |
| **Reserve list authoring** | Static `reserve_order`: fails closed whenever `max(reserve_order) > len(pool)` | Explicit `reserve_order` + explicit `max_reserve_count` (`0..128`): materializes available candidate ordinals `<= len(pool)` in exact declared order up to `max_reserve_count` |
| **Zero reserves (`max_reserve_count=0`)** | Only if `reserve_order=()` was statically authored in package | Supported both explicitly (`max_reserve_count=0, reserve_order=()`) and naturally when `pool` fills Draw with 0 tail players (`shortfall_count == max_reserve_count`) |
| **Main WC `selection_policy_id`** | `"explicit-reviewed-frozen-field-positions.v1"` | `"explicit-reviewed-frozen-field-positions.v2"` |
| **Draw-time authentication & freezing** | `TournamentWildCardAuthority.fingerprint` + `QualificationWildCardAuthority.fingerprint` in `draw_input` | **Same canonical authorities** PLUS immutable `ReviewedInitialWildCardReserveEvidence` (`reviewed_initial_wc_reserve_evidence.v1`) and SHA-256 fingerprint verified on every reopen, audit, and replay |
| **v1 receipt compatibility** | Zero new keys added; `verify_draw` rejects spurious v2 evidence keys on v1 receipts | Verified strictly against `approved_field` + `spec` + `authority.fingerprint`; tampering fails with `G2IntegrityError` |
| **Existing v1 careers** | Unchanged — never migrated or auto-clipped | Unaffected unless a new career explicitly adopts a v2 package |

---

## 2. Q192 Boundary & Lifecycle Verification Summary

All tests run against the real production domain/Gen II/HTTP/SQLite stack (zero mocked rules):

### 2.1 FAX v0.3 W46 WC Q192 Boundary Matrix (`Main 128 = 96+8+24`, `Q 192 = 188+4`, `reserve_depth = 32`)

| Adjusted Q Pool (`Q_adj`) | Total Eligible (`T = 104 + Q_adj`) | `v1` Outcome | `v2` Outcome | Materialized Q Reserves (`shortfall`) |
|---|---|---|---|---|
| `191` | `295` | **Reject** (`cannot fill the whole initial Draw`) | **Reject** (`cannot fill the whole initial Draw`) | N/A (underfilled Q) |
| `192` | `296` | **Reject** (`outside the actual frozen field`) | **PASS** (full Q192 = 188 direct + 4 Q WC) | `0` (`shortfall = 32`) |
| `193` | `297` | **Reject** (`outside the actual frozen field`) | **PASS** (full Q192) | `1` (`shortfall = 31`) |
| `223` | `327` | **Reject** (`outside the actual frozen field`) | **PASS** (full Q192) | `31` (`shortfall = 1`) |
| `224` | `328` | **PASS** (32 reserves) | **PASS** (identical 32 reserves & Q authority) | `32` (`shortfall = 0`) |
| `225` | `329` | **PASS** (32 reserves + 225th below-cut) | **PASS** (identical 32 reserves + 225th below-cut) | `32` (`shortfall = 0`) |

### 2.2 Additional Scenarios Verified
- **Zero reserves & custom caps:** `max_reserve_count=0`, custom non-contiguous candidate order `(250, 195, 193, 194, 240)` with `max_reserve_count=2` preserves exact declared order and uniqueness.
- **Invalid / duplicate / negative controls:** duplicate nominees, duplicate reserves, nominee/reserve overlap, `0` / boolean ordinals, `max_reserve_count=0` with non-empty `reserve_order`, `max_reserve_count > len(reserve_order)`, out-of-range nominee, released nominee with exhausted reserves, duplicate pool IDs, tampered reserve evidence, and spurious v2 keys on v1 receipts all fail closed.
- **Withdrawals, reserve exhaustion & Lucky Losers:** pre-draw withdrawal repair (`193 -> 192 -> 191`), post-draw RWC use -> RWC exhaustion -> ordinary `qualification_promotion` (pre-Q), completed-Q `TournamentLuckyLoserOrderAuthority` (12 Q16 losers ordered by round reached) -> `lucky_loser` -> exhausted LL/external reserves -> `bye` before Main start.
- **Multi-season population decline:** 3-season FAX v0.3 v2 package (`225 -> 205 -> 192`) cleanly materializes `32 -> 13 -> 0` reserves with full Q192 draws and exact per-season evidence.
- **Real HTTP/SQLite E2E (`tests/api/test_gen2_wc_reserve_authority_v2_e2e.py`):**
  - Short-reserve v2 draw: HTTP `/preview` -> `/execute` -> `/save` -> `Fork` (`timeline-2`) -> independent separate-process `Replay` + `audit` -> cold OS reopen -> advance -> `Restore` to pre-draw head -> deterministic identical v2 re-draw -> independent `Replay` + `audit`.
  - Strict v1 rejection: HTTP `/preview` (409) and direct `/execute` (409) both report exact `outside the actual frozen field` while leaving `l5_branches`, `l5_revisions`, empty `l5_drafts`, and all `l5_blobs` `(digest, sha256(body))` byte-identical across cold reopen and `audit`.
  - Explicit zero-reserve v2 draw & concurrent same-week Q16 pair draw: Preview, Execute, Save, cold reopen, and anchor-free `audit` all pass.

---

## 3. Long-Career Resilience Audit (Documented & Reproduced — No Unauthorized Rule Changes)

Targeted inspection of entry fields, reserves, withdrawals, and multi-season FAX/Finals paths identified five additional long-career population/horizon hazards beyond static Q WC reserves. None were silently altered; all concrete triggers are reproduced in `tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_lifecycle.py`:

1. **FAX v0.3 W47 overlap (`P06` + `WC`) amplifies active-pool pressure (`native_entry_portfolio.py:1126-1138`):**
   - `FAX-V03-P06` (Main 64 / Q 32 = 88 entrants) plays W46–W47 and draws at **W45**. `FAX-V03-WC` (Main 128 / Q 192 = 296 entrants) plays W47–W50 and draws at **W46**.
   - Because both overlap in W47, all 88 `P06` draw participants are excluded from `WC`'s eligible pool, lifting W47 total distinct-player demand to **384** (`416` under v1's static 32 reserves). Busy multi-tournament weeks W10 (`352`/`384`), W21 (`346`/`378`), and W43 (`340`/`372`) show similar compression.
2. **Symmetric Main WC v1 reserve tail fails on smaller categories (`native_fax_v03_season.py:230-237`):**
   - On FAX Bronze (`Main 24 = 18 direct + 2 WC + 4 Q`, `Q 16`), 36 players fill the entire Main + Q draw, yet v1 Main WC demands position `52` (`18 + 2 + 32`) and v1 Q WC demands `68`. Opt-in `v2` fixes both Main WC and Q WC symmetrically (`16` Main reserves + `0` Q reserves at `T = 36`).
3. **`_complete(spec, field)` vs Main WC promotion cliff (`native_entry_portfolio.py:1054,1256` & `native_initial_wild_cards.py:161`):**
   - `_complete()` checks `len(direct_main) == dm and len(qualification) == Q` (`dm + Q`), ignoring that `mw` Main WCs promoted out of Q reduce adjusted Q unless `T >= dm + mw + Q`.
   - For FAX WC (`dm=96, mw=8, Q=192`): `T <= 287` produces graceful `outcome = "insufficient_applications"`, whereas **`T = 288..295`** passes `_complete()` and then raises `ValueError` (HTTP 409), halting the career instead of recording `insufficient_applications`. Requires PO decision on whether `insufficient_applications` should cover `dm + Q <= T < dm + mw + Q`.
4. **Post-draw RWC repair schema & zero-backfill gaps (`post_draw_wild_card_repair.py:193-202,315` & `replacement_source_authority.py:488`):**
   - `TournamentPostDrawWildCardRepairAuthorityBuilder.build` only accepts `draw_input` `v3..v9` (rejecting `v13` used by Q-WC / FAX v0.3 editions).
   - On `v3` draws with 0 below-cut Q players, promoting a Main RWC out of Q fails closed (`no below-cut Q backfill player`).
   - After Main starts with an open replacement cutoff and exhausted RWC + LL + external reserves, `TournamentReplacementSourceAuthorityBuilder` raises `ValueError` (`policy is not yet explicit`).
5. **Finals source completeness & 50-season index ceiling (`native_finals_admission.py:96,248` & `native_fax_v03_season.py:138,356`):**
   - `_terminal_receipts` requires every Finals-eligible edition in the season to have a completion receipt; any single ordinary tournament ending in `insufficient_applications` will block W61 Finals admission unless a versioned policy handles cancelled/underfilled source editions.
   - Multi-season FAX builders and Finals Race schemas hard-cap `season_index < 50` (`1..49`), blocking a full 50-season career with preseason `season_index=0` (which requires `season_index=50`).

---

## 4. Paired Performance, Memory & Persistence Measurements

Measured locally on `buuk` base `c0adda32e6f395b9d2a374657316fba438ca16db` (Python 3.12.16):

### 4.1 Q192 Draw Resolution + `DrawInput` + `Draw` + Reserve Evidence (25 warm iterations)

| Case | Median (ms) | p95 (ms) | Peak Python Heap (`tracemalloc`) | WC Receipt JSON (uncompressed) |
|---|---:|---:|---:|---:|
| `v1` (`Q_adj = 224`, 32 reserves) | `216.12 ms` | `222.11 ms` | `1,143.9 KiB` | `12,764 B` |
| `v2` (`Q_adj = 224`, 32 reserves) | `221.19 ms` | `225.75 ms` | `1,175.9 KiB` | `15,007 B` (`+2,243 B`) |
| `v2` (`Q_adj = 223`, 31 reserves) | `222.37 ms` | `227.17 ms` | `1,096.9 KiB` | `14,951 B` |
| `v2` (`Q_adj = 192`, 0 reserves) | `215.42 ms` | `290.72 ms` | `1,159.6 KiB` | `13,220 B` (`+456 B`) |

### 4.2 Real HTTP/SQLite Persistence (64-player Q16 `24/16/4`, 4 reserves, separate-process `audit`)

| Version | Draw HTTP | Save HTTP | Cold `audit` CLI | SQLite File Size | `l5_blobs` Count & Compressed Bytes |
|---|---:|---:|---:|---:|---:|
| `v1` | `290.8 ms` | `136.6 ms` | `5,901.3 ms` | `1,032,192 B` | `153` blobs (`830,282 B`) |
| `v2` | `324.7 ms` | `326.0 ms` | `5,747.8 ms` | `1,019,904 B` | `153` blobs (`829,804 B`) |

**Takeaway:** Draw latency impact is ~`+5 ms` (+2.3%, within measurement noise), Python heap overhead is `+32 KiB`, blob count is unchanged (`+0` blobs), and compressed SQLite storage impact is negligible (`~0 B` net).

---

## 5. Recommended Product Owner Approval Path

1. **Approve opt-in `reviewed_initial_wc_field_positions.v2` (`Option A`)** for new Gen II packages/careers, keeping historical `v1` permanently frozen and strict.
2. **Confirm symmetry** — both Main WC and Qualification WC use `v2` with explicit `max_reserve_count` and authenticated `ReviewedInitialWildCardReserveEvidence`.
3. **Decide default adoption timing** — keep `wc_field_position_version="v1"` as default until Product Owner explicitly approves flipping new FAX v0.3 package generation to `"v2"` in a separate follow-up PR (never migrating existing Saved careers).
4. **Triage Section 3 resilience follow-ups separately:**
   - `_complete(spec, field)` vs Main WC `dm + Q .. dm + mw + Q - 1` cliff;
   - `insufficient_applications` interaction with W61 Finals admission;
   - `v13` support and zero-backfill policy in `TournamentPostDrawWildCardRepairAuthorityBuilder`;
   - `season_index <= 50` extension if 50-season FAX careers with preseason index `0` are enabled.
