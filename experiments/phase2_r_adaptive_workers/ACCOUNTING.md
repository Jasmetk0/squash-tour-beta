# R measurement boundaries

## One isolated Windows leg

The Python supervisor runs one benchmark process at a time in a private working
directory. `accounting.run_process` expects an absolute Python path, an explicit
environment and a positive wall deadline in seconds. Only an `exit` with code
zero can proceed to sporting comparisons. A process exit on its own says nothing
about result validity. Keep the bounded output excerpt private. It can contain
local paths. Publish only the validated structured measurements.

* Windows 10+ x64 only. stdlib ctypes reuses the W Job structures and queries
  in `tools.desktop.process_tree` at engine revision
  `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. The W files are unchanged.
  R uses a new unnamed Job per launch with kill-on-close and W's 1 TiB
  accounting ceiling for peak commit. It never gives helpers a larger budget.
  This ceiling enables counters. It does not emulate limited physical RAM.
* Windows assigns the Job **during** CreateProcessW via STARTUPINFOEX.
  There is no separate launch/attach or suspended thread selection window.
  Only NUL stdin and a combined output pipe are inherited. A daemon drains
  the pipe continuously and retains the last 4 KiB. No executable shell is used.
  An unsupported assignment or missing interpreter fails the leg.
* For a standard venv R launches the matching base executable directly with
  CPython's `__PYVENV_LAUNCHER__` set to the venv interpreter. This keeps
  `sys.executable` and `sys.prefix` in the venv while the measured parent
  runs the actual workload. Test coverage checks both values. Otherwise a
  launcher waiting on the interpreter could appear to do no work while all
  engine CPU appeared in the descendants.
* A pre-existing console is reused. Without one R requests a hidden console.
  A pilot with an unconditional hidden console acquired an extra
  `conhost.exe` even in the serial case. Check `hidden_console`. Job process
  counts include OS processes in the Job and possible descendant venv shims.
  Use the engine's `spawned` and `accepted` for match workers and adoption.
* `at_exit` counts processes still visible at the parent exit observation.
  They have up to 100 ms within the original deadline to drain. A survivor
  fails the leg as `orphan` even if cleanup succeeds. Timeout, interrupt and
  orphan cleanup target only this private Job. `survivors` is measured after
  cleanup. The 3 s cleanup check cannot convert a failure to success.
* Temporary output files in a sandboxed Windows temporary directory hit an
  access denial retry loop during early harness development. Two stalled
  probes were stopped via their own venv process identities before engine
  runs. The pipe implementation removes this dependency.

## Reading the counters

| Field | Observation |
| --- | --- |
| `wall_ms` | Whole supervisor leg from before setup to after shutdown, including process startup, work, verification performed in the subprocess, descendant drain and output capture. |
| `parent_cpu_ms` | Kernel plus user from GetProcessTimes on the retained interpreter handle after exit. |
| `tree_cpu_ms` | Job cumulative kernel and user time including terminated descendants. |
| `children_cpu_ms` | Job CPU less parent CPU. Includes every other process in the Job. A negative residual invalidates the run. Windows CPU counters are quantized. CPU can exceed elapsed time. |
| `host_busy_ms` | System kernel plus user minus idle from just before launch to after process accounting. The estimate `outside_busy_cores` subtracts Job CPU and divides by full wall. These intervals differ slightly. The estimate includes supervisor work and noise and may be slightly negative. |
| `parent_peak_ws_bytes`, `parent_peak_private_bytes` | Kernel process peaks for resident working set and private commit (PeakPagefileUsage). Private commit is virtual allocation charged to the process. It does not measure disk traffic. |
| `tree_peak_commit_bytes` | Windows Job PeakJobMemoryUsed, independent of sample cadence. Zero or unavailable is reported as null. |
| `tree_peak_ws_bytes`, `children_peak_ws_bytes` | Largest observed concurrent sum of resident working sets for the whole Job and descendants respectively. Shared mappings can be counted multiple times. |
| `tree_peak_private_bytes`, `children_peak_private_bytes` | Largest observed concurrent sum of process PrivateUsage. No sum of independent per-process peaks. |
| `samples`, `interval_ms`, `missed_process_samples`, `processes_peak` | Poll count, requested wait, missing process reads and highest observed Job occupancy. Polls are sequential scans and can miss peaks or race exits. Each process handle is checked for Job ownership. |
| `sample_wall_ms`, `supervisor_cpu_ms` | Elapsed scan cost and whole supervisor CPU. Neither is subtracted from the benchmark. Setting `interval_ms=0` disables the memory polls while retaining CPU, kernel peaks, deadline and containment for observer controls. |

A sampled child peak of zero can mean no child was caught. Use the independent
Job total and application counters to distinguish it from zero launches.
Use separate comparisons with profiling and sampling switched on and off.
A scan time alone cannot bound the effect of contention or observer hooks.

## Descriptive analysis

Run from the repository root with one consistent experiment design and build.

```powershell
python -m experiments.phase2_r_adaptive_workers.analysis measurements.jsonl
python -m unittest experiments.phase2_r_adaptive_workers.tests.test_accounting experiments.phase2_r_adaptive_workers.tests.test_analysis -v
```

`analysis.summarize(rows)` accepts the same decoded records. Analyze different
revisions, verification settings and observer intervals separately. Mixed
identities within a backend reject analysis. Duplicate legs and
disagreement of successful sporting signatures or match counts for a case,
backend and seed reject analysis. Keep failed observations in the input.
Their identifiers remain visible in `failures`. Process metrics, timings and
slot summaries use successful observations only. Optional counters have their
own sample counts. The descriptive tables include min, median, max, sample
variance (at least two observations), and nearest-rank p95 only at n ≥ 20.
Repeated legs on one machine are not independent population samples.

The case, backend, mode and profiling flag define a group. Slot index and width
stay distinct to preserve ordering and expose cold and warm effects. Serial
and stock contrasts are matched within case, backend, profiling flag, seed and
block. The first occurrence of each arm pairs with the first of its control
after sorting by order, then the second with the second. This handles ABBA.
Unequal arm counts in a block are left unpaired. Failed observations preserve
their positions and their pairs contribute no deltas. A speedup above one
means the variant was faster. Negative deltas mean lower variant latency.
The whole-leg speedup is computed per pair before taking the median.

`zero_compute_bound` is the hypothetical ceiling from removing all measured
serial parent match computation with every other whole-leg cost unchanged.
For each serial leg it is 1 / (1 − compute_ms / wall_ms). This is only
reported for a profiled leg and requires non-overlapping, complete timers.
It cannot predict scheduler
speed, an unmeasured season, or removal of work outside that timer.
