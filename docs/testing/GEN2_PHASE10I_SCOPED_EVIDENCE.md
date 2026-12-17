# Phase 10I · local scoped evidence and dependency checkpoints

The baseline is `f0a27cce39bc53725ba549cfa4b545c9b78966d4`
(tree `42823c16`). This slice carries the unmodified Phase 10H local
comparator `aed2bd63` once. It does not activate a workflow or provide a
hosted CI attestation.

## Dependency and conflict checks

For each observed ref, reachability counts are left-only/right-only
against that exact product baseline. `git merge-tree --write-tree`
tested content alignment in memory, without changing branches,
committing a merge, or editing the index.

| Role | Observed exact head | Left/right | Draft merge result |
| --- | --- | ---: | --- |
| `buuk` | `fa4cd02dc5227768f75b3d12d3501a40ded30a68` | 0 / 35 | Ancestor; no extra patch |
| #2261 | `c2b20fa89d4e735b6bcf7beb8355287e9fc010e8` | 0 / 32 | Ancestor; do not reapply |
| #2257 | `f21a233338a613a0487f24126363b9198e2c446b` | 1 / 35 | 9 conflicting paths; intentional reconciliation required |
| #2258 | `53814bb3d563da2810004f0cb7cf44eaca27f28e` | 35 / 35 | No text conflict; package approval and rights gates remain separate |
| #2207 | `a8342ebdf0dac2f6995e88d8529a8f95de7e8a61` | 109 / 73 | 43 conflicting paths on older common base `43fb8b90`; retain archive owner's integration |

The #2257 conflict set includes `.github/workflows/ci.yml`,
`tools/pytest_telemetry.py`, `tools/verify_critical_matrix.py`, the
frontend changed-test helper and five corresponding gate tests. Its 54
changed paths all overlap the product series from their common base.
A conflict-free draft is neither a functional result nor release approval.
Recheck on the combined Phase 10I executable candidate; these are exact
readback conditions for the named Phase 10H head, not predictions.

Suggested order for reviewer work: preserve the existing owned native
ancestor, check the cumulative managed product in executable scenarios,
carry the optional scoped evidence producer once, reconcile #2257's
differing semantics intentionally, and only then consider a separately
approved hosted pilot. Keep #2207 portability, #2258 historical packages,
v2 RNG, and optional performance as independent tracks. No required check,
branch protection, or Merge Queue is activated by this work.

## Fixture provenance

Before this change two fixtures in different folders with the same
source basename and line number could produce identical fixture-origin
fields. Traces now distinguish the checkout-relative repository path and
line, with a portable module/qualname fallback for locked dependencies.
Absolute runner paths are not included. Selection, fixture execution and
existing exact per-test setup/call/teardown checks are unchanged. The new
trace should not be mixed with historical benchmark receipts.

## Local test and negative evidence

The tested code commit `c9fd1a71a` targets locked Linux Python 3.11.18.
One full audited plan retained all 5,159 frozen IDs and added 635, with
no losses. Full plan collection: 43.698 s. The public CLI tested the
existing native Entry-qualification module (26 cases), not the yet
unintegrated automatic Entry implementation. Reference and scoped arms
executed all 78 ordered passing phases with identical cases, fixtures
and phase hashes. Scoped/reference wall elapsed was 2.116/10.771 s;
collection elapsed was 1.291/9.323 s. These are one pair, following a
full plan on the same host, not a whole-suite or hosted benchmark.

Two public CLI negatives, using distinct fresh output paths, exited
nonzero before output: probe modules from different partitions and a
plan validated under a different configured hash seed. The prior
collect-only zero-exit control remains in the historical 10H evidence;
it was not duplicated. 24 focused comparator tests passed, including
the collision and checkout-relocation regression. 451 additionally
selected existing checkout, scope, preflight, producer, verifier and
shard boundary tests passed. No GitHub Actions were dispatched.

[Sanitized plans and paired run summary](evidence/gen2-phase10i-scoped-evidence.json).
