# Phase II · local review kit · HOLD

Copy this folder to a fresh private directory outside the checkout. This kit contains no career databases, player data, compiled binaries or CI credentials. Use the retained test inputs in their original lab. Directory names deep and limit mean the W13 and W18 Saved pairs (fax.sqlite and fax.meta.json). SHA-256 identifiers are in the report. Keep these sources closed and read-only. The phase2 checkout and deep27 baseline are siblings of those input folders and the scripts. Use a disposable working directory, distinct output names and a machine with headroom. The rejected writer prototype is documented for attribution. Its 80-match W05 witness is not needed to reproduce the final comparison. The simulation probes stop when available system RAM falls below 1,050 MiB or process RSS exceeds 2,650 MiB.

In each worktree prepare the normal project environment and native extension separately. Use the repository native builder on the target machine. Run the following in a PowerShell session with Python 3.12 from that environment, initially from the parent directory. Use a fresh shell with no inherited Gen II overrides. To match the recorded final order run phase2 before deep27 for W13, then phase2 before deep27 for W18. The sample below runs the other order. Use new names on repeats.

```powershell
$env:PYTHONHASHSEED="0"
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:PYTHONUTF8="1"
foreach ($work in @("deep27","phase2")) {
    Push-Location $work
    $env:PYTHONPATH="$PWD/src;$PWD"
    python tools/build_gen2_canonical.py --check
    if ($LASTEXITCODE) {throw "Verify build"}
    python ../p2fax.py "W13-$work" deep 74
    if ($LASTEXITCODE) {throw "W13 did not complete"}
    python ../p2fax.py "W18-$work" limit 79
    if ($LASTEXITCODE) {throw "W18 did not complete"}
    Pop-Location
}
Set-Location phase2
$env:PYTHONPATH="$PWD/src;$PWD"
python ../p2pair.py W13-proof deep W13-deep27 W13-phase2
python ../p2pair.py W18-proof limit W18-deep27 W18-phase2
python ../p2round.py
python ../p2receipt.py
```

A run name containing prof enables cProfile across opening and commands. Exclude it from timing comparisons. p2receipt.py deliberately bypasses the new prefix memo for leg A within the same process, leaving the store's proof collection active. The raw data in p2slot.json and p2rss.json describe a rejected native writer prototype. No prototype code or binary is included.

p2W13.json and p2W18.json record the proof and per-leg metrics. p2finalproof.py names all original trials, including experiments only available in the original lab. For new comparisons use p2pair.py. Bhist is the final implementation, Af the adjacent Phase I comparison. B13, B18 and their r repeats include the rejected writer. Bonly names the discarded writer alone. Bbatch, Bcache and Barena are other discarded trials. Use the test logs and commands for test scope. Do not mix the two PR quality patches into the Phase II performance comparison.

# Test commands for a configured Windows terminal in phase2

Use the repository Python 3.12 environment. Build and verify the project extension first, following the repository native build instructions. The two optional native numerical fixtures require Zig 0.13 on PATH.

```powershell
$env:PYTHONPATH="$PWD/src;$PWD"
$env:PYTHONHASHSEED="0"
$env:BETA_ENGINE_MATCH_WORKERS="0"
$env:PYTHONUTF8="1"
python tools/build_gen2_canonical.py --check
python -m tools.rng_v3.build --zig
python -m pytest -q -o addopts= tests/experiment_gen2/test_history_lookup.py tests/experiment_gen2/test_gen2_entry_evidence_reuse.py tests/experiment_gen2/test_archive_facts.py tests/experiment_gen2/test_batched_receipt_history.py tests/experiment_gen2/test_gen2_model_encoding.py tests/experiment_gen2/test_gen2_native_encoding.py tests/experiment_gen2/test_gen2_canonical_hash_writer.py --disable-warnings --tb=short
$env:PYTHONPATH="$PWD/build/rng-v3;"+$env:PYTHONPATH
$env:TEST_RNG_V3_NATIVE="1"
$env:TEST_V3_MATH_FAST="1"
python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_match_rounding.py tests/experiment_gen2/test_gen2_slot_bytes.py tests/experiment_gen2/test_gen2_compact_history.py tests/experiment_gen2/test_gen2_shared_texts.py tests/experiment_gen2/test_gen2_match_rng.py tests/experiment_gen2/test_gen2_v3_contracts.py tests/core/test_numerics_v3.py tests/domain/test_match_engine_performance_equivalence.py tests/domain/test_match_engine_hot_loop_determinism.py tests/domain/test_match_stamina.py tests/domain/test_match_engine.py --disable-warnings --tb=short
$env:TEST_V3_MATH_FAST=""
$env:TEST_RNG_V3_INTEGRATION='1'; $env:TEST_RNG_V3_NATIVE='1'; python -m pytest -q -o addopts= tests/experiment_gen2/test_gen2_legacy_saved_rng.py tests/experiment_gen2/test_gen2_sport_rng_v3.py tests/experiment_gen2/test_gen2_compact_history_runtime.py::test_draft_recovery_save_and_replay_are_equal_in_every_mode tests/experiment_gen2/test_gen2_compact_history_runtime.py::test_fault_before_the_journal_changes_nothing_and_the_same_runtime_continues tests/api/test_gen2_native_slot_order.py tests/experiment_gen2/test_gen2_week_text_reuse.py tests/experiment_gen2/test_gen2_cpp_week_composition.py --disable-warnings --tb=short
```
