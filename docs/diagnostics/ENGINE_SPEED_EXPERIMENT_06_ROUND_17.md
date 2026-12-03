# Experiment 06 / round 17 — CI failure attribution and isolated correctness gate maintenance

**DO NOT MERGE. Evidence/tooling only, no additional runtime optimization.** Parent `79224b4a779aff701ab72fd8a2d0b666082a739b`, shared baseline `be945627247998984b065050d9f473dd9bd172cd`. This round prioritizes a newly observed correctness-gate blocker over another speculative microbenchmark.

## Actual cumulative CI results

For parent HEAD, [Fast CI run 47078780194](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078780194), backend job [144157150901](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078780194/job/144157150901), failed during "Run PR critical backend tests". Log summary: **1678 passed, 1 failed, 1 skipped, 2476 deselected**; 9661.88 s reported pytest duration; stopped after first failure. No claim that the rest passed. The first failing case is:

`tests/application/test_native_sporting_legacy_fence.py::test_reference_calendar_equality_cannot_grant_legacy_ownership[False]`

`AttributeError: 'Session' object has no attribute 'get'` in `src/beta_engine/application/run_calendar_read_authority.py:161`, at `branch = session.get(RunBranchModel, branch_id)`.

Three existing acceptance workflows at the same HEAD completed successfully:
- [Native Overlapping Cross-season Signed](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078780382)
- [Native Two Signed Seasons](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078780141)
- [Native Four Editions Consecutive Weeks](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47078780205)

These are cumulative branch results, not isolated per-prototype evidence or performance comparisons. No workflow dispatched or edited. The common baseline returned no pull_request workflow runs through the commit query; no actual baseline CI rerun performed.

## Attribution

Retrieved both complete files at both pinned refs, compared exact returned source text. Both are identical:
- tests/application/test_native_sporting_legacy_fence.py
- src/beta_engine/application/run_calendar_read_authority.py

The test supplies a local mock Session implementing only scalar(). The existing production fence now uses Session.get() to inspect the branch and its Saved head before the legacy clock/ownership query. Thus the original mock fails before its intended assertion, for either boolean native_owner setting. This is a source-level defect already present on the shared baseline, not a demonstrated regression caused by our prototypes. A real baseline pytest run is still needed for complete confirmation.

## Executed local reproduction

Copied the exact require_supported_legacy_sporting_calendar function from the pinned baseline into /tmp/exp1986r17/fence.py. Verified trimmed length 2194 and FNV-1a 9e1a612f against connector source. Executed its unchanged body using a minimal clock/resolver and mock SQL model/query stand-ins (not a real DB session or full engine). Original mock has only scalar; extended mock implements get and records calls. Six cases actually executed and assertions passed:

| Mock | Input | Observed outcome | scalar calls |
|---|---|---|---:|
| Original | nonnative | AttributeError missing get | 0 |
| Original | native checkpoint | AttributeError missing get | 0 |
| Extended | nonnative | returns exact clock | 1 |
| Extended | native checkpoint | ValueError native population sporting checkpoint | 1 |
| Extended | native_fork_saved_root.v1 | ValueError independent native Branch aggregate | 0 |
| Extended | native_fork_saved_root.v2 | ValueError independent native Branch aggregate | 0 |

The final two cases also asserted two get calls. No production fence weakening. Suggested test-only repair for the coordinating integration owner: implement Session.get for the existing mock, explicitly representing the non-fork branch/head, and add separate coverage for both native fork schema versions. Do not remove the production get checks. No change to those unrelated files in this experimental branch.

## Runner maintenance

Add independent rounds 14 and 15 to the isolated correctness runner (round 15 selects original unconditional streaming commit). Round 16 is intentionally not an independently applicable delta, so its hybrid is excluded: it requires the combined target function patch from rounds 15+16. The round 15 regression test was already extended in the later branch but runner applies only the selected round's src/tests delta. No real execution of the expanded round mapping in the full repository. Existing test paths were checked at pinned refs.

## Reproduction on a full checkout

```bash
git worktree add --detach /tmp/exp06-baseline be945627247998984b065050d9f473dd9bd172cd
cd /tmp/exp06-baseline
PYTHONPATH=src python -m pytest -q tests/application/test_native_sporting_legacy_fence.py
```

Use a compatible installed dependency environment. Repeat the test against the pinned round-16 HEAD in a separate disposable worktree, then compare the exact failures. Do not mutate baseline. For the independent round 14/15 gates use the existing runner, one at a time:
```bash
python scripts/run_isolated_engine_experiment.py 14 --output /tmp/exp06-r14-tests
python scripts/run_isolated_engine_experiment.py 15 --output /tmp/exp06-r15-tests
```

Local full checkout unavailable; no new native performance measurement. Next: isolate a high-priority candidate with real fixtures if possible; otherwise another independent hypothesis. Alert integration owner to the baseline test issue rather than repeatedly restarting long Fast CI to reach the same failure. Draft stays open, no shared workflow/base changes.
