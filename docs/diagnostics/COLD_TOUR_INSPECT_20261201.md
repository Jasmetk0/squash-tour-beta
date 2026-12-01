# Cold Tour Inspect — preliminary diagnostic handoff (2026-12-01)

## Status and scope

#1959 HEAD `af3762cbaded50fc8b3422394d4f7a639365ecfa` is Ready for review, not merged at last verification; `buuk` remains `4394afc6da0307b7889eb69c4553b49971ae43bf`. No new production branch or patch until #1959 is actually integrated. This diagnostic branch was already preserved separately from #1959. Existing source and tests remain untouched. Re-read AGENTS and PRE_ALPHA_TEST_POLICY / PRE_ALPHA_PERFORMANCE_MEASUREMENT. No change to 120s acceptance limit.

Prior #1959 evidence: cold GET 145.713s after-W15 and final restart 172.010s after W16; earlier inclusive lineage/world phases 89.255/129.291s (cold wall 98.691/141.043s) for after-W12/15. The wide lineage phase is not an exclusive bottleneck and must be decomposed. Peak RSS 4372/5416.5 MiB vs after-response 1949/2317.8 MiB. No cold improvement claimed.

## Verified inputs

Original source artifact 15245414522, run 46076041064, ZIP SHA-256 `00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60` (149394100 bytes). Original expires 2026-12-05 03:18:15 UTC. An independent downloaded archive was verified in the private chat environment and backed up to the owner's private file library. No database was committed, uploaded to public storage, or published anew. The runner currently uses the original artifact; after expiry an authorized private transfer mechanism will be needed. No later verified snapshot found in the giant 46530037050 log-only artifacts.

| after week | players | revisions | bytes | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 09 | 1020 | 53 | 287657984 | 917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977 |
| 12 | 1020 | 76 | 424906752 | 08442ef033da0df1571c80a35f32f145460fea03cfddcfa74f851d17c4dde9ee |
| 15 | 1040 | 95 | 532959232 | 3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304 |

All three were independently extracted, each hash/size/HEAD checked against manifest, SQLite quick_check returned ok. Runner repeats these checks on independent copies; exact physical Saved v2 revisions/nodes/audit/storage are compared before/after read-only GET. Inputs remain unchanged.

## Coordination / overlaps

#1875 (47beee7a) covers physical graphs, canonical layout sharing, streaming hashes; isolated synthetic improvements did not establish real cold end-to-end benefit. #1907 (1372c318) is exclusive manual Save decode ownership, not cold reader. #1953 (b933fa9d) is segmented live storage, not this optimization. #1957 is merged, already skips ineligible Saved/live fingerprint probe. #1959 is independent compact historical origin reuse. Reviewed additional open #1840 (bounded-memory cold lineage, review record of #1841), #1838 (deferred historical payload), #1837 (oversize resident checkpoint), #1830 (wide DAG flatten), #1829 (readiness/slot projection); do not duplicate these changes. Coordinate if actual observed bottleneck belongs to those tasks.

Source route under examination: admin_calendar_tour.inspect -> CalendarTourService.inspect/_context -> CalendarStandaloneMatchService._context -> SimulationPersistenceRepository._validated_branch_revision_state_in_session -> _validated_branch_revision_lineage_core_in_session -> _prevalidate_cold_global_lineage -> canonical proof prewarm, HEAD replay, oldest-first ancestor validation, ordinary lineage walk. Then decode_prevalidated_calendar_sources, load_checkpoint, live and origin gates, projection. Within lineage there are existing transaction-local proof scopes, decode sharing and explicit historical text release; do not remove or bypass authentication and do not assume repeated visits are redundant.

## Preliminary runs launched

Run [46657992279](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46657992279) at diagnostic workflow `dde675339da32bf49aadad62b12c85f812482cb4`; engine pin `af3762c`, harness `c1513a52ab725c67764ca693c4e262efd7612253`, diagnostics `be9ef7e237a8844b05ab366bf5e7e81f8db5d6b3`. Five independent jobs in progress at last inspection:

- W09 phases 142679543079
- W12 phases 142679543580
- W15 phases 142679543430
- W15 cProfile 142679543734
- W09 tracemalloc 142679543648

Driver: from separate checkouts `engine`, `harness`, `diag`, call `bash diag/scripts/run_cold_inspect_diagnostic.sh w15-phases` (or any of five case names), with runner environment and read token for original artifact. `scripts/diagnose_cold_tour_inspect.py` has observed-inclusive and self-relative-to-observed-child spans, SQL trace counts, returned node-body lengths, direct text/byte argument lengths, strict parse raw/decoded/proven call counts, chunked diagnostic hashes of large raw checkpoint input to group actual identical strings, RSS samples, startup-to-ready/response, exact complete response digest. No diagnostic hashes become authority. Profile mode uses separate service cProfile and exports pstats. Alloc mode separately measures Python traced peak/current. Direct string lengths are lower bounds (not recursively sized dictionaries/models); ASCII bytes exact where applicable; instrumentation overhead and nested spans are not additive. SQL trace counts actual statements, not bytes transferred at the disk layer. No raw database body or response is uploaded. Only report artifacts on public repository; no private backup data uploaded to Actions.

## Next verified checkpoint

Inspect job conclusions and downloadable artifact digests, independently compare response hashes across all modes at each snapshot and physical before/after. Investigate actual hottest functions/exclusive CPU and repeated bytes, not simply inclusive phase ranking. If profiler/alloc fails, preserve failure and use a bounded sample/memory method. Before starting production branch, verify #1959 merged and fetch actual buuk. Recheck all overlapping PRs. Pin integrated baseline A, run uninstrumented A/A fresh processes on one host, compare the pre-merge diagnostic source tree to new base, then select ONE independent safe candidate only with supporting evidence. Record fresh A/B, Save/restart/corruption and unchanged HTTP/history. No benchmark or production patch in this stage establishes a cold speedup yet.


## Preliminary profiles completed — 2026-12-01

All five jobs in 46657992279 succeeded. Independently downloaded ZIPs match GitHub SHA-256 metadata; each physical-before equals physical-after, and complete HTTP JSON hashes agree between modes at the same depth (W09 phases/alloc, W15 phases/cProfile). Engine pin remains af3762c (not yet merged; buuk still 4394afc6). No production source changed.

| Phase observation | after-W09 | after-W12 | after-W15 |
| --- | ---: | ---: | ---: |
| HTTP wall (s) | 64.411 | 95.335 | 127.416 |
| HTTP process CPU (s) | 64.309 | 93.692 | 125.368 |
| process launch to ready (s) | 4.669 | 4.809 | 4.429 |
| peak RSS MiB | 3335.891 | 4453.551 | 5391.664 |
| RSS after response MiB | 1695.312 | 2136.312 | 2480.539 |
| cold prevalidation inclusive thread CPU (s) | 54.375 | 81.541 | 111.139 |
| canonical.verify_text calls / observed CPU (s) | 105 / 9.936 | 151 / 13.957 | 189 / 17.809 |
| canonical.verify_text direct input text Gi-character-equivalent | 5.522 | 11.775 | 18.744 |
| physical.materialize calls / inclusive CPU (s) | 107 / 2.386 | 153 / 4.905 | 191 / 7.548 |
| physical.flatten calls / output Gi-character-equivalent | 53 / 2.818 | 80 / 6.600 | 136 / 15.926 |
| strict checkpoint parser calls / inclusive CPU (s) | 8 / 3.134 | 8 / 3.976 | 8 / 4.468 |
| strict part calls | 24 | 35 | 44 |
| replay.incremental_checkpoint calls / CPU (s) | 109 / 6.611 | 178 / 8.198 | 277 / 11.068 |
| canonical.span_hash calls / CPU (s) | 822 / 2.886 | 1464 / 5.237 | 2106 / 8.147 |
| canonical_hash calls / CPU (s) | 2560 / 6.867 | 3567 / 7.102 | 5064 / 8.255 |
| release_snapshot_saved_text calls / self relative to observed children (s) | 207 / 3.199 | 299 / 6.309 | 375 / 9.385 |
| global origins self relative to observed children (s) | 4.011 | 6.769 | 9.866 |

Different runners: do not infer controlled scaling curve or speedup from raw timings. Inclusive phases overlap; self is relative to observed children, not complete exclusive attribution. Input/output char counters count repeated visits and references, including cache hits, not physical SQLite reads or heap allocations. W15 observed physical node fetch direct output 0.103 Gi-character-equivalent (1240 calls), physical SHA direct input 0.098 Gi-character-equivalent (15202 calls). SQL trace is incomplete: only 4 SELECT, 1 BEGIN, 38-ish statements categorized as "--" in phase summaries because statements with comments and SQLite UDF nested queries are not fully attributed; cProfile shows 2123/1334 sqlite Cursor.execute and 2119 fetchall calls. Do not equate trace buckets to total SQL query count. Further instrumentation should distinguish ORM and raw direct fetches.

Large raw inputs to strict checkpoint parser: exactly one largest input per snapshot (109564764, 161910125, 203637954 characters respectively), plus repeated two separate 1991112-character smaller inputs twice each and three other smaller inputs once. Four of eight parser calls carry a proven body. Whole checkpoint is not repeatedly passed as identical raw string in this measured parser; this does not exclude other large JSON operations or model reconstruction. W15 checkpoint.saved inclusive 33.381s, self relative to observed children 12.627s; checkpoint.live inclusive 3.680s. Candidate needs finer attribution beyond checkpoint parse.

W15 cProfile (separate instrumented request 230.231s; handler profile 228.440s) top true internal times: json.encoder.iterencode 41.067s, json.decoder.raw_decode 28.079s, Pydantic to_python 13.517s, sqlite fetchall 12.326s, str.encode 12.186s, openssl_sha256 11.990s, sqlite execute 11.961s, str.join 11.392s. cProfile overhead prevents using these as uninstrumented savings. `_incremental_checkpoint_fingerprint` 277 calls / 20.600s inclusive (local encode 171 calls / 10.604s); `GlobalSlot.snapshot_fingerprint` 254 calls / 7.231s inclusive, including 168 canonical_hash calls / 4.752s. `_simulate_slot_match` 58 calls / 12.617s inclusive, actual MatchEngine.simulate 58 calls / 12.054s; no assumption identical match inputs. Existing identity memo (scope 256 objects, up to 4 roots and 4 chains) may already reuse substantial prefix work. Need identify actual repeat bytes and cache hit behavior before selecting a change; avoid duplicating #1875 canonical proof/hash experiments.

W09 tracemalloc: handler traced peak 2741 MiB, traced current 302 MiB (not same as process RSS). Instrumented peak process RSS 5838.477 MiB, after-response 3841.648 MiB, 394.986s HTTP; major profiler overhead. Not evidence of production memory leak or actual uninstrumented savings. No specific allocation-type census yet. Complete response SHA W09 c553293375ae736f2ef1c504b99a6a29fe8f08e16b813c11555648d7f0ff21fb; W12 728f0b81ebb49a853b57dccf85589453f2e2c3b83b3a54e982a9c8594dea64cc; W15 49f135f2a571e0fa5a0de802fe3a2c4cd6343c40376c64b4ba18e43a714afc71.

Verified artifacts:
- W09 phase 15492797158: dd253adcb09819efa8f132239b2642eb9f5969f318cf78290735059a46385f78
- W12 phase 15492757240: a74e02a0dcb2c2e7ca334b5c8cfc202473c52835e7731815940bdc1070662532
- W15 phase 15493181786: dd5e1e40ab3cfe68576fc3d8e8a5b1d86f5cf43579a9ac22a097770d4247191e
- W15 profile 15492563142: 6fe471bd25a0734bf82eafaddde7a5ab48324aff4d30889145efdb0208afeab0
- W09 alloc 15494401336: 69071ae67091415d499eb8f06dc5cd40d50b591858af644e17ee92b7863f7097

## Focused follow-up (no production patch)

Run [46660067177](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46660067177), workflow commit 52fc4d6bd77cc1f24fe4a6737922abeccc0a7e37, diagnostic pin 0300155d36a075285e8cc1256f1a96341b5e11bc, same af3762c engine. Two parallel W12/W15 fingerprint observation jobs started. New observer groups actual UTF-8 encoded output >=1 MiB by caller and SHA-256; measures count, total bytes, original encoding CPU, additional diagnostic hash overhead; counts actual canonical_hash results by caller/digest; observes existing checkpoint prefix root/chain hits and shared event prefix length before original function. All observers call original code unchanged, do not memoize production results, and keep only digests/counters. This specifically tests whether private replay fingerprint work repeats identical serialization (including identical events represented by distinct model instances) rather than assuming it. Compare exact response hash and physical history, report repeated bytes and CPU lower bounds (large output only); if candidate overlaps an active PR, coordinate. No source change, no speedup claimed. After #1959 merge, create isolated production branch from actual buuk, pin A and perform same-host A/A; do not use pre-merge profiling timing as acceptance baseline.


## Actual-byte fingerprint attribution completed

Run 46660067177: both W12/W15 jobs success. Downloaded artifact ZIP hashes match GitHub metadata: W12 15493513618 SHA-256 4ba356c9d48fbc5f67e498426f2dbbb9fb3ee5a0e57e14fbeaef1b2d7de37ec1, W15 15494895711 SHA-256 ce4b6a82736eedb15d349e04ceef78cc35dfccdf5d7e58dc97ce892e892da3be. Both physical before/after reports equal; exact complete HTTP JSON hashes equal earlier phase profiles at respective depths. Observed HTTP walls 103.247s / 148.393s (instrumented, not timing acceptance). Prefix counters below restricted to actual GlobalCompetitionCheckpoint invocations of incremental function, not calls for other model types.

| Observation | W12 | W15 |
| --- | ---: | ---: |
| checkpoint prefix function calls | 45 | 71 |
| root identity hits | 42 | 68 |
| chain identity hits | 40 | 66 |
| total event positions visited | 666 | 1239 |
| shared event positions | 565 | 1094 |
| event positions newly encoded | 101 | 145 |
| auxiliary requested | 43 | 69 |
| local encode JSON >=1MiB calls / unique actual digests | 116 / 40 | 160 / 49 |
| local encode bytes total / repeated (decimal GB) | 0.513 / 0.343 | 0.717 / 0.505 |
| local encode CPU total / estimated repeat CPU | 5.385 / 3.599s | 7.751 / 5.459s |
| slot snapshot canonical hash calls / unique digests | 132 / 22 | 168 / 28 |
| slot snapshot canonical hash CPU / estimated repeat CPU | 2.886 / 2.405s | 3.792 / 3.160s |
| slot snapshot >=1MiB JSON bytes total / repeated (decimal GB) | 0.246 / 0.205 | 0.313 / 0.261 |

Repeated bytes per digest = total bytes minus one occurrence; repeat CPU estimate = sum(group CPU*(1-1/group calls)), not an observed optimization. Large JSON threshold and caller grouping limit scope. Local encode includes roots and auxiliary encodings, not only events. The slot snapshot JSON CPU is inside its canonical hash CPU, not additive. Actual-byte equality does NOT establish safe identity reuse; many equal values may originate from different decoded instances. Existing checkpoint prefix memo already shares 565/666 and 1094/1239 event positions. One full live checkpoint canonical JSON serialization remains required to match the actual live value. Do not remove it or rely on row declarations. Repeated hashes of initial world also observed but smaller (~0.6s) and not a candidate yet.

## One additional narrow identity-only screen

#1959 still not merged (Ready for review, buuk 4394afc6). No production branch/patch yet. Source inspection: GlobalSlot.snapshot_fingerprint uses slot object identity in the private scope, but accept_slot makes a model_copy updating accepted/walkovers, sometimes schema version; frozen snapshot projection depends only on effective v4-vs-legacy schema, Run/Branch, week, number, source fingerprints, players, authorities. Different slots can share those exact contributing private objects even if accepted evidence changes. Existing replay_scope.identity_values supports composite identity values with explicit immutable scalar key. Potential candidate would stay entirely in private replay scope; full hash outside, no physical proof change. Need prove actual useful identity hits before deciding, and test v4, changed owner, week, participants/authority, same slot with accepted progress, mutation outside scope and corruption. Alternative event serialization reuse is only plausible for exact same live object within scope, and must be bounded by retained bytes; do not cache equal digests alone or widen mutable ownership. Existing result_match_json does related reuse for exact match objects. Do not combine independent candidates.

Run [46661303023](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46661303023) launched one W15 identity-only shadow observer, workflow 346541fc2f585b99166af8a55ec997e9399ee4dd, diagnostic pin ce4ea0fe7008db3d714eab912c7afc63e514096f. It calls every original operation, tracks scoped vs outside-scope snapshot calculations, existing identity hits, exact tuple/member identity potential hits and actual digest disagreement, weak refs without extending lifetime, bounded hypothetical event encoded-byte LRUs 16/32/64 MiB with same live event object and actual encoded SHA match. Reports measured serialization CPU on potential hits, excluding model_dump; does not return cached results or modify engine source. Counter estimates only, not A/B. Compare full response and physical history, then decide if identity screen supports a small candidate. Official A/A and production branch await actual #1959 integration as instructed. No need for more broad profiling without concrete hypothesis.


## Identity screen disposition

Run 46661303023 job 142691277584 succeeded. Artifact 15494004197 ZIP SHA-256 ae5526b9f6e64d873bdc367e2dd702f2c9076843ed13b84b6b5789f39ec075fc independently verified. Physical before/after equal; complete HTTP JSON SHA matches all earlier W15 observations. Instrumented HTTP wall 149.802 s, not an acceptance measurement.

- Slot snapshot calls 254; existing memo hits 86; 168 actual scoped computations, 4.971s observed thread CPU. Same exact tuple identity potential hits 28 (0.801s CPU); more permissive same exact member identity potential hits 40 (1.155s). No recorded digest disagreement.
- Event encode calls 145, 695235901 actual UTF-8 bytes, 7.571s measured encoding CPU. No recorded same live event identity hits under 16/32/64 MiB shadow budgets, no digest disagreement. The observer uses weak references and conservative bounded metadata; zero observed hits is not a universal proof of zero possible reuse.

**Decision:** reject adding an event-byte cache. Do not select slot snapshot composite-identity reuse as this stage's principal candidate: measured headroom ~1s is too small for the 120s goal, before implementation/lookup costs, and broader retention may increase memory. No production patch or performance claim. The previous repeated-byte totals mostly reflect distinct objects, not a proof of safe reusable identity. Physical verification/canonical text work remains within #1875's coordination boundary.

## Prepared independent uninstrumented timing / replay attribution

At last check #1959 is Ready for review but still open/unmerged; buuk 4394afc6. No new production branch. Diagnostic-only commit ad2982e4 extends the verified runner to perform five sequential fresh-process/copy timing samples on a single runner per depth, one dependency install/extraction, exact input hash/quick_check and physical before/after per sample. All five full HTTP JSON hashes must match. Reports median/range, CPU, RSS, startup-to-complete, 120s violations. No OS page-cache flush claim. This is a preliminary variability screen on af3762c, not final baseline A unless actual merged source is subsequently verified and official A/A repeated as appropriate.

Commit e1ed726c adds replay gate attribution: original `has_replayed_global_components` result, candidate selection hit/absence, actual replay receipt/event lengths, supplied prefix lengths, original replay CPU, exact MatchEngine memo key grouping and actual existing hits. No validation bypass, memo changes or reuse of observed digests. The profile's two competition replays (62.469s inclusive cProfile; 58 actual match simulations) need to be explained before attempting replay optimization; may be legitimate different histories. Diagnostic pin 52ec5f53, workflow ce05858c1a5f17da40147e6f709b739c6bfa8cc5, cases w12-aa, w15-aa, w15-replay. All remain on af3762c and separate from the production PR. Verify actual workflow registration and results next. Once #1959 merged, pin actual buuk and begin official integrated-base A/A; do not make a speculative cold patch in advance.


## Preliminary A/A and replay boundary evidence — completed

Run 46662866595: all three jobs SUCCESS. Independently downloaded archives match GitHub SHA-256 metadata, ZIP integrity checked; all 11 physical before/after reports equal and full HTTP JSON SHA matches previously recorded corresponding depth. Exact engine af3762c; at last verification #1959 remains open / Ready for review, buuk 4394afc6. Not an integrated-base acceptance A/A.

| Uninstrumented timing | after-W12 | after-W15 |
| --- | --- | --- |
| HTTP wall samples (s) | 113.573,113.890,114.100,115.009,113.901 | 148.922,147.572,147.064,149.289,147.147 |
| HTTP wall median (s) | 113.901 | 147.572 |
| HTTP wall range (s) | 113.573–115.009 | 147.064–149.289 |
| CPU median (s) | 112.241 | 146.890 |
| launch-to-ready median (s) | 3.613 | 3.291 |
| launch-to-response median (s) | 117.763 | 150.925 |
| peak RSS median (MiB) | 4381.613 | 5322.430 |
| response RSS median (MiB) | 1969.531 | 2243.086 |
| HTTP >120s | 0/5 | 5/5 |

Each depth has one runner with five fresh processes, independently verified copies. Page cache not flushed. Across-depth comparison is descriptive, not a same-host scaling experiment. 18.68% reduction of W15 median required to meet 120s HTTP goal; startup-to-response is separate. Diagnostic transport remains longer solely to measure violations.

Artifacts:
- W12 A/A 15496606630 SHA-256 42b8b41625039cca4a108f3844325f200a7cb4ad8f93d04eb3055ac48e08e9fa
- W15 A/A 15495074388 SHA-256 c93b1714521f97e4b41fb7677b3c622e0219e375e710b23b3105cd1998d14da1
- W15 replay 15496136641 SHA-256 05e9433ab1fd113bba6151870d272c1fe97ca0935de552249832240d2d4ab086

Replay observer: W15 HTTP wall 149.505s (instrumented). 96 component-gate calls, 86 accepted replay evidence (89.6%), 87 candidates present, 9 absent and 1 candidate present but actual-value check did not accept. Gate CPU 10.309s; raw input binding 89 calls / 0.834s (nested, not additive). Two successful independent competition replays:
1. v13, 42 events, 116 receipts, no supplied prefix, 30.886s thread CPU, 58 simulated matches.
2. v13, zero events, two receipts, no supplied prefix, 1.206s thread CPU, zero simulated matches.

All 58 exact MatchEngine input keys unique, cache enabled for all, zero existing memo hits, total actual match CPU 4.902s, diagnostic extra key CPU 0.002s. No evidence that this cold request repeats match simulation or repeats the same full replay. Reject a larger MatchEngine result cache or dropping the second replay. No reason to bypass the one candidate-value mismatch; it can represent a legitimate difference and actual-value checks must remain. These results disprove the proposed duplicate-replay hypothesis on this workload.

## Coordination decision before any production change

The three strongest screened standalone cache hypotheses (event bytes, slot snapshot identity, MatchEngine replay) did not support material improvement: zero observed event identity hits, ~1.16s maximum observed slot CPU opportunity, zero repeated MatchEngine keys. Do not combine these to claim savings. The largest remaining measured work is prevalidation and canonical proof/decode/materialization across the 95-revision lineage. The currently integrated #1841 specifically trades additional reads for bounded RSS and already optimizes canonical span hashes and private replay prefixes. Its earlier W12 data shows why simply holding all old payloads is unacceptable. #1875 already experimentally covers authenticated subtree reuse, relocated layout sharing, streaming hashes, chunked comparison, encoded spans and sampled canonical prewarm; synthetic gains did not establish large real end-to-end cold gains. Its sampled prewarm experiment raised RSS and was rejected. Do not reproduce those experiments or remove release calls to save wall time.

Proposed coordination with owner / #1875 agent: share the verified W15 phase and actual replay evidence. Investigate the prewarm -> release -> oldest-first validation sequence at a deeper architectural level only as an agreed nonoverlapping task, e.g. whether a bounded exact-text proof representation can hand off across consecutive stages of the SAME SQLite snapshot while dropping the large text and retaining enough independently authenticated evidence to check every current actual byte. This is a question, not an accepted design: actual current-row binding, invalidation on writes/savepoints, Run/Branch scope, canonical validation, content hash, source/reachability, corruption, and bounded memory must all survive. Digest-only shortcuts relying on declared fingerprints or unverified physical rows are forbidden. Do not create a competing proof-layout/graph patch independently. An alternate local candidate could be selected only after new concrete evidence outside that overlap. Report architecture-level blocker rather than force low-value optimization.

**Next action:** owner/Work integrate #1959 if appropriate; verify actual buuk and source tree. Establish the official A/A and coordinate scope before any production candidate. No separate production branch has been created; no source or tests changed, no merge. No further broad CI profiling launched after this result; existing evidence suffices to make a coordination decision. No cold speedup claimed. Original fixture archive was privately backed up as documented above.
