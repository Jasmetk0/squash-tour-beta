# Test Suite 2.2: evidence and adoption boundary

## Runner environments

[Run 49895936804](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936804)
ran on merge checkout `a492b94442655ae78aa42443d25124ef87826f15`. All 13
shard jobs succeeded. Backend aggregation rejected mismatched hosted image
versions (Ubuntu 26.04, `20261129.15.1` vs `20261214.36.1`). The 5,268
selected IDs are not an accepted aggregate; no test assertion failure was
observed in that run.

| Option | What it establishes | What it does not establish |
| --- | --- | --- |
| Explicit Ubuntu LTS runner label | Stable OS release line | Immutable VM build; GitHub rolls images across runners |
| Digest-pinned OCI userland and locked tools | Reproducible selected userland | Host kernel, CPU, mount behavior or tool used outside the container; requires evidence-aware workflow changes and patch ownership |
| Bounded observed compatibility | Same exact reviewed workload, checkout, lock and behavior on a specific observed pair | Global equivalence or performance comparability; future image revisions need new evidence |
| Immutable VM image under project control | Control over VM provisioning and updates | Safety for untrusted PRs for free; capacity, isolation and patch ownership must be designed first |

GitHub describes its rolling image deployment in
[runner-images](https://github.com/actions/runner-images#image-deployment).
The candidate keeps strict acceptance until a real paired diagnostic and
review support an explicit policy. A common OS label, same Python version
or synthetic positive control alone are not authorization to accept drift.
A pair that lands on the same hosted image is a control, not cross-image proof;
do not retry it automatically. Compare behavior as well as environment, keep
raw image revisions in evidence, and keep benchmarks separately strict.

## Adoption checklist

1. After stabilization, verify actual merge checkout, current PR head/base and
   frozen witness coverage. Do not copy intermediate checkout results forward.
2. On disposable, owner-approved PRs exercise backend, frontend, mixed,
   proven docs-only, unresolved browser-only/external scope, failure, stale
   head/base and cancelled run. Require the exact final check name to appear
   on the intended commit. Do not treat skipped/cancelled as acceptance.
3. Review any changes to workflow, verifier, selectors, locks and the witness
   with trusted reviewers; PR-authored checks are not independent attestation.
   Keep current protections until an explicit, separate owner decision. Ensure
   the branch requires current base, and pin the check's expected GitHub App.
4. This covers Fast CI's PR lanes, not native/hybrid browser acceptance,
   release checks or the merge queue. Do not turn on a required merge-queue
   check until an explicit `merge_group` path provides equivalent (or broader)
   evidence. See [GitHub required-check behavior](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).

## Frontend acceptance is currently red

Same-basename selection loses cross-file assertions. For example
`ViewerPhase1FinalReleaseGuard.test.ts` reads other test files directly;
`viewerVisualQaDoc.test.ts` reads a file outside `web/`, now explicitly
routed. The expanded lane runs Vitest rather than assuming a dependency graph
can be inferred from filenames. It does not exclude failing files.

On the base, Node 20.20.2 independently reproduced five Viewer source-guard
failures from two files and 24 failures in `App.viewerPhase1A.test.tsx`.
Some assertions no longer describe the current Viewer. Do not blanket-update
them or weaken coverage: compare each failing contract to the owned product
behavior before deciding whether to fix implementation or test. The candidate
only restores a missing real QueryClient provider in the Admin diagnostics
component tests; all five original assertions run unchanged and pass.

## Local acceptance and hosted gap

`tests/tools/test_fast_ci_scope.py::test_candidate_acceptance_from_path_classification_to_final_freshness`
runs the **actual** scope resolver and final workflow shell with local
fixtures for path-filter output, job conclusions and read-only GitHub
responses. It is not a replay of the Actions scheduler or the pinned
`paths-filter` action. The matrix supplements the exact ID/artifact verifier
and does not duplicate the expensive backend matrix.

| Scenario | Must succeed in Fast CI | Must not count as acceptance |
| --- | --- | --- |
| Backend-only code | Scope, backend preflight, focused preflight, every planned critical shard, backend verifier and publication | Skipped/missing critical coverage or optional-case evidence presented as executed |
| Frontend-only change | Scope, stable frontend baseline, changed plus full suite as scoped, web build | Green build alone, partial test invocation or an old test/build receipt |
| Mixed backend and frontend | Union of the applicable lanes | A pass from only one side |
| Mixed dependency/security changes | Applicable union plus dedicated World Package security lane and selected preflight steps | A missing or skipped selected security lane |
| Complete ordinary Markdown-only diff | Scope and docs-only quick check; zero-test lane explicitly scoped | An incomplete list, non-Markdown diagnostics or documentation consumed by frontend tests |
| Viewer QA Markdown | Frontend test/build lane | Docs-only substitute |
| Delegated browser script only | No certified Fast CI verdict yet; exact dedicated browser ownership must be integrated separately before requiring this check universally | An all-skipped Fast CI success |
| Unclassified/incomplete diff | Broad fallback covering backend, frontend and applicable explicit checks | Narrow/docs-only success from incomplete scope |
| Missing/corrupt collection or shard, absent phases, wrong run/plan, bad latest retry artifact | No verified backend receipt | Earlier green artifact covering up a newer failure |
| Missing/expired/wrong published backend result metadata | No final success | A bare successful job with an absent or unrelated result artifact |
| Failed, cancelled, or unexpectedly skipped selected job | No successful final check | A fallback success or GitHub's ordinary skipped-job semantics |
| Stale head/base, closed PR, read-only lookup failure | No final success | A green check for a different PR merge |
| Explicitly skipped unselected jobs | Final may pass when all applicable lanes are proven | An unexpected success with evidence from an unselected job |

When backend is selected, the verifier only emits a receipt after the audited
selection and completed execution artifacts validate and the sorted outcomes
file is written. The receipt binds head, base, synthetic merge SHA, run,
attempt and outcomes digest. Final requires an uploaded artifact ID/digest and
looks up only its metadata (exact run, PR head, attempt name, nonexpired
nonzero size and digest). It does not re-download every shard or equate the
outcomes file hash with the archive hash. A same-run previous successful
attempt can be valid on an identical merge; actual hosted propagation of those
outputs must still be observed. Frontend selector and build each emit a
separate receipt after success for that same run and checkout. Final also
checks live PR base SHA and target branch ref SHA. It needs read-only Actions,
pull-request and contents permissions, not PR checkout or write credentials.

### Minimum hosted sequence to propose after local stabilization

1. Reconcile this candidate with the final runtime integration on the current
   target base. Identify the exact base, head and resulting synthetic merge
   SHA. Check the reviewed witness and the new runtime's native critical
   sentinel before spending runner time; disclose any unresolved frontend
   failures independently. Take results from a new merge only.
2. On disposable, separately approved same-workflow PRs, collect the cheap
   docs-only and frontend-only positive lanes first. Observe a deliberately
   failed cheap lane and an interrupted/cancelled attempt without modifying
   repository protections. Verify the actual check name, tested SHA and
   concluded check state, not just job counts. A rerun after base movement
   must not certify the old merge. Keep negative artifact/schema mutations
   local; don't delete or corrupt live evidence.
3. Propose **one** combined mixed PR as the paid full backend proof
   (13 planned shards, locked preflight and aggregate plus selected frontend
   and security). Record exact run/attempt, read-only artifact metadata,
   all-case outcome and ID proof, and clocks/cost separately. The backend-only
   route can be observed independently on a future suitable product PR instead
   of launching a second heavy matrix just to verify a local routing fixture.
   A historical shard passed run with a failed aggregate is not an allowance.
   Do not automatically rerun to sample runner images.
4. Keep current protections and gated browser/release workflows. Only propose
   adopting the new required status after hosted evidence confirms each
   applicable row, realistic cost estimates and exact commit/status source.
   Merge queue remains unsupported; no hosted verification or settings change
   is authorized by this page.

### Coordination with #2256

[Coordination draft](https://github.com/Jasmetk0/squash-tour-beta/pull/2256)
owns the durable `docs/PRE_ALPHA_TEST_POLICY.md` umbrella and
`docs/coordination/FAST_CI.md` proposal. This evidence page covers the exact
#2257 implementation and must not overwrite those files. When drafting the
joint integration, retain #2256's latest reading of statuses, trusted workflow
review, rollback, protected-base proof and separate release/browser rules;
merge the #2257 subsection additively and link this page as acceptance
evidence. The emitted candidate check is exactly `Fast CI Final`, not an
already-required status. The docs-only scope proof here isn't a general
Markdown link checker, and the external browser-only receipt and
`merge_group` remain separate adoption requirements. Reconcile those
differences with the coordinator, not with a protection change.
