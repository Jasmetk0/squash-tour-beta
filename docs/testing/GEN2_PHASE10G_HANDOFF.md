# Phase 10G · native Gen II Linux follow-through

Pinned baseline: `2b882c273a64ec9b05e13d572ac59c12bacbe0c0`.
[Lead review and acceptance boundaries](https://github.com/Jasmetk0/squash-tour-beta/pull/2257#issuecomment-7816073274).
Only generated test data and disposable local SQLite copies. Windows/NTFS is deferred by
the Product Owner, not treated as either a Linux blocker or platform acceptance. No default
RNG, hosted workflow, permissions, archival ownership, licence, or protected branch changes.

## Product review order

1. **Shared Package projection:** move the existing entity-snapshot/fingerprint algorithm to
   the pure Run Package domain. The stock application and native creation call the same
   function. No stored shape or fingerprint changes. The stock package/reopen and independent
   Gen II creation/replay checks ran together; this does not remove the remaining SQL-backed
   stock or migration facilities.
2. **Draft repair and padded promotion:** the existing, exact server-owned padded Category
   now has Draft→Schedule→announce→Entry authority. The Draft restarts as a private source
   projection, cannot edit the Package, and has no implicit draws or field. W4 Entry binds
   the exact reviewed source; the planned shell still holds no match authority. The Admin
   supports the reachable Round of 16 award and optional prize planning. Empty means unknown,
   not zero; an invalid currency links to the field and blocks only the affected operations.
3. **Match reads:** strict bounded decode reuse within one exact authenticated Saved revision;
   no cross-revision cache or weakened validation. [Managed read-only API and UI](GEN2_MANAGED_SAVED_MATCH_DETAILS.md)
   show at most eight selected results/50 rallies each and page one long rally log. Cold reopen,
   sibling independence, exact shared ancestors, Restore and invalid ID/offset cases are covered.
4. **Schedule composition:** [reusable reviewed campaign source](GEN2_REVIEWED_QMAIN_CAMPAIGN.md)
   accepts 2–12 non-overlapping windows using four existing sporting templates. No ad-hoc
   per-edition runtime. Real eight-Edition/79-match W52 campaign verified actual players, shared
   slots, BYEs/seeded Q/Main, repeated player participation, cold restart and independent replay.
   This is typed, code-reviewed synthetic composition, not arbitrary package editing in Admin or
   acceptance of third-party ATP/FAX data. Master §6.8 still prevents an Edition crossing W→1;
   calendar-year rollover and later ranking publication are separate and unchanged.

## Independent evidence

- **Saved IDs and sporting reproducibility:** [controlled 64-player W52 and exact repeated-ID proofs](https://github.com/Jasmetk0/squash-tour-beta/commit/5d6502e0d0a7a19dc1b83a2c67df46de1c6ef574).
  Only the valid Save UUID namespace moved; the native opening, source, identities, fields
  and all 36 match seeds were identical. The immutable slot/checkpoint hash diverged during
  the first W4 slot; first physical values diverged at W5 because development consumes the
  checkpoint hash. The two full years had 1,930 versus 1,932 rallies, five different match
  contexts, and 82 anchor-free replay commands each. A third fresh run using the exact same
  UUIDs matched 12 full records, receipts and physical values in the smaller control.
  The original 1,931/1,930 artefacts were not recreated exactly. Master §17.4 guarantees
  reproducibility from the same Saved starting state and command, not using just the same
  opening seed after distinct Save identities. No RNG policy change or rewriting of history.
- **[Strict Saved batch proof](GEN2_STRICT_SAVED_MATCH_BATCH.md):** on the exact same 128-player
  40-match immutable database, cold ABBA medians 108.27→6.76 s (~16×), full record hashes
  unchanged, the same 198 authenticated blobs / 803,336,098 verified decoded bytes, zero
  writes. This is core retrieval, not HTTP or whole-engine time. After real Fork and Restore,
  concurrent original/child requests returned identical exact known records in requested
  order, and a pre-Main Saved revision exposed only its 16 actual qualification matches.
- **[Existing optional C++ writer](GEN2_CANONICAL_LINUX_PHASE10G.md):** 9.31→3.41 s encoding
  only (2.73×) on three parsed, authenticated slots (26 played matches). V-A-B-B-A-V, exact
  saved bytes on every iteration, 13 existing policy/ABI/fallback tests, 175 MiB peak process
  memory in this diagnostic. The verify mode ran both encoders and took 12.48 s. Neither
  this change nor the scoped API redefines defaults, integrity or whole-engine speed.
- **[Local scoped-suite parity](https://github.com/Jasmetk0/squash-tour-beta/blob/a7611508acaf60273e94ffcda8a2ed8618bfc6c4/docs/testing/GEN2_PHASE10G_SCOPED_EXECUTION.md):**
  all 5,779 critical IDs remained in the exact ordered plan. The seven expensive shared-W52
  cases and all 21 setup/call/teardown outcomes produced identical fixture and phase hashes;
  local pytest wall 144.96→84.29 s. A second 49-case scheduling/ranking sample matched all
  147 phases (67.48→6.53 s); it is cheap-case/discovery-dominated, not a hosted or whole-suite
  speed prediction. An earlier interrupted comparison is recorded separately, not averaged in.

## Local product checks

- Real isolated backend checks: 4 Draft/promotion cases (including 20 real padded
  matches and optional-award findings), 7 stock Package / native creation controls,
  5 integrated final tests for real managed history and campaign authoring refusals,
  and 41 strict match membership and decode boundary regression checks.
- Real Chromium padded Draft→Schedule→Entry saw 20 matches, four actual qualifiers, cold
  Save and exact published W5 ranking; anchor-free replay. The match history Chromium
  smoke on the first reader slice showed two authenticated tally/rally pages after cold
  reopen with zero writes. The final pinned TypeScript/Vite build succeeded. The exact combined
  build passed two real Chromium/HTTP/SQLite journeys (172.61 s): the padded Draft from review
  through points, and the managed Tour/Fork/Restore journey including bounded rally pages and
  signed game scores. The complete final Vitest suite was green: 4,289 tests in 423 files
  (169.19 s); focused TypeScript and all 30 focused Vitest checks also passed.
- A previous raw browser launch failed before page load with a pipe reset under shared
  load; later bundled browser acceptance used the existing local Chromium harness. Scope
  is managed Gen II Admin only, not public Viewer.

## Scale and recovery evidence

- **[1,000 players / all 52 weeks / six Editions](https://github.com/Jasmetk0/squash-tour-beta/blob/d5d5a8edd93f1f7847f3bbdb313d5e04ce5ae1ef/docs/testing/GEN2_PHASE10G_SCALE_RECOVERY.md):**
  the initial traced play reached W31; a later server received SIGKILL (-9), not an HTTP
  deadline. The trigger could not be established; a host memory coincidence, without a
  per-process kernel receipt, is not proof of OOM. Authenticated W33, the latest actual
  Saved state, retained all 45 original signed revisions and no draft commands. A
  WAL-aware backup preserved that prefix, and ordinary cold process segments continued
  the same owned Run to S2 W1. The source SQLite and WAL bytes stayed unchanged.
  Final: 36 real matches / 1,797 rallies, 71 Saved revisions, 82-command anchor-free audit
  and all 36 complete match hashes. Resume counted 145.316 s to final Save, 160.517 s
  including cold verification, and 327.492 s with audit and individual full record checks.
  This is completion after a controlled continuation, not a continuous-process or FAX pass.
- **[Two actually played seasons](https://github.com/Jasmetk0/squash-tour-beta/blob/aabe075ca39c2f0f32effe618c45c201627a2345/docs/testing/GEN2_PHASE10G_TWO_PLAYED_SEASONS.md):**
  independently generated 64-player W52, 16 Editions / 158 actual matches, S3 W1 cold
  equality and 87 current ranking contributions after S1 awards expired. 149 Saved
  revisions; 28,868,608-byte SQLite on cold reopen, versus 14,266,368 at S2 W1.
  Independent full replay: 180 commands / 148 successor revisions. This demonstrates
  repeated actual sport, not just mostly empty calendar rollovers or a two-season
  acceptance of the 1,000-player source.
- **Measured bottleneck:** in the 1,000-player resumed trace (147 actual HTTP requests),
  exclusive per-request thread CPU 107.947 s; strict event validation 25.951 s, ledger
  serialization 21.115 s, history projection 8.679 s, verified inflation 5.333 s, and
  MatchEngine 1.426 s for the 12 actually played matches in this segment. Percentages
  depend on the sampled workload, and do not predict a production-scale speedup.
  Raw match batching amortizes repeated decoding of identical authenticated events;
  the optional C++ writer is relevant to a different measured slice.

## Closure matrix

| Task | Result | Boundary |
|---|---|---|
| 1 · determinism | Mechanism verified, versioned choice remains | Exact repeat is deterministic; independent Save identities can affect later development without changing match seeds. No unapproved correction to old histories. |
| 2 · historical retrieval | Scoped Admin adoption verified | New managed batches retain exact branch/revision/record guards; public Viewer and arbitrary import remain excluded. |
| 3 · scale | W52 completed with replay and all records | One segmented recovery from a killed Linux process; unknown signal origin, no clean unbroken host result claimed. |
| 4 · more dates/editions | Verified | Real 8-Edition year and 16-Edition two-year sequence, not arbitrary package shapes or cross-Season play. |
| 5 · multiple played years | Verified at 64 players | 158 actual matches across two years, current/expired ranking checks, restart and audit. Not 1,000-player multi-year. |
| 6 · performance | Measured independently | History raw-read crossover and C++ encoding-only crossover; no whole-engine/default speed claim. |
| 7 · sport architecture | Expanded, bounded | Reusable native templates and source graph available; visual authoring of arbitrary calendars and #2258 historical/package rights pending. |
| 8 · Set later | Expanded | Padded format, exact source gates and optional money repair; not general public package editing or global notifications. |
| 9 · history | Expanded | Exact game scores, rally pagination and completed season/ranking controls; no generalized statistics portal or public authority switch. |
| 10 · CI | W52 local fixture pair verified | Seven shared-fixture cases and 21 phases matched; total local pytest 144.96→84.29 s. Nothing changed in hosted workflow, defaults or branch requirements. |
| 11 · Gen I | One dependency removed | Shared pure entity snapshot; remaining migration/recovery adapters and related tests are intentionally retained. |
| 12 · integration | Isolated review handoff | No merge; #2207, #2258 and real reference #2261 retain their respective holds. |
