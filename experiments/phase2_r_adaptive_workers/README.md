# R · Adaptive match execution laboratory

Issue #2492, coordination #2476. LAB ONLY, integration HOLD. All files are confined to this directory. No installation, career migration, calibration, packaging, distribution or release permission. Run on a quiet Windows x64 CPython 3.12 host. No Actions needed.

## Reproduce the R0 pilot

Use a fresh worktree at the **lab** commit recorded under `head` for the target series. Both engine archives come from `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. Use a new absolute scratch directory outside the checkout. The commands assume a private venv with existing repository dependencies (our read-only dependency path was supplied via PYTHONPATH). Use the venv interpreter for every command.

```powershell
$lab = "experiments.phase2_r_adaptive_workers"
$p = (Resolve-Path ../scratch).Path
$env:PYTHONDONTWRITEBYTECODE="1"
$env:PYTHONUTF8="1"
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:TEMP=$p
$env:TMP=$p
python -B -m "$lab.prepare" "$p/py"
python -B -m "$lab.prepare" "$p/z" --zig $env:R_ZIG
python -B -m $lab "$p/py" "$p/pilot2" --pairs 1 --profile
python -B -m $lab "$p/z" "$p/pilotz" --pairs 1 --profile
foreach ($n in 0,1,2,3) {
  $rate=@(0,20,20,0)[$n]
  python -B -m $lab "$p/py" "$p/obs$n" --pairs 1 --modes serial --interval $rate
}
```

Zig/Clang requires an existing absolute path to Zig 0.14.1 in R_ZIG. It is an independent lab comparison. The helper uses the archived CPython probe and official --check. Without it use the Python commands only. Build outputs, raw stderr, SQLite and archives stay local. The build timestamp can affect the binary digest.

## R0 observations

The 8-player fixture is an original W52 ranked Cup in the official fictional world. It uses NativeScenario, four eligible entrants, two semifinals and one final, weekly logical-week.v2, Preview/Execute/Save on eight commands after creation and a real reopen. Like [Y2](https://github.com/Jasmetk0/squash-tour-beta/tree/43e940ba3d018c02669fb6ff0e34493ad9d63bcd/experiments/phase2_y_differential), stock and serial both use the same local fast switches except for match workers. R names and capture costs differ. Production defaults stay unchanged.

| Windows pilot, n=1 per cell | Serial wall ms | Stock wall ms | Spawned | Accepted | Child CPU ms |
|---|---:|---:|---:|---:|---:|
| Python |7067|7158|2|0|2219|
| Zig/Clang |6387|6914|2|0|1422|

All four fresh legs have the same complete evidence signature, three matches and 130 rallies. Cold timing includes interpreter startup, verification and teardown. Unprofiled serial sampling control in order off/on/on/off took 6762/6781/6255/7709 ms. Sampling did not produce a consistent slowdown, but background noise dominates this small experiment. Polling consumed under 0.7% of elapsed time in each profiled pilot. One sandboxed attempt could not open the new SQLite temporary directory (WinError 5), before collecting a comparison. The successful runs used normal Windows permissions on private scratch. MSVC and physical 8 GiB NOT RUN.

See [accounting](ACCOUNTING.md) and [raw pilot rows](evidence/). Fields in JSONL v1 include base, head, compiler and actual module hash, configuration, case, seed, order, platform, job metrics, status and failure code, operation/slot counters, log and result evidence. IDs, rally payloads and private paths stay off GitHub. Results are comparable within matched blocks only. Failed legs stop the block, retain local diagnostics and never qualify as performance evidence.
