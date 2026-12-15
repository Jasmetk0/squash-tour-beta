# Critical scheduling and discovery

The candidate keeps 13 shards, complete modules, in-module order, all existing
markers, every dedicated gate and the separate manual suite. It changes the
placement estimates and expands default pytest discovery. CI never downloads
historical artifacts to choose cases or to certify a pass.

## What was missing

At `642e209574408af660c8c44713e6e6133812aad9` the configured test root excluded
all 40 cases in `tools/tests`. Seventeen Earth package audit cases were marked
`pr_critical`. The two Windows-related modules account for the other 23 cases.
They still have their platform-specific checks. All 40 passed explicitly on
Linux. The new root adds them to ordinary discovery. It does not turn a Linux
execution into Windows evidence.

The [scheduler-only audit](collection.json) of code
`2736a5e7fa41e86524c7a2f6dd23d19c7c7af37c` collected 5,223 distinct critical IDs. Filtering away
the 17 previously undiscovered cases and 47 new scheduling controls recovered
the exact 5,159 ordered IDs from run 49381009552. The 13 partitions contained
2, 129, 301, 437, 451, 438, 489, 495, 343, 787, 359, 579 and 413 IDs. The smallest
partition holds the inseparable W52/W80 result-closure module. The offline checks
do not establish the outcomes of a future execution.

The unfiltered locked collection grew from 7,859 to 7,946. Filtering the
additions recovered identical ordered triples of ID, resolved fixture names and
marker names for every existing case. The hashes in `collection.json` use compact
ASCII JSON. All 94 focused cases in the reproduction command below passed.
The pre-existing SQLAlchemy reset-listener deprecation warning remains visible.

The old hints lacked `tests/api/test_gen2_internal.py`. The three critical
consumers of `prepared_slots` therefore paid for the same W52 setup in two
processes in all six captures. They can now fit in one. Each still works with
its own test state. The planner uses actual pytest dependencies. It leaves
fixture construction and test selection to pytest.

## Evidence and model

[study.json](study.json) pins six complete first attempts, including the
synthetic merge checkout and an aggregate SHA-256 over all original reports,
summaries and event files. Each archived verifier result had to equal the
uploaded results file byte for byte. All 78 shard reports had to reproduce
their own phase totals and preserve the original selected order. No module
could span two shards. The training sample uses #2192 and #2193, both with
5,159 cases. Four other runs are sensitivity checks with different code or
different collections. No cross-run pass is credited.

[module-samples.jsonl](module-samples.jsonl) groups every module by ordered
node digest, case count and path. Each run value contains the original shard
index and setup + call + teardown seconds. [replay.json](replay.json) holds
the paid outer session setups and all 42 scenarios. Each file has an independent
SHA-256 in the study manifest. A same-shard duration swap can preserve summed load
while silently changing the next plan. Tampered counts, IDs, timings and setup
charges must all fail before sample parsing.
The [independent fault controls](retained-controls.json) include both the rejected
intermediate approach and the corrected reader. Its initial totals check accepted
a different ID, case count, setup charge and a same-shard duration swap.
The final reader rejected all seven mutations and reproduced the clean reports.
The study manifest is a reviewed local trust anchor. It must not be rewritten
automatically when checking the evidence.

1. Deduct each actual `prepared_slots` or `storage_fault_seed` charge from its
   first consumer in the original job. Keep nested setup costs inside the outer
   charge. In particular `prepared_slots_w52` adds no second charge.
2. Use the median exclusive time of matching training samples. Add one of the
   planner's existing standalone offsets per consumer. Its grouping step already
   deducts that offset for each additional consumer. The storage seed was shared
   once in each capture. It receives no extra forecast saving.
3. Reassign complete modules, respecting the existing fit limit. Replay each
   capture's exclusive costs and charge its observed mean paid setup once per
   new shard using that fixture. Comparing first-consumer raw totals directly
   would misprice moved fixtures. All other phase costs stay as observed.

All values below are seconds of pytest phases. Columns 9–15 give the modeled
largest shard at that shard count. The last column estimates the reduction
in summed phases at 13. It excludes installs, collection, upload, waits, billing
and the additional cases introduced by this PR.

| Source PR | Original maximum | 9 | 10 | 11 | 12 | 13 | 14 | 15 | Sum saved at 13 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| #2192 | 1025.15 | 1302.32 | 1199.98 | 1066.94 | 980.49 | 980.49 | 980.49 | 980.49 | 39.56 |
| #2193 | 1019.01 | 1250.04 | 1138.47 | 1049.61 | 935.60 | 935.60 | 935.60 | 935.60 | 42.04 |
| #2195 | 1112.50 | 1337.67 | 1231.37 | 1164.82 | 1119.52 | 1077.02 | 1077.02 | 1077.02 | 47.81 |
| #2189 | 1032.89 | 1306.34 | 1173.13 | 1131.04 | 1032.89 | 1032.89 | 1032.89 | 1032.89 | 37.65 |
| #2194 | 1021.03 | 1378.09 | 1209.85 | 1123.12 | 1021.03 | 1021.03 | 1021.03 | 1021.03 | 42.78 |
| #2190 | 1150.83 | 1410.72 | 1310.62 | 1180.40 | 1150.83 | 1150.83 | 1150.83 | 1150.83 | 39.99 |

The proposed placement narrows the #2192 phase-load standard deviation from
140.19 to 52.84 seconds. Fourteen and fifteen buy no smaller maximum in any
of the original six runs. Twelve regresses the #2195 case by 42.51 seconds versus thirteen.
We retain thirteen pending a repeat on the final revision. A 20-minute Fast CI
wall time cannot be inferred. Even #2192 spent 245 seconds in preflight before
shard availability, plus 213 seconds waiting on its last-finishing shard.

The #2190 row is conditional. That separate candidate introduces a third shared
fixture. Its consumers can split under a planner without its W2 grouping hint,
making the estimate optimistic. Keep the W2-specific offset and measure it again
if that candidate is adopted. Recalibrate after changing Earth report preparation
even if all original test names stay identical. A digest covers names and order,
so it cannot detect cost changes inside an unchanged case.

## Same-input placement experiment

[slots-local.json](slots-local.json) contains the ordered node lists, telemetry
digests, working time, CPU, peak RSS and block counters. Run order was A1, B1,
B2, A2, C1 on Linux, logical CPU 1, Python 3.11.16, pytest 9.2.0 and the hash-locked
Fast CI environment. All used clean control commit
`642e209574408af660c8c44713e6e6133812aad9`, a new temp directory per process,
no calendar override and the original test implementations. Other workloads
shared the host CPU quota. Every case produced passing setup, call and teardown.
No branch or database was shared across processes.

| Placement | Wall s | CPU s | Pytest s | Collection s | Paid outer setup s | Peak KiB | Output blocks |
|---|---:|---:|---:|---:|---:|---:|---:|
| A, two processes, mean | 271.84 | 212.10 | 266.98 | 13.52 | 155.01 | 727528 | 648000 |
| B, together, mean | 196.57 | 153.46 | 194.00 | 6.99 | 85.35 | 730006 | 492716 |
| C, reverse, one run | 182.68 | 141.16 | 179.89 | 6.66 | 78.33 | 713220 | 492608 |

A1/A2 took 273.71/269.97 seconds. B1/B2 took 193.44/199.70. Mean summed local
wall decreased 75.27 seconds, CPU 58.63 seconds. These include one fewer
process and collection. The 13-job forecast claims neither saving. Peak is
the largest Unix child high-water mark per variant, averaged across repeats.
Input block counts were cache-sensitive. No hosted or billed saving is claimed.

To repeat, use the three modules named in `study.json` in listed order.
In A invoke modules 1 and 3 together, then 2 separately. In B invoke 1, 2, 3
together. C uses 3, 2, 1. Use a fresh `TMPDIR` and an empty output directory
outside the checkout for each process. Pass the output directory followed by
module paths to this command in the locked environment.

```bash
PYTHONPATH=src taskset -c 1 python -c '
from tools.pytest_telemetry import PytestTelemetry
from pathlib import Path
import sys
recorder = PytestTelemetry(Path(sys.argv[1]), audit=False, partition=0, partitions=1)
raise SystemExit(recorder.run(["-v", "-m", "pr_critical", "-o", "addopts=", "--maxfail=1", *sys.argv[2:]], plugins=[]))
' "$OUT" "$@"
```

## Hosted pilot and queue effects

The pilot at `c827548a1d7ebf9b60070289402df972a00acf34` used the same placement
method, with 37 new controls and the 17 restored Earth cases. All 5,159 original
IDs and outcomes were present, in the same unpartitioned order. The remaining
54 passed. The links include head, synthetic checkout, tree, image, interpreter,
phase and job totals, individual queue intervals and artifact fingerprints.
Each row combines the 13 shards of a single run. Queue is the interval from
a job's creation to its start. Concurrent waits add up. Billing is unknown.

| Attempt 1 | IDs | Shard jobs s | Shard waits s | Pytest phases s | Phase SD s | Longest job s | Workflow elapsed s |
|---|---:|---:|---:|---:|---:|---:|---:|
| [#2192](hosted/49381009552.json) | 5,159 | 12,000 | 1,702 | 11,236.71 | 140.19 | 1,095 | 1,513 |
| [#2216 pilot](hosted/49423440632.json) | 5,213 | 11,909 | 22,997 | 11,153.21 | 90.63 | 1,096 | 3,841 |
| [#2217 original planner](hosted/49425682271.json) | 5,172 | 11,682 | 16,275 | 10,900.71 | 134.83 | 1,062 | 3,475 |
| [#2216 second](hosted/49437913670.json) | 5,222 | 11,245 | 28 | 10,491.04 | 115.21 | 1,041 | 1,179 |

The pilot paid 47.223 seconds for a single outer setup on shard 4. In #2192
the two charges were 33.065 and 46.061 seconds. With different additions the
unmodified planner in #2217 also grouped those modules and paid 35.122 seconds
once. This counterexample rules out treating the observed 91 fewer shard-job
seconds in the pilot as a repeatable saving. That run spent 510 seconds before
the shards, then 2,249 waiting on shard 6, 1,055 executing it and 27 finishing.
The queue explains why work can be more balanced while elapsed time increases.

[Collection and install review](collection-advice.md) details the measured
ceiling on those overheads, including verified pip cache hits. Retain the
separate preflight, locked fresh environments and complete pytest discovery.
No result is imported from a previous workflow.

## Six later runs with frozen hints

The [second #2216 run](hosted/49437913670.json) on
`df5a956bafc74fe29140478be41625345d303da3`, tested as
`a7d5af465a2255df7822e1ca5ff5cdbefb13310d`, had 5,217 passes and the same
five planned skips. Every original case retained its outcome. Shard 4 again
paid for the outer setup once (37.137 s). The final shard took 1,041 s after
126 s before shard creation and a further 2 s wait. The final checks took
10 s. The workflow finished in **19:39**, with 11,480 s of total job runtime
(191.33 runner-minutes). The two observed elapsed times differ by 44:22.
One sub-20-minute result cannot establish stability.

[Full replay](holdouts.json) keeps the training pair and weight file unchanged.
It uses every shard again, with each later run's own cases and paid setup
durations. Neither #2216 run moved a single case at width 13. Both reproduced
all 13 observed phase sums. In the other runs, placement is a counterfactual.
The table measures the largest sum of pytest phases in seconds. Runner startup,
fresh installation, collection, waiting and tail checks would be additional.

| Run | Observed | 12 | 13 | 14 | 15 |
|---|---:|---:|---:|---:|---:|
| [#2216 first](hosted/49423440632.json) | 1035.354 | 1083.676 | 1035.354 | 922.805 | 864.845 |
| [#2217](hosted/49425682271.json) | 1004.644 | 1004.644 | 1004.644 | 1004.644 | 1004.644 |
| [#2219 first](hosted/49429857718.json) | 995.202 | 946.478 | 946.478 | 946.478 | 946.478 |
| [#2221](hosted/49432802783.json) | 973.342 | 955.752 | 877.035 | 832.587 | 832.587 |
| [#2219 second](hosted/49437489470.json) | 963.859 | 1064.355 | 1009.420 | 876.978 | 882.360 |
| [#2216 second](hosted/49437913670.json) | 984.884 | 989.442 | 984.884 | 984.884 | 984.884 |

Larger widths can help some of these later runs. No new runner is enabled.
The #2219 second run is a useful counterexample. At 13, the frozen estimates
reduce combined setup cost by 43.653 s while increasing the longest phase
sum by 45.561 s. Fixture logic can change cost without changing a single ID.
[Two reciprocal holdouts](fifa-refresh.json) replace only the seven FIFA
module estimates, training on one matching #2219 fixture revision and testing
on the other. The 13-way maximum becomes 960.769 s on the second and remains
946.478 s on the first. This small, separate experiment leaves the actual
hint file untouched. Recalibrate on the integrated revision after changing
the fixtures. Check the critical path and the sum of work together.

For replay, use each `pin` from `holdouts.json` with
`tools.critical_costs.read_capture`, its own unpacked directory and the
`consumers` from `study.json` converted to sets. Pass the capture, the
frozen `read_weights` output and the same sets to `scenario_table`.
For each reciprocal trial use `calibrate(training, [training], groups)`
to override just the seven listed entries. Input fingerprints, environment,
head, checkout and original results are required for each capture.

## Third run and a separate FIFA prediction

[Run 49442603371](hosted/49442603371.json) tested
`34df273b734e388b6dc448965169290df0871e0d` on checkout
`42d918634085e35d8280c6df41aea835b0ec3af7`. The
[previous 5,222-case plan](collection-08e5bd11.json) again yielded
5,217 passes and the same five conditional skips. The result SHA-256
matches run 49437913670 exactly. Shard 4 again paid one outer setup
(32.841 s). The 13 jobs used 11,213 s with 23 s of cumulative shard
waits. They contained 10,452.19 s of pytest phases and 377.32 s of
collection. The full workflow took **20:06** (141 + 2 + 1,052 + 11 s).
All jobs used 11,461 s, or 191.02 runner-minutes. Neither this run nor
its predecessor establishes a reliable time reduction.

The [separate third evaluation](third-replay.json) verifies the unchanged
placement against this run. It also evaluates the seven previously estimated
FIFA values on [#2219 run 49442781674](hosted/49442781674.json) without
training on that run. It checks the original fixture and all seven module
blobs. [Individual phases](fifa-last.json) again verify the same 36 passing
IDs. They used 160.742 s including 0.187 s across the 20 later consumers.
The three additional controls took 0.165 s. The workflow used 11,120 job
seconds and finished in 20:26.

| #2219 third run, 13 shards | Observed | Frozen #2216 model | Model with seven refreshed costs |
|---|---:|---:|---:|
| Longest phase sum in s | 1014.654 | 849.506 | 822.725 |
| Total phase sum in s | 10140.740 | 10099.039 | 10099.039 |
| Standard deviation in s | 146.657 | 52.166 | 48.111 |

Both forecasts assume one fewer outer W52 setup. The incremental
26.781 s improvement in maximum is purely modeled. The separate branch
was running its original planner. Keep these seven values out of the
base hint file until the corresponding fixtures are integrated and
measured together.

An offline input change at `2736a5e7fa41e86524c7a2f6dd23d19c7c7af37c`
adds distinct, positive, exact integer IDs for captures, reference and
training, with explicit membership checks before reading any archive or
sample. A duplicated run or a boolean equal to integer 1 must not receive
a second training vote. Both input routes reproduced the original six runs'
hints, sample rows and 42 forecasts byte for byte. The new critical
regression case changes the collection and potentially the placements,
which requires a fresh check of the actual head.

[Independent qualification](schedule-qa-2736a5e7.json) rejected 35 malformed
source sets before opening files in each input mode. Three valid sets per
mode reached the reader. A separate calculation reproduced all 573 weights,
42 original forecasts and 14 reciprocal FIFA forecasts. It checked the
historical arithmetic, without executing the product.

## Fourth held-out run and exact input checks

[Fast CI 49446679201](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49446679201)
ran on head `36aa51646bf5535e6edd20989f4116c82826eb0f`, merge
`1233412e9830ab7d659896c8b8a167acd3a374a6` with the original base.
All [15 ZIP digests](hosted/49446679201-zips.json) matched GitHub. Replaying
the full collection and 13 sets of reports reproduced the published JSON byte
for byte. All 5,159 original IDs were retained. The 64 additions are the 17
previously excluded tools cases and 47 planner controls. The [run record](hosted/49446679201.json)
has 5,218 passes, five planned skips and no overlap. It also records one real
outer W52 setup and one storage fault seed, both on shard 4.

Workflow elapsed was **22m49s**, including 154 s before the last-finishing
shard was available, 206 s from job creation to start, 992 s of that job and
17 s of final work. The longest job among the shards took 1,050 s and finished
earlier. All job runtimes summed to 12,048 s (200.80 runner-minutes), all
creation-to-start intervals to 387 s. Shard pytest processes took 11,476.205 s
in total, including 394.446 s collecting. The 13 installations took 136 s.
No billing data was available. The four elapsed observations include 64m01s,
19m39s, 20m06s and 22m49s. They do not establish stable sub-20-minute CI.

[Whole-module replay](fourth-replay.json) preserves all 5,223 cases and the
same measured 11,053.564 phase seconds at each width. Maximum phase loads at
12, 13, 14 and 15 workers were 1,023.039, 990.587, 990.587 and 990.587 s.
The frozen 13-worker plan reproduced all actual shard phase loads. There is
no phase benefit to paying for a fourteenth worker on this sample.

At `b56a5feb6c2b6d725e4e17b9465fd289cd76e15d` only the offline check for
a positive integer ID was extracted. All 94 targeted tests passed and
raw-archive and retained-sample replay again produced byte-identical results,
hints and samples. [Independent review](independent-schedule-full-b56a5feb.json)
checked both input paths, 35 malformed sources per path and the forecast
arithmetic on the first three hosted placements and the separate holdouts.
The fourth hosted run above is a separate measurement. No old result supplies
pass credit for a new revision.

## Alternatives and integrity controls

[Width experiment](split-width.json) treats the two actual parameter IDs of
the result-closure module as independent modules **offline only**. For each
source, the ordered digest and the sum of those two measured times must match
the original module. Refit the same training pair and replay widths 12–14.
At 13, the modeled maximum falls by 35.22–133.22 seconds and the sum stays
unchanged. At 12, three runs regress. This omits the effect of separating
module state, fixture lifetimes and imports. Keep the module intact pending a
paired isolated execution and a separate review of its contracts.

An [early independent CLI check](earth-cli-da969ceb.json) showed that a hook
running late in collection could change the selected list after the planner
printed its counts. The revised command binds original item identity and order
at collection finish, verifies each protocol start and ordered teardown, then
compares the recorded selection before publishing. The [hook replay](earth-schedule-75ef9cdd.json)
covers every Earth ID with an omission, a replacement and a path substitution.
The audit requires the 17 known cases before publishing the plan. A new
valid case can be added. Order is preserved from the original collection.
The [independent replay of the scheduling hooks](scheduler-qa-08e5bd11.json) ran 12 isolated CLI
probes on the revised code. Its separate 5,213-case input checks allocation
against the earlier pilot. A deliberate skip can still give pytest a valid
teardown. Only the aggregate verifier can enforce the accepted skip policy.
Review the companion matrix checks for exact skip reasons and identities.
The final matrix verifier remains required for outcomes and disjoint coverage.
Changing the executable body behind an item or forging pytest reports is outside
this integrity check. Review plugin, conftest, workflow and dependency changes
as executable code. A decision about removing any existing contract requires
an independent review.

## Reproduction and rollback

Rebuild the forecasts from retained samples without network access. The output
must be a new directory. Remove `--samples` and replace the second argument with
the parent of `<run>/unpacked/` directories to verify original Actions artifacts.
Keep the collection, all 13 shards and the critical-results attempt directories
together for each run. Sample replay has no authority to certify a test outcome.

```bash
study=docs/diagnostics/test_suite22_overnight/scheduling
python -m tools.critical_costs "$study/study.json" "$study" "$OUT" --samples
cmp "$study/replay.json" "$OUT/replay.json"
cmp "$study/module-samples.jsonl" "$OUT/module-samples.jsonl"
cmp tools/fast_ci_observed_module_seconds.json "$OUT/fast_ci_observed_module_seconds.json"
PYTHONPATH=src python tools/run_pr_critical_shard.py --audit --telemetry-dir "$AUDIT"
python -m pytest -q tests/tools/test_critical_costs.py tests/tools/test_run_pr_critical_shard.py tools/tests
```

Restore the planner and hint file as a pair to undo the recalibration. The
discovery fix is independent. Retain the previous explicit Earth package and
Windows checks. Manual Full Test Suite and release requirements remain in place.
