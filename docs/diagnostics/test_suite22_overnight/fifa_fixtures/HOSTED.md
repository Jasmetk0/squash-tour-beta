# FIFA report fixtures in Fast CI

The complete setup, call and teardown phases of the original 36 nodes took
515.674 s on #2192 and 179.411 s on #2219. Two new fixture guards
added 0.0012 s. Including them, the observed difference
was 336.262 s (65.21%, 5.604 summed minutes of test phases).

| Group | Cases | #2192 s | #2219 s |
|---|---:|---:|---:|
| First consumer in each module | 7 | 128.202 | 125.049 |
| Later consumers | 20 | 336.789 | 0.191 |
| Unchanged bodies | 9 | 50.684 | 54.170 |

Each candidate module recorded one real builder setup and a separate copy for
each of the 27 consumers. The setup timer overlaps the first node. The
first consumer and unchanged test groups varied while the later consumers
stopped repeating the build. The [local A/B/B/A experiment](README.md)
provides independent evidence for the attribution. Both sets of numbers measure the original test-code
candidate. A later PR revision requires its own CI.

| Module suffix | Cases | #2192 s | #2219 s | #2192 job | #2219 job |
|---|---:|---:|---:|---:|---:|
| `2023_ranking_outcome_validation` | 6 | 90.406 | 65.841 | 151982312672 | 152159485138 |
| `dimension_score_prototype_audit` | 5 | 94.123 | 12.427 | 151982312813 | 152159485128 |
| `structural_feature_hypotheses` | 5 | 86.827 | 16.989 | 151982313095 | 152159485191 |
| `prototype_signal_audit` | 4 | 65.814 | 17.954 | 151982312775 | 152159485142 |
| `country_calibration_signals` | 5 | 74.300 | 13.643 | 151982312749 | 152159485166 |
| `dimension_evidence_scores` | 7 | 68.055 | 40.641 | 151982312751 | 152159485219 |
| `observation_identity_resolutions` | 4 | 36.148 | 11.915 | 151982313095 | 152159485191 |

## Inputs and scheduler drift

The baseline checkout has the same tree as `642e209574408af660c8c44713e6e6133812aad9`.
Comparing it with the #2219 checkout identifies only the seven modified test
modules, the two new test files and diagnostics. The `src`, `config` and
`scripts` trees, dependency lock and workflow remained unchanged.

There are eight complete historical captures of the original 36 cases.
They range from 489.657 to 519.964 s.
Three have matching tracked inputs. The comparison covers the complete
`src`, `scripts` and `config` trees, the seven test module blobs, pytest and
test configuration, the Python lock, Fast CI workflow, planner, weights,
telemetry and matrix verifier. All runs used the same reported runner image
and Python and pytest versions.

| Matching inputs | 36 original cases, s | Later 20 consumers, s |
|---|---:|---:|
| [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | 515.674 | 336.789 |
| [49399212682](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399212682) | 503.783 | 324.496 |
| [49425682271](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49425682271) | 495.842 | 322.107 |

The other five captures differ in production source, scripts or selection
inputs and supply context only. Even for matching inputs, other tests in
the same process and the machine load can differ. The 36 cases retained
their shard numbers between #2192 and #2219, but 2,678
of 5,159 original nodes moved shards across 342
of 573 original modules. The unchanged eight-player FIFA Earth branch
case took 816.892 and 682.873 s respectively. It uses no new report fixture.

## Coverage and timing boundaries

Both matrices were rechecked with `tools.verify_critical_matrix` against their
own full unpartitioned selections. Each execution reproduced its published
results digest. The new result map equals the old one plus precisely the two
passing guards. All 5,154 original passes and the same five planned skips
remained. No result was reused between SHAs. The focused set also had the same
case order inside each module. All 38 target cases recorded passing setup, call
and teardown phases without xfail.

| Measurement | #2192 [49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) | #2219 [49429857718](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49429857718) |
|---|---:|---:|
| Workflow creation to update | 25:13 | 43:59 |
| Longest critical shard job | 18:15 | 17:39 |
| Critical shard jobs summed, s | 12,000 | 10,998 |
| Critical jobs creation to start summed, s | 1,702 | 5,275 |
| Critical shard test processes, s | 11,664.204 | 10,618.530 |
| Critical shard collections, s | 397.184 | 373.678 |
| Critical shard phases, s | 11,236.709 | 10,216.215 |
| All successful Fast CI job minutes | 204.87 | 187.13 |

Each column covers 13 critical shards. Creation to start is a queue proxy.
Collections and phases are already included in process time. Preflight,
frontend and conditional jobs, runner load and queueing vary. Whole-workflow
differences cannot be assigned solely to the fixture. Billing, CPU, peak RSS
and disk I/O were unavailable from these hosted reports.

* #2192 ran checkout `46ae97fa42324e0ea22ebc911b11b4aa1397a0a9` on PR head `71b859334d787f19433ae9d0016e545d54909a3d`.
* #2219 ran checkout `b9ac5a3d9c48fa1e5704df8fbd6dc4ca73ab38c0` on PR head `30ed133d70cfcc8ab58703c21caf72fc8f3cbc50`.
* Both reported Python 3.11.18, pytest 9.2.0, Linux
  x86_64 and runner image `20261129.15.1`.

On #2219 the initial change detector waited 192 s after creation and the
backend preflight waited 555 s. Shard 0 was the last to finish. It waited
775 s and ran for 1,000 s before the final aggregate gate. These waits
occurred in sequence. Do not add the waits of all parallel jobs to wall time.

[Hosted records](hosted.json) link the two primary runs to the GitHub job
timestamps, downloaded ZIP digests, event streams, shard positions, phase
times and fixture setups. The other seven captures retain per-module evidence
and input differences. Null entries in the baseline manifest denote absent
paths. All references use attempt 1. Each case group can be reconstructed
from the ordered nodes and `using_copy` lists in [measurements.json](measurements.json).
For each module, the first such node owns the first-consumer cost. The rest
form the later-consumer group. The other cases are unchanged bodies.

## Replication on the second head

[Run 49437489470](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49437489470)
used head `ca31157c40089b640e1fb576ac2564d9650bfa23` and checkout
`d29ea768fd6536c1c5862bc621864580bacea52c` on the same runner image,
Python and pytest versions. The aggregate verified 5,157 passes, the same
five planned skips, all 5,159 original outcomes and three passing controls.
The reports include one real builder per module.

| Sum of pytest phase seconds | Baseline | First | Second |
|---|---:|---:|---:|
| Seven first consumers | 128.202 | 125.049 | 128.938 |
| Twenty later consumers | 336.789 | 0.191 | 0.245 |
| Nine unaffected cases | 50.684 | 54.170 | 51.760 |
| Original 36 cases | 515.674 | 179.411 | 180.942 |

Adding all three controls to the second run costs 0.191 s. The observed
difference from the original 36 is 334.541 s (5.576 aggregate pytest
minutes). This is consistent with the separate local ABBA. Every case
including the first consumer still gets its own working copy.

Across the workflow the jobs took 11,663 s (194.38 runner-minutes) and
waited 35 s in total. Elapsed time was 19:44, comprising 151 s before
shards, 2 s waiting on the last-finishing one, 1,023 s running it and 8 s
for the tail. Compare the first run's 43:59 and 11,228 job seconds.
Crediting the elapsed difference to the shared input would be misleading.
Billing remains unknown. Review new placement estimates on an integrated
head with #2216 before applying estimates from either branch.

The [recheck](recheck.json) retains all 36 identities, per-run phase sums,
positions, fixture events, pins, archive fingerprints and the later
diagnostic checks on `987154f17347cd508d2489490673ad67ed49544c`.
Those checks reproduced the six original local recordings including 648
phase reports and 102 fixture setups. The measurements file was byte
identical. They rejected 48 identity changes, 36 phase changes, 18 coverage
changes, three missing fixtures and 63 invalid fixture definitions or
owners. Use a private, explicitly selected measurement directory. Its
location must be outside the compared repositories.
