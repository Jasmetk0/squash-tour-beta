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
   proven docs-only, delegated browser-only/mixed scope, failure, stale
   head/base and cancelled run. Require the exact final check name to appear
   on the intended commit. Do not treat skipped/cancelled as acceptance.
3. Review any changes to workflow, verifier, selectors, locks and the witness
   with trusted reviewers; PR-authored checks are not independent attestation.
   Keep current protections until an explicit, separate owner decision. Ensure
   the branch requires current base, and pin the check's expected GitHub App.
4. This covers Fast CI's PR lanes and explicitly named delegated browser
   jobs, not general native/hybrid browser or release acceptance or the
   merge queue. Do not turn on a required merge-queue
   check until an explicit `merge_group` path provides equivalent (or broader)
   evidence. See [GitHub required-check behavior](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).

## Frontend selection and historical baseline

Same-basename selection loses cross-file assertions. For example
`ViewerPhase1FinalReleaseGuard.test.ts` reads other test files directly;
`viewerVisualQaDoc.test.ts` reads a file outside `web/`, now explicitly
routed. The expanded lane runs Vitest rather than assuming a dependency graph
can be inferred from filenames. It does not exclude failing files.

On the earlier base, Node 20.20.2 independently reproduced five Viewer source-guard
failures from two files and 24 failures in `App.viewerPhase1A.test.tsx`.
Some assertions no longer describe the current Viewer. Do not blanket-update
them or weaken coverage: compare each failing contract to the owned product
behavior before deciding whether to fix implementation or test. The initial
Admin fix restored a missing real QueryClient provider; all five original
assertions ran unchanged and passed. The consolidated frontend proof is
recorded separately in [the exact candidate handoff](FAST_CI_DEEP_HANDOFF.md).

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
| Delegated browser script only or mixed | The latest successful exact owning PR workflow and each relevant browser job's named command and checkout proof, in addition to any selected ordinary lanes | An all-skipped success, a recent workflow with the same name but the wrong identity, or an older green run replacing the latest red |
| Complete but unclassified diff | Broad fallback covering backend, frontend and applicable explicit checks, plus any recognized delegated owner | Narrow/docs-only success from unknown paths |
| Incomplete file list | Broad fallback attempts relevant compute, but Final remains non-green because it cannot exclude missing delegated work | Claiming complete coverage because the broad Fast CI jobs passed |
| Missing/corrupt collection or shard, absent phases, wrong run/plan, bad latest retry artifact | No verified backend receipt | Earlier green artifact covering up a newer failure |
| Missing/expired/wrong published backend or delegated browser artifact metadata | No final success | A bare successful job with an absent or unrelated artifact |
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
Markdown link checker. Hosted external-browser receipts and `merge_group`
remain separate adoption requirements. Reconcile those differences with the
coordinator, not with a protection change.


## Delegated browsers: read existing execution, do not launch duplicates

The seven exact browser-script exclusions in Fast CI's reviewed path policy
retain their cross-workflow owners. The Native Gen II Managed Viewer has an
additional independent owner axis on its existing explicitly scoped PR paths.
It is not a new exclusion from backend or frontend coverage. Other browser,
API, release and security checks remain separately required when applicable.
Owner workflow IDs are pinned as well as paths and actual job/command names.

| Changed delegated scope | Owning workflow ID and required job |
| --- | --- |
| Full Simulation boundary | `385328447`, canonical boundary / closure / frozen evidence |
| Saved player or Tour replay | `381113573`, real saved tournament replay after restart |
| Entry timing | `402609139`, real Chromium entry timing |
| Player career, season archive, or follow alerts | `417659577`, the respective Chromium matrix axis (each touched axis required) |
| Native Gen II Managed Viewer (existing owner paths, including shared proof action) | `459068717`, Native L5 / Saved lineage and real Chromium |

The Managed Viewer owner path list must match Final's corresponding scope
exactly. Shared proof-action changes select every applicable browser axis,
including the Managed Viewer. The test scripts and underlying expensive real
browser commands are unchanged; the Managed Viewer validates the two exact
expected successful JUnit test names before evidence publication. The owner
records a successful final named proof step **after** the named real browser
step and official evidence upload. The proof checks actual Git HEAD, both
ordered synthetic merge parents, clean tracked inputs, and an upload ID and
digest. The compact v2 proof step name binds PR/merge/base/attempt to that
upload ID and digest. Artifact names retain attempt-1 names and gain an
attempt suffix on a rerun so existing evidence is not overwritten. Final
reads only Actions metadata: for each selected browser it rechecks the
archive's exact ID, name, owning run/PR head, digest, nonzero size and
nonexpired state. It does not download browser archives, attest every file
within them, or guarantee that an artifact remains after Final completes.
An expired archive therefore blocks a later Final-only rerun, including one
considering previously successful jobs retained by an owner partial rerun.

With a complete path inventory, Final selects the newest applicable run
by the pinned owner's workflow number, immutable PR head, source repository
ID and source branch. A same-repository run still needs the provider's PR
link. If that link is empty for a fork, the exact fork identity only selects
a candidate: each selected job still needs the successful named browser
command, exact PR/base/merge-bound proof and live archive. A newer run with
unknown source cannot be bypassed to reuse an older pass. It rejects
pending, cancelled, failed or changed latest records; no older green run
substitutes for a newer red one. Within a completed successful owner run,
it verifies the latest recorded execution of every relevant browser job. A
prior successful job retained by an owner partial rerun can still count only
for that same run and exact PR number/base/merge, with its own attempt in the
proof. A manual browser dispatch, prior base or merely matching PR head does
not count. After all relevant jobs and artifacts are read, Final rechecks
every selected owner so a retry observed while another workflow is being
inspected cannot silently invalidate the earlier receipt. These are bounded
snapshots, not an atomic cross-workflow transaction; the current Fast CI run
separately checks live head and base.

[A historical owner run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50017254496)
confirms the provider's source repository ID and branch fields for an
ordinary PR. It is not evidence that the new verifier, proof step name or fork
fallback works on GitHub Actions.

### Hosted adoption gap: completion order and provider behavior

- The workflows are independently scheduled. Final does at most one short
  read-only reread after a two-second grace for an absent or pending owner.
  It does not poll, queue duplicate browsers or automatically rerun on
  readiness. A fast browser-only Final may still finish first and remain
  non-green. For a stable exact merge, an operator can request a **Final-only**
  rerun after the existing owner completes. GitHub documents retention of
  [outputs from jobs outside a partial rerun](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs);
  confirm the actual candidate check's receipts and selected jobs before
  relying on this procedure. Draft
  browser skips remain unexecuted; Ready-for-review triggers the existing
  scoped owner workflows (entry timing and Managed Viewer also run on Draft).
  A base change
  requires fresh exact owner evidence, not a stale rerun.
- An ambiguous PR association, missing fork event/source metadata, inexact
  synthetic merge, persistent API indexing lag or exhausted metadata listing
  fails closed. The exact fork evidence route is tested with local provider
  fixtures, not a hosted fork; organization approval and token policy can
  still prevent the owner execution or receipt lookup. GitHub evaluates
  owner `paths` filters over a limited changed-file
  list, independently of the PR file-list API used by Fast CI. A relevant path
  outside the owner trigger's diff window may have no independent PR run
  even if Fast CI found it. Split an oversized adoption PR or review a
  separate trigger policy. Do not equate manual or missing execution with a
  pass. See [GitHub's path filter and diff limits](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions#git-diff-comparisons).
- Before making this universal as a required check, request separate approval
  for a disposable same-repo browser-only proof. Observe an owner pending
  result, actual named command and proof step at same merge, explicit
  Final-only rerun, retained/failed browser retry, a cancellation and stale
  base. Separately observe one approved fork browser-only PR before promising
  fork support, then validate the selected mixed route. Corrupt/missing
  evidence has deterministic local regression coverage; do not corrupt live
  artifacts for a negative drill. No hosted execution, protection or
  automation change is accomplished by this adoption note.

These checks assume the owner workflows, verifier, scope mapping and evidence
steps were reviewed as trusted code for this candidate; an Actions provider
is not itself attestation of adversarial PR-authored commands. There is no
`pull_request_target` execution, status injection, or added write permission.


### Native Managed Viewer follow-up (18 December 2026)

Staged from the joined Gen II + Fast CI exact source `44ae748534107c1076b534eab1c91c5f31ed8464`, not on the integration or Dot branch. Registered owner workflow ID `459068717` was verified against its [successful earlier real Chromium run 50271395653](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50271395653) at the original native source. The new receipt wiring on exact source `fbe701b733a6201f83f42ea9c94e04e9684919b4` passed [focused hosted run 50301883768](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50301883768), job 155157695254: **382 passed in 47.07s**; exact tracked source clean. Scope, actual disposable Git checkout proof, JUnit record validation and simulated GitHub artifact/owner faults were exercised. New JUnit guard rejects wrong, duplicate, missing, skipped, failed or errored cases. Retried owners need an attempt-specific artifact. No new real Chromium run or actual PR receipt is claimed here; the earlier browser result covers a different source. Real exact-merge owner evidence remains required at adoption. No branch protection, product runtime or other work branches changed.
