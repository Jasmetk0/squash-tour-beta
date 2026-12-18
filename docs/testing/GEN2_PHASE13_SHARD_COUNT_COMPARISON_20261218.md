# Phase 13 — shard count comparison (18 December 2026)

**Advisory only.** No production CI change, no altered test selection or gate. Item counts and phases are a model of measured prior durations, not benchmarked full-matrix times at every shard count.

## Actual qualified reference

[50364748188 attempt 2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50364748188/attempts/2) completed all 13 shards at #2269 exact head `958775f6e8b420e437a570ceda7aa2d2c7b5b88e`, 5,889 selected nodes. Read the actual successful job logs and phase telemetry across 11 first-attempt + 2 second-attempt shards. Approximate timestamp-derived job wall from first/last recorded timestamp, excluding scheduler wait.

- Median setup before pytest 20.359 s, collection 38.120 s, final tail 4.485 s.
- Median total non-test-phase job overhead 67.772 s (range 53.492–81.353 s). Actual successful-shard aggregate 205.78 runner-minutes, 191.17 phase-minutes; overhead ~7.1%. This excludes failed attempts and other workflows.
- Eleven first-attempt jobs started logging within 2.596 s; no evidence of queue saturation in this specific cohort. This does not guarantee future concurrency.
- Longest indivisible case: `test_fifa_earth_small_run_can_fork_and_continue_independently`, 779.589 measured seconds. Longest original successful job 1248.324 s including setup.
- #2270 current failure occurred at the focused preflight checkout, *before* any shard. It is not evidence that the matrix is too large.

## Same-selection planner sweep

[50379922652](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50379922652) exact implementation `42719e17f0b8268fdfbb353dd0300fca580bf514`, isolated workflow head `7400d74c3cd75ca8bc02e792ed6bc1a0cbd7fedf`. Collected one time, 5,901 unique ordered cases; exact selection event digest `8c32aa195c56e7e094fd651d4622b36acc78ba995e660508e87a1c85658359b7`. All 635 placement units assigned exactly once in each plan, including reviewed two-case split. Same original calibrated weights, shared fixture rules and source-pinned partitioning; no sporting tests or independent plans with different selections.

| Shards | Longest estimated test phase | Estimated longest job (phase + median overhead) | Estimated aggregate runner-minutes | Cases/shard range |
| ---: | ---: | ---: | ---: | ---: |
| 7 | 27:14 | 28:22 | 198.6 | 717–1131 |
| 9 | 21:11 | 22:19 | 200.8 | 403–1004 |
| 10 | 19:04 | 20:12 | 202.0 | 505–843 |
| 11 | 17:20 | 18:28 | 203.1 | 378–988 |
| 12 | 15:53 | 17:01 | 204.2 | 359–741 |
| 13 | 14:40 | 15:48 | 205.4 | 284–801 |
| 14 | 13:37 | 14:45 | 206.5 | 273–730 |
| 15 | 13:00 | 14:07 | 207.6 | 1–804 |
| 16 | 13:00 | 14:07 | 211.5 | 1–741 |
| 18 | 13:00 | 14:07 | 213.7 | 1–606 |
| 20 | 13:00 | 14:07 | 216.0 | 1–896 |
| 24 | 13:00 | 14:07 | 220.5 | 1–670 |

Median overhead from prior qualified jobs is added once per shard. Preflight, other gates, queue delay, artifact verifier, host variance and rerun cost are not included. At 16 shards the reviewed shared storage-fault group no longer fits the balancing target: total expected test-phase work increases by 162.81 s. 15 reaches the 779.591 s indivisible unit; 16–24 offer no modeled critical-path gain. Extremely balanced estimated loads do not imply equal real workloads.

## Recommendation

Keep the current 13 for the not-yet-executed intended-buuk-base matrix on #2270. It is not too many relative to the measured overhead. 15 is the model's useful upper knee (about 101 s / 10.6% shorter longest job than 13, ~2.2 runner-minutes more), not a proven real-world optimum. Do not start many full matrices merely to compare counts. After healthy exact-head CI and evidence, decide whether to test 15 once on a normal reviewed update; retain 13 if transient runner failures or queue pressure dominate. Optimize the ~13-minute single legacy FIFA Earth fork scenario before considering more than 15. Preserve its actual HTTP/SQLite, snapshot removal, fork and independent continuation contracts. No deletion, downgrade, or partial matrix acceptance.
