# Gen II validation foundation: Phase 10C integration notes

## Exact ownership

- PR #2257 Fast CI and Viewer review baseline: `f3c1d94b2700165669e991447837539a1aba0244`.
- Runtime review baseline: PR #2261 `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8`.
- Common base: `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`; both are still independent drafts.
- The reviewed baseline pair composes to tree `7284639f1c52d91b7c14dd3ea34d9b871fbdc938` by an explicit three-way from that base. There is no file overlap between #2261 and the prior CI + Viewer candidate. #2258 owns package implementation and is not included.
- #2256 only overlaps `docs/PRE_ALPHA_TEST_POLICY.md`. A separate preview tree `9938d38f8491a174a1e21884907d2a693900227c` combined the old #2257 candidate with #2256 `a0f19c7eec16f34934017f5c7bae97e42838821e` and retained both sections. Keep that document under #2256 coordination. Preserve the 27-season ATP requirement, 25-season FAX gate, distinction from the two-season engineering checkpoint, independent Browser/Native Tour gates and explicit protection adoption. This candidate does not include that preview or change those gates.

## Compatibility and adoption boundaries

1. Review the Public Viewer wire as a product slice independent of the workflow. The saved comparison endpoint continues to bind the exact current revision. Stock directories otherwise operate at their existing Saved context, with genuine unavailability for ratings and derived top-by-internal-rating. This is not a review of every stock Viewer endpoint or proof of native Gen II Viewer.
2. Keep the existing backend collection execution on the shared runner until the opt-in scoped experiment has comparable end-to-end execution, fixture, import-order, outcome and runner proof. Do not equate exact collected node IDs with identical test execution. Keep the strict existing runner-image gate.
3. Review the Fast CI sync changes separately; no externally trusted status or protection is introduced. Use `FAST_CI_FINAL_ADOPTION.md` for the lowest-cost provider proof, awaiting independent authorization. The saved Public roster has its own existing browser workflow; it is not one of the seven Fast CI delegated exceptions.
4. The Gen II foundation is test-only. It does not award runtime/package readiness and does not imply support for Earth/ATP/FAX, Phase 10C packaging, native Viewer, or release acceptance. Keep the Restore/week RNG research as a separate opt-in experiment with the earlier negative witness; no default policy or signed replay changes.
5. The benchmark is a budget-sized synthetic tool, not a FAX replacement. Record each scenario, environment, operation counts, service-vs-total definitions and exact code revision. Do not extrapolate season throughput or billed CI cost from these runs.

## Gen I test disposition (no deletion)

- Possible retirement only **after confirmed stock-clone support removal**: `tests/application/test_legacy_run_clone_namespace.py::test_clone_namespace_creates_only_remapped_legacy_data` and `tests/application/test_legacy_run_clone_preflight.py::test_clone_preflight_marks_future_checkpoint_kinds_unsupported`. Both protect legacy-only shape or classification today; the old clone code still has a reachable route in the stock repository.
- Keep the stock-clone rollback contract until the equivalent supported recovery path is verified. Also keep `test_stock_viewer_and_native_fork_migration_preflight` and `test_internal_gen2_migration_play_replay_and_gen1_fallback`: these protect actual migration and fallback, not just legacy implementation shape.
- Keep common sporting, calendar, ranking and export contracts until explicitly mapped to an equivalent executed test. A small synthetic rollover is not the former W52/W61 or package-Q/Main acceptance.

## Local evidence and tested surfaces

- First exact combined tree `026b1d8b6fa3172076cba685a1ac840cd1eb383a`: 430 focused Python tests and 4,244 frontend tests in 418 files passed, including a production build. CPython 3.11.18, Node 20.20.2, Vitest 4.1.12. This is not a full combined backend matrix. For the later review tree, reuse frontend evidence only if `web/src`, Vitest/Vite config, package files and the frontend test inputs still match that tree.
- The [stock Viewer follow-up](https://github.com/Jasmetk0/squash-tour-beta/commit/d5130afa80fd357492a2573e8a5b6f5582d896bd) passed 12 targeted Python checks including actual Saved HTTP/SQLite and forced storage-error redaction. Its existing dedicated real-browser acceptance passed on the second local attempt: Chrome for Testing 156.0.8078.4 with Playwright 1.64.1, real Saved state before/after, Czech and English, 4 rating/fitness display redactions, 3 incorrect time states rejected, explicit GET retry and no SQLite mutation. The initial renderer crashed during a negative-case reload; the full repeat succeeded without reducing scope. No hosted assertion is made.
- The [Fast CI scope sync follow-up](https://github.com/Jasmetk0/squash-tour-beta/commit/6ef2946574d6fccd9513dc259b1c2c0005085651) passed 271 focused scope/wiring/evidence tests plus actionlint 1.7.11. GitHub's documented retained job outputs on partial runs do not establish this workflow's exact dynamic marker or fork metadata shape. Keep those live provider observations open; don't trigger a heavy matrix to answer them.
- [RNG shadow](https://github.com/Jasmetk0/squash-tour-beta/commit/4513e9bef9fc0efc18cb0ca055733662c7f8dcb7) stays off the integration tree. The new shadow procedure passed on the generated HTTP/SQLite case alongside 55 focused tests; the original negative witness still intentionally stops at the observed 128→129 Positioning difference. Another observed mechanism is Full Simulation v2 child seeds keyed by the reviewed parent payload, so the weekly shadow is not a product-wide parity claim.

- Stock Viewer follow-up changed the live browser script but not `web/src`, the lock/package, Vite/TypeScript config, prebuild script or the manual QA document read by frontend tests. The 4,244 frontend outcomes therefore transfer to the unchanged frontend test inputs, not to the new browser script (which was exercised separately).

## Short next hosted proof (not dispatched)

On a separately approved disposable Draft, keep existing branch protections
and use a docs-only lane plus one existing delegated-browser path each on its
own simple review. Verify Final's exact check origin/name, the actual synthetic
merge parent tuple, owner archive ID/digest and how the Jobs API reports the
post-upload dynamic marker. For a stable exact head/base and retained archive,
observe the explicit Final-only recheck. Exercise a focused cancelled attempt
or a naturally interrupted retry, not a second paid matrix. Fork token/PR
association and real retry timing remain distinct. A later mixed check needs
one separately approved full backend run; the earlier same-runner-image probe
did not qualify different hosted images. No mandatory check is changed here.

## Scaling observations (not a speedup claim)

The four sequential local scenarios all used one edition and the exact same
benchmark executable. 8 players / 4 Main entrants / W4 took 20.09s (19.71s CPU);
32/4/W4 took 19.31s (19.14 CPU); 32/8/W4 took 26.85s (26.82 CPU); and 32/8
with two additional saves through S2W2 took 25.39s (25.14 CPU).
The last case replayed 13 commands/12 signed revisions from root after a fresh
server and a real Restore. At 32/8, largest waited child peaked around
267,424 KiB; the longer lineage kept 1,076,130 bytes of compressed stored
payload (not DB file size). Roster and bracket changes also change actual rally
work; C and D both played 7 matches/432 rallies, but D's raw elapsed time did not
increase despite added operations, showing this one-pass timing is noisy.
Do not infer solver scaling or a benefit until repeated same-host A/B on
identical workloads. Edition-density, 1,000 players and real packs remain open.

[Benchmark source and full operation/disk table](https://github.com/Jasmetk0/squash-tour-beta/commit/5835c53e32c946eb85a4c0e74b6c4462a8b7dae3).

## Still to decide

- Keep saved-data/API compatibility under the Public product rule. No new
  Reveal mode, no native Viewer compatibility claim, no private career access.
- Decide whether a newly signed Restore or Fork of equivalent sporting state
  should preserve future rolls across identities. Master PAQ-127 governs
  identical Saved input and recorded command/seed, which the current witness
  does not violate. If a stronger product contract is desired, first design
  versioned PAQ-128 seed/provenance handling; keep archived receipts/replays.
- Next Phase 10C evidence: a real production-native package acceptance that
  authenticates a reviewed Q/Main feeder across Save/restart and advances to an
  exact next-week ranking. Keep the newly runnable component contract and old
  broader mixed/legacy qualification acceptance separate until then.

## Candidate contents (versus #2261)

- Only two production files differ from #2261:
  `src/beta_engine/api/routers/viewer_people.py` and
  `src/beta_engine/application/viewer_people_read_model.py`, carrying the
  reviewed stock Viewer boundary. No Gen II runtime or package files change.
- Real parentless HTTP and recovery cases share the generated L5 fixture. The
  separate authored 4-Q/8-Main component uses the real match feeder, match
  simulator and ranking engine in memory. It verifies two Q wins feed Main,
  seven Main matches, no prepublication ranking, W1 rollover results
  and expiry one season later. It is not a native package install or a user
  acceptance gate. Both old and new scenarios remain.
- The ten changed native/Phase 10C files and all tracked native engine,
  domain, infrastructure, configuration, routers used by the native tests,
  and build inputs were checked for byte equality against that test-only
  branch; the only additional application change is the stock Viewer people
  projection outside this native entry point.
- [Native test and synthetic Phase 10C fixture branch](https://github.com/Jasmetk0/squash-tour-beta/commit/843225c5b4e4e5c0f882c1ad898d4d8671e8e888):
  30/30 scheduled knockout/feeder/results checks on its exact tree. Pre/post
  extraction plan serialization was byte-identical for the existing W52,
  W80/S56 and terminal W52 cases.
- Across the consolidated code, 454 focused Fast CI, stock Viewer and
  scheduled Phase 10C component checks passed in 56.73s on locked CPython
  3.11.18. The separate pinned native run returned 9/9, including actual
  restart/Fork/crash, root replay, original ranked Main and slot-order
  controls. Neither focused set replaces the full backend CI matrix.

## Scoped backend collection experiment: separate, not activated

The independent opt-in implementation measured a local full planner pass and
all 13 scoped collection legs on one exact candidate. All **5,303 distinct
IDs in 582 modules**, including the **5,159 frozen witness IDs**, were
preserved, as were ordered fixture providers and marker names. The full audit
was 59.32s measured wall; narrow discovery ranged 9.45–20.32s (median 16.50s),
with maximum waited-child RSS 209,740–324,132 KiB vs 358,720 KiB on that audit.
This is a local discovery comparison, not a 13-shard execution result or an
estimate of GitHub bill or critical path. Ordered provider identities and marker
names cannot by themselves prove values, predicates or module import side
effects. The strict hosted image requirement and current default broad
collection remain unchanged.

[Source-only Fork helper follow-up](https://github.com/Jasmetk0/squash-tour-beta/commit/36f44c552d846661a98610f7e0d5efd6743b3325)
removes an unverified nested-fork argument without altering the supported
command. A fresh copied generated store passed child Fork + independent audit
(1 step / 3 revisions) with the source head unchanged. The earlier 9-test count
belongs to the parent test tree, not a second run.
