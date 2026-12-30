# R · Adaptive match execution laboratory

**LAB DONE · integration HOLD. Keep stock.** [Results](RESULTS.md) · [integration decision](INTEGRATION.md) · [evidence manifest](evidence/manifest.json) · [issue #2492](https://github.com/Jasmetk0/squash-tour-beta/issues/2492) · [coordination #2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476).

Start with the offline commands below to audit the saved data. They cover 93 successful legs across the successive lab versions. These are repeated calculations, not unique matches or independent seasons. The 40 balanced comparison legs all used `ee47283f2a22b1901e88769ed0d7d68d8f50b43c`. The R5 evidence and tested code are at `c734aed30ea8650c07028f7374565522ad95b7ba`. The final handoff adds documentation only. The exact publication head is recorded on #2492.

```powershell
python -B -m experiments.phase2_r_adaptive_workers.verify
python -B -m experiments.phase2_r_adaptive_workers.report
```

All files are confined to this directory. No installation, career migration, calibration, packaging, distribution or release permission. Use a quiet Windows x64 CPython 3.12 host for new measurements. No Actions needed.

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

## Reproduce the rest of the lab

* [R1 dispatch measurements and failure ledger](PROFILE.md)
* [R2 policy, simulator and train/test split](POLICY.md)
* [R3 overlay, measurement scopes and validation](ARCHITECTURE.md)
* [R4 process tests and recovery](FAULTS.md)
* [R5 data and conclusions](RESULTS.md)
* [R6 proposal, ownership and rollback](INTEGRATION.md)

The [dependency manifest](requirements.txt) extends the pinned project's pyproject.toml. The offline checks do not require the engine archive, a GPU or a compiler. Use CPython 3.12. Run from the repository root in an isolated venv. Keep outputs outside the checkout. The engine workload requires Windows x64, Git with the base commit and the repository's existing dependencies. Scratch should have space for two complete archives, their build caches and a private database per FAX leg.

```powershell
$lab="experiments.phase2_r_adaptive_workers"
$d="experiments/phase2_r_adaptive_workers"
$env:PYTHONPATH="src;."
$env:PYTHONUTF8="1"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"
python -B -m "$lab.verify"
python -B -m "$lab.report"
python -B -m "$lab.analysis" "$d/evidence/paired-short.jsonl"
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs "$d/tests" --ignore="$d/tests/test_process_faults.py" tests/experiment_gen2/test_gen2_slot_bytes.py tests/experiment_gen2/test_gen2_match_workers.py::test_the_number_of_children_respects_memory_and_cores
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs "$d/tests/test_process_faults.py"
python -m ruff check $d
python -m ruff format --check $d
```

At the R5 evidence commit the first pytest invocation passed 96 cases plus 15 subtests in 10.11 s. The separate real fault invocation passed all 15 cases in one run in 26.81 s. Ruff passed both checks on 26 files. The [R4 ledger](FAULTS.md) preserves the earlier failed and skipped attempts. No full repository regression, CI or external release check was run. The dependency versions used here included pytest 9.0.3, httpx 0.28.1, pydantic 2.12.5, fastapi 0.135.3, starlette 1.0.0, anyio 4.13.0 and Ruff 0.15.13.

Never count skipped cases as passes. Verification checks the LF-normalized inventory, each comparison's pin and order, sporting evidence against its peers, the model fit and timing eligibility. Raw JSONL can be reanalyzed one design at a time. Leave the failure ledger out of speed measurements.

### Prepare a private reference FAX starting state

Use the R0 archives. In a separate PowerShell session with the same venv, set $p and $env:TEMP as above. No existing career is needed. The setup here uses the isolated Zig build and an explicit, already implemented entry policy. Do not mix in other experimental switches. Stop on failure. Preserve the closed directory for the next commands.

```powershell
New-Item -ItemType Directory "$p/fax"
Set-Location "$p/z"
$env:PYTHONPATH="src;."
$env:PYTHONHASHSEED="0"
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:SQUASH_GEN2_NATIVE="1"
$env:SQUASH_GEN2_PROFILE="fast"
$env:SQUASH_GEN2_MATCH_WORKERS="0"
python -B -m tools.bench_fax_v03_full_season --target-ordinal 61 --db "$p/fax/r.sqlite" --json-out "$p/fax/preseason.json" --experimental-entry-result entry_portfolio_result.v2
python -B -m tools.bench_fax_v03_full_season --target-ordinal 63 --db "$p/fax/r.sqlite" --json-out "$p/fax/opening.json" --experimental-entry-result entry_portfolio_result.v2
```

The two setup operations took 67.68 and 19.21 seconds. The benchmarks start from their closed output. R verifies the portfolio, ordinal 63, seed 2030001, 1040 players, expected root and no pending command on open. The reference S1 W3 head is `77eb6492ed864c4f8bc1e0bed9dc68382c3294a3cb1ed6238499c957f44a8069`. Copying a fresh database is outside the timed Job and identical across modes. Each Job includes its own open, preview, execution, save, full detail reads and reopen.

### Run matrix

From the repository root in the original session, use the matching lab commit for each series. Git status must be clean. The pilot command below used `c85687a06df7b037efd624f87c07d09662014933`. The current harness uses cached FAX Preview and includes another admission check before Execute. Do not mix the pilot and current timings.

```powershell
python -B -m $lab "$p/py" "$p/faxcheck" --cases fax1 --seeds 2030001 --modes A serial stock --pairs 1 --profile --verify --model "$d/evidence/python-fit.json" --fax "$p/fax"
```

The following R5 commands used `ee47283f2a22b1901e88769ed0d7d68d8f50b43c`. Execute one line at a time in fresh output directories. A nonzero exit stops that design. Keep all completed and failed rows. Repeating a failed design needs a new output directory. Neither the 60 s per-leg ceiling nor Replay limits are modified.

```powershell
python -B -m $lab "$p/py" "$p/fax5" --cases fax1 --seeds 2030001 --modes serial A stock B --pairs 2 --model "$d/evidence/python-fit.json" --fax "$p/fax"
python -B -m $lab "$p/z" "$p/short5" --cases cup cup8 --seeds 802 --modes serial A stock B --pairs 2 --model "$d/evidence/zig-fit.json"
python -B -m $lab "$p/z" "$p/large5" --cases medium large --seeds 804 --modes serial A stock B --pairs 2 --model "$d/evidence/zig-fit.json"
python -B -m $lab "$p/z" "$p/faxz5" --cases fax1 --seeds 2030001 --modes serial A stock B --pairs 2 --model "$d/evidence/zig-fit.json" --fax "$p/fax"
python -B -m $lab "$p/z" "$p/cap5" --cases small --seeds 803 --modes serial cap1 stock cap4 --pairs 1 --profile
python -B -m $lab "$p/z" "$p/stress5" --cases stress --seeds 802 --modes serial stock A B --pairs 1 --profile --queue 1 --model "$d/evidence/zig-fit.json"
python -B -m $lab "$p/z" "$p/stress6" --cases stress --seeds 802 --modes serial stock A B --pairs 1 --profile --queue 1 --model "$d/evidence/zig-fit.json"
python -B -m $lab "$p/z" "$p/fax3z" --cases fax3 --seeds 2030001 --modes serial A stock B --pairs 1 --profile --model "$d/evidence/zig-fit.json" --fax "$p/fax"
```

The `--pairs` count denotes complete ordered sets. Two sets form one forward and reverse comparison. The `--profile` option adds worker traces. `--verify` enables stock independent replay of the returned calculation. A/B with no model cannot start new workers. An injected stress cap only applies to the experimental controllers. Unmodified stock retains its own queue depth. Numbers in this report apply to the pinned lab and machine. Use separate output folders for any reruns.
