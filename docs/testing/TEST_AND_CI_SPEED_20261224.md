# Speed of tests, CI and native builds, 24 December 2026

Base: joint candidate #2399 at `9abf0938`. This work changes tests, `tools/` and
three workflows. In `src/` it adds one opt-in switch, reuses one fingerprint inside
the ordinary Saved lineage and speeds up the check of country ratings. It does not
change a test's assertions about the product, a threshold or a default.

## Where the time goes

| Part | Measured | Source |
|---|---|---|
| Native module build | 2.9 s, check 0.07 s | local, `build_gen2_canonical.py` |
| Complete backend regression | about 60,200 s of single-core work, 11,062 tests | logs of run 51411892705 |
| Its 12 hash shards | 37 to 147 minutes | the same run |
| Longest files | `test_fax_native_following` 4,108 s, `test_fax_native_seven` 3,861 s, `test_fax_native_opening` 1,390 s | the same run |
| Fast CI critical selection | about 10,900 s in 13 shards of 666 to 1,109 s | run 51443496126 |
| Waiting of a Fast CI shard for a runner | 2 to 23 minutes | the same run |

The native build is not a bottleneck. pytest processes use one core almost
completely (CPU time equals wall time), while every runner has four.

The manual Full Test Suite could not finish at all: its single backend job needs
about 17 hours and GitHub stops a job after 6 (run 47366717964 ended that way).

## Several processes on one runner

The same 136 tests in 8 files, one GitHub runner per row, one run each:

| Processes | Job | Longest process | CPU seconds of all processes | Run |
|---|---|---|---|---|
| 1 | 19:25 | 1,129 s | 1,032 | 51461224765 |
| 2 | 10:06 | 567 s | 1,020 | 51461229041 |
| 3 | 8:46 | 495 s | 1,199 | 51461233348 |
| 4 | 6:53 | 378 s | 1,234 | 51461237829 |

Three processes take 2.2 times less than one, four 2.8 times less. The CPU time
of the same tests grows by roughly a fifth with three or four processes, so the
gain is smaller than the number of processes. Peak memory was at most
1,039 MiB per process in this sample. The default is three processes, because
the largest files of the complete suite need more memory than this sample.

## Fast CI

One complete run each, both green with the strict aggregate (6,872 critical tests
in both). The runs had different heads: #2399 and this branch.

| Layout | Jobs of the critical selection | Sum of job time | Longest job | First start to last end | Run |
|---|---|---|---|---|---|
| 13 partitions, 13 runners | 13 | 199.5 min | 17:28 | 31:17 | 51451697479 |
| 18 partitions, 6 runners | 6 | 95.7 min | 18:48 | 18:50 | 51465753720 |

The first layout waited for free runners between its jobs. The new one needs
half of the runner time and fewer runners at once, so the other workflows of the
same push start sooner. One test of about 980 s,
`test_calendar_native_tournament_result_closure_flow.py`, bounds the longest job.

## Complete regression in lanes

Run 51507830805 at `f0e06836` (Gen II integration regression, all jobs in lanes).
Later commits changed the reuse of fingerprints in the ordinary Saved lineage, one
test, the order of files inside a lane and this document.

| Part | Before (#2399, run 51451679141) | Now |
|---|---|---|
| Full suite | 12 runners, 37 to 147 min in run 51411892705 | 6 runners x 3 lanes |
| Four Gen II modes | 12 runners | 4 runners x 3 lanes, 55 to 99 min |

The full suite collected 11,150 tests and ran each exactly once: 11,125 passed, 25
were skipped, none failed. The lanes of runners 0, 1, 3, 4 and 5 took 53 to 84
minutes. Runner 2 took 3 h 11 min, because `test_fax_native_seven.py` alone needs
3 h 10 min. As before, the suite leaves out tests marked `long_season`, which have
their own jobs.

Each of the four Gen II modes ran all 1,582 collected tests exactly once: 1,563
passed, 19 skipped, no problem reported by the identity check.

Two earlier complete runs of the night (51464990612 at `985f8458`, 51471946804 at
`62f07e94` with `compiled_canonical=verify`) had 8 green runners of 12. Every
failure has a known cause:

| Failure | Runs | Cause | Now |
|---|---|---|---|
| Earth test, 2 cases | both | the fork request took 122 s, the test client waits 120 s | waits up to 600 s, the fork is faster |
| `test_scope_verification_and_statistics` | `verify` run | the test assumed that no process-wide writer exists | pins its own scope |
| Lost runner after 2 h 56 min and 3 h 40 min | both | `test_fax_native_seven.py`, alone on the runner for the last 1.7 and 2.4 hours. #2399 lost its shard 8 the same way after 3 h 5 min, without lanes | see below |

A lost runner uploads nothing, so the lanes now write their current file and memory
to the job log every five minutes. Files above 5 GB run first in their lane, because
the runner of `test_fax_native_opening` peaked at 14.4 of 16 GB when it ran between
other files.

## Compiled canonical JSON

Profiles of the longest tests (`seven`, `opening`, Earth, native calendar flows)
spend 25 to 50 % of their time turning models into canonical JSON for
fingerprints. The compiled writer that internal Gen II steps already use returns
the same bytes, but it was not available outside them.

`SQUASH_COMPILED_CANONICAL=on|verify` makes it available to the whole process. It
is **off by default**. `verify` computes both encodings and raises on any
difference. Without the native build `on` uses the ordinary encoder and `verify`
refuses. Paired runs, one per side, both sides at the same time on one machine:

| Test | off | on | Change |
|---|---|---|---|
| `test_tour_compact_played_origin.py` | 106 s | 86 s | -19 % |
| `test_earth_world_run_acceptance.py` | 708 s | 574 s | -19 % |
| `test_calendar_native_tournament_result_closure_flow.py` | 1,111 s | 958 s | -14 % |

These pairs measured a prototype with the same writer. In `verify` mode 1,475 of
1,478 tests from 113 related files passed at first. Two of the others counted
encoder calls on the ordinary path and now pin that path; the third needs a clean
checkout and passes in one.

Gen II keeps its own switch: its runtime ignores this one, and a step that uses the
Python encoder on purpose, like an audit replay, still does. The fingerprints
of the Global Slot state and its shared records now ask the active
writer for the complete model instead of a dump first, also inside Gen II steps
with the compiled writer. The bytes are the same.

The switch reaches the ordinary native career outside Gen II steps. Turning
it on by default is a product decision and is not part of this change.

## Fork of an Earth career

`test_earth_world_package_run_integration.py` failed in both complete night runs:
its fork request took 122 s and the test client waits 120 s. The test now waits up
to 600 s, but the request itself was also worth a profile. Every Saved Revision
holds the complete Run Package state, 64 MB of JSON for an Earth world. The lineage
check computed its fingerprint again for each of 15 revisions, although only four
different states exist, and this was 40 % of the request.

The ordinary Saved lineage now remembers a fingerprint under the SHA-256 of the
complete current content of the state (`package_state_fingerprint`). Damaged or
different content has another key, gets its own fingerprint and is refused as
before. Gen II loads, the independent Replay, the audit of a FAX setup and the
second proof of the fork evidence do not use it and compute every fingerprint.

Two paired runs of the same fork of a four-week career, both sides at the same time
on a machine that was also running tests: CPU time 117.9 and 115.8 s before, 100.9
and 93.4 s after (-17 %); elapsed 166 and 162 s before, 152 and 141 s after (-11 %).
A first version that reused the fingerprint in more places was faster, but an
independent review showed that it also reached the audit of a FAX setup, so the
reuse was narrowed.

Loading one Earth package (108,000 ratings) takes 2.1 s instead of 2.5 s, because a
rating is checked without a `Decimal` and a generator. The old and the new code gave
the same result or the same error for 6,000 random histories and 7,100 single
values, and an independent review repeated this with 24,000 evidence objects. The
content of all four built-in packages is identical.

## Order-dependent tests

`config/simulation/season_category_points.json` was written into the shared
checkout by three API test files, whose apps had a private season calendar but no
private category points:

- `test_admin_calendar_template_apply_contract_api.py`
- `test_admin_season_builder_dry_run_build_api.py`
- `test_admin_season_builder_preflight_api.py`

Two tests of the first file,
`test_existing_target_calendar_produces_deterministic_target_fingerprint` and
`test_template_and_calendar_files_unchanged_and_no_audit_created`, passed only
after another test had written that file. Alone on a clean checkout of `9abf0938`
both fail. They now prepare the category points themselves, and every API test app
with a private calendar has private category points. All 15 changed files pass,
each in its own process, and leave the checkout unchanged.

The old CI step checked only tracked files, so it could not see the new file. The
lanes of the Full Test Suite now fail and name the test file.

As a wider check, 633 short test files (8,308 tests) ran in one process in reverse
order at `59ad8924`. No further dependency appeared: 8,287 passed, 2 were skipped and
19 tests of `test_fast_ci_checkout.py` failed. Those 19 need a Python with a shared
`_hashlib` module and fail on this machine without these changes too. They pass in CI.

## Considered and not done

- **One shared base career for the 13 native Fork Admin tests.** Preparing it
  takes 40 s of about 200 s per test. Sharing would save under 1 % of the suite
  and join tests that are independent today.
- **Fewer collected files per critical partition.** Each partition collects the
  whole suite (30 to 47 s) before it selects its own tests. That is part of the
  evidence that the audited plan is complete, so it stays.
- **Reusing verified history between requests.** Repeated verification of the
  Saved lineage is a large part of the FAX tests, but that changes the trust
  model and needs the owner's approval.
- **Tests that walk through a whole season on the older calendar path.** Their time
  grows faster than the number of weeks (111 s for 7 weeks, 358 s for 52, 443 s for
  61, 699 s for 80). Every week reads, checks and writes the complete state again.
  This is the older native calendar runtime and not Gen II, so it was left alone.
- **New weights for the Fast CI partitions.** Its runners took 12.6 to 20.2 minutes
  in run 51471928569, but a single Earth test takes 17.5 minutes, so better weights
  could save at most about two minutes.
- **Repeated reads of country packages.** Earth tests spend 17 % of their time
  loading the same country files again. The code reads them again on purpose, so
  that a later request never uses a stale copy.

## Memory

`test_fax_native_opening` needs about 9 GB: its process 2.4 GB and the process
that reopens the career 6.9 GB. Next to another FAX test it was killed for lack
of memory on a 16 GB machine. `test_fax_native_following` needs about 10 GB too. The
lane runner now samples the memory of each file, keeps large ones on different
runners and starts them first. In run 51507830805 the lanes of one runner together
needed 7.9 to 15.0 GB; the start order was added after it.

`test_fax_native_seven` is the open risk. In that run it passed, but its processes
together reached 14,957 MiB on a 16 GB runner, when no other lane was left. It has
no reserve: a few hundred megabytes more and the runner is lost again.
