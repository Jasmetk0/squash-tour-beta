# Phase 10F · native closure and verification

This is an isolated successor of Phase 10E `f773910352d5a2ff9e6bb7f7b4610bde6ee1820c`.
Baseline review: [Phase 10E lead audit](https://github.com/Jasmetk0/squash-tour-beta/pull/2257#issuecomment-7814202448).
Only generated data, real local HTTP/API/SQLite unless labeled otherwise. No integration into
`buuk`, change to branch protection, default switch, licence approval, external release, or hosted execution.

## Review order and authority

1. **Previously verified base.** Preserve original Phase 10A–E branches/commits; Phase 10C
   composition `36574fb3`, managed Admin baseline `de122cdf`, native recovery and ownership `f7739103`.
   [Phase 10E exact evidence and its boundaries](GEN2_PHASE10E_HANDOFF.md).
2. **Read-only history.** `gen2_managed_history.py` projects one authenticated immutable Saved revision.
   Bounded row pages for official ranking, historical publications, identities, confirmed Edition titles,
   results, matches and actual completed seasons; no Viewer or persisted index changes. The per-player
   timeline pages at most eight actual ranking publications (not derived rank or zero-filled missing rows).
   Direct Selected Edition results retain source/slot validation; a cold closed-result read can still scan
   history metadata and events. Payload bounds do not guarantee low end-to-end cold CPU.
3. **Draft to Schedule to Entry.** Review [native promotion](GEN2_NATIVE_EDITION_PROMOTION.md) and
   [acceptance](GEN2_EDITION_DRAFT_PROMOTION_ACCEPTANCE.md). The existing signed Draft is not an
   alternative Edition registry. An exact owned server-reviewed source and clean Saved Draft are prerequisites
   for the explicit schedule; scheduling adds no participants, draw, match or award. Announce and Entry
   follow the already applicable timing; play and points then use existing Tour authority. Unknown or invalid
   settings remain visible and scoped to the affected operation. No automatic licence/rights approval.
4. **Manual historical Branches.** [Restore, Fork and existing transport controls](GEN2_MANUAL_HISTORY_CONTROLS.md).
   A newly opened manual Fork starts at the same actual shared Saved revision, not a copied career.
   The internal pointer envelope is not presented as a Saved revision. Restore appends a Saved revision and
   leaves older history reachable, with an authenticated safety checkpoint. Viewer selection stays unchanged.
5. **New sporting geometry.** [Padded native Q/Main](GEN2_NATIVE_PADDED_QMAIN.md):
   a neutral reviewed synthetic 13-player Main on a 16-position bracket, 12 Q entrants in four
   independently validated three-player sections; four genuine qualifiers, explicit BYEs and seed geometry.
   This extends old versioned inputs, not default sporting or historical rules. A new reviewed
   managed profile starts the single padded Edition at W4. The paired package holds two exact,
   disjoint fields (42 professionals), six shared slots and 40 real matches. The same-season offset
   control plays across the calendar-year boundary; this is not a Run season transition.
6. **Performance and CI.** Keep benchmarks, collection/coverage experiments and deployment/branch policy
   independently reviewable; never use local evidence to synthesize a hosted Final attestation. One exact
   review-eligible subset can use the existing [adoption sequence](FAST_CI_FINAL_ADOPTION.md).
   - [Usable scoped collection, exact roster/phase evidence](https://github.com/Jasmetk0/squash-tour-beta/blob/df62a9171c0bf03537b6ce409b7c5c5568f949a6/docs/testing/GEN2_PHASE10F_TEST_SUITE.md):
     all 13 rosters / 5,779 unique cases; actual ABBA of identical nine cases/fixtures/phases,
     102.01→25.41 s median local pytest. The 7-case W52 shared fixture passed the scoped arm
     but not completed in the full-discovery comparison due an externally killed process.
   - [Full-year measuring harness and lossless raw evidence](https://github.com/Jasmetk0/squash-tour-beta/blob/45747e47bde7da382aeeaf2fc19c0e084b67441e/docs/testing/GEN2_NATIVE_YEAR_BENCHMARK.md):
     256 generated players, six Editions/36 real matches, 2,103 rallies, 82 anchor-free commands,
     70 successor revisions, 214.49 s wall/213.34 s CPU, live server peak 320.1 MiB,
     SQLite/WAL 25.48/4.62 MB on the measured Linux run. The separate 1,000-player arm had
     a verified W20 Save after 24 matches; the later disconnect did not prove cause or year completion.
   - [Dense padded load evidence](https://github.com/Jasmetk0/squash-tour-beta/blob/dot/phase10f-padded-proof-20261217/docs/testing/GEN2_NATIVE_PADDED_LOAD.md):
     independent 128-player late W52 fixture (40 matches, 2,184 rallies, 62 replay commands),
     and 512-player W4 fixture (40 matches, 1,957 rallies, 14 replay commands, 10 successors).
     Both checked exact full records, common per-slot snapshot, cold re-open and the following ranking.
     The 512 arm finished in 233.54 s wall and had 585.2 MiB server HWM; current full individual
     history extraction alone used 118.07 s against the unchanged 120 s helper deadline. This is
     the next measured pressure point, not grounds for weakening integrity or the FAX gate.
   - [Strict match-record batching](https://github.com/Jasmetk0/squash-tour-beta/blob/e32643981ca066da805ce7224cb157f982a185b2/docs/testing/GEN2_NATIVE_MATCH_BATCH.md):
     on identical generated Saved SQLite bytes and 36 full JSON records, lookup 29.57→4.54 s,
     CPU 28.99→4.50 s; 183 authenticated blobs/230,914,399 decoded bytes for all arms,
     no writes, ~3 MiB more peak process memory. Measure the internal opt-in method separately;
     no change to default Admin, worker policy, RNG or validation scope.

## Local acceptance and ownership

- The standard locked frontend TypeScript/Vite build succeeded on the final executable source.
  Seven actual Chromium/managed HTTP/SQLite journeys passed (281.67 s), with optional Tour season
  rollover enabled on the pre-fence UI. A separate exact graphical Manual Fork/Restore retest
  covers the updated UI's shared request fence (45.75 s). The exact full Vitest rerun passed
  **4,287 tests in 422 files** (164.95 s; also 43 focused checks). A previous run's one new
  assertion clicked before UI recertification settled; after explicit wait guards, the entire run passed.
  Includes nine real matches in the browser's reviewed Draft-to-Tour path, verified ranking,
  two-career attention isolation, browser restart/Restore, real manual child play, and source
  history preservation. Neither mocks nor a bare build are treated as sport acceptance.
- The six focused backend cases (Draft/Promotion, post-Restore portability, managed profiles,
  Saved history) returned five passes and one incorrect test assertion comparing rank-eligible rows
  against all 40 generated players. Corrected assertion checks the actual Official ranking (36
  eligible rows in the observed fixture) across two pages; isolated rerun passed in 47.33 s.
  Runtime source did not change between that run and the assertion correction.
- Separate local sport proofs: 20 real W52 matches + 60 replay commands, 40 shared-slot matches
  + 14 replay commands, six calendar-year boundary matches + 58 commands, and exact A/B first
  shared slot on the combined tree (eight full records, same frozen inputs, distinct receipts).
  The full paired fixture checks all 40 complete match records; the reversed-order claim is
  deliberately for its first eight-match slot. Preserve the earlier mixed-duration order test.
- Independent scopes include two full Draft promotion formats (9 and 6 matches), K27 with archived
  Draft review, two exact manual branch integrity scenarios, 14 adjacent compatibility and recovery
  passes (+ one Windows-only skip), and the unchanged legacy Saved v2→Gen II migration control.
  No current Windows, real FAX, external Package rights, whole multi-Branch portable admission,
  nor production Fast CI Final activation claim.
- Publication and review destinations: product branch `dot/phase10f-native-20261217` / #2257
  checkpoints, [same early slice and explicit lineage checks](https://github.com/Jasmetk0/squash-tour-beta/pull/2257#issuecomment-7814505358),
  and [review checkpoint with independent bench/CI refs](https://github.com/Jasmetk0/squash-tour-beta/pull/2257#issuecomment-7814792785).
  Benchmark and CI studies are separate, not product ancestry.

## Assignment closure matrix

**COMPLETED** means implemented and exercised for the scope stated. **PARTIAL** means a real
subset, an independent prerequisite, or an unfinished/unauthorised broader path. **BLOCKED** means
a specific product/environment authority or evidence dependency, not an invitation to bypass it.

| Phase 10F | Status | Implementation, evidence, and remaining edge |
| --- | --- | --- |
| 1 · integration | COMPLETED | Exact isolated successor / immutable review units, owners #2257/#2261/#2258 stay separate. Original branches preserved. |
| 2 · full manual Edition life cycle | PARTIAL | Exact compatible reviewed synthetic source: incomplete Draft → Save/restart → repair → schedule → public announcement → existing Entry/Draw → actual matches → points → cold reopen/replay. Arbitrary Calendar/Package editing or promotion unsupported. |
| 3 · Nastavit později | PARTIAL | Typed missing/invalid/unresolved/optional requirements and links to the affected operation / editor; unrelated Week Advance stays available. A new object type still needs its own Master-backed adapter. |
| 4 · attention | COMPLETED | Derived internal Admin views and repair, no persistent novel notification system. Real restart, two-career isolation, unrelated transition, Restore of the source state. Policy for global follow/read/dismiss remains separate. |
| 5 · versioned templates | PARTIAL | New approved synthetic geometries use frozen source versions and existing contracts. No dynamic third-party loading, licensing, or general reviewed package editor. |
| 6 · larger geometry | COMPLETED | 20 actual games (8 Q + 12 Main), seeded BYEs, four feeders, Save/cold restart and independent replay with S2 W1 publication. More historical geometry, group and hybrid formats are separate. |
| 7 · mixed schedule | PARTIAL | Existing mixed-week proofs still distinct. Exact versioned padded pair: 40 games/six frozen shared slots, serialized distinct fields, Q→Main, results and cold replay. No arbitrary mixed calendar admission. |
| 8 · Q/Main across seasons | BLOCKED | Master §6.8 explicitly forbids one pre-alpha Edition crossing W→W1. Real command/CLI rejection; W52→S2 W1 **publication** after same-season play remains tested. A newer explicit Product Owner change to the Master is required to implement play. |
| 9 · dense season | PARTIAL | 256 players/36 matches across a full W52 year; 128 players/40 matches in a late W52 fixture; 512 players/40 matches at W4. The 1,000-player arm verified 24 matches only. These are not reference FAX or ATP workloads. |
| 10 · multiple seasons | PARTIAL | Crossed into season two with published ranking, cold/older Restore and anchor-free verification on generated fixtures. Full second dense season / longer target-scale costs remain open. |
| 11 · attribution | PARTIAL | Reproducible traced generated season with separated Python/engine/history/SQLite/codec and operational costs as instrumented. Disk profiler reflects isolated local filesystem, not Windows SSD or true production resources. |
| 12 · optimization | PARTIAL | Opt-in archived-match batch saves repeat event decoding with matching full records, unchanged authentication density and exact bounded input. Default adaptive workers / RNG not changed. |
| 13 · history | PARTIAL | Read-only ranking/publications, player ranking trail, confirmed Edition titles/results/matches and completed-seasons list; boundaries selected by revision/Branch. No exhaustive per-player titles/totals, all-filters, public Viewer, or full late-career read acceptance. |
| 14 · ordinary Branches | COMPLETED | Manual and Tour reviewed historical Fork/Restore; primary/child history checked independently, exact retries, repeated manual branching and preservation of old signed bytes. |
| 15 · graphical transport | BLOCKED | #2207 owns grouped archive/policy. Existing same-runtime transport exercised after manual Restore; whole multi-Branch input fails closed. Catalogue import ownership, destination and compatible exact format must be reviewed together. |
| 16 · compatibility | PARTIAL | Physically older synthetic raw DB opened unchanged and used for new exact manual Fork. This is not permission to accept a different producer/runtime archive manifest. |
| 17 · test efficiency | PARTIAL | Scoped collection compared locally with actual execution and fixture/phase checks. Keep default until exact lowest-cost hosted acceptance and inventory review. |
| 18 · Gen I retirement | PARTIAL | Keep shared sport rules and tests, live stock features and legacy-only migration/rollback waiting for replacement. No removal of protected historical or live contracts. |
| 19 · Fast CI | PARTIAL | Local negative ownership/attempt/selector cases, exact native integrated tests and documented deployment order. Mandatory hosted check and protected settings unchanged. |
| 20 · evidence handoff | COMPLETED | This matrix distinguishes implementation/control/blocked scope. Graphical import, real Windows, private reference #2261 and Master-disallowed play are not claimed. |

### Carry-over gates from Phase 10E

- **2 Windows** unchanged: actual authorized Windows/NTFS, long and non-ASCII path, sharing,
  recovery at real interruption. The Linux tests and [runbook](GEN2_MANAGED_RECOVERY_ACCEPTANCE.md) do not substitute.
- **8 / 17 historical views** expanded (Manual Branches plus Tour publications/results/players), but not
  exhaustive analytics. **10 / 11 Draft and attention** now have a real reviewed promotion path plus
  operation-specific attention, not a universal object lifecycle or read/dismiss policy.
- **12 / 14 / 15 / 19 geometry, calendar, density and scale** expanded with exact synthetic proofs; historic
  package rights and actual FAX loaded responsiveness remain open. **13 / 16 schedule/time and expiry** keep
  same-season Edition boundaries; tournament weeks cannot cross seasons in pre-alpha.
- **18 transport** same-runtime/copy-based only. **20 optimization** only measured narrow surfaces.
  **22 Test Suite and 23 legacy:** independent review/hosted proof precede activation/removal.
- #2261 remains its own reference FAX cold-response hold. No private career, checkpoint transfer or synthetic
  substitution. #2258 remains historical source and licensing owner; #2207 remains archival transport owner.
