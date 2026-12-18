# Phase 11A: where the generated native FAX W2 cold audit spends time

This is one instrumented, query-only Linux cold audit of the published
W2 proof's exact 15,835,136-byte primary. Source SHA-256
`8ca1192e2e4d491291ce78d5921ff7e403da9f54e7609ef250e8530cfdfe086c`,
head `saved-phase11a-native-test-w2`, root
`b21142421a8eff67b03f92830027d8c7720288be847717855c978d11b09bb3de`.
It re-executed the 13 commands from the 9 setup revisions, no anchor, no
writes and no source-byte change. This is diagnostic, not a hosted CI or
production FAX result, and not an A/B performance claim.

- **130.590 s wall / 130.108 s CPU / 827,112 KiB peak RSS.**
- Re-execute stage: **86.883 s inclusive**. The instrumented 86 MatchEngine
  calls account for 13.164 s of that stage, not total replay.
- Setup-prefix reconstruction: **24.356 s inclusive**, including the
  opening frame input at 6.304 s, Draw projection at 5.035 s and prestart
  projection at 3.793 s.
- Physical ledger and checkpoint walks: **2.614 s** and **4.097 s**
  inclusive, respectively, measured as separate sibling calls; less than
  5.2% of total. Re-executed header comparison: 0.260 s; K-27 audit: 0.142 s.
- Nested measurements are not additive: 649 inflations of 121 unique
  digests used **5.633 s inclusive** across all phases. Single-row SQLite
  blob body reads used **0.093 s**. Reuse counts alone are not evidence of
  a disk bottleneck or a reason to weaken any check.
- Draw adoption used 14.488 s in total, and the two no-match result
  confirmations 14.809 s. The last two-match slot still took 8.170 s.
  Approximately 60 s of Execute wall time is exclusive of the instrumented
  narrower functions and cannot yet be attributed to one function.

## Prioritized follow-up

Investigate the repeated exact Saved Draw proof in experimental W1 before
changing generic decoding. A narrow candidate can eliminate duplicate
`_w1_due` evaluation within one synchronous service preparation, keeping
the same scoped owner/root validation and complete original sport proof.
Do not cache typed mutable payloads across commands or heads. Next look
at existing result projections and actual cache misses in tournament
completion, then canonical slot serialization only if a focused
measurement justifies it. Do not duplicate #2261 production work.

The original audit was not shortened, and this result does not select a
different default, an anchor, a timing policy or a CI threshold.
