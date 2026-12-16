# W6 storage isolation and literal SQLite evidence

**[PROPOSAL] Owner review required.** This branch addresses a false green
in real Gen I storage-fault tests and wrong-database reads in test evidence.
It retains the existing W6 session setup and all original checks. No
production files, workflow triggers, weights or release policies changed
relative to control A. The W52 prerequisite extends paths in four
workflows covering native global slots, native Full Simulation, Gen II
internal and hybrid platform. That prerequisite needs its own review.
No hosted runner savings are claimed.

| Boundary | Commit | Review unit |
| --- | --- | --- |
| Original integration reference | `642e209574408af660c8c44713e6e6133812aad9` | #2192 and original collections |
| Local control A | `ce315241646de4b2fc860a342f7bbdf1a0b31000` | Prerequisite providing the W52 SQLiteSeed helper |
| Literal path reader | `7437b6761e80cc804e53d0699bb9999b9376a3a6` | Two shared readers and five new critical controls |
| Other fixed readers | `f45a6b5ecd791845b2b760cdd107de6be609f68e` | Seven contexts across five modules |
| Local candidate B | `2a1f0b94faa7dc4ce779065df0e6f31e44596d51` | Sealed W6 setup, private copies and ten new critical controls |

The [contract map](CONTRACTS.md) describes the exact protections, remaining
Gen I responsibilities and the separate, unactivated path experiment.
[Replay instructions](REPLAY.md) include the Linux timing and fault probes.
Use the source pins above for reproduction. This evidence follows in a
separate documentation commit.

## Faults reproduced

The original fixture exposed the path to a shared database. A committed
4,152-byte WAL changed SQLite user_version from 0 to 122 without changing
the main file digest. The private VACUUM copy carried 122. Quick integrity,
the actual storage-health body and fixture teardown all accepted it.
[The independent integration-branch receipt](buuk-probe.json) records the
W2 investigation that supplied this reproduction.

[A new paired fault probe](wal.json) used one real 25,505,792-byte W6 image
with 13 revisions. The metadata commit produced 4,152 WAL bytes. A second
commit moved HEAD from revision ending `015` to its valid parent
ending `013`, bringing the WAL to 12,392 bytes. The main hash still matched. With the writer open,
A's later private copy inherited both changes despite a clean SQLite
integrity check. B's earlier and later copies retained user_version 0,
the inspected HEAD and the same ordered logical rows. A new capture
against the old receipt rejected the changed HEAD.

Three literal filenames caused both original helper reads to select a
different database. The original integrity check even reported success on
a corrupt requested database when the sibling was healthy. In isolated
negative controls, `#` and `?` also permitted a DELETE inside an uncommitted
transaction on the sibling. Explicit rollback preserved both files. The
replacement consistently selected the target and refused DELETE with
SQLITE_READONLY. The real classifier and desktop backup checks failed
three times out of three in each literal-path control run. The candidate
restored ordinary behavior with two passes and the same explicit bounded
tmpfs skip. See [path evidence](paths.json) and [all run summaries](runs.json).

## What the local run proves

All 18 W6 consumers passed in each of four new Linux processes across
both orders. Each process produced one fresh session input, 24 shared-input
copies and six further private copies of unsaved states. The initial
backup adds one more destination. The health contract also passed alone
in each storage mode. Both real Gen I preparations produced the same HEAD
and ordered digest across all 13 revision tuples. The compact inline W6
image occupied 25,505,792 bytes and Saved v2 occupied
6,914,048 bytes. This small sample gives no evidence of long-season
performance. All 36 focused component cases passed in the pilot, including
the 21 prerequisite controls.

One disjoint candidate selection covered all 89 original cases in the
14 directly affected modules. It recorded **85 passes and 4 skips**.
The skipped IDs required a bounded tmpfs mount and matched the same
cases in #2192. The Saved v2 deferred origin test was explicitly included
outside the critical marker. The seven distinct cohorts used
2,623.079 s of local pytest-call wall and 2,046.633 s of CPU in total.
Repeated checks and the 36 components are excluded from that total.

| Mode in selection.json | Passed | Skipped | Local pytest call | CPU incl. children | Warnings |
| --- | ---: | ---: | ---: | ---: | ---: |
| `forward` | 18 | 0 | 645.483 s | 501.631 s | 797 |
| `api_rest` | 15 | 0 | 654.001 s | 470.635 s | 837 |
| `memory` | 6 | 0 | 282.427 s | 198.438 s | 374 |
| `verified` | 19 | 3 | 224.928 s | 158.381 s | 210 |
| `infra` | 21 | 1 | 64.885 s | 43.818 s | 278 |
| `canonical` | 5 | 0 | 500.183 s | 459.285 s | 1090 |
| `v2` | 1 | 0 | 251.171 s | 214.443 s | 364 |

The first canonical W52 command reported five pytest passes and 15
matching phase records. The outer launcher returned 1 during an
interruption. Its cause remains unknown. The register keeps this result
as `Bcanonical`. Only the fresh `Bcanonical2` rerun with a successful
outer command contributes to the table and total.

The [mixed-session probe](mixed-session.json) passed the actual W6 health
and W52 global Save cases together. It retained 48.77 MiB of seed bytes
simultaneously. Process peak RSS was 525.0 MiB. The W52 adapter returned
its own sealed image. Pytest reported 437 warnings. Sending the W52
input to the W6 copy path afterward triggered the intended calendar
refusal.

[Original scope and audit](scope.json) cover all 7,859 original root tests,
including 5,159 critical. Their ordered node IDs, resolved fixture names
and marker names were unchanged. Control A adds 21 prerequisite cases.
B adds another 15, giving 7,895 collected and 5,195 critical. The default
root is `tests/`. Separate `tools/tests` coverage is outside this claim.

[The unchanged planner](placement.json) agrees with the actual collection
audit on 13 non-empty partitions. The original 18 consumers remain together
on partition 3 in B. The added modules move 426 previous modules between
partitions relative to A. A complete hosted run still needs to check the
actual disjoint execution and timing. In both #2216 measurements the W6
and W52 preparations shared a partition. Recheck retained memory if that
schedule is combined with these guards.

## Local cost

| Process and order | pytest reported | pytest call wall | CPU incl. children | W6 setup | Driver peak RSS | Warnings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 forward | 704.200 s | 706.528 s | 515.653 s | 102.716 s | 811.8 MiB | 795 |
| B1 forward | 643.640 s | 645.483 s | 501.631 s | 107.158 s | 888.7 MiB | 797 |
| B2 reverse | 630.380 s | 631.840 s | 502.899 s | 76.055 s | 880.9 MiB | 797 |
| A2 reverse | 584.600 s | 586.129 s | 452.125 s | 87.619 s | 842.2 MiB | 795 |

Every displayed warning group in those four runs was the SQLAlchemy 2.1.6
`PoolEvents.reset` signature deprecation, already tracked in #2221. The
measurements retain the warnings and the existing hook.

Mean B minus A was -7.667 s of wall
(-1.19%) and +18.376 s of CPU
(+3.80%). The wall differences had opposite signs in the two
orders (-61.046 and +45.711 s). Average driver peak RSS increased by
57.8 MiB. Kernel output block counters fell by
22.46% on average. Treat this as a safety proposal with a memory cost.

The two fresh W6 preparations on each side matched on calendar,
format, size, page profile, HEAD and the digest
of all 13 ordered revision tuples. The tuples include sequence, revision ID,
parent, kind and content hash. All four fresh file digests differed.
The independent same-input replay held the file bytes fixed across four
processes and all 96 private VACUUM copies matched the donor byte for byte.

The 24-copy replay including capture and teardown averaged
5.137 → 4.878 CPU s and
66.944 → 62.284 wall s.
The additional acquisition cost was 0.212 CPU s.
The 24 private copies took 0.464 fewer CPU s in total.
Output block counters fell by 31.89%. The mean change in resident
memory during acquisition was 0.0 → 23.5 MiB.
This replay ran at lower priority on a shared CPU. Its verification and
external witness reads are separate from the timed intervals.

The [paired metrics](comparison.json) separate full pytest and same-input
copy intervals. [Per-leg copy observations](copy-replay.json) use the same
donor hash on all four legs. Peaks are process high-water marks in KiB.
CPU sums user and system time for the driver and reaped children. The
machine ran other work. A two-pair result cannot establish stable CI savings
or billing. Full case order, fixture setup, status, resource counters,
fingerprints and pilot runs appear in [runs.json](runs.json).

## Historical savings belong to the earlier change

[The original sharing comparison](historical.json) uses three SHA-256
verified GitHub artifacts and logs of the synthetic PR checkouts from #2151 and
#2166. All six JUnit legs passed the same ordered 33 cases. The 17 test
declarations retained identical ASTs, including decorators, between each
pair. The setup body after directory allocation also matched. Each job
ran the control first and the candidate second.

| Run | Two pytest processes in seconds | Delta | Whole comparison job | Workflow elapsed |
| --- | ---: | ---: | ---: | ---: |
| 49117067402 | 816.934 → 674.528 | −17.43% | 1,515 s | 1,518 s |
| 49135173270 | 797.956 → 657.909 | −17.55% | 1,477 s | 1,480 s |
| 49151979579 | 669.430 → 530.054 | −20.82% | 1,216 s | 1,220 s |

The first pair had matching production, config and root test hooks. In
the second, the root hook had changed and both legs used the explicit
paired event. The third also changed Gen II K27 production code. Treat
these as historical observations with distinct source boundaries. The
pytest deltas exclude installation and job overhead. Job creation to
start was two seconds per job. The single comparison jobs accounted for
25.25, 24.62 and 20.27 runner-minutes respectively. No billing,
hardware-level IO or scoped memory data were recovered from those runs.

In the later #2192 Fast CI run `49381009552`, all 18 W6 cases ran on
shard 3. Their 260.928 s of phases include 33.493 s of fixture setup.
All 33 cases across the four modules consumed 504.118 s. The whole
shard measured 786.546 s inside pytest and 808 s as a GitHub job.
The two #2216 jobs used different checkouts. The corresponding 18-case
phase totals were 232.609 and 266.392 s. Nine re-hashed artifacts,
job clocks and exact revisions appear in [scope.json](scope.json).

## Remaining decisions

* Review the W6 guard and reader commits on their exact dependency. Refresh
  evidence if the checkout or the SQLiteSeed helper changes. Hosted Fast CI,
  manual paired acceptance and applicable release gates remain independent.
* Preserve the real unprivileged skips in the record. A host that supports
  the bounded volumes is needed to exercise those negative storage cases.
  Windows reserved-path behavior also remains unverified here.
* [Direct helper scope](support.json) identifies the other affected cases.
  [Quality and independent review](quality.json) record the two replay guard
  fixes and all 14 rejected negative controls. Changed existing files retain
  11 default Ruff findings compared with 13 at A. The same oversized
  pre-existing function triggers the additional complexity check. No new
  finding by file, rule and diagnostic was introduced.
* The separate unsealed-path experiment needs its own acceptance before
  deciding on adoption. No previous run can satisfy checks at a different
  SHA. There is no change of sporting results, migration path or archival
  behavior proposed here.

## Internal scope and release review

All new databases came from test builders or synthetic component inputs.
The evidence includes digests, opaque test identities and timings. It
contains no database images, credentials, player packages or live careers.
The scripts use the existing locked environment. No dependency, asset or
distribution change is proposed. Keep the retained donor and every working
copy private. A positive internal test result grants no external release
clearance. The product-wide review and explicit owner approval still apply.
