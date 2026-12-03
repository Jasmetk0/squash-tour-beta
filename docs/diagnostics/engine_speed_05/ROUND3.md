# Round 3 — specialized first-draw kernel and pure Python scratch alternative

Diagnostic only — DO NOT MERGE. Baseline remains be945627247998984b065050d9f473dd9bd172cd, previous evidence d4d76b03de4feef58857e22beba3f6ef6dc66f50. No production changes. Full checkout still blocked by DNS/network; no actual MatchEngine, persistence, platform compatibility or CI proof.

## Changes

- mt_first_v2.c specializes the common four-word (128-bit) MT19937 seed path, unrolls the key cycle and makes both wrap points explicit. Shorter seeds retain the variable-length key cycle. Same mathematical operations as V1; no new random stream.
- bench_v2.py compares baseline branch construction, direct Python Random(seed), a single locally owned scratch Random reseeded per one-shot, native V1 and native V2. Scratch is deliberately local, not global/shared; never use it for escaping or reused RNGs.
- Verification: bitwise double equality against CPython random.Random(seed).random() for 100,012 cases (25,000 random seeds at each of 32/64/96/128 bits plus 12 boundary values). All passed. This does not imply exhaustive equivalence or Windows support.
- All 25 timed runs produced the same ordered SHA-256 digest: b97637783826bf6e3af7d4946672ea7cfd05ae3b54b7e573fc25c1cef8eafa1f.

## Measurements

Real baseline core/rng.py and core/types.py; same reconstructed source tree as prior rounds. Synthetic branch tree, 34,560 draws per process. Five fresh processes per mode, rotating order across five rounds. Wall/CPU includes local setup, branch tree, RNG work and digest; compilation/import before measurement. No discarded runs in the reported 25-process comparison. An earlier attempted seven-round run timed out before recording its complete results; not included. RSS includes interpreter/launcher, not isolated RNG memory.

| Mode | Median wall ms | Median CPU ms | Median RSS KiB | Wall reduction vs baseline |
|---|---:|---:|---:|---:|
| baseline | 250.370 | 250.209 | 96152 | — |
| direct | 249.306 | 249.264 | 96152 | 0.4% |
| scratch | 226.636 | 226.627 | 96152 | 9.5% |
| native-v1 | 187.642 | 187.581 | 96152 | 25.1% |
| native-v2 | 178.239 | 178.166 | 96148 | 28.8% |

V2 vs V1 median wall reduction 5.0% (1.053x throughput), but V2 slower in two of five rounds; small noisy sample, not a robust cross-platform speed claim. Scratch merits consideration due to lower integration/build burden. No meaningful RSS change. Raw per-process observations in round3_raw.jsonl.

## Reproduction

From this directory, compile both C files with cc -O3 -Wall -Wextra -Werror -fPIC -shared mt_first.c -o mt_first.so and analogous mt_first_v2.c -> mt_first_v2.so. Use a complete baseline checkout path as --repo-root; for the recorded run, a minimal baseline/ source tree contained the two exact Git blobs documented previously. Run python bench_v2.py verify --repo-root baseline. Then run each mode in a fresh process, rotating order, or use run_round3.py 0 1 2 3 4 with baseline/ in this directory (remove existing round3_raw.jsonl first; runner appends). Never commit compiled binaries.

## Decision

Stop micro-optimizing until actual MatchEngine A/B can be executed. Keep V1 and V2 as diagnostic candidates. A scratch RNG with operation-local ownership is a lower-risk alternative, but its lifetime and concurrency must be explicit, and exact complete-match output, stateful branch behavior, resume, replay and Save/restart need to be proven. The 28.8% is NOT a season or match-engine speedup. If one-shot RNG accounts for fraction p of total runtime, optimistic Amdahl wall reduction from this microbenchmark is approximately 0.288*p, before additional integration overhead. Real fraction is unknown. Use existing match_ab.py narrow path and compare full results before any production decision. No shared workflows changed or launched manually.
