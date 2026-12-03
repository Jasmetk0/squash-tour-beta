# Experiment 07, round 2 — attribution inside one authorized native child

**Status: diagnostic prepared and locally component-tested; fresh production measurement blocked. DO NOT MERGE.**

Pinned starting HEAD 9d8b4bec7ceca17662cdf195eba675b21fa8ac27, common base be945627247998984b065050d9f473dd9bd172cd, unchanged production src tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989. Round 1 was negative at batch=1. Do not remove any explicit Save.

## Prior real evidence, not a new benchmark

Merged #1878 (https://github.com/Jasmetk0/squash-tour-beta/pull/1878) already removed repeated source contexts and duplicate preparation in the native worker (32-player global slot worker 53.0 -> 17.9 s, whole scenario 105 -> 62 s). Merged #1905 (https://github.com/Jasmetk0/squash-tour-beta/pull/1905) already uses incremental post-write verification; historical d8 next-slot 44.0 -> 28.6 s, writer lock 35.6 -> 19.6 s, whole sequence 551.3 -> 491.7 s. Its exact old baseline phase attribution: read+plan+prepare ~7 s, sport write 4–5 s, then-independent full post-write verification 21–25 s, parent receipt/commit <0.5 s. These measurements precede further merged optimizations; they do not establish the present bottleneck or a receipt-authentication-specific fraction. Do not reproduce #1878/#1905.

At the pinned current source, authenticate_children is called in _plan_step, _terminal and the independent post-write _install_prepared_step (when post_state is available); other branches use read_native_task_progress. Existing production profiler already measures total authenticate_children time and native contexts but does not separate caller sites and number of historical child receipts. We need that fraction before any additional optimization.

## New diagnostic

scripts/experiments/engine_speed_07_step_attribution.py wraps the unchanged real harness scripts/profile_native_full_simulation_step.py. It records wall time and thread CPU of authenticate_children per caller, including input child count and outcome, with no change to valid inputs, results or propagated original exceptions. The child count is the number offered to a call, not the number actually inspected before a failing call. It reconciles its count with the existing profiler (worker + other threads); it rejects incomplete/dirty-source evidence. It hashes the immutable input database and manifest before/after, retains the existing history digests and reports the worker-specific inclusive time fraction. Caller groups span all threads; do not sum overlapping inclusive measurements as disjoint phases. Instrumented timings are diagnostic, not final A/B speed evidence. No new runtime or workflow code.

Local checks on exact script blob f7da9ed44d0883c2f3bb7a9654ec06b3c71e2440:
- python .../engine_speed_07_step_attribution.py --self-test: PASS (nested wrapper/call-site, original argument and return identity, exception identity, counts and timing).
- python -m py_compile .../engine_speed_07_step_attribution.py: PASS.
- Wrapped the verbatim baseline authenticate_children from the round-1 script (blob 9eb5f895f8edd947f38c2bd569aa831252e44d43) with 449 synthetic receipts. Original and wrapper accepted unchanged input and both rejected a corrupted final result with the same ValueError; 2 calls, 898 offered children, 1 failure recorded. This is diagnostic-component evidence only.

## Exact reproduction when a complete checkout is available

The current pinned harness CLI has global and short, **not slots**. Use Linux, project test dependencies, repository root, and fresh paths. Check git rev-parse HEAD:src equals the tree above; set PYTHONPATH=src, PYTHONHASHSEED=0 and BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 consistently.

    python scripts/profile_native_full_simulation_step.py --clock global --population 8 --root /tmp/exp07-global-input --prepare
    python scripts/experiments/engine_speed_07_step_attribution.py --clock global --input /tmp/exp07-global-input --root /tmp/exp07-global-profile
    python scripts/profile_native_full_simulation_step.py --clock short --root /tmp/exp07-short-input --prepare
    python scripts/experiments/engine_speed_07_step_attribution.py --clock short --input /tmp/exp07-short-input --root /tmp/exp07-short-profile

The global acceptance test executes two next-slot children, explicit Save after each, separate confirm-result commands and Saves, Week Transition, explicit Save and frozen target assertion. It does NOT perform a cold restart. The short matrix is the distinct actual-match/points/all-weeks/season-rollover acceptance. Inspect report.json, receipt-attribution.json, fixture manifest hashes and the history digests; preserve the immutable input for candidate comparison. Run an uninstrumented matched baseline before claiming actual A/B gains. If the total receipt-specific fraction is too small (proposed triage threshold 5% of worker wall), reject this optimization even if its microbenchmark is attractive. If material, evaluate a strictly per-invocation preparation aid without bypassing independently read post-write data or changing Save; include cold reopen and exact history comparison in the matched candidate acceptance.

## Blocker

Repeated git ls-remote in the local container returned 'Could not resolve host: github.com'. The available GitHub connector can inspect/write repository text and existing Actions evidence but has no workflow dispatch operation; the existing real harness requires a complete checkout and real fixture. No new real profile, no new speed claim, no changes to shared CI and no hosted matrix dispatched. This iteration establishes actual prior evidence and a tested diagnostic, not a new functional engine variant. Do not repeat synthetic A/B for the same hypothesis while the real attribution is missing.
