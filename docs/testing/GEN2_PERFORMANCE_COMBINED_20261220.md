# Gen II combined performance review candidate — 2026-12-20

**HOLD / review only. No merge authorized.** The product owner decides the eventual integration path. This is a source composition, not a merge into buuk. Do not integrate both this composition and the same individual PRs.

## Exact provenance

Base: #2323, `5ce0553069231052592beb9b186bde518f5f2e88` (itself 262 commits ahead of checked buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68` at composition time).

| Source | Frozen head | Focus |
| --- | --- | --- |
| #2324 | `4860a893af99eae102bf7f8b7db3be55af1255df` | Authenticated Edition batch history |
| #2325 | `c458b19297ca4864e878ca08e510d19d419010f3` | Roster/effects and logical vs physical match counts |
| #2326 | `b46c14007db7bcd1383d69f4da8844b08d607954` | Bounded verified window decode |
| #2327 | `eeb231d80b21ec4e19a968de082f47a583ee7bd3` | Stale replay graphs and L5 encoding retention |

Sixteen distinct paths copied as the exact source blobs. All four sources also edit `runtime_l5.py`. Each of its individual GitHub unified patches was reapplied to the exact common base and compared byte-for-byte to the fetched source head. Its ten original-base hunks have disjoint context ranges and were composed in base-line order with strict context checks. No conflict resolution or unrelated production edits. The base, source branches, and ongoing #2324 profile are untouched.

## Existing independent evidence (not combined acceptance)

- #2324: independent focused checks succeeded; the 1,040-player cutoff ABBA job [50663094136](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50663094136) is still generating the common cutoff. No large speed claim.
- #2325: [50665409841](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50665409841), 28 passed; exact two-Finals Saved identity. Superseded intermediate count-only change failed parity, now fixed including closed K-25 summary. Fold 4.1603 -> 0.3400 ms and sequence probe 7.6522 -> 0.02082 ms are isolated operations.
- #2326: [50665838707](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50665838707), 24 passed; exact Saved and Restore identity. 32 MiB logical blob read traced peak 33,985,298 -> 2,764,481 bytes.
- #2327: [50666565835](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50666565835), 26 passed plus paired exact Saved identity. Synthetic cache retention 256 -> 128 MiB at private step boundaries. The small canonical FAX probe did **not** exercise real v2 encoding eviction. Additional real Saved v2 forced-eviction and unit contracts [50666999316](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50666999316), 7 passed. No full-career memory or speed guarantee.

## Combined gates

1. Run focused contracts for each change and actual two-Finals native career, Saved restart and Restore. Independent same-seed base/candidate processes must reproduce exact Saved root, revision ID, ranking fingerprint, match totals, Finals and Restore identity.
2. Run real v2 encoding eviction regression, closed-history tamper/absence checks, native Finals acceptance and Saved-count contracts. Use bounded, synthetic non-private fixtures only.
3. After combined correctness, measure a representative overlapping-edition FAX window with the same frozen initial checkpoint in isolated processes, record elapsed/CPU, parent and worker memory scope, database and WAL sizes, exact Saved identity and all sporting counts. Start no redundant full-season run until the ongoing #2324 long profile is accounted for. The 128 MiB encoding retention cap is provisional and may trade CPU for memory.
4. Approval and full integration stack review before buuk. This composition is not authorization to merge any source.
