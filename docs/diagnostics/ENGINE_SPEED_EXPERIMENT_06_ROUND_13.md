# Experiment 06 / round 13 — isolated correctness runner and CI evidence

**DO NOT MERGE. Evidence/tooling only; no new runtime change.** Parent `a24cd1ce72c1273d70d94939508b6d40fffeaff0`, shared baseline `be945627247998984b065050d9f473dd9bd172cd`. This round addresses the full-repository verification gap rather than repeating synthetic performance tests.

## Actual state observed

Local `git ls-remote https://github.com/Jasmetk0/squash-tour-beta.git HEAD` failed with "Could not resolve host: github.com". Connector exposes file/commit reads and workflow-run/job inspection, but no workflow dispatch action or direct full source archive materialization into local checkout was available. No nightly matrix launched, no shared workflow altered.

Existing [Fast CI run 47074132044](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47074132044) for parent `a24cd1ce72c1273d70d94939508b6d40fffeaff0` was inspected: changes job succeeded; backend job 144141068855 was in progress, dependencies and Compile backend source succeeded, browser authority structure check succeeded, PR critical tests still running. Other existing runs included 47074132013 (Native Four Editions Consecutive Weeks) and 47074132029 (Native Two Signed Seasons), both in progress at inspection. No passing final integration result claimed. Existing ci.yml uses `pytest -v -m pr_critical --maxfail=1 --durations=10`; the added focused experiment tests do not acquire that marker automatically. Do not equate an existing CI pass with execution of every experimental test, or a cumulative branch with isolated A/B.

## New runner

`scripts/run_isolated_engine_experiment.py` pins all nine runtime commits, creates disposable detached worktrees at the common baseline, and applies only the selected commit's src/ and tests/ delta to B. It never imports earlier experiment changes merely because they precede the selected commit. Before patching it checks applicability; errors are reported rather than silently cherry-picking a different base. Existing relevant domain tests run in A and B; the newly added candidate tests run explicitly in B. It records SHA, parent, changed files, patch, commands, exit status, timeout and logs. It removes both disposable worktrees; no branch update or workflow dispatch. Default 180-second timeout per variant, one round per invocation. Patch-only mode performs no tests. All selected test paths confirmed present in the pinned HEAD tree; all nine candidate commit IDs and parents verified through connector. Actual patch applicability on the full checkout and actual test outcomes remain unverified.

## Executed local runner self-test

Compiled the exact runner with `python -m py_compile`. SHA-256 `0e7fd741570cebcf8b8f9e4e4f245bb72e077341a90a243ec06d499885764a17`. Executed `execute()` against a temporary miniature local git repository with baseline source/test, an unrelated earlier source commit, and one selected source+test commit. Candidate test asserted the unrelated source file was absent. Results:

| Scenario | Exit | Actual result |
|---|---:|---|
| Patch-only A/B | 0 | both patch_ok |
| Real pytest in temporary miniature repo | 0 | A passed, B passed |
| Dependent patch against baseline | 1 | rejected: src/unrelated.py absent |
| Cleanup check | 0 | original checkout clean; temporary worktrees removed |

These validate the runner mechanics only. They are **not Squash Engine tests**. No new wall/CPU/RSS performance measurement or runtime speedup claimed. Runner's elapsed_s includes test startup and differing A/B test selections; it is not a comparable performance measure.

## Reproduction on a real checkout

Use an existing clone with a compatible installed dependency environment. Fetch the two named experimental refs if missing, without switching the current branch; then run the script from the experiment branch (or copy it into a neutral location). Output path must not already exist. Pass an absolute Python interpreter path if not using the invoking interpreter.

```bash
git fetch origin experiment/engine-speed-20261203-baseline experiment/engine-speed-20261203-06
python scripts/run_isolated_engine_experiment.py 12 --output /tmp/exp06-r12-preflight --patch-only
python scripts/run_isolated_engine_experiment.py 12 --output /tmp/exp06-r12-tests --timeout 180
```

Supported rounds: 1,2,3,5,7,8,10,11,12. Start with 12 (actual v12 tournament fixture and newly added fallback/call-count regression) or 10 (existing v11 chain validation). If a selected isolated patch conflicts, stop and document the failure rather than automatically importing other optimizations. A/B selected test pass is an integration correctness gate, not a native Saved benchmark. Actual Saved fixture, wall/CPU/RSS, full output fingerprint and restart/replay measurement still required before production integration. Next: use this runner on a clone if available, otherwise investigate one additional independent source-level hypothesis; don't repeat the same blocked clone attempt without new evidence.
