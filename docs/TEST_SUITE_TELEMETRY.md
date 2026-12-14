# Fast CI test timing

Fast CI publishes a collection artifact and one execution artifact per existing
backend critical shard. Names contain the shard number and GitHub run attempt.
Use the same workflow run and attempt for timing comparisons.
The 2.1 candidate uses thirteen partitions. Pass `--partitions 9` to both audit and execution for a nine-runner comparison. The five-runner commands below retain the original layout size.

- `summary.json` records the tested checkout and PR head, runtime and runner
  image, selection size, exit code, collection and pytest process wall time,
  time to first failure, phase totals and the ten slowest tests and fixtures.
- `events.jsonl` contains the ordered selection of pytest node IDs, individual
  setup, call and teardown reports, and each actual fixture setup with source,
  scope, requesting scope owner and elapsed time. Nested subtests have separate
  events under the parent node ID. Their time is included in the outer call. Fixture reuse does not emit a
  setup event. Fixture times can overlap nested fixture work and test phases.
  Helpers called directly inside a test, including database copies, are included
  in that phase. Measure those helpers separately before attributing their cost.
- Compare the audit selection with the disjoint union of shard selections.
  A nonzero exit code, missing summary or incomplete set of teardown reports
  can indicate a partial execution. Preserve such evidence and exclude it from
  completed-run timing comparisons.
- Shard runner-minutes in these artifacts cover the pytest process. Use GitHub
  job `started_at` and `completed_at` for full runner-minutes, including checkout,
  installation and upload. Derive CI elapsed time from the workflow timestamps.
  Keep queue time separate where the GitHub job exposes its creation time.

To reproduce the existing selector and emit artifacts locally with the locked
Fast CI environment and the same checkout:

~~~sh
PYTHONPATH=src python tools/run_pr_critical_shard.py --partitions 5 --audit --telemetry-dir /tmp/pytest-collection
PYTHONPATH=src python tools/run_pr_critical_shard.py --partitions 5 --partition 0 --telemetry-dir /tmp/pytest-shard-0
~~~

## Historical comparison

The completed #2145 [Fast CI run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49100390713)
selected 5,098 cases. Its five critical jobs used 195.82 runner-minutes. Timing
comes from GitHub job intervals and pytest's final summaries.

| Shard | Cases | Job seconds | Pytest seconds |
| --- | ---: | ---: | ---: |
| 0 | 935 | 2434 | 2403.13 |
| 1 | 921 | 3266 | 3234.87 |
| 2 | 944 | 2906 | 2883.45 |
| 3 | 1354 | 1527 | 1499.30 |
| 4 | 944 | 1616 | 1588.55 |

The slowest job took 2.14 times as long as the quickest. The slowest observed
call was the FIFA Earth small-run fork at 842.99 s. The W80 and W52 native
result-closure calls took 513.82 s and 450.80 s. The two Earth 1,000-player
product runs with Save, reopen and fork took 439.21 s. The largest setup
reported in the top-ten lists was Saved v2 history equivalence at 129.56 s.
The logs only retain the top ten phases per shard. Use complete telemetry for
fixture attribution and for weight calibration on the merged Gen II baseline.


## Measured allocation experiment

Measured weights come from the completed historical run above. Each module
weight sums intervals between consecutive final pytest outcomes, at millisecond
resolution. Log transport, startup, collection and end-of-session reporting can
affect the intervals. The intervals are historical wall-time observations and
should not be used as fixture timings.

The replay recovered all 5,098 node IDs, including outcomes printed on a
separate line. Both historical and proposed assignments have the same disjoint
selection. The offline result reduces the peak summed test interval from
3,201.75 s to 2,294.38 s (28.3% modeled). Use the actual workflow to measure the
trial. Avoid attributing runner-image, scheduling and dependency-installation
differences to module placement. A module retains the legacy estimate if the
recorded case count differs from the current collection. For a comparable local
run add `--legacy-weights` to both audit and execution commands.

## Execution coverage

Backend PR critical checks that the disjoint union of executed test IDs equals
the unpartitioned collection and verifies each phase sequence, including setup
skips. It publishes the sorted node-to-outcome mapping as `results.json` and
records its SHA-256 in the log. When retrying failed jobs the verifier takes
the latest available attempt of each partition from this run and checks the PR
head. Incomplete evidence fails the aggregation. For a fresh measurement use a
single attempt with all shards running together.

## Fixture-aware planning trial

The 2.1 weights use [complete pytest events from #2158](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49136437274)
and [#2163](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137787578).
The [calibration job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49152062787/job/151200974170)
checked the two disjoint selections against their own collections and measured
5,094 and 5,095 cases. For each module it averaged the sum of setup, call and
teardown seconds from each matching case count. Each subtest is included through
its parent. Fixture setup times overlap pytest phases and are never added to
the totals. The eight new history cases use the fallback until timed.

The previous two runs paid for a fresh SQLite setup in every consumer module.
In this candidate pytest resolves the actual fixture dependencies after
selection. Modules that share `storage_fault_seed` or `prepared_slots` can stay
on one runner. The planner discounts the historical repeated setup once for
each additional module. It groups only calibrated modules whose combined
estimate fits the mean shard budget. Each module stays whole and each shard
preserves the original test order. The database is local to a single pytest
process. Tests still operate on private copies.

The estimates of 42.441 s per storage seed and 41.855 s per global slot seed
apply to the two calibration runs. When recalibrating using shared sessions,
charge each preparation exactly once. Repeating the same discount on data
already collected with sharing would underestimate the work.

| Schedule on the 5,103-case integration candidate | Longest estimated pytest phases |
| --- | ---: |
| Historical weights, 9 shards | 1,590 s |
| New weights with sharing, 9 shards | 1,326 s |
| New weights with sharing, 12 shards | 994 s |
| New weights with sharing, 13 shards | 979 s |
| New weights with sharing, 14 shards | 979 s |

These are offline estimates. Queueing, both preflights, collection, runner
variation, installation and the final aggregation are additional costs.
Thirteen is the smallest of these layouts that isolates the complete W52/W80
result closure module. Its two cases were the largest combined cost across
both samples. The next largest module exercises the FIFA Earth small-run fork.
Both must retain their native persistence, restart and history checks. No
simulation contract is moved to Gen II by this planner change.

For a new measurement, use a single Fast CI attempt per configuration, check
the checkout, the number of setups per named fixture and both critical
`results.json` SHA-256 values. Compare wall time and summed GitHub job minutes
separately. For the historical schedule use the planner and weights at
`3e8c1f882df0a8fd355ae75592fabb74d9eebf09`. Setting nine partitions on the new
planner retains the new weights and grouping. `--legacy-weights` instead uses
the initial manual estimates and disables grouping.

## Shared W2 for two follow-up knockout modules

The eight-player unscored and four-player scored follow-up tests both establish
the same initial 2030 calendar, play the same opening match and Save the W2
transition before varying the tournament command. Reuse that setup only within
one pytest session, with separate immutable seeds per calendar. Open each test
on its own SQLite backup. Keep all commands, negative cases, normal Save,
replay, restart, original history and Restore assertions in each body.
The session checks both seed digests again at teardown.

[Paired execution](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49314765833/job/151741646810)
on the same runner, using the exact two modules on f87a401d and on d533558a.
The four executions retained all four node IDs and twelve phase outcomes per execution.

| Order | Seconds including setup and teardown |
|---|---:|
| Original 1 | 690.622 |
| Shared 1 | 668.482 |
| Shared 2 | 668.258 |
| Original 2 | 679.391 |

The observed mean saving of 16.636 seconds is charged once when the two complete
modules fit in one shard. Each width is independently initialized. Recalibration
must account for the original cost already removed from a shared execution.
This does not predict total Fast CI time. Different user-facing scenarios
and the real W52/W80 closure tests remain separate.
