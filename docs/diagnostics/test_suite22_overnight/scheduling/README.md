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
`81f4fb8210fb5435fc6655144fe333dd4916b2f1` collected 5,213 distinct critical IDs. Filtering away
the 17 previously undiscovered cases and 37 new scheduling controls recovered
the exact 5,159 ordered IDs from run 49381009552. The 13 partitions contained
2, 179, 696, 385, 358, 371, 414, 297, 463, 389, 335, 668 and 656 IDs. The smallest
partition holds the inseparable W52/W80 result-closure module. The offline checks
do not establish the outcomes of a future execution.

The unfiltered locked collection grew from 7,859 to 7,936. Filtering the
additions recovered identical ordered triples of ID, resolved fixture names and
marker names for every existing case. The hashes in `collection.json` use compact
ASCII JSON. All 84 focused cases in the reproduction command below passed.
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
sample. Twelve regresses the #2195 case by 42.51 seconds versus thirteen.
Thirteen is retained pending a complete hosted comparison. A 20-minute Fast CI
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
