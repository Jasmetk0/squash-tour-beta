# Test Suite 2.2 baseline and overlap audit

This is a historical reconstruction of the 23 successful workflow runs on
[#2192](https://github.com/Jasmetk0/squash-tour-beta/pull/2192), plus five
additional Fast CI observations. All 28 observations are attempt 1. No check
on a later commit can inherit their pass status.

## What was measured

* [workflows.jsonl](workflows.jsonl) and [jobs.jsonl](jobs.jsonl) are compact
  projections of the Actions runs and jobs endpoints, including step-derived
  install, pytest and collection costs. Filter on `pr == 2192` first. Join
  jobs on `run`. Job identifiers link to
  `https://github.com/Jasmetk0/squash-tour-beta/actions/runs/{run}/job/{job}`.
  Seconds use UTC timestamps at the precision GitHub supplies. Elapsed is
  run creation to last update. Wait is job creation to start, including any
  scheduler overhead. Jobs not yet created because a predecessor is running
  contribute no wait. Job seconds are start to completion. The sum of
  successful job durations is a consumption proxy. GitHub billing, CPU and
  work done by external check providers are unknown.
* [critical.json](critical.json) binds the head, checkout, tree and parents
  from Git to each capture. For each original `pytest-collection-attempt-1`
  and all 13 `pytest-shard-N-attempt-1` artifacts, run
  `tools.verify_critical_matrix.verify(directory, str(run), head, list(range(13)))`
  from the baseline. Compare sorted compact JSON byte-for-byte to the
  downloaded `critical-results-attempt-1/results.json`. Check the checkout,
  interpreter, OS and architecture on every shard, and confirm each shard's
  node list equals the ordered full list filtered to its module set. Sum
  phase events from all cases and reconcile each phase with each published
  summary. All six captures passed these historical checks. The v1 schema
  cannot prove some newer invariants, such as a package fingerprint or
  the exact skip reason. Artifact retention is finite.
* [contexts.json](contexts.json) binds jobs, roles, explicit arguments and
  environment differences for the six requested modules on #2192. A null
  variable means no workflow override. The Python lock names refer to
  `.github/requirements/<lock>.lock.txt`. [overlap.jsonl](overlap.jsonl)
  lists all 83 IDs, fixtures resolved in local pytest collection, markers,
  runtime, observed critical phase cost and 198 job-context occurrences.
  The local tree at `642e209574408af660c8c44713e6e6133812aad9` matches
  `46ae97fa42324e0ea22ebc911b11b4aa1397a0a9` by tree object. Its
  Linux Python 3.11.16 locked 7,859-case collection has exactly the hosted
  5,159 critical IDs. Test code is the same. Relevant job differences are
  explicit, including the hosted Python 3.11.18 patch version.
* `verified_critical_phase_reports` means the per-case result is verified.
  `log_name_and_successful_invocation` means the node appears in the
  successful invocation's log, including warnings or timings.
  `collected_from_successful_command` means the exact module or explicit
  node was requested, the step passed and its collection was reconstructed.
  Quiet output does not prove a separate observed pass per node. In
  particular, the preflight is not a reusable per-case results artifact.
  Dynamic fixture requests may add dependencies, for example W52 through
  `request.getfixturevalue("prepared_slots_w52")`.
* [frontend.json](frontend.json) transcribes both successful Vitest file
  lists in job 151979997589. The 14 stable files (254 tests) and 13 changed
  or colocated files (210 tests) were disjoint in this run.

## Critical path and runner demand

The 23 runs have 90 successful jobs, three skipped jobs, 43,699 job-seconds
(728.32 runner-minutes) and 8,803 cumulative seconds from job creation to
start. These intervals overlap. Their sum is not a workflow elapsed time.
[Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552)
accounted for 12,292 job-seconds (204.87 runner-minutes), including 12,000
on the shards. All 13 shard logs confirm a primary pip cache hit. The
15 locked installation steps, including two preflights, still took 155 s
in aggregate. Keep the clean environments and hash and dependency checks.

The 25 min 13 s elapsed time decomposes as follows.

| Interval on the path that finished last | Seconds |
| --- | ---: |
| Creation through creation of shard 7 after preflights | 245 |
| Shard 7 created to started | 213 |
| Shard 7 running | 1,046 |
| Final verification and workflow update | 9 |

Shard 11 ran longest (1,095 s). It completed before shard 7. Across the
13 shards, waits ranged from 4 to 219 s, adding to 1,702 s. The other
five Fast CI runs had shard wait sums between 26 and 55 s. A scheduling
model that ignores this variance cannot promise a 20-minute workflow.
The 11,664.204 s of shard pytest process time include 11,236.709 s of
setup, call and teardown reports plus 397.184 s of collection and other
unattributed process overhead. Preflight collection added 27.801 s.
Fixture times are nested in phase reports and must never be added again.

## What repeats, and why it stays

| Module | #2192 observations and decision |
| --- | --- |
| `test_gen2_internal.py` | All four in focused, standalone and each of three compiled verification platforms. Three also in Fast CI shard 8. The actual Admin migration and fallback is the fourth, outside the critical marker. The first pair looks close, including the Python patch and lock, but uses different process grouping, event and roles. Compiled mode, ARM and Windows remain distinct. |
| `test_tournament_config.py` | All 24 in both focused and explicit security regression. Zero in the critical matrix. The dependency-change baseline was skipped here. Preserve independent security feedback. |
| `test_admin_group_browser_ui_contract.py` | Nine in early authority structure checks and shard 10. These are source guards. Real browser acceptance remains necessary. |
| `test_match_result_outcome_integrity.py` | Three in focused and shard 10. A forged winner must fail before costly runs start. |
| `test_match_engine_performance_equivalence.py` | All 15 in shard 4, only the lazy generator sequence also in focused. |
| `test_calendar_global_slots.py` | All 28 in each explicit W52/W61/W80 invocation, three in shard 4. The width is an environment input, not a node parameter. Some individual setups are fixed W52. Dependencies are unlocked in the width jobs and the full module exercises order, fork and recovery together. Inspect the resolved fixture and calendar before considering any consolidation. |

69 node names recur. None of these 69 has sufficient evidence for automatic
cross-job reuse. A future single-source result needs the same checked-out
tree **and** SHA, test and dependency inputs, runtime flags, platform, job
attempt, grouping, and complete untampered phase outcomes with negative
controls. Each consuming gate must still fail closed if the producer fails,
is skipped or goes stale. A smoke invocation cannot substitute for a release
gate. Preserve the existing manual Full Test Suite and dedicated long runs.
