# Phase 10H: integration dependencies and scoped evidence

This is a local, opt-in diagnostics slice, not a workflow change or a required
check. Nothing here changes the backend test inventory or declares a PR accepted.

## Pinned Git graph

Read-only fetch; ancestor counts are `git rev-list --left-right --count <ref>...<native>`
after deepening the checkout enough to reach the common ancestor. Ref names can
move; use the object IDs when reproducing the statements.

| Role | Observed commit | Relation to native baseline |
| --- | --- | --- |
| `buuk` | `fa4cd02dc5227768f75b3d12d3501a40ded30a68` | Ancestor; 0 left, 32 right |
| #2261 | `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8` | Ancestor; 0 left, 29 right |
| #2257 | `f21a233338a613a0487f24126363b9198e2c446b` | Independent from the same buuk; 1 left, 32 right |
| Phase 10G native baseline | `3bc66af296b79bb0141fef7606f760d7317a70dc` | Tree `ea20aefe8e017f9a7f01bd1fcf1c23b893bc9cae` |
| Phase 10G published local comparator | `a7611508acaf60273e94ffcda8a2ed8618bfc6c4` | Separate evidence branch; ported as two commits below |

## Reviewable slices and prerequisites

1. **Native base and sporting slices.** The 10G baseline already contains the
   pinned #2261 head. Do not reapply it as an additional patch. The stages
   layer W52/W61 sporting composition and two-season evidence
   (`bd7f7424` through `1464d825`), opt-in management and browser
   (`36574fb3` through `2b882c27`), then the late package, draft, history
   and campaign work (`629517ee` through `3bc66af2`). These are dependency
   ranges, not claims that each individual commit can be reapplied in isolation.
   See the native handoff for exact product and machine acceptance limits.
2. **Local test-tool slice.** On top of 10G, `3b0456f5054bebc3ba450b4cfef99bdb5527c563`
   ports the 10G comparator/proofs and `b407b6e0a2b0c0575565704be4c8f0aa177ff1f1`
   ports the 49-case report. `8e00ddd42f65d488286dd69d1ac2e70746c48f8e`
   hardens report publication. This depends on the existing checkout/index,
   locked Linux Python dependencies, full critical witness, verifier and shard
   planner at the selected tree. It does **not** require a merge of #2257, an
   Actions job, change to branch protections or a Gen II runtime modification.
3. **Required check adoption stays separate.** The 10D composition
   `36574fb3c270228b7881a16362523aaca625c1c4` already contains an evolved CI
   implementation. Every path changed by the observed #2257 commit is also
   changed between buuk and the 10G baseline, including both workflows,
   verifier, telemetry, selector and critical witness. The workflow and
   verifier blobs themselves differ. Reconcile intent with #2257's owner,
   not by a blind cherry-pick or by treating its green individual jobs as an
   accepted aggregate. Preserve the existing strict runner/provenance checks.
   Before a future hosted pilot, the trusted reviewer must verify the exact
   candidate wiring, full inventory and changed-path policy; then separately
   approve a small acceptance run using the matrix in
   [Fast CI Final adoption](FAST_CI_FINAL_ADOPTION.md). No default scope,
   `buuk` protection, or Merge Queue adoption follows from this work.

## The report-publishing fix

The experiment previously trusted pytest's successful process exit when
writing an execution report. A collect-only run or hook-driven premature exit
can return zero without proving execution, and later aggregation only checked
per-phase totals. The report producer now requires the planned ordered roster
and exactly one genuine passing setup, call and teardown for each node,
rejecting repeated/missing nodes, skips and expected/unexpected passes marked
by xfail. A scoped collection-only partition must not emit test phases.
These checks do not change production CI or strip intentionally skipped tests
from its normal inventory; such a local pair cannot serve as timing evidence.

## Local evidence on the implementation commit

Linux, Python 3.11.18, SQLite 3.55.0; dependency lock checked and
`pip check` clean. Focused comparator tests: 23 passed in 1.36 s; Ruff
passed. The actual CLI's audited full collection planned 5,794 IDs (5,159
frozen plus 635 additions), hash
`8421e0cca869c9e2309462e5820f893936faaba7996a3befdfc2b2be82692c7c`,
with 58.24 s collection and 59.93 s pytest wall. Neither old measured module
group spans only one current partition: the 49-case group was refused before
execution without a report; the two W52 modules now land in partitions 5 and 8
(zero-based). Earlier pairs remain evidence for their exact old test plan
only. A negative CLI control supplied `PYTEST_ADDOPTS=--collect-only` with
a separate scratch manifest rebound to that exact setting (all planned case
rows unchanged). The CLI exited 1 with missing execution phases and wrote no
execution report. This demonstrates more than rejecting an environment mismatch.

No whole-matrix, hosted compatibility, full workflow rerun semantics, browser,
or private FAX behavior was run by this test-tool branch. Phase 10G's local
W52 and 49-case results are not an acceptance claim for this commit.

A fresh bounded pair successfully exercised the existing CLI planner, scoped
runner, full-collection reference runner, and report comparator with
`--probe tests/domain/test_calendar_official_ranking.py`:

| Arm | Passing cases | Passing phases | Collection | Pytest wall |
| --- | ---: | ---: | ---: | ---: |
| Scoped first | 29 | 87 | 0.066 s | 0.661 s |
| Full-collection reference | 29 | 87 | 67.014 s | 68.778 s |

Case digest `c7bfdad4e09176e0ee691d4282f1c44ef0cd735792fa40a269659892916d05c8`,
fixture trace `a3876b55585523f6641aa28c4726ceeecbe454851381a9ed7b3e4b74e04c47b6`,
phase trace `ddf4055d17541283eb8172861e56a613844a4311171ad904adf568aa4c06196c`
matched. This one cheap ranking module was chosen because it still resides
in one current shard. Nearly all observed difference is discovery, not
ranking computation; do not project this ratio onto full or hosted CI.
