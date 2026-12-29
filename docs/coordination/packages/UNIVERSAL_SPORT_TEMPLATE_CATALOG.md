# Universal sports template catalogue · aggregate ATP 2024–2025 pilot

17 December 2026 · #2258 continuation at `9d0d1949293af3030e898d1905bbae1651e1c7ba` · integration base `fa4cd02dc5227768f75b3d12d3501a40ded30a68`. Reviewed AGENTS.md, Master and assignments at #2256 `a0f19c7eec16f34934017f5c7bae97e42838821e`, #2243 and existing [format](UNIVERSAL_SPORT_FORMAT_PROJECTION_CONTRACT.md), [award](UNIVERSAL_AWARD_POLICY_CONTRACT.md), [entry](UNIVERSAL_ENTRY_POLICY_CONTRACT.md) and [approval workflow](../../ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md). Radim's mandatory ATP 2000–2026 plus FAX gate unchanged; FIFA/PSA separate. IP-02 BLOCKED. No external collection, real source package, runtime, core, CI configuration, Master, or Codex #2261 changes; no merge.

## 1. Concrete result: ten physical format shapes, not 127 code paths

Reused the existing 127 pilot structure sections (already retrieved at #1919 `c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8` during the Entry review). The two Wimbledon profiles put geometry in section 3 rather than section 4, so fetch only those two already existing files on the same commit for their nominal shape. Join by stable occurrence ID from the [prior crosswalk](ATP_GEN2_RESEARCH_CROSSWALK.md). Compare with the 23 explicitly installed profiles at pinned buuk. No new historical research or publication of per-edition source facts. The following **aggregate** is a structural screen of text labels and numeric consistency, not a fully confirmed historical or runtime profile.

| Suggested geometry key (not registered production template) | Main actual / physical | Q actual / sections | 2024 | 2025 | Total pilot |
|---|---:|---:|---:|---:|---:|
| KO-M28-B32-Q16-S4 | 28 / 32 | 16 / 4 | 36 | 28 | **64** |
| KO-M32-B32-Q16-S4 | 32 / 32 | 16 / 4 | 11 | 14 | **25** |
| KO-M32-B32-Q24-S6 | 32 / 32 | 24 / 6 | 1 | 2 | 3 |
| KO-M48-B64-Q16-S4 | 48 / 64 | 16 / 4 | 1 | 1 | 2 |
| KO-M48-B64-Q24-S6 | 48 / 64 | 24 / 6 | 2 | 1 | 3 |
| KO-M56-B64-Q28-S7 | 56 / 64 | 28 / 7 | 4 | 2 | 6 |
| KO-M96-B128-Q32-S16 | 96 / 128 | 32 / 16 | 0 | 1 | 1 |
| KO-M96-B128-Q48-S12 | 96 / 128 | 48 / 12 | 5 | 6 | 11 |
| KO-M128-B128-Q128-S16 | 128 / 128 | 128 / 16 | 4 | 4 | 8 |
| G2x4-KO4 | 2 groups of 4, then 4-player KO | no onsite Q | 2 | 2 | 4 |
| **Total** | | | **66** | **61** | **127** |

All 123 KO shapes resolve a text projection for Main real field, Main capacity, total Q entrants, sections, ordinary Main BYE, Q no-BYE, nominal Main/Q seed counts. 4 hybrid shapes have group/KO/advance evidence. One conditional protected-BYE case (nominal baseline only) is retained as an exception; effect on actual field cannot be inferred. Three seed text cells contain additional qualifiers; compare labelled nominal amount even when qualified. No actual source correctness, eligibility, timing, match count, scoring or award authority is certified by this tally. Source facts must remain separate from any approved squash adaptation.

The two most frequent geometry shapes cover **89/127 (70.1%)** of the whole pilot, 89/123 KO (72.4%). Across 127 editions there are ten geometry keys / twelve (category, geometry) combinations, not 127 unique programming tasks. These numbers **do not** measure all sporting-policy variants, approval or historical coverage beyond 2024/25. A group shape is only geometry; ranked ATP Finals and unranked Next Gen bind different selection/scoring/award policies.

## 2. Most significant shared-policy conflict

Master §15.2/§15.6/§15.15 fixes automatic Main seed quota and Q seed layers in the shared squash Draw. Current `canonical_qualification_seed_count` in `src/beta_engine/domain/tournaments/draw_input_authority.py` allocates `min(actual_Q_players, section_count * max(1, physical_section_capacity // 4))`. Compare labelled source nominal seed counts against this **full-field, equal-section** squash formula. Main comparison uses full nominal known non-Q seats; actual later underfill could reduce the count. It does not assert source-specific seed count is executable today.

| Category | KO editions | Main nominal aligns | Q nominal differs | Strict explicit positive Q WC |
|---|---:|---:|---:|---:|
| ATP 250 | 68 | 68 | 68 | 66 |
| ATP 500 | 29 | 29 | 29 | 29 |
| Masters 1000 | 18 | 18 | 17 | 18 |
| Grand Slam | 8 | 8 | 0 | 8 |
| **Total** | **123** | **123** | **114** | **121** |

- **114/123 (92.7%)** nominal Q seed comparisons differ (60/64 in 2024; 54/59 in 2025). All 114 differences are precisely double the current canonical seed quota. Nine agree (eight Slams and one other Masters shape). This is a shared rule-family review, not 114 discrete implementation requests. No source rule interpretation beyond the numeric comparison. Three labelled seed cells contain additional text, including one mismatch; preserve these qualifications.
- **121/123** knockout records have a strictly numeric positive Q wildcard cell; 97 have a strict numeric Main WC cell, 95 both. The other Q cells are not proven zero. Conditional counts and observed-vs-planned WC remain explicit. `TournamentEntryFieldCapacity` has `wild_card_slots` subtracted from Main capacity, not a separate Q WC bucket. `ATPKnockoutProfile` currently carries `wild_cards` and Main `seeds_count` only. Do not equate this with a validated Q WC nomination policy. Manual interventions/upstream candidates might exist; the **audited ordinary capacity/profile route** does not express distinct Q WC quota and nominee authority. This is another high-volume reusable admission-policy gap.
- Prior [entry review](UNIVERSAL_ENTRY_POLICY_CONTRACT.md) finds distinct Main/Q rank-date strings for 67/115 ordinary ATP cases. Shared geometry alone cannot certify Entry, seed, WC, LL, ranking or schedule.

### Explicit product choices — not automatically adopted

| Choice | Benefit | Cost / limitation |
|---|---|---|
| A. Approved adaptation to existing squash canonical Q seeds | Reuses FAX-style automatic Draw and protects determinism; no new seed authority. | Many ATP nominal seed counts differ. Historical count remains source fact; explicit proposal approval, visible diff. Does not solve Q WC / historical admission alone. |
| B. Explicit supported alternate Q seeding rule revision, scoped to approved ATP policy | Reproduces labelled nominal count where applicable without individually coding 114 events. | Master protects default formula; needs explicit Radim decision and later runtime-owner implementation/review (seed layer/placement/underfill/BYE/repair/determinism/replay). Must not alter FAX or force all Q sizes to double. |
| Q WC handling separately | Versioned eligible reserved Q places and nominations where source rule requires them, or explicitly approved squash adaptation | Separate product decision / authority, exact seat conservation, no hidden ordinary application, preserved Turn Pro, scope and repair/eligibility; not implied by A or B. |

**Recommendation:** design B as a bounded opt-in rule for future authorized ATP binding if historical fidelity is desired; no global override, no change to default FAX, no schedule implication; leave unapproved bindings Draft. If Radim prefers pure squash rules in first pre-alpha, A can be reviewed and applied efficiently across matching source families with existing required exact per-edition approvals. Neither decision is made here. Master §15.15 explicitly does not make all rule choices unrestricted. The 2000–2026 playable scope alone is not blanket approval of historical adaptation, alternate seeding algorithm, Q WC, or single/multiple snapshot policy.

## 3. Installed pilot: exact shape join and separate awards

All **23** currently explicit ATP sporting profiles have a matching nominal shape in the research screen (19 KO + 4 hybrid). For KO exact comparison included Main actual, Q entrants, Q spots, Main BYE and Main seed value; group exact comparison 2x4 and 2 advancers per group. No claim of full sport/source parity. 19 KO have no separate Q seed count field and all 19 join to a source Q seed comparison differing from the default formula. This is an observable difference in representation/default rule, **not evidence that existing approvals are invalid or that a bug occurred in an actual game**. Inspect original adaptation/approval decisions; do not overwrite approved profile or source.

The installed subset has **two distinct exact Main + Q numeric award-table signatures across 19 KO**, and **two distinct ranked/group award signatures across four hybrids**. Equality tested on canonically sorted keys, values and for groups ranked flag/group win + KO table; no public copy of real point tables. Separate these policies from format, and keep source proof and revision identity. This is not a count of the minimum award variants for all 127, nor proof that two award tables cover all categories/periods. 104 pilot entries (96 ATP + eight Grand Slams) have no explicit installed ATP sporting profile on this pinned source; prior crosswalk status stands. No new profile has been installed.

## 4. Proposed catalogue hierarchy and deterministic binding

This is a catalogue of reusable mechanisms and typed revisions, **not a parallel sporting engine**. Each family has one stable template family ID; versioned detail keeps content fingerprint, applicability, activation and provenance. Existing Run/Branch owners materialize approved references into existing fields/snapshots. A Package carries selected template revisions and edition bindings; imported Run retains independent immutable copy, no live external link.

| Family | What a revision owns | What it never decides |
|---|---|---|
| Format/geometry | actual and physical counts, sessions, Q structure, phase crossings | ranking policy, WC/seed/eligibility, match winner |
| Entry/selection | ordinary windows vs Finals/age selection; eligible seat categories, quota and authentic reference timing | match score, authority of unpublished ranking |
| Seed/placement | permitted canonical policy or explicitly approved alternate; separate Q layers and immutable rule ID | which players became eligible, rewriting accepted draws |
| Match format | atomic approved squash match format per Edition/phase/round | source tennis set scoring copied wholesale, historical score |
| Schedule/process | Run-clock projection, explicit slot dependencies, Q/Main release, cutoffs, prior-year evidence | hidden date fallback, fabricated announcement or commitment |
| Awards | Main/Q/group point formula/table and abnormal-result semantics | publication or validity if ranking policy differs |
| Ranking/Race | Best N, mandatory/bonus/disciplinary and validity rules, explicit publication/authentic source scope | inventing a missing historically applicable rule |
| Optional prizes | explicit supported prize table/currency/policy where required | ranking points inferred from money; missing amounts replaced by zero |
| Edition binding | exact stable edition, source assertions, accepted effective references, explicit exceptions & approval | mutation of family revision or other editions |

Selection order: choose exact approved applicability by sport/category/format/effective-date + explicit exception refs; no loose name match, no guess closest year. Compute shape check against resolved slot/capacity, then validate each policy separately. Conflicts/missing facts/rights stay independent of shape and use operation-scoped Draft (Set later) / reminder. Identity still required; no incomplete production profile. For actual user-authored custom templates with known valid values, use existing product permissions; historical source-edition approval remains mandatory. Catalogue roles do not change current pack model or add a new package format without separate architecture review.

## 5. Next integration sequence

1. **Resolve two cross-cutting rules with owner** (Q seed layering and distinct Q WC; single-ranking adaptation review from prior step). No silent product changes. Use single reviewed policy proposal across matches, then exact individual edition proposal approval still required.
2. **Prioritize two common shapes covering 89 real pilot entries**, then 48/56/96/128 shapes. Source evidence includes Q dates/rounds, reserved-seat and bonus exceptions; test independently. Existing probes and prior native FAX geometry evidence link in #2258. Group shape first ranked/unranked separate.
3. **Compile a private/authorized source-binding workqueue** when rights allow: per edition technical shape, effective award and entry refs, Q seed/WC policy and exact temporal availability. For all 2024/25 source read, not blanket approved. Do not move public historical corpus or publish new real tables. Finish real award/ranking/prize variation evidence, especially 2021–25 season-policy gap; no interpolation from installed tables.
4. **Review current runtime candidates with lead after #2261**, existing W52 same-week/cross-week boundaries and prestart dependencies. Existing Python probes still NOT RUN here; don't repeat long simulations. Minimal accepted path for each mechanism and Save/restart/replay before two real seasons.
5. **Expand to 2000–2026** using existing specialist year shards, independent historical effective date revisions and individual exceptions: 2007 round-robin and other format changes, ranking transitions, prestart, cancellations, 2020 exceptional regimes and 2026 future statuses etc. Counts for older seasons cannot be extrapolated from pilot. Owner owns exact approval and merge. FAX independent 25-season gate; FIFA/PSA explicit independent competition policies, no inherited ATP defaults.

## 6. Reproduction and verification

[universal_catalog_review.mjs](universal_catalog_review.mjs) reports aggregates only from three authorized local inputs: prior crosswalk doc, pinned #1919 source checkout, exact pinned buuk installed profile JSON. No external access by script, no mutation or per-edition output. For structure-section metadata parser, use strict recognized labels, numbers and consistent arithmetic; classify ambiguous or missing required rows as unresolved. Wimbledon source heading treated separately; real nominal counts of special cases remain qualified. No reconstruction of missing data.

```sh
node docs/coordination/packages/universal_catalog_review.mjs \
  docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md \
  /path/to/authorized-pinned-research-checkout \
  /path/to/pinned-buuk/config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json
```

Actual connector-side V8 computation on retained exact source sections plus the two Wimbledon structure sections and installed JSON: all 127 recognized, 123 KO + 4 groups, 23 installed exact shape joins, **12/12 synthetic guards** (valid shape, seeds compared separately, invalid capacity/spot/Q geometry, BYE, WC conditional, ambiguous geometry, duplicate seed label, group shape). Node CLI not executed; Python/Gen II runtime not executed (executor unavailable); no fresh sports simulation, source approval or legal clearance. See prior exact #2258 evidence; rerun reviewer on authorized copies before adopting report, especially if source heads change.

No merge.
