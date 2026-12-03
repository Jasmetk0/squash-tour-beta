# Round 5 — real-match evidence and warm-path confounder check (DO NOT MERGE)

## Observed Round 4 result

Source head 3db55b75711e0828c7292e7b16305a3594208937; actual Fast CI [run 47059128461](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47059128461), Backend PR critical job 144089951221, successful. Test execution 11.30 seconds; 1 passed, 6544 deselected (43.35 s overall). Raw extracted child rows and summary preserved in round4_ci_raw.jsonl. Bounded production-input-path domain benchmark, not full Tour/Save integration.

Nine timed children and one separate profile child, three matches each, 208 rally events per corpus. All ten corpus fingerprints equal 239046bbd909d50e1dcb238beb7ced48a82c82459f993c16727c4d53a6396a73; single fixture fingerprint also equals existing golden 7ef71261c0027218d76b9bc507bb637634871d73138382bbf29e2f424fca29cc. Each narrow child executed 1,911 transformed draws at seven reviewed sites.

| Mode | Work wall median ms | Work CPU median ms | Total wall median ms | Peak RSS KiB |
|---|---:|---:|---:|---:|
| baseline | 907.131 | 907.011 | 908.076 | 362796 |
| scratch | 970.703 | 970.617 | 971.748 | 362796 |
| native V2 | 970.127 | 970.012 | 971.237 | 362796 |

Scratch +7.01% and native V2 +6.94% slower than baseline on this measured path. All three native and scratch timed children were slower than every baseline child. No observed RSS advantage; process high-water mark may obscure smaller allocation changes. Profile (separate child) had 12,307 branch calls, 6,060 random calls, 4,357 uniform calls and 296 choice calls. Narrow coverage is 18.34% of random+uniform call count, NOT runtime fraction. Profile cumulative branch 83.669 ms; random 49.036 ms; uniform 46.001 ms; choice 1.990 ms, on 1,499.553 ms total profiled time. These times are not an attributable production latency budget; profiler overhead and nesting matter. No season extrapolation from this evidence.

## Material confounder and last controlled follow-up

Round 4 starts the work timer before corpus() causes lazy imports, so first AST parse/transform/compile can be charged to candidate work. Candidate draw counter is another small asymmetry. This is a legitimate negative cold-path measurement, but not proof that warm narrow RNG operations are slower. Preserve the observed regression; do not subtract estimated setup from it.

round5_match_probe.py derives from the exact previous runner, retains source blob guard and the same three-match corpus. Candidate helpers no longer count draws during timing. Prior real execution established seven sites and nonzero coverage. Each fresh child runs one full warmup corpus, then two timed corpora; all work including warmup and import is retained in total timers. Compare each result with warmup and all variants with the round-4 fingerprint. Three rotations, 9 children, 27 warmup matches + 54 timed matches. Report setup, warm per-corpus median of per-process means, total wall/CPU, RSS and raw samples. Compile in disposable directory, no production or shared CI changes. The single changed diagnostic test replaces the former Fast CI diagnostic; the old runner remains for reproduction.

**Status:** new runner/test prepared from verified source and reviewed statically; not executed locally (complete checkout unavailable). No claim of warm-path result until the next actual Fast CI log. If warm gain is not material, terminate RNG-native direction; even if modestly positive, use the full set/cases and Save/restart gates before any production change. No Windows claim. Keep Draft open, DO NOT MERGE.
