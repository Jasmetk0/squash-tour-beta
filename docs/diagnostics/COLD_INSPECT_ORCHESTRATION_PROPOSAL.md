# Cold Inspect orchestration — technical proposal (2026-12-01)

## Status / dependency

Stacked on the exact final #1959 HEAD `af3762cbaded50fc8b3422394d4f7a639365ecfa` (parent branch `diag/tour-inspect-scaling-20261201`). #1959 is open, not merged; buuk is `4394afc6da0307b7889eb69c4553b49971ae43bf`. The owner authorized this stack instead of waiting for merge. This Draft is intentionally not targeted at buuk. Do not merge either PR here. After parent integration, rebase/retarget this stack only with technical lead authorization and re-run final-head evidence.

Diagnostics and exact artifacts: [handoff at b57c124](https://github.com/Jasmetk0/squash-tour-beta/blob/b57c124880e01f671de5949f186e76e67ec9bbf9/docs/diagnostics/COLD_TOUR_INSPECT_20261201.md). Baseline A = af3762c; B = A plus exactly one candidate; diagnostic scripts live on the independent diagnostic branch. No candidate production code in this proposal commit.

## Evidence

Five real fresh-process HTTP GETs each: W12 median 113.901s (113.573–115.009), W15 147.572s (147.064–149.289); all ten exact HTTP JSON and physical history matches. W15 5/5 exceeds normal 120s; median peak RSS 5322.430 MiB. Need ~18.7% lower HTTP wall on that host for the goal; startup time additional. Independent runs on different hosts cannot be combined as matched A/B.

W15 instrumented phases: canonical.verify_text 189 calls / 17.809s CPU, cold prevalidation inclusive 111.139s, release_snapshot_saved_text 375 calls / 9.385s self relative to measured children, physical.flatten 136 calls / 15.926 Gi-character-equivalent output. These counters count repeated visits; not exclusive independent costs or promised savings. Scope-level identity screening: 0 event-cache hits, ~1.16s slot snapshot potential, 58 unique MatchEngine inputs, 86/96 gates already reuse existing replay evidence, two legitimately different replays. Reject those cache/replay shortcuts.

## Actual orchestration

`SimulationPersistenceRepository._prevalidate_cold_global_lineage` discovers unproven metadata, retains rows and drops large payloads; proves each raw canonical text oldest-first including HEAD, reusing predecessor as reference. It releases each ancestor via `release_snapshot_saved_text`; only latest reference/limited process cache retains full text. HEAD replay seeds exact actual replay evidence. Horizon boundaries may seed additional replays. `_prevalidate_unproven_oldest_first` loads each ancestor again, `bind_refreshed_text_digest`, runs complete original validator and releases text plus parent. The routing `_shared_decode` calls PROOFS.prove, so the first pass's canonical verdict/layout generally is lost on release and the second pass must prove again. Then ordinary lineage walk calls the same validator and verifies run, sequence, fork reachability, requested payloads, change summaries; completed transaction-local metadata proofs already help it. Preserve all those final gates.

Existing #1841 bounded-memory strategy intentionally releases texts; removing release or retaining all decoded trees is not acceptable. #1875 experiments on physical graphs, layout sharing/relocation, chunk comparisons and hash operations showed mixed end-to-end results; do not reproduce or change their algorithms. This proposal is solely a lifetime/phase-handoff question.

## Candidate 1: bounded detached canonical-verdict handoff

Question: can an existing successful prewarm proof be transported WITHOUT retaining its text, bound to the exact actual row in the same unchanged SQLite read snapshot, then reattached to the exact freshly verified string for second-pass validation?

**Design, conditional on measured feasibility:**
- During existing prewarm, after the current verifier returns a genuine proof of the actual materialized row, record a small operation-private ticket for that row. Capture only existing layout metadata (no new layout algorithm, no re-encoding), the actual full-text digest already computed/bound by existing physical reader/release path, length, exact Run/revision, row signature and current physical snapshot generation. Do not hold the text, raw bytes, mutable decoded values, ORM row or proof object via the ticket. No new persisted fingerprint or physical source proof.
- Use the existing snapshot identity/invalidation mechanism, not a new transaction key scheme. Capture only if the physical reader has authenticated actual row and exact digest, and the bound current string is the same one actually proved. Only an internal constructor may produce a ticket. Never accept caller-supplied digest in isolation, a declared content hash, or an arbitrary layout. If existing digest binding cannot supply the exact validated string safely without changing physical hash operations, abandon this design.
- At oldest-first reload, use the existing materialization, refresh binding and current-row check; require same live session + transaction/generation, exact row/owner, actual freshly bound text digest/length equal to ticket. Require exact identity of the refreshed string in the physical digest memo, NOT just ORM attributes. Consume ticket only once. If anything differs, not canonical, missing, oversized, malformed or writer/nested transaction changed, do ordinary prove; no changed verdict. Existing component, content hash, dependency graph, origin, terminal/closure, owner, source/reachability and lineage gates always run. No semantic validation proof crosses a stage from a mere canonical verdict.
- Important: existing Layout.same is relative to the specific prewarm reference. Only reattach a reference if the immediately previous reattached proof is bound to the exact predecessor ticket/reference. Otherwise do not inherit span hashes or decode-sharing reference; use ordinary fallback where sharing would be lost. Never use same flags with an unrelated reference. Use the existing canonical algorithms unchanged. Detached tickets need proof-owned immutable/scope-private metadata; audit ownership and any mutable layout use before coding.
- Hard cap on retained metadata and entry count, with deterministic fallback and observable budget metrics; account for full reachable layout objects/containers, not just number of tickets. No process-global ticket retention; clear on scope exit or any invalidation/failure. Keep release behavior exactly intact. Measure total live objects/RSS, actual ticket size, budget hit/evictions. The possible saving is the redundant canonical proof construction, not physical materialization/authentication. If this forces new canonical layout/hash algorithms, coordinate with #1875 first rather than independently changing them.

### First validation of feasibility (no production patch)

Observe the existing prewarm and validation stage calls at exact A, count which second-pass proofs are new vs existing, match current actual digest / revision and prewarm verdict through existing digest-binding observations, estimate retained layout size via recursive deduplicated Python object census without keeping layouts/text alive, check reference continuity, calculate CPU spent in repeated proof creation. Report direct and exclusive limits; do not count layout census overhead as baseline. Inspect actual byte-binding paths and current snapshot cache clearing. If sufficient opportunity and bounded metadata feasible, implement candidate 1 ONLY; if not, report no candidate instead of forcing a patch. An alternative full HEAD decoded payload handoff would retain a large mutable tree and risks ownership/RSS, so not selected. Removing the standard lineage walk or its current-row check is not selected.

### Regression / A/B gates

Test reattachment only after genuine canonical proof + exact actual fresh read; changed actual text including same-length noncanonical bytes, wrong Run/branch/revision, wrong connection/session/snapshot generation, direct SQL write/savepoint rollback, pending ORM change, fallback, reference mismatch, budget/eviction and proof scope exit. Cover existing v1 and v2, malformed history reason, fork/restore/horizon and closure. Compare full deterministic HTTP JSON; all physical Saved v2 revisions/nodes/audit/storage, exact Save receipt except two documented timestamps, explicit Save and fresh restart. Assert no changed API timeout. A/A already preliminary at A; matched same-host alternating A/B, goal 5 each, W12 & W15, fresh copy/process, measured startup and HTTP wall/CPU/RSS. Subsequent warm/draft/Execute/Save/restart; if meaningful, full W13/W16. No merge or speed claim before verified results.

## Open decision

This is a technical proposal, not a proven implementation. The full performance target likely needs additional coordinated architecture work; even eliminating all duplicated canonical proof computation alone may be insufficient. The technical lead should verify boundary with #1875 and review the exact proof lifetime/invalidation design. No production changes have been made.


## Feasibility evidence — detached full layout handoff rejected

Run [46682584997](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46682584997), exact A af3762c. Both jobs succeeded. Independently downloaded ZIPs match GitHub SHA-256 metadata, ZIP integrity checked; physical before/after equal, complete HTTP JSON hashes equal prior observations.

| | W12 | W15 |
| --- | ---: | ---: |
| Artifact | 15507885800 | 15506371597 |
| Prewarm actual verifications | 76 | 95 |
| Prewarm observed CPU (s) | 10.0245 | 11.3557 |
| Oldest-first actual verifications | 75 | 94 |
| Oldest-first observed CPU (s) | 9.7550 | 10.5086 |
| Same actual SHA / exact digest memo binding / exact refreshed identity | 75/75 each | 94/94 each |
| Sum per-proof layout graph footprint for ancestors (MiB) | 605.179 | 943.195 |
| Max individual proof including HEAD (MiB) | 16.272 | 20.489 |
| All prewarm layouts incl HEAD, summed nodes | 4,693,520 | 7,276,436 |
| Instrumented HTTP wall (s) | 154.104 | 184.421 |

W12 ZIP SHA-256 8c4ebcdefaf9c4c6b94e43a05c804eaa185544369f94b86af15e76a5551eb9ef; W15 78b5b74c6681e9c48c0c0ae158ef6a33d03b02bddf6b3c358090789a7de6f977. Response digests respectively 728f0b81ebb49a853b57dccf85589453f2e2c3b83b3a54e982a9c8594dea64cc / 49f135f2a571e0fa5a0de802fe3a2c4cd6343c40376c64b4ba18e43a714afc71.

Size census recursively deduplicates within one layout but sums across proofs; shared metadata across proofs may be counted multiple times, excludes tickets and text, not actual incremental RSS. These are conservative budget calculations, not a memory benchmark. Oldest-first repeated-proof CPU is instrumented and is not equal to saved wall time. No layout cache was implemented. A deterministic contiguous oldest prefix budget (preserves consecutive predecessor continuity) gives:

| Budget | Eligible ancestor count W12 / W15 | Observed repeated verify CPU W12 / W15 (s) |
| --- | ---: | ---: |
| 32 MiB | 17 / 17 | 1.494 / 1.209 |
| 64 MiB | 24 / 24 | 2.476 / 1.982 |
| 128 MiB | 34 / 34 | 3.540 / 2.746 |
| 256 MiB | 48 / 48 | 5.450 / 4.296 |
| 512 MiB | 68 / 68 | 8.686 / 6.943 |

Even a hindsight greedy selection with 128 MiB accounts for only 5.273 / 4.233s of observed repeat CPU, before discontinuity/fallback/retention/lookup costs; not an implementable policy justified by this data. Full retention could require substantial RAM and would still not close the ~27.6s W15 HTTP gap on the timing host. A compressed/shared layout representation would intersect #1875. Therefore reject full detached layout cache as the principal optimization; do not make a new layout/hash algorithm or weaken the exact-string canonical verifier. Exact snapshot binding was encouraging, but not a proof of safe ticket reattachment.

## Alternative orchestration screen: one oldest-first validation pass (conditional)

Investigate a different scheduling choice using only existing validators/scopes: after ordinary cold metadata discovery, recognize HEAD with existing routing gate, then run ordinary oldest-first complete revision validation with existing authenticated parent prefix/replay evidence and shared decode scope. Let the unchanged standard lineage walk validate HEAD and all requested records afterwards. This removes the separate speculative canonical prewarm and HEAD/boundary component replay as a package; the latter are pre-seeding work, not the mandatory revision gates. Horizon changes still go through existing exact-value and prefix authentication; never assume a prefix is compatible. Do NOT bypass current-row checks, content hashes, component/owner/dependency/origin/closure checks, source reachability or standard lineage validation. No writer sessions. Original fallback on errors. This is intentionally a diagnostic hypothesis, not a production patch: skipping HEAD pre-seeding can increase strict redecoding/replay, repeated hashing, or memory, and change error ordering if fallback is mishandled. It differs from #1875's sampled prewarm (which retains the HEAD-first architecture). Test against exact pinned A using fresh actual W12/W15 snapshots and independent processes; compare full response/physical history, bounded memory and elapsed/CPU. Stop if clearly regresses. Only if promising and independently reviewed should production implementation and full regression/ABBA follow. Keep all diagnostics outside the stacked PR's production diff. No speedup claim.

Screen launched: [46684160916](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46684160916), workflow `552c93a18cf4edaf4e406c4550711ac1f3aa3509`, diagnostic pin `91644ab1934ea9b9ab999d0644e57cad0d6196e6`, A and B checkouts both exact af3762c, B receives one diagnostic-only source substitution in repositories.py. W12 AB, W15 BA, one pair per depth, same runner per pair, independent verified copies/processes, 8-minute per-request diagnostic stop bound, standard 120s acceptance remains. Reports exact diff, full JSON equality, physical history before/after, input hashes, RSS, CPU, timing. This is a feasibility screen only; not production correctness/acceptance or an implementation on #1967. Both jobs in progress at last verified workflow query. Parent #1959 unchanged; #1967 still Draft, only proposal documentation. If clearly worse or incomplete, retain original order and document result for technical lead.


## Oldest-first screen: interrupted, not a valid A/B result

Run 46684160916 completed with both jobs failed (runner shutdown, exit 143; no artifacts uploaded). W12 A logged HTTP 200 / 89.943s wall / 88.287s CPU / 4459.406 MiB peak RSS / full response SHA 728f0b81ebb49a853b57dccf85589453f2e2c3b83b3a54e982a9c8594dea64cc, then the job was interrupted without a completed B. W15 B (first in BA order) was interrupted before any COLD_RESULT; A did not run. These are log-only observations, not a validated paired comparison. Do not infer OOM from SIGTERM, nor claim a candidate speedup. Candidate oldest-first without HEAD pre-seeding might accumulate parent payloads because the ordinary validator materializes authenticated parent prefixes and stores full records in snapshot memo (whereas seeded replay usually avoids that path). This is a source-based risk hypothesis, not a measured cause of shutdown.

One smaller W09 guarded pair launched: [46685688442](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46685688442), workflow be9a76d070b95184e5674af72d010437ea6d494a, diagnostic pin bd8f552fea23992f65dfc04448db8b7f1b0d1586. Exact A and the same diagnostic-only order substitution, AB on one runner, fresh verified copies. Guard commit 31c1c8d14cfb0da5ef395ae2c031631655dc209d samples process RSS/HWM and host available memory every 0.25s, prints progress every 10s; stops at sampled 5632 MiB process peak, host MemAvailable below 1536 MiB, or 240s diagnostic elapsed, records reason and returns 86 for guarded stop. API server is a thread in same process; this guard is outside production, not a change to the standard HTTP limit. It does not guarantee protection from all runner shutdowns or host OOM. Evaluate report and exact response/physical equality; if guarded stop or substantial regression, reject alternative ordering and hand technical lead concrete evidence. No rerun of heavier W12/W15 until smaller case justifies it. Parent #1959 unchanged; #1967 still proposal only, no production patch.
