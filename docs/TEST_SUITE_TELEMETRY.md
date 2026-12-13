# Fast CI test timing

Fast CI publishes a collection artifact and one execution artifact per existing
backend critical shard. Names contain the shard number and GitHub run attempt.
Use the same workflow run and attempt for timing comparisons.
The default is nine partitions. Use the five-partition commands below for the historical control.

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
