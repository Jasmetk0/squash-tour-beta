# Universal sports templates — ranking-award catalog pilot (ATP 2024–2025)

**17 December 2026 | Coordination evidence, not a production catalog.** Complements the [edition crosswalk](ATP_GEN2_RESEARCH_CROSSWALK.md) and the existing universal geometry review in #2258. Radim's full ATP 2000–2026 pre-alpha scope is unchanged. No source authorization, historical edition approval, native Gen II playability or new production implementation is implied.

## 1. Reproducible scope and aggregate findings

Inputs: all 127 existing research profiles referenced by the crosswalk, pinned to research #1919 HEAD `c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8`; the identical 23 installed reference profiles at integration base `fa4cd02dc5227768f75b3d12d3501a40ded30a68`; Master §§18.1–18.2; prior geometry evidence. No new historical data collection. The reviewer recognizes one points table per profile, maps labels to the appropriate physical bracket stages, checks coverage/order, then groups equal **nominal numeric stage vectors**. For annotated cells it retains the annotation classification in memory, but it does not resolve footnotes or silently certify leading numbers. Group awards are compared separately.

| Category | Editions | Distinct nominal patterns | Pattern sizes | Editions with annotated points cells |
|---|---:|---:|---|---:|
| ATP 250 | 68 | 2 | 66 + 2 | 66 |
| ATP 500 | 29 | 2 | 26 + 3 | 3 |
| Masters 1000 | 18 | 3 | 11 + 6 + 1 | 18 |
| Grand Slam | 8 | 1 | 8 | 0 |
| Finals | 2 | 1 | 2 | 0 |
| Next Gen Finals | 2 | 1 | 2 | 0 |
| **Total** | **127** | **10** | **123 KO + 4 group editions** | **87** |

Eight KO vectors cover 123 editions; two group vectors cover four. The largest two vectors cover 92/127 editions, but 64 of those 92 have annotations. The remaining 40/127 editions without annotated point cells are **not** automatically data-complete, approved, rights-cleared or exempt from prose rules. Do not equate exact numeric-vector equality with complete policy equality. The number of final immutable sport-rule versions remains unknown.

| Review discriminator | Observed |
|---|---:|
| Explicit BYE-alternate point cells / distinct editions | 53 / 53 |
| Explicit WC-alternate point cells / distinct editions | 12 / 12 |
| Star-marked point cells / distinct editions | 40 / 34 |
| Annotated cells / distinct editions (overlap included once per edition) | 105 / 87 |
| Explicit BYE alternate equals physical first-stage nominal award | 53/53 |
| R96 label requiring physical R128 mapping (96 entrants in 128-slot draw only) | 2 |
| Qualifying winner nominal award strictly above Q terminal loser | 123/123 KO |

Installed profiles: 19/19 KO nominal Main tables, 19/19 Q tables and 19/19 ranked flags agree with the source projections; six of those 19 have annotated cells. All 4/4 group profiles agree on cumulative KO stages, group-win award and ranked flag. This is a useful baseline against accidental reprogramming, **not** proof that their conditional award semantics, ranking windows, entry geometry, source permissions or runtime behavior are compatible. No crosswalk gate is changed.

## 2. Split the shared rules into composable, separately versioned parts

Proposed catalog design (not an engine contract change):

| Component | Purpose | Fail-closed condition |
|---|---|---|
| `draw_shape@version` | Physical bracket or groups, section counts, capacities, qualification | Unknown or incompatible stage keys |
| `award_schedule@version` | Nominal ranked/unranked values for each canonical stage; group increment plus cumulative KO table where applicable | Unknown value is NOT zero, missing ranked stage, source ambiguity |
| `award_entitlement@version` | When a stage unlocks; real-win/W/O, BYE and replacement handling; entry-dependent awards only where allowed | Unresolved annotation, unsupported policy or conflict with Master |
| `ranking_policy@version` | Window, validity, Best N, disciplinary zero, tie-break order | Missing or unapproved window/change; no automatic ATP mandatory-counted rule |
| `edition_binding@version` | Exact dated association of components to an edition, evidence, approval, rights, separately typed financial/other fields | Unknown bindings stay Draft; overlapping selectors or unreviewed exceptions |

Each version should be immutable and independently reviewable; a dated category selector is only a candidate, not an authority. An explicit edition exception must name the affected component and source/approval, never replace unrelated modules. Resolve once and freeze the accepted version in the Run's resolved definition; no retroactive default update. Keep physical stage mapping separate from the actual entrant count. The catalog need not contain 1,600 procedural implementations, but still requires one verified binding per included historical edition and an explicit coverage manifest for cancellations/unsupported scope.

### Conditional awards vs Master §18

- A qualifier has one additive Q+Main award for an edition; an LL receives the Q loss award, not the qualifier award. All 123 nominal Q screens pass the strict ordering check; this does not prove runtime calculation.
- Canonical stage entitlement already distinguishes BYE/replacement from a real win and handles W/O. All 53 explicit BYE alternates in the pilot coincide numerically with the first physical stage; use this as a testable hypothesis for the existing behavior, not permission to ignore annotation context. Check one no-unlock case, a true win and W/O, including replacement, per supported mechanism.
- An explicit WC alternate is entrant-dependent. The inspected stage-table route alone does not express a WC-specific entitlement. Do not drop the condition, turn all first-stage awards into zero, or assume historical ATP rules override Squash Engine policy. Resolve source meaning, Master compatibility and Radim's adaptation decision before publication. Star annotations require their own note/prose resolution, including cross-table context.
- Group events: a semifinal/final **win increment** must be transformed into the corresponding cumulative KO-stage award. Group wins are separate; an undefeated total is a consistency check, not an additional bonus. Participation/alternate rows in the inspected tables are explicitly zero; Next Gen is explicitly unranked, not missing points. Do not reuse the ranked Finals schedule for the unranked event.
- Ranking publication requires the ranked table to be complete before public announcement. Unknown `award_schedule` or `award_entitlement` blocks that affected action, not ordinary Draft editing. Money is separate and must not obstruct ranking publication solely because prize values are missing. Source/approval gates still apply independently.
- Master forbids mandatory counted tournaments; historical ATP Race/mandatory-counted ranking concepts are not an automatic engine policy. Freeze the explicitly approved adaptation of windows/Best N and tie-break rules, rather than copying a historically accurate but conflicting ranking computation.

## 3. Next integration sequence (proposed)

1. **Technology pilot 2024–2025:** use the 26-edition ATP 500 nominal cluster and the 8-edition Grand Slam cluster as the comparatively clean numeric baselines; no assumption about other gates. Exercise the large 66-edition ATP 250 cluster as the priority conditional-policy pilot; add a Masters BYE/WC case and the ranked/unranked group pair. Reuse 23 installed reference profiles as comparisons, not as evidence of clean Gen II playability. Cover exact Q seed geometry discrepancies already recorded in the geometry review independently.
2. **Private, rights-authorized mapping:** resolve the 87 annotation-bearing edition records and any prose-only rules by shared mechanism and referenced historical notes. Classify each as Master-compatible current behavior, explicit adaptation decision, missing evidence, unsupported requirement, or edition override. Store raw vectors/mappings and historical approvals only through authorized workflow. No inferred fallbacks.
3. **Historical extension:** consolidate the existing season-rule research in #2028 (2000–2002), #2027 (2003–2012), #2030 (2015–2020 / 2026) and the modern profiles. Review dated category/format/points/ranking policy validity separately. Existing gaps identified in the coordination crosswalk for 2013–2014 and 2021–2025 season-wide rule authority are not filled by interpolating adjacent years. Prefer actual source re-use and precise transition boundaries; treat exceptional disruptions, team competition, new categories and Finals format changes as explicit scoped exceptions. This step does not claim their source rules are already verified or production-ready.
4. **Acceptance gate:** compare authorized resolved definitions against their exact evidence and approved adaptation per edition. Run small targeted native Gen II award scenarios once core owners provide a stable creation/play path. Then test one bounded season slice and subsequently the required complete seasons under the separate acceptance owner. Keep research completion, numeric equality, rule compliance, rights, Radim approval and native acceptance as independent statuses.

## 4. Verification and limits

`universal_award_catalog_review.mjs` is a documentation-side, read-only aggregate reviewer; it shares the unchanged geometry pure functions through two exports and a direct-invocation guard. It does not import engine code. Run later in an authorized workspace:

```sh
node docs/coordination/packages/universal_award_catalog_review.mjs --self-test
node docs/coordination/packages/universal_award_catalog_review.mjs \
  docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md \
  /path/to/authorized/research-checkout \
  config/reference_packages/atp_tour_1990_2026/squash_sporting_profiles_v1.json
```

Actual evidence on 17 Dec: all 127 source profiles processed and 16 synthetic assertions passed in connector-side V8; nominal matches and counts above reproduced from pinned inputs. The Node CLI, Python tests and native Gen II runtime were not executed because the selected executor failed to start. Source-text parsing is specific to the pinned pilot, not a general historical parser. Its output does not contain edition mappings, actual point values, raw source text or signatures. The aggregate result and synthetic vectors are not a distributable real-world package; IP-02 remains blocked and no source right or per-edition approval is granted. No production pack, core, CI/workflow, FIFA, PSA, FAX or Codex branch changes. No merge.
