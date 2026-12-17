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
