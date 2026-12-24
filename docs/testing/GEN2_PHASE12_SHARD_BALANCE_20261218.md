# Phase 12 — balance Fast CI critical shards, without changing coverage

## Baseline (partial hosted attempt, not a passing matrix)

[Run 50346887488 attempt 1](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50346887488), PR #2266 head `25ca84e354ad5bf864e4efc69b7769db300de2a4`. Preflight collected 5,821 cases in 625 modules. 11 of 13 shards passed. Shards 5 and 6 were assigned Ubuntu 26.04 image 20261129.15.1 rather than the collection's 20261214.36.1; the platform, Python native libraries and native tools differed. Both correctly stopped before pytest. Do not waive host qualification or interpret their missing tests as a pass. A single failed-jobs-only retry was requested for that exact run after diagnosing the cause.

| Shard | planned cases | pytest phase total (s) | hosted test step (s) | result |
|---:|---:|---:|---:|---|
| 0 | 118 | 996.5 | 1034 | success |
| 1 | 679 | 970.3 | 1017 | success |
| 2 | 376 | 991.7 | 1040 | success |
| 3 | 550 | 926.7 | 975 | success |
| 4 | 426 | 939.2 | 989 | success |
| 5 | 517 | not executed | 2 | host mismatch before pytest |
| 6 | 330 | not executed | 3 | host mismatch before pytest |
| 7 | 470 | 891.3 | 936 | success |
| 8 | 529 | 839.3 | 882 | success |
| 9 | 512 | 888.2 | 936 | success |
| 10 | 556 | 883.1 | 931 | success |
| 11 | 381 | 874.8 | 921 | success |
| 12 | 377 | 652.0 | 698 | success |

The worst successful test step was 1,040 s and the best was 698 s. Shard 0's two isolated result-closure HTTP cases alone took 458.475 s (W52) and 536.775 s (W80), from its summary top_tests (job 155316331050). The old planner cannot schedule these independently, although each uses a fresh tmp_path SQLite database and server.

## Calibration and scheduler change

- Reconstruct the old largest-first planner using the collection's 625 module counts, old timing table and reviewed shared-fixture groups. Exact 13 partition counts and all 524 parsed module placements matched. The old estimated loads were ~980 s each.
- Parse completed verbose pytest result timestamps from the 11 successful jobs, assign each interval to the test's module, and update a module only when its result count exactly matches the audited module count. The sum of timestamp intervals per successful shard differed from its recorded phase total by at most about 1 s. These elapsed estimates are not exact per-module phase telemetry. Preserve prior measurements for modules not fully observed, including two failed shards; preserve old pre-session costs for the seven shared-seed consumers (prepared_slots / storage_fault_seed) to avoid subtracting the session saving twice.
- Update 517 module timing entries and retain old/fallback estimates for the rest. The two exact reviewed per-case weights are additional to the module fallback weight.
- Only split the two exact result-closure case IDs, with a matching source SHA-256, full known selection, positive per-case timing and approved tmp_path/width fixture dependencies. Unknown fixtures, changed source, partial selection, extra cases or missing weights fall back to whole-module allocation. All other modules remain whole. No test ID change, no changed fixture setup lifetime, no changes to the lock, verifier, witness, host qualification, or shard count.
- Validate the new planner on the prior collection using an independent JS calculation (not Python execution). Old split-free refit under the refreshed estimate retains a ~995 s indivisible unit; allowing the two reviewed cases yields projected loads 916, 916, 916, 916, 916, 916, 916, 916, 916, 916, 916, 916, 916 s in shard order. Exact projected counts: 546, 319, 414, 532, 308, 384, 308, 380, 900, 390, 485, 391, 464 (sum 5821). The two cases have different owners, all units disjoint and complete. Projected worst phase load about 916 s (roughly 8% below the observed longest phase, before runner startup/collection). This is a placement model using partial old estimates, not measured speedup; actual fixture guard or changed collection can alter the plan.

## Required hosted verification

The existing preflight runs the planner unit suite, including negative fallback cases. The final matrix must retain exact ordered node hashes, all critical witness IDs, successful test phases, and host qualification. Compare final-head shard test step/phase durations, runner minutes, actual split activation and maximum wall time with the prior run; do not claim a live gain until that evidence exists. No local Python execution: selected executor failed provisioning. No FAX/runtime, product defaults or merge changes.
