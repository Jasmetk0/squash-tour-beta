# API startup and shutdown

The stock application now constructs a real Full Simulation worker during startup. Since `f07fb6ea7392102e813d2ef928d9fdd858e3f2c4`, `src/beta_engine/main.py` obtains the worker factory from `runtime.repository._session_factory`. Three older startup tests returned a bare object and raised `AttributeError` before they could check the application state. All three failures reproduced in the focused control and the supplementary application run. Replacing the obsolete successful-start fixture restores the original checks.

This change covers a single test module. The baseline is `642e209574408af660c8c44713e6e6133812aad9`, the code candidate is `9f702f56a8eea13d252282ca841035d22d2f5796`, and both source trees are `41f77a2afaa75c05babbccc4b4ef52906d079c29`. Each test gets a separate temporary directory. The observer records the real build and worker calls and disposes resources on failures. Only the original construction-only check intentionally rejects every attempt to build.

| Original or added case | What must remain observable |
| --- | --- |
| Construction | No runtime construction, state binding or file creation |
| Explicit relative path, smoke | Exactly one startup with the requested URL. The returned runtime is bound by identity |
| Module-level app | Import is lazy. A fresh module loads the default path on entry and restores the original module, working directory and environment afterward |
| Explicit absolute path | The same lifecycle uses the supplied database and does not redirect to another file |
| Raised RuntimeError and CancelledError | The exact exception propagates, including cancellation identity. The real worker has stopped before observer cleanup |
| Task cancellation | An actual pending cancellation reaches the running context. The same cancellation leaves it and the worker stops |

The original four IDs, order and markers remain. Three acquire temporary-path fixtures. Three new cases carry `pr_critical`. The default collection changes from 7,859 to 7,862 and the critical set from 5,159 to 5,162. The smoke case remains a smoke case. Retain the focused command even when Fast CI passes.

## Recorded checks

```bash
PYTHONPATH=src:. python -m pytest -o addopts= -p no:cacheprovider -vv tests/application/test_app_bootstrap.py
PYTHONPATH=src:. python -m pytest -o addopts= -p no:cacheprovider -vv tests/application/test_app_bootstrap.py tests/application/test_full_simulation_server_tasks.py
```

[Observations](observations.json) include the per-case phases, collection changes, exact arguments, input lock, timestamps, CPU, peak RSS in KiB, block counters and output digests. Measurements used local Linux Python 3.11.16 and the Fast CI lock. Parent wall and CPU include import and collection. The phase sum includes only setup, call and teardown. CPUs were shared with other tests. No billing data or performance saving is claimed.

| Launch | Passed / total | Process wall s | Phase sum s | CPU s | Peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original module | 1 / 4 | 45.209 | 0.083 | 11.516 | 209840 |
| Candidate module | 7 / 7 | 76.842 | 15.865 | 12.450 | 203100 |
| With dispatcher, first attempt | 12 / 13 | 170.263 | 147.150 | 73.075 | 334988 |
| Same order on a separate CPU | 13 / 13 | 74.022 | 61.124 | 53.866 | 339420 |
| Dispatcher first | 13 / 13 | 72.466 | 60.235 | 53.329 | 341632 |

The first joint attempt returned HTTP 503 `storage_busy` in the unchanged
`test_expired_worker_recovery_fences_old_owner_and_reuses_same_children`.
The log included SQLite lock and invocation-heartbeat failures. This case passed in isolation on both pins and in both subsequent combined orders. Contention is a possible cause. The initial result remains a failure and needs investigation if it recurs. No timeout or lease was adjusted.

The seven tests also passed in reverse order, individually, in each of two concurrent processes, with an external Gen I URL sentinel and in both literal and query-like temporary paths. Checks after successful exits verify module identity, environment, cwd and thread cleanup. The observations include all failed launches.

[Controlled mutations](faults.json) record 20 failing probes against 15 distinct altered source byte strings, with the intended signal, fresh healthy controls before and after, and a separate old construction guard control. Each mutation ran in an isolated export. The candidate contains no altered production file. The [first independent review](lifespan-fcf87bb8.json) led to stricter path and worker observation. [Later review](life-v3.json) identified an insufficient physical SQLite check, idle event loop replacement and exception identity gaps. [Final independent replay](life-v5.json) recorded 12 positive outcomes and 13 intended rejections on the candidate. Do not sum overlapping fault sets.

The database probe checks the actual main file, a persistent table and six required column names through an independent connection. It cannot certify all types, keys, constraints or Saved contents. The observed worker is idle. Busy dispatch, process restart, completed simulations and Windows paths remain separate acceptance responsibilities. The existing SQLAlchemy pool reset deprecation warnings remain visible. Rollback affects the test file and these reports only. It would also restore the three known startup failures.
