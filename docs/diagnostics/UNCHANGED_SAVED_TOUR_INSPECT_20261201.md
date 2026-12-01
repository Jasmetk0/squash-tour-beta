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
