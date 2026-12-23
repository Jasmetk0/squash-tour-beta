# Speed of tests, CI and native builds, 24 December 2026

Base: joint candidate #2399 at `9abf0938`. This work changes tests, `tools/` and
two workflows. It does not change `src/`, a test's assertions about the product,
a threshold or a default switch.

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
