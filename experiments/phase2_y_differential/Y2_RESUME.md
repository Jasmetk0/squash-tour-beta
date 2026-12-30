# Y2 · Windows operation costs

This experiment lives entirely under `experiments/phase2_y_differential/`.
Its parent is the finished Y commit `ad69f78797715560d9d59d4a51c71f0dd2109e4e`.
The default engine for **both** sides is `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`.
Use the branch `lab/phase2-Y2-profile-evidence` on a Windows x64 workstation with
the repository's existing CPython 3.12 environment. Work from the checkout root.
No PR, merge, CI, runtime change, gate change, system installation or release.

[Findings](Y2_RESULTS.md) · [medium manifest](Y2_manifest.json) · [prefix manifest](Y2_witness.json).
The pool effect and its reproducer are handed to C/I in
[#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8231430331).
No open runtime work belongs to this branch.

**Lab status DONE. Integration HOLD.** Exact measured lab pins are
`e9da400b00ca6525f1fe7bab0b17b450632ab98b`,
`89cac7d24e03c0bc47f3a8df9526c8a3f5449fd1` and
`76ef86f0fcc044d3cff329b1b174b309064ae8be`.
The latest pin contains all options below. Each manifest entry identifies the
version that produced its raw report. The optional MSVC measurements remain
NOT RUN on this host. A machine with MSVC can use the next commands unchanged.

## What to run

Use one command at a time. Avoid another heavy workload. Use fresh labels and
no `--resume` for measurements. A pair means A then B. The second pair
reverses this order. A leg always gets a new interpreter and SQLite file.
Use the arguments recorded for each series in [the manifest](Y2_manifest.json).
The values of `--a-ref` and `--b-ref` default to the exact SHA above.

```powershell
$lab = 'experiments.phase2_y_differential'
python -B -m $lab medium --b fast --pairs 2 --name y2_python
python -B -m $lab medium --a fast --b fast --b-disable MATCH_WORKERS --pairs 2 --name y2_pool_py
python -B -m $lab experiments/phase2_y_differential/corpus/y2_final.json --a fast --b fast --b-disable MATCH_WORKERS --pairs 2 --name y2_witness
```

For the requested **MSVC** comparison, use an x64 Developer PowerShell
or the installed C++ Build Tools discovered by the pinned builder. A missing
compiler returns `NOT RUN` before the first leg. The same applies to a
missing verified module. A compiler failure has its own diagnostic.

```powershell
python -B -m $lab medium --a-engine msvc --b fast --b-engine msvc --pairs 2 --name y2_msvc
python -B -m $lab medium --a fast --b fast --b-engine msvc --pairs 2 --name y2_fast_msvc
python -B -m $lab medium --b-engine msvc --pairs 2 --name y2_off_msvc
python -B -m $lab medium --a fast --b fast --a-engine msvc --b-engine msvc --b-disable MATCH_WORKERS --pairs 2 --name y2_pool_msvc
```

For the **separate owner-approved Zig/Clang experiment**, set
`$env:Y_ZIG` to the absolute path of a local Zig 0.14.1 `zig.exe`. The
compiler, CPython headers and import library must already exist. No download.
The recorded compiler name in `environment.compiler` describes CPython itself.
Each native selection identifies its actual compiler under `builds`.

```powershell
python -B -m $lab medium --a-engine zig --b fast --b-engine zig --pairs 2 --name y2_zig
python -B -m $lab medium --a fast --b fast --b-engine zig --pairs 2 --name y2_native_fast
python -B -m $lab medium --b-engine zig --pairs 2 --name y2_native_off
python -B -m $lab medium --a fast --a-disable MATCH_WORKERS --b fast --b-disable MATCH_WORKERS --b-engine zig --pairs 2 --name y2_serial_fast
python -B -m $lab medium --a fast --b fast --b-engine zig --without-pool --pairs 2 --name y2_serial_confirm
python -B -m $lab medium --a fast --b fast --without-pool --a-engine zig --b-engine zig --b-disable CPP_CANONICAL --pairs 2 --name y2_writer
python -B -m $lab medium --a fast --b fast --without-pool --a-engine zig --b-engine zig --b-disable NATIVE_MATCH_RNG --pairs 2 --name y2_rng
python -B -m $lab medium --a fast --b fast --a-engine zig --b-engine zig --b-disable MATCH_WORKERS --pairs 2 --name y2_pool_zig
```

## Verification and diagnosis

- Run `python -B -m pytest -p no:cacheprovider -o addopts= -q --tb=short experiments/phase2_y_differential/tests`
  and `python -B -m ruff check --no-cache experiments/phase2_y_differential`.
  Run tests separately from timings. The ordinary suite does not require a compiler.
  On the last code pin, 298 passed and 4 Windows symlink checks skipped
  (privilege error 1314). Ruff check and format check passed on 33 files.
- Six unchanged engine tests passed in a separate run. Set `PYTHONPATH` to
  `src;.`, `SQUASH_GEN2_NATIVE` to `0` and `BETA_ENGINE_MATCH_WORKERS` to `0`
  for those controls. Run `python -B -m pytest -p no:cacheprovider -o addopts= -q tests/experiment_gen2/test_gen2_slot_bytes.py tests/experiment_gen2/test_performance_profile.py::test_the_profile_is_exactly_the_reviewed_set tests/experiment_gen2/test_performance_profile.py::test_every_switch_of_the_source_is_listed tests/experiment_gen2/test_performance_profile.py::test_the_runtime_and_its_helper_processes_receive_the_profile`.
- Reports and sealed pairs stay under `experiments/phase2_y_differential/work/<name>/<key>/`.
  Give the full paths of chosen fresh `report.json` files to
  `python -B -m experiments.phase2_y_differential.evidence`, one case per invocation.
  It emits a compact JSON object to stdout. Keep the nine-operation prefix separate.
  Result hashes, timestamps in PE files, binary hashes and timing samples can differ between builds.
  The evidence checker validates selection, paired sidecars and common trace identity.
  Seals are corruption checks. Fresh re-execution is needed for independent replication.
- If the original effect is absent, inspect `free_before_mib` at schedule,
  `worker_children`, `workers_ready`, `worker_matches` and `workers_cpu_s` before interpreting
  the paired deltas. Keep the engine's admission policy. Never force workers into an
  unavailable memory budget. A zero-helper run is an important negative observation.
- Local logs can contain machine paths. Leave all work directories, build outputs,
  SQLite files, caches and logs out of Git. The compiler's content-addressed runtime
  cache is under `work/z/g`. Each experiment uses a fresh archive per SHA and backend.
  The wrapper compiles and probes in that archive, then the official pinned script
  runs `--check`. The measured leg has its original 60 s ceiling. Compiling a cold
  C++ toolchain has a separate 180 s preflight, excluded from leg metrics.
- `native.py` checks the source bytes, ABI, unique module, compiler, import and build
  record. `phases.py`, `overlap.py`, `worker.py`, `runner.py` and `phase_report.py`
  capture operation clocks outside the sporting stream. The original comparator and
  independent oracles still run. The profile only permits explicit deactivation of a
  single allowlisted switch per side that fast actually enables. The common control
  `--without-pool` holds MATCH_WORKERS off on both fast sides. Cold restart and audit helpers
  select Python/off. Y2 performance series are strictly the short W52 Cup and its prefix.
