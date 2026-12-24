# Gen II slot replay and native parity, 20 December 2026

**Draft for coordinator review.** Start at #2333 `ba2f0bc791bcd0aa61d6c2be10c9b65e7228399e`.
Fetched `buuk` was `fa4cd02dc5227768f75b3d12d3501a40ded30a68` (#2248).
Keep #2335 historical Finals acceptance separate. All private inputs stay local.

## Why this change

- #2300 and #2303 already addressed the rally loop and RNG prefixes. #2333 preserves string conversion. #2334's eight runs found only 0.49% on the match benchmark. No RNG, match, worker or sporting changes here.
- #2323 supplied the native benchmark. #2328's W8–18 ABBA reported a memory reduction and +0.42% play time. #2332 already indexed frozen slot membership. No repeat of either full campaign.
- [#2331's generated profile](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50670912510) isolated computation (32.3%), other apply (19.7%), effects/validation (12.4%), freeze (12.2%) and encoding reuse (10.5%). Its generated workload used the native writer. Local measurements below use Python.

Private W7 input, zero-based Saved lineage positions 10 → 11, two co-scheduled draws. Local cProfile times are inclusive and overlap. First command (16 matches, 824 rallies) took 6.43 s instrumented. MatchEngine used 3.30 s including 1.37 s in hidden-control rallies. The 52,547 RNG branches used 0.53 s. Finalization used 0.56 s, including 0.43 s for effect result fingerprints. Two independent slot encodings used 0.56 s. Keep the mutation checks between checkpoint and ledger. Sixteen roster scans in continuation_states cost 0.004 s, and the window continuation count was below 1 ms.

Two freeze passes used 0.86 s including scheduling. The same two Draws were rebuilt 14 times across schedule, validation, feeder lookup and tournament projection (0.74 s). With four matches remaining in the penultimate slot, plan builds still cost 0.62 s. The last command took 8.70 s instrumented, including 6.81 s in apply_global_slot. Fingerprinting two tournaments used 3.51 s. Awards separately re-encoded all 86 match records in 2.17 s.

## Implementation and review

Use the existing private inspection functions in a fresh L5 Preview or Execute scope only for Next Slot / Next Match. The full serialized binding and Draw select a plan. The returned plan's current content must still match. Failures do not install values. The first and last command now build two plans each (previously 14 and 22). Preview does not carry verification into Execute. Both typed and wire requests are covered.

Stream canonical match bytes into the tournament hash. Reuse each row digest for awards only after matching the same record and its current nested bytes. The Edition and receipt share one terminal fingerprint. Retained mutation guards have a provisional 64 MiB total budget per Execute across all Editions. A miss uses the existing full row fingerprint. This budget excludes temporary dumps, the existing plan cache and other runtime memory. No change to inspection-week defaults, schemas, Saved bytes or replay authority. Rollback by reverting the patch.

Adversarial checks cover equal detached Draws, poisoned returned plans, changed source hashes and Draw IDs, mutation inside frozen records, budget edges, context copies after failure, duplicate ledgers, reverse match order and interrupted Save. The isolated command-scope test stubs L2. Separate HTTP/SQLite tests exercise the real runtime. The #2332-era test failed on the untouched base because it sent unfiltered slots directly into the helper. It now tests filtering through completed_tournaments and still checks duplicate rejection. The order test now requires the existing redacted recovery notice on restart and its removal after Save. Windows readers use process peak working set via K32GetProcessMemoryInfo.

## Measured window

Windows 10 x64, CPython 3.12.10, Pydantic 2.12.5, serial, hash seed 0. Each leg starts a fresh process, copies the digest-pinned W7 SQLite input, loads the same parent and times only eight recorded Execute calls with journal disabled. A is #2333 and B is this patch. Every leg independently reconstructs the recorded components, summary, requests, Tour and checkpoint through replay_check, with unchanged branch HEAD. 1,000 players, 86 matches and 4,795 rallies. Excludes setup, cold open, outer Admin views, journal, Save, confirmation, transition and Restore.

| Order | Version | Execute wall s | CPU s | Last slot wall s |
| --- | --- | ---: | ---: | ---: |
| 1 | A | 34.1300 | 33.8594 | 7.8655 |
| 2 | B | 30.2570 | 29.8906 | 6.0210 |
| 3 | B | 28.8817 | 28.7500 | 5.9450 |
| 4 | A | 34.5545 | 34.4531 | 7.5312 |
| 5 | B | 30.4485 | 30.2188 | 6.4865 |
| 6 | A | 37.2993 | 36.7344 | 7.6677 |

First ABBA mean 34.3422 → 29.5694 s (−13.9%). The follow-up BA pair used the final CLI with memory reporting. Peak process working set including load was 859,632 KiB for B and 952,332 KiB for A in that pair only. Six-leg medians A → B were 34.5545 → 30.2570 s wall (−12.4%), 34.4531 → 29.8906 s CPU (−13.2%) and 7.6677 → 6.0210 s last slot (−21.5%). Small sample on one recorded window. Individual slot times vary. No season extrapolation.

## Native Save and recovery

Separate deterministic two-Finals runs used #2323's driver and a small synthetic clock/package fixture (72 players, seed 802, W52, target ordinal 67). Real L5 creation, 18 ordinary and 30 Finals matches, 117 Saved revisions, 1,417 blob addresses, cold reopen, checkpoint audit and Restore on an isolated SQLite backup. The complete JSON witnesses matched including both reservations, sporting counts, every revision ID/root pair in sequence, sorted blob addresses and the following values.

| Evidence | SHA-256 |
| --- | --- |
| Saved state | `370086801226e119e4ea90f8c4aa7489fc247434da28424b11d0b841a7d9bef8` |
| Lineage | `c8477b6c771982dfc11e54524f7639d2d5bf0eaedd54d84b7f5788f9073de7cb` |
| Blob addresses | `8dce5e51c90124db8c4531b66ecfb06c2741dabde5ff0ca69be1b2551ad8d86b` |
| rev-000116 root | `dbb8ad7e770446b1eea500c6dc5a447e5343acea264caf6733e9d5aa6ed8d3a5` |
| Ranking | `fddb633bb4826c3ee42f894ab2835a46ef848d56339e4174e15a47a9b69dcb6f` |
| Restore target rev-000107 | `9219dede45388ec8c1be30dae6af3ef43cd478829bd6739a45c31d3e6b4db663` |
| rev-restore-000117 root | `ddff4a2f6c6ce0fe6f860202ee9315fe52dd2159dd1d94d83e10abd2d5b590b1` |

## Reproduction

From this checkout use the same Python environment for both source trees. Set `$seed` to an authorized standalone copy of the W7 seed. Keep all profiles local. The second loop needs no private data. Use a fresh directory for the baseline.

```powershell
$base = Join-Path $env:TEMP ("gen2-" + [guid]::NewGuid())
git archive --format=zip -o "$base.zip" ba2f0bc791bcd0aa61d6c2be10c9b65e7228399e src
Expand-Archive -LiteralPath "$base.zip" -DestinationPath $base
$env:PYTHONHASHSEED="0"
$env:PYTHONUTF8="1"
$env:SQUASH_GEN2_CPP_CANONICAL="off"
$paths = @{ A="$base/src;."; B="src;." }
foreach ($leg in "A","B","B","A","B","A") {
    $env:PYTHONPATH=$paths[$leg]
    python -m tools.bench_gen2_slot_replay --source $seed
    if ($LASTEXITCODE) { throw "Replay failed" }
}
foreach ($leg in "A","B") {
    $env:PYTHONPATH=$paths[$leg]
    python -m tools.bench_gen2_slot_replay --two-finals > "$base/$leg.json"
    if ($LASTEXITCODE) { throw "Native run failed" }
}
if ((Get-FileHash "$base/A.json").Hash -ne (Get-FileHash "$base/B.json").Hash) {
    throw "Parity failure"
}
```

For separate profiling add `--profile <fresh-local-prefix>` to a replay. Inspect `-0.prof` through `-7.prof` with pstats sorted by cumulative and internal time. Keep instrumentation out of wall comparisons.

Focused checks run with `PYTHONPATH=src;.`, `BETA_ENGINE_MATCH_WORKERS=0` and `python -m pytest -q -o addopts=`. Run each group in its own process because the ledger reads configuration at import.

```text
tests/api/test_gen2_inspection_integrity.py tests/domain/test_fax_opening_slot_plans.py tests/domain/test_native_canonical_knockout_contracts.py tests/domain/test_calendar_global_slot_contracts.py tests/application/test_mixed_global_slot_schedule.py tests/api/test_gen2_internal.py::test_serial_result_bytes_are_exact_and_scoped tests/api/test_gen2_internal.py::test_slot_assembly_uses_original_result_chunks_in_canonical_order tests/api/test_gen2_internal.py::test_serial_evidence_is_cleared_after_rejected_execution tests/domain/test_calendar_slot_edition_index.py
tests/api/test_gen2_native_slot_order.py tests/api/test_gen2_native_qmain_slot_save_recovery.py
tests/tools/test_bench_fax_v03_native_runner.py::test_runner_two_finals_season_resume_and_exact_saved_totals
```

## Recommendation

Prioritize a paired generated W61 overlap using the existing native writer in verify mode for correctness and on mode for timing. Measure live Preview/Execute/Save, peak memory and next cold open. The local machine lacked the C++ toolchain. Serializing the same validated tree fewer times showed a measurable gain without expanding the native boundary. Investigate remaining result encoding and nested mutation guards before a new C++ port. Keep the season, historical Restore, full regression, remote CI and release gates independent. No new third-party dependencies, historical data, public artifacts or release permissions.
