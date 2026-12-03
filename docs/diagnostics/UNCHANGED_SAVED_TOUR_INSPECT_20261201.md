# Unchanged Saved Tour Inspect — baseline and investigation plan

## Scope and pinned parent
2026-12-01 technical lead: pause Cold Inspect until coordinated architecture work with #1875. #1967 is a completed documentation-only negative result. Do not layer this work on it. #1959 still open, exact HEAD A af3762cbaded50fc8b3422394d4f7a639365ecfa, parent branch diag/tour-inspect-scaling-20261201; buuk 4394afc6da0307b7889eb69c4553b49971ae43bf. Stacked Draft targets #1959 branch. No merge, no change to #1959. Owner alone decides integration. No production code change until evidence supports one candidate.

## Prior evidence and nonoverlap
- #1959 full W16 real HTTP run 46635379570: main sequence 2812.378→2371.476s, Execute 804.394→624.460, Inspect after Execute 546.903→418.088, Save 512.266→416.015, Preview 298.056→262.111, Inspect after Save 455.265→454.877 (22 requests, 19.18% of B main sequence). No change to HTTP count. See earlier exact evidence in diagnostic report b57c124.
- #1921 merged (5acc6004): authenticated decoded v13 body replaces top-level JSON round trip, nested strict JSON validation remains. Old warm costs 65–70% strict decode on former baseline, not assumed current. W15 repeated GET 22.28→19.12s in former A/B. #1957 merged (945fa6d1): different live claim skips ineligible Saved probe; same claim still requires actual-value hash. #1959 compact origin inputs primarily improves dirty path.
- #1837 open: one resident oversize full decoded checkpoint (1 GiB modeled budget, extra ~0.5 GiB W10 RSS); explicitly do not duplicate or enlarge cache. #1825 open: typed defensive-copy implementation experiment, not generic copy algorithm work here. #1841 merged bounded cold history and replay fingerprints. #1875 open physical graph/layout/hash/streaming work; do not modify those. #1907 open exclusive Save decode/pins ownership; do not transfer live cache ownership. #1953 open opt-in segmented live storage; no physical-format change. #1967 rejected cold proof retention and oldest-first changes. Recent search also surfaced #1949 / #1946 Draw Save proof handoff, Execute same-transaction unchanged Saved HEAD decode, native transition InitialWorld parse; do not duplicate their scope. Specific patches and current baseline must be checked before candidate selection.

## Current call path (A)
CalendarTourService._context authenticates Saved HEAD/world through CalendarStandaloneMatchService._context; request-local proofs, origin projections, global_replay_projection_scope. _context_from_saved chooses private decoded global Tour source, uses existing Execute same-transaction saved_sources reuse, _retain_miss=False for current global source. decode_prevalidated_calendar_sources binds exact actual component owner/fingerprint, attempts replayed value, uses decoded_global_checkpoint_component and strict_decode. On large miss parse_checkpoint_json(None,_decoded=state) already avoids the full round trip; it still strict-encodes/validates root and each event, then outer model validates and fingerprints. Known canonical proof is tied to exact payload identity; do not assume available on warm reads. load_checkpoint verifies actual live bytes and may reuse verified Saved model when full canonical hash matches and scope/claim agree. Native working context and projection still bind health/lifecycle/origin and live state. Potential repeated representations are hypotheses, not permission to skip strict validation. Determine actual current time, count, size and model ownership first.

## Diagnostic design
Use preserved exact Saved v2 after-W09/W12/W15 snapshots from artifact 15245414522, archive SHA 00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60. Verify input SHA, size, quick_check, Run/Branch/HEAD and revision count; fresh process and independent physical copy each trial. Reuse pinned #1921 real HTTP states harness c1513a52 with previously verified evidence wrapper, deterministic IDs, exact full JSON hashes and physical table digests. Sequence: cold GET setup (reported separately), repeated unchanged clean GETs, Preview, Execute, dirty first/repeated GET, explicit Save, first/repeated clean GET. No harness optimization; same requests for A/B. No diagnostic cold profiling in phase mode. Instrument warm phases only, with actual counts, inclusive and observed-self thread CPU, direct text/byte lengths, exact input digest grouping (extra observer CPU reported separately), GC durations/counts, RSS before/after and process HWM; old phase totals not additive. Profile one selected warm GET separately if needed. Timing mode uses no phase hooks. For initial screen run phases at W09/W12/W15 and two independent W15 uninstrumented A/A sequences same runner. These are bounded first measurements, not final acceptance. Explicit restart in final A/B and full W13/W16. Long diagnostic transport records 120s violations, never changes engine timeout. Do not claim peak RSS difference is a leak. Exact physical rows/nodes/audit/storage compare across timing replicas excluding created_at as documented; full non-Save JSON equality, normalize only two creation timestamps in Save receipt. Record per-stage clean/dirty equality and saved flag.

## Acceptance
Candidate only after real profiles; choose exactly one independent improvement, no new process cache of entire checkpoint/response. Verify current actual row binding, immutable ownership, mutation/cross-Run/Branch guards, stale or corrupt data rejection with original reason, explicit Save/Working Draft/Restore/fork/restart/rollback. Targeted tests and same-host alternating A/B exact pinned commits, independent copies/processes, repeated trials (target >=5 per arm). Count and CPU of decode/copy/bytes, peak/current RSS, actual request sequence wall/CPU including Execute and Save; no cost shift. If supported, full real W13/W16. If not, report diagnostic negative result. 

## Initial baseline launched
[Run 46689099240](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46689099240), workflow commit `543167d7fdd8b1df4838339efb8c6cd59a726411`; independent diagnostic branch pin `f25e1f8acf9138574cb526775107c15191e9489f`, observer `c74fa0ab5d3423721cb0e672e11a4938449896f5`. Engine and harness pinned as above. Jobs: w09-phases, w12-phases, w15-phases, w15-aa (two independent uninstrumented full states sequences on one host); max parallel 2. First cold GET setup recorded without deep instrumentation; phase runs measure every warm GET/Preview/Execute/Save separately, including strict part decoding, checkpoint/live/saved context, projection copies and GC. Existing full JSON and physical evidence wrapper retained. Initial sequence uses one repeated unchanged GET, one first dirty and three repeated dirty GETs, first and repeated after Save; no final restart in initial screen (final acceptance requires it). A/A equality of physical history, full request JSON and normalized Save receipt checked; compare cold/repeat and first/repeat after Save complete hashes too. No source modifications; diagnostic hooks and request instrumentation not valid timing acceptance. Phase results pending, no selected production candidate. Preserve/verify artifacts and inspect profile before changing anything.


## Baseline result — all four jobs succeeded

Run 46689099240. Downloaded all four ZIPs and independently checked their SHA-256 against GitHub metadata and ZIP integrity. W15 A/A both exact full request JSON (only the two Save receipt creation timestamps normalized) and physical Saved revisions/nodes/audit/storage equal, and W15 phase run matches A/A snapshot/history/physical tables/final view digest. Input copies and pinned source unchanged. Artifacts:
- W09 phases 15508913979, e2be9cd751cf915b1963a864c7d0b4fc80a4b4e8bfe2a58ff3f39ac4659d7589
- W12 phases 15511990190, 0e9a8150a89f9667554ed034b49d7d4f5b279f67ebab701804742f00285582ec
- W15 phases 15512336019, db96b654ed8f9c28db9f3424005b8758d9701d40f1f19cc4b1a1afea6635098e
- W15 A/A 15512413545, 23014d5da05dab66f863a49f1383bc05b9c2d373be896b67c8bb746c78c47d1b

W15 same-runner uninstrumented A/A wall seconds (two independent complete states trials, setup cold GET reported separately):

| operation | A1 | A2 | median |
| --- | ---: | ---: | ---: |
| cold setup | 164.439 | 163.302 | 163.871 |
| repeat unchanged | 21.428 | 21.051 | 21.240 |
| Preview | 20.157 | 19.701 | 19.929 |
| Execute | 42.340 | 41.410 | 41.875 |
| first dirty Inspect | 29.076 | 29.131 | 29.104 |
| dirty repeats 1/2/3 | 29.211 / 29.329 / 29.367 | 28.935 / 29.358 / 29.933 | 29.073 / 29.344 / 29.650 |
| Save | 50.437 | 49.618 | 50.028 |
| first after Save | 21.427 | 21.128 | 21.278 |
| repeat after Save | 21.526 | 21.026 | 21.276 |
| main states sequence (incl cold setup) | 465.643 | 460.018 | 462.831 |
| parent peak RSS MiB | 7415.9 | 7433.9 | 7424.9 |

Post-Save RSS after first GET 3003.6 / 3027.3 MiB; after repeat 3050.1 / 3065.6 MiB. HWM is process cumulative including Save, not the isolated request peak. No leak inference. Cold setup already exceeds standard 120s; not target of this task.

Fresh detailed phase runs, first GET after Save, inclusive thread CPU seconds except explicitly observed-self:

| phase | W09 | W12 | W15 |
| --- | ---: | ---: | ---: |
| HTTP wall | 11.952 | 19.418 | 19.353 |
| saved checkpoint cache path incl strict decode/hash | 7.397 | 11.851 | 11.918 |
| strict parse (2 calls, v13 decoded body + root) | 4.117 | 6.543 | 6.703 |
| checked checkpoint incl derived model fingerprint | 1.997 | 3.268 | 3.231 |
| _decoded_value observed-self (key serialization / cache admission overhead) | 1.325 | 2.080 | 2.020 |
| lineage/world | 1.633 | 3.093 | 2.819 |
| live checkpoint (one call, no independent live strict parse) | 0.259 | 0.421 | 0.396 |
| copies (one observed call) | 0.119 | 0.207 | 0.176 |
| projection | 0.627 | 1.081 | 1.055 |
| JSON render | 0.056 | 0.085 | 0.093 |
| GC callback wall total | .294 | .399 | .430 |

W15 repeated clean GET: strict parse 6.559s, _decoded_value self 2.021s, checked checkpoint 3.190s; first dirty GET 6.413 / 1.969 / 3.243s. W15 first after Save parser _decoded=1 / _proven=0: #1921 is active and the existing proven span is not supplied on this warm path. Save live independent strict decode 11.978s inclusive. Observed copy cost is small here; generic defensive-copy work overlaps #1825 and is not the selected candidate. All phase observations are instrumented; inclusive times overlap. Different runner speeds (W12 similar wall to W15) forbid treating these as a matched scaling curve. Async serialization not instrumented by synchronous wrapper; response render and total HTTP measured. The self time is not a direct measurement of serialization alone. Do not equate 2.020s with guaranteed saving.

## Selected feasibility question: redundant oversize checkpoint cache admission

Read `native_fork_source_projection.decoded_global_checkpoint_component` / `_decoded_value` at A. The wrapper builds exact canonical envelope/key before checking 64 MiB limit unless the already proven canonical span is supplied. Oversize returns the same strict decode callback, which invokes _checked_checkpoint (schema, Run/Branch, actual model fingerprint) then _prime_private_fingerprint. On warm W15 known large state this likely serializes ~203 MB solely for a cache entry that cannot exist, followed by strict part parsing and model fingerprint. #1945 merged already fixes analogous post-commit Save admission using its own exact canonical text; this new screen targets reader-side probe only, not post-commit Save's existing logic. #1957 is distinct live checkpoint probe. #1949 same-transaction Execute Saved source reuse remains unchanged; #1946 Draw Save trigger proof also unchanged.

**One diagnostic upper-bound screen** [46695286669](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46695286669), workflow 9ecf66f397897b7aa1f9f6ee7c2138aeea0b33bb, diagnostic pin 756bdd36abf3f8d223982ae2bdaeeaa6991f4224. Exact A for both fresh-process W15 copies, one AB pair on same runner. B forces only the v13 checkpoint component cache wrapper to call the original strict decode callback and _checked_checkpoint + _prime_private_fingerprint directly. This is diagnostic only, NOT a valid general admission policy and not a production patch. A logs actual canonical envelope text length at existing encoding/known span without extra encoding; assert every observed text exceeds 64 MiB and B actually bypasses. Same sequence and exact full response/physical evidence; no final restart in this screening pair. B does not trust a declaration, create/borrow a validation proof, reuse decoded state, relax any semantic/fingerprint gate, increase memory budget, change physical storage, or change standard timeout. Other component/cache work stays as baseline; any changed sequence/Save/cold setup cost included. If meaningful time/RSS opportunity, then design ONE narrowly scoped conservative production admission decision; if marginal, reject.

Possible production design to review only if screen supports: bounded scalar cache-eligibility hint keyed to exact already authenticated Saved record identity (Run/Branch/revision ID and verified signed canonical content hash; verify actual row/signature/byte gate first, not a declaration). Store only size/exceeds-limit, limit version, and identity, never raw text, DTO or proof; one bounded slot or use existing metadata lifetime. On first authenticated read, existing actual canonical envelope serialization observes size and normal strict decode/check completes; on successful explicit Save, existing #1945 exact canonical text/size path may supply the same scalar for the just-committed record, if exact ownership/identity can be established without duplicate encoding. No changes to Save authority. If either binding or eligibility is missing, use ordinary cache path; if a hint matches, skip only cache admission and still execute strict decode + actual model fingerprint/owner checks every time. Canonical component size is a pure property of exact canonical payload, not authority to return a model. Test exact byte-limit boundaries, noncanonical and changed actual stored bytes, forged declarations, corruption, Run/Branch/fork/restart, concurrency, mutation, eviction, dirty and Save; actual signed bytes always checked. Do not use a mere declared component fingerprint as a certificate of any value. No production design selected yet; review if the scalar hint adds enough value for first-after-Save and repeat, and whether simpler exact operation-local size bound exists. No extra full checkpoint cache or general physical layout/hash work.


## Admission screen completed — one positive matched pair

Run 46695286669 job 142813452116 succeeded. Downloaded artifact 15513419928; independently verified ZIP integrity and SHA-256 25b3a7de5aeaab488a90429e4fdc5fcf412808d3dbf5c9f442fe5bd366ec86b3. Same pinned af3762c for both arms, fresh processes/copies, AB on one runner. Exact snapshot, history, physical tables, full non-Save response JSON and normalized Save receipt equal. A recorded ten admission texts, each 203638085 characters (ASCII canonical envelope); B ten forced bypasses. This screen used no general eligibility algorithm and no final restart; it is not acceptance of production code.

| operation | A wall s | B wall s | A CPU s | B CPU s |
| --- | ---: | ---: | ---: | ---: |
| cold setup | 196.013 | 196.521 | 192.811 | 193.311 |
| repeat unchanged | 25.583 | 22.883 | 25.302 | 22.531 |
| Preview | 24.229 | 21.349 | 23.920 | 20.997 |
| Execute | 50.271 | 47.008 | 49.543 | 46.298 |
| first dirty Inspect | 34.778 | 31.761 | 34.568 | 31.537 |
| dirty repeats 1/2/3 | 34.833 / 34.639 / 34.754 | 31.919 / 32.009 / 31.935 | 34.454 / 34.396 / 34.426 | 31.681 / 31.727 / 31.735 |
| Save | 58.648 | 58.858 | 57.854 | 57.916 |
| first after Save | 25.567 | 22.268 | 25.399 | 22.277 |
| repeat after Save | 25.381 | 22.328 | 25.280 | 22.206 |
| sequence incl cold setup | 550.866 | 524.342 | 543.896 | 517.506 |

Warm after-Save wall -12.90% / -12.03%; repeat unchanged -10.55%; sequence -4.81%, parent peak 7505.0→7379.1 MiB (-1.68%), RSS after first post-Save read 3121.8→2982.7 MiB. These are one diagnostic pair, not a production speedup claim. Prior A/A was on another host, not used as paired baseline. Cold setup >120s in both arms remains outside this task.

## Selected production candidate — no new retention, bounded size lower bound

Instead of the previously proposed cross-request scalar hint, use a purely operation-local deterministic lower bound from already decoded JSON. This avoids persistent metadata, binding/invalidation complexity and first-after-Save dependency on earlier requests. Candidate source commits e27a944261ee1b13015b9c8438b33d0dfecb8f29 and 8e2952011b95f50f6574bcb6801d96260f68884e. Tests 39e79a595e11e0a25e01b6fc43946f651e0912e8 and 0cc7bfb0bd01b0386d64e9eca892878ec40d8d9c. B pinned at the latter. One optimization only: prevent unnecessary serialization for admission of provably oversize Saved v13 checkpoint on already authenticated decoded JSON path.

- New helper `_decoded_checkpoint_exceeds_budget` inspects existing v13 event player lists and advance completed/developed/recovered/target lists, exact builtin JSON dict/list/string types. Distinct serialized occurrences, not assumed schemas or extrapolated player sizes. For each actual counted string key length+3 (quotes/colon); string value length+2 (quotes); list max(2,1+2*n) (brackets, commas, one character minimum per item); attribute pair ["name", value] increases its one-character lower bound by len(name)+5. Other values one character. Ignore braces, other delimiters, escaping/UTF-8 expansion and most nested data. Thus this counts only a lower bound of distinct positions in the compact canonical envelope. Only strictly greater than actual cache byte limit allows omission. Same Python object appearing at multiple distinct JSON paths still serializes separately. Neither a declared hash nor guessed record size is used.
- Fixed caps (128 events, total 48000 list entries, 32 fields per record, 64 attributes per list) bound additional work. Stop on proven excess; inconclusive and unsupported shapes keep original cache admission. No new cache, metadata, model, proof, serialization buffer or persistent state; no change to physical format, graph, hash algorithm, strict decode or model validation. Only enabled from `decode_prevalidated_calendar_sources` private authenticated decoded Saved JSON path, not general projection callers. Existing known-span path remains as-is. The already-authenticated payload is locally owned; no new model sharing. On success call original checked(source) (strict decode callback, scope/hash) and original private fingerprint prime. Cache unchanged, exactly as original oversize branch. All mandatory Saved/Working/live/semantic checks occur at their original call sites. No changes to Save authority or timeout. This is separate from #1945 post-commit admission and #1957 live probe.
- Local read-only shape screen of actual live checkpoint JSON from preserved W09/W12/W15 snapshots (not a production HTTP benchmark, nor a claim about Saved text identity). Raw lengths 109565060 / 161910529 / 203638374; events 22 / 33 / 42. A simpler direct field lower bound with nested attribute minimum reached 67108934 after 40121 rows at each depth, CPU 0.767 / 0.778 / 0.722s on this local container (rough feasibility code, not exact final helper). Shallow-only bound insufficient W09/W12; W15 67109177 after 75611 rows, ~0.3s local. Final capped helper expected to prove oversize on these histories; confirm actual Saved reader path in tests and diagnostic instrumentation, do not equate local CPU with hosted gain. Smaller or differently shaped checkpoints may incur bounded extra scan and fall back. Measure this possible regression before acceptance.
- Unit tests cover randomized real JSON including Unicode/escapes/aliases, strict lower bound threshold, exact cache byte boundary, unsupported/event cap, no admission encoding on proven miss, original fingerprint/scope error, strict decoder error, no cache mutation and isolated returned values, nonopt-in and known-span fallback. Real HTTP test compares same full clean/dirty/after-Save/restart responses with bound forced off and checks physical rows unchanged; after out-of-band Saved v2 root corruption asserts original exact 409 reason. Existing regression suite includes prior decode, Saved/restore/fork/history, Execute and Save paths. Tests written, not yet reported as passing.

## Production candidate initial screen launched
[Run 46700756684](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46700756684), workflow 7c07cb74085b8458df8f96063ccb6d06af3447ea, diagnostic pin 74c1cd5ffaaf86de854ac37f2cdb4e548f25ff4c. A exact af3762c; B exact 0cc7bfb0bd01b0386d64e9eca892878ec40d8d9c. Regression job first; W09 AB and W15 BA single real states pair each on same runner per depth only if regression passes. All requests unchanged from pinned #1959 evidence harness; includes final independent restart and exact full response/physical history evidence. Initial screening only; not final ABBA or full-week acceptance. No forced bypass on B; actual committed candidate. Later instrument actual bound success/cost, count omitted canonical encodings, small fitting-cache overhead, W12 and repeat ABBA >=5 per arm as feasible, then W13/W16 if supported. No merge. Parent #1959 remains exact open HEAD; #1970 remains Draft.


## Initial candidate regression: assertion failure and test-only correction

Run 46700756684 regression job 142833294359 failed in new real HTTP test test_authenticated_oversize_reads_match_original_and_reject_corrupt_head, specifically first `both(server)` after explicit Save, assertion `any(used)` with empty list. Earlier clean/repeated/dirty reads passed the actual-bound and response/physical equality assertions. Unit step passed; remaining HTTP suite reported only this failure. A/B matrix correctly skipped; no production timing evidence. Artifact 15515114114 (GitHub-reported SHA 7278fbdbf1430e58b969bcc0b246960be5813a507643b21471e500948a85b7be). Source review: when existing canonical span is available, original admission already avoids re-encoding and candidate intentionally does not scan. This is a plausible explanation for the first-after-Save assertion failure on small fixture, not yet observed directly in the failed test. Do not equate absence of the new helper with an integrity regression or assume the span cause without retest.

Test-only correction ce67f17cc2873dfd94d324f96d989d5f97472ec8 observes the actual checkpoint admission call's decoded-Saved opt-in and known span length; requires calls, requires helper invocation exactly for no-span inputs, requires real bound success on this fixture, and verifies present span is genuinely oversize under the reduced budget. Initial repeat unchanged must still use actual bound. Full response/physical equality checks and restart/corruption assertions unchanged. No production modification. Re-run [46703345652](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46703345652), workflow 7b6ba55f9a633d51b8a78f46f735445c45905218, diagnostic pin 849b4347d657edf0bc13a76c4d3d10d2b0453954, B exact ce67f17c, A unchanged af3762c. Regression must pass before W09 AB and W15 BA start. No claim of passing corrected test or measured production speedup yet.


## Corrected regression and initial production A/B — success

Run [46703345652](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46703345652), all three jobs success. Independently downloaded and checked ZIP integrity and GitHub SHA-256:
- Regression 15519071509, c3e8439af9fce138f046c8d54e63631dd3e8a35b875d40269c20be81eefc3ebd; 72 infrastructure and 26 HTTP successes (count of success markers in quiet pytest logs), including corrected real HTTP test, changed Saved bytes, corruption, restart, fork, restore, rollback and previous cache/Save/Execute regression cases. No failing markers. Existing SQLAlchemy deprecation warnings. Full project suite not yet run.
- W09 15520580930, 65067c5064a0de355adf90180d43a2d78f8af9c6359453a2eb43a6036badeeca, AB.
- W15 15522600597, 00cb3c27d2d415b4832150fe88d0b47036aa4ccfad3e1fedfa155c152dde7978, BA.

Exact A af3762c and B ce67f17c verified, clean source trees and input snapshots. Independently compared reports: input snapshot, logical history, exact Saved table digests, final view, all ordered full response JSON excluding only two documented Save creation timestamps, restart view equal. W09 54 revisions / 53 audit / 8527 nodes; W15 96 / 95 / 15209. No extra HTTP operations. Actual production lower-bound candidate, not forced bypass.

| operation | W09 A→B wall (s) | W15 A→B wall (s) |
| --- | ---: | ---: |
| cold setup | 60.006→60.833 | 174.123→169.954 |
| repeat unchanged | 9.838→9.208 | 21.977→19.858 |
| Preview | 9.641→8.700 | 20.833→19.203 |
| Execute | 18.444→17.577 | 44.386→41.683 |
| first dirty Inspect | 13.123→12.295 | 30.294→28.510 |
| dirty repeats | 13.102/13.328/12.896→12.046/12.305/11.988 | 30.815/30.385/30.595→28.270/28.638/28.464 |
| Save | 20.903→20.861 | 52.247→53.047 |
| first after Save | 10.068→8.927 (-11.33%) | 21.984→19.995 (-9.05%) |
| repeat after Save | 10.283→8.980 (-12.67%) | 21.576→19.899 (-7.77%) |
| sequence incl cold setup | 197.634→189.203 (-4.27%) | 485.694→464.816 (-4.30%) |
| sequence CPU | 196.588→188.551 | 483.388→462.125 |
| final restart GET | 62.605→61.060 | 174.768→177.782 |
| total including restart/evidence | 270.466→259.323 | 677.789→658.917 |
| parent peak RSS MiB | 3944.2→3900.6 | 7492.3→7423.4 |
| first post-Save RSS after MiB | 1940.8→1894.2 | 3100.0→3059.6 |

One pair per depth, different machines across depths, not a final speedup estimate. W15 cold setup/final restart exceed 120s for both arms; cold work intentionally deferred, no timeout changed. Save small +1.53% W15 needs repeats. HWM cumulative; no leak conclusion. Results warrant repeated same-host measurement.

## Repeated benchmark and real attribution launched

[46711105026](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711105026), workflow dfdc05d5ee42cae6796ad5fdd64fd1d6c3d1b48e, diagnostic pin 6c5438f1611fd360ac29c58c72e969b7072ad153, observer 15e36995af7d11a2260e2e9f310c942398750f3b. Same unchanged source A af3762c, B ce67f17c (the tested source tree; later PR commits documentation only).
- W12 ABBA, two independent complete sequences per arm on one runner.
- W15 ABBAABBAAB, five independent complete sequences per arm on one runner. Fresh copy/process and final restart per trial; no A/B mixing across hosts. Standard 120s violations reported, diagnostic workflow time budget only.
- W15 BA separate instrumented pair: actual production bound invocation/success/CPU, existing actual envelope encoding count/characters/CPU, existing span use, detailed strict decode/fingerprint/copy/phase counts and GC. Both original functions called; no force-bypass and no extra serialization. Instrumented results not mixed with timing acceptance.
All continue exact full response, physical history, receipt and restart gates. No production modification or merge. Full W13/W16 benchmark after repeat/attribution results confirm meaningful improvement and bounded overhead; no broad matrix yet.


## Repeated same-host candidate measurement — passed

Run [46711105026](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46711105026): all three jobs success. Independently downloaded archives, verified exact SHA-256 and ZIP integrity, comparison status equal with no failures:
- W12 ABBA artifact 15525026977, 8a5af34b584f8833fc131f7d600ee69bd76944fb0194e2c5a8023e95f51135d7.
- W15 ABBAABBAAB artifact 15534499538, a15c2f1454d9d75762c0a21846494828db905ba305cc178dbee834d005da77fa.
- W15 BA separate attribution artifact 15521579925, f7f97dcbbb0d4cea2ad9dfcd4e6de1a67bf70497ec5cf03e1ec623c86d473be1.
A af3762cbaded50fc8b3422394d4f7a639365ecfa / source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989; B ce67f17cc2873dfd94d324f96d989d5f97472ec8 / source tree 367bddc04f2e372e64653abf957a9c5e4617f2d3. All fresh processes and copies, exact ordered full HTTP and physical Saved evidence, receipt timestamps only exclusions, final restart equality. Two independent samples per arm at W12, five per arm at W15. No comparison of timing across different runner hosts.

| metric (median wall seconds unless noted) | W12 A→B | W15 A→B |
| --- | ---: | ---: |
| cold setup | 139.719→140.269 | 195.185→193.665 |
| repeat unchanged | 20.394→19.013 (-6.77%) | 25.078→22.819 (-9.01%) |
| Preview | 19.145→18.008 (-5.93%) | 23.618→21.494 (-8.99%) |
| Execute | 39.090→37.693 (-3.57%) | 49.445→47.098 (-4.75%) |
| dirty GET sum | 107.555→100.895 (-6.19%) | 136.372→126.979 (-6.89%) |
| Save | 45.043→44.413 (-1.40%) | 57.724→58.102 (+0.65%) |
| first after Save | 19.866→18.007 (-9.36%) | 24.581→22.327 (-9.17%) |
| repeat after Save | 19.835→18.175 (-8.37%) | 24.438→22.450 (-8.13%) |
| both post-Save GETs sum | 39.701→36.182 (-8.86%) | 49.013→44.725 (-8.75%) |
| sequence incl setup | 419.182→404.821 (-3.43%) | 542.729→520.863 (-4.03%) |
| sequence CPU | 414.547→400.698 (-3.34%) | 535.493→513.670 (-4.08%) |
| restart GET | 143.140→141.863 | 196.507→196.533 |
| total including restart/evidence | 575.878→560.500 | 753.654→733.946 |
| parent peak RSS MiB | 5773.9→5736.25 (-0.65%) | 7492.7→7443.5 (-0.66%) |

W15 first post-Save A samples in trial order: 24.581,24.551,24.340,25.088,25.326; B: 22.082,22.327,22.770,22.255,22.694. Every B faster than fastest A. W15 main sequence A range 539.308–548.633, B 519.044–530.747. W15 peak A range 7461.1–7494.5, B 7429.8–7502.1 MiB. No meaningful peak regression in this sample; no leak conclusion. Cold setup/restart 8/8 W12 and 20/20 W15 exceed 120s, no warm request over standard threshold in these runs; cold work deferred. Small fitting-cache timing not yet separately quantified. W15 Save +0.65% within observed sample spread, not proof of no regression.

Attribution pair (instrumented only): nine warm checkpoint admission calls in each arm, no known span; A encoded nine exact 203638085-character envelopes (total 1832742765 ASCII characters/bytes, 22.349667808 CPU seconds); B zero envelope encodes, nine real bound calls / nine successes, 3.444083575 CPU seconds. Difference in observed CPU ~18.906s; not a controlled isolated CPU saving estimate because measurement includes observer overhead and distinct processes. Actual strict parse calls unchanged (two per warm request), fingerprint check count unchanged (one), defensive copy counts unchanged; Save still independently parses its live checkpoint. Confirms candidate removes the unwanted admission work, not strict validation. Separate instrumented pair exact response/history/restart evidence equal. Attribution HWM 7429.1→7495.3 MiB; do not combine this with uninstrumented timing/RSS sample.

## Full week validation launched

[46735704976](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46735704976), workflow 78b57488509deeb89f6ef4a9928d82c44f08a4b2, diagnostic pin ef320c73a5cf17588b2dd21f5dca01a04ad3b5ea. Exact same tested A/B source and pinned real #1959 harness, scenario week; W13 from after-W12 AB, W16 from after-W15 BA, one independent paired full-week sequence per runner with identical HTTP requests, full physical and response evidence, restart. Diagnostic trial outer limits 80m / 100m, workflow 245m; no change to standard 120s acceptance or production timeouts. Results pending. No broader season matrix. #1959 unchanged and unmerged, #1970 remains Draft. No additional production code changes. Final review after full-week evidence; fitting-cache overhead and any CI/check gaps explicitly report rather than claim all workloads improved.

## Exact-input admission verdict (candidate C) — 2026-12-03

Base: `buuk` `ec35d468be8bc024066a0c28df817cefc4c99ac4` merged into this branch as `8429b07` (original #1970 production diff on the current base, clean merge). Candidate C: production commit `1a35e58`, unit tests `ed36fab` (source tree identical to `1a35e58`).

### Where the repeated cost was (real warm GET, instrumented)
- Cold GET: the lineage walk has just proven the HEAD text, so the existing canonical span supplies the exact envelope size. Neither the bound nor an envelope encoding runs.
- Warm GET: `PROOFS.lookup` misses, so no span is available.
  - Original #1970 re-runs the lower-bound scan on EVERY warm read.
  - Fitting (512 / 1,760 players): the scan returns inconclusive (66–282 ms CPU), then the mandatory exact encoding (254–1,025 ms) and SHA-256 (33–104 ms) for the cache key still run.
  - Oversize W12: the scan proves excess (266–524 ms) and the encoding is avoided.
  - The verdict for identical bytes was therefore recomputed on every request.
- No trusted exact size exists on a warm read without that encoding.
  - A trustworthy identity does exist: the repository's per-read physical validation signature of the HEAD row (all metadata plus SHA-256 of the exact stored bytes, Saved v2 via envelope and re-hashed nodes).
  - This is the same key the existing revision validation proof uses.

### Change
- The lineage reader passes that HEAD signature, bound to the identity of the payload decoded from it (like `_saved_head_payload_proof`), to checkpoint admission.
- The first exact observation for those bytes is remembered as ONE bit (exceeds / fits) in a bounded 32-entry LRU per repository. Exact observations are: the proven span, the actual envelope encoding, or a proven lower-bound excess.
- Later reads of the same bytes:
  - oversize go straight to the strict uncached decode, with no scan and no encoding;
  - fitting go straight to the unchanged exact cache path (encode + SHA-256 key), with no scan.
- Without a bound signature, the original #1970 behaviour applies.
- The verdict only selects between two existing paths that return the same strictly checked value. A wrong verdict cannot change a value or the retained cache (unit-tested).
- Unchanged: 64 MiB boundary, cache format and budget, timeouts, strict decode, scope/fingerprint and Saved history validation.

### Same-host A/B/C timing (local container, Python 3.11.18, fresh process and byte-identical copy per trial)
Commands: diagnostic scripts outside the PR (`profile_admission_phases.py`, `run_abc.sh`, `summarize_abc.py`; fixtures built once with A by the pinned harness `7d538dd`, `profile_fitting_saved_checkpoint.py --build`).
- Order `ABCCBABCAACB`: 4 processes per arm, one cold plus 5 warm unchanged Saved GETs, then one separate instrumented observation GET.
- Every response hash, Saved/Working Draft/live checkpoint/Tour table digest and the input SHA are equal across all 36 processes, before and after.

| Input | A buuk | B original #1970 | C candidate |
| --- | ---: | ---: | ---: |
| 512 players, Saved v2 W6, envelope 22,453,313 B, SHA `62f9ad9a…` | 2.440 s | 2.502 s (+2.54%) | 2.479 s (+1.59%) |
| 1,760 players, Saved v2 W6, envelope 65,955,611 B (62.90 MiB, fits), SHA `ddf4c734…` | 6.269 s | 6.361 s (+1.47%) | 6.196 s (−1.16%) |
| Real W12 after-W12 (artifact 15245414522, ZIP SHA `00d901d4…`, DB SHA `08442ef0…`), 76 revisions | 21.646 s | 18.309 s (−15.42%) | 17.893 s (−17.34%) |

- Values are the warm-wall median of process medians.
- The 512 and 1,760 fixtures are new builds from current A. Their SHAs differ from the earlier CI fixtures and are reported separately.
- Separate observation GET:
  - B: 1 scan, 0 verdict lookups. The scan returned inconclusive for both fitting fixtures (72/66/68/80 ms at 512; 219/282/238/224 ms at 1,760) and proved excess at W12 (279/266/324/286 ms).
  - C: 0 scans, 1 remembered verdict. Fitting fixtures keep exactly one encoding, as in A; at W12 there is none.
- Cache entries are identical (22,453,313 / 65,955,611 B / none).
- C adds exactly one validation-signature call per GET (21 → 22). Its digest is already memoized within the read, so total signature CPU is unchanged (A 212–223 ms, C 205–208 ms per GET at 1,760).
- Variance:
  - Fitting process medians overlap across all arms; C vs A at 512 and 1,760 is within noise.
  - At W12, processes 6–12 ran after a container restart on a slower host phase. Within each phase B and C are faster than A, and C vs B (one ~0.3 s scan) is within noise.
- Cold GETs at W12 exceed 120 s in every arm (126–163 s). This is unchanged, and Cold Inspect stays deferred.

### Longer sporting scenario (harness `c1513a52` `states`, real W12, one process per arm, order A, C, B)
- Sequence: cold GET, repeated GET, create-edition Preview + Execute (Working Draft change), first/repeated dirty GET, explicit Save, first/repeated post-Save GET, then a restart in a new process.
- Warm operations sum: A 216.88 s, C 203.15 s (−6.3%), B 224.32 s (+3.4%, single noisy sample).
- Main sequence including cold: A 359.26, C 355.15, B 372.80 s.
- Final view, history (77 revisions / 76 audits, checkpoint/Tour/lifecycle digests) and restart view are equal. Per-request statuses and response byte counts are equal; this harness records no per-request hash.
