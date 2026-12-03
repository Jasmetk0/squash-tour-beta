# Experiment 05 — one-shot deterministic RNG kernel (DO NOT MERGE)

**Status: measured limited kernel prototype, not an integrated engine speedup.**
Baseline: be945627247998984b065050d9f473dd9bd172cd. Assignment head before prototype: 90344b050d9054fb3f1672965d2e4388af4b1fff. Candidate source is in the same commit as this report. All changes are diagnostic-only; no production files, dependencies, shared CI, other branches, or sporting rules changed.

## Hypothesis and evidence
The production core/rng.py creates a lazy random.Random for each drawing child. Match Engine's nested rally-detail/segment/closure and interval calls include fresh children used for a single random/uniform draw. Hypothesis: specialize the first draw of nonnegative BLAKE2b-derived 128-bit seeds; keep the exact seed material and MT19937 53-bit floating result. Do not substitute another generator or change draw order. Master 17.4, 31.11, 31.18 require determinism and authoritative history; production rollout would require exact complete results and recovery, not just this microbenchmark.

Independent cProfile on the fixed workload below (baseline copy, 0.477s profiled): 34,560 Random constructors 0.181s cumulative, seed 0.169s cumulative (C seed alone 0.133s), 44,736 branches 0.184s cumulative, derive 0.141s cumulative. These times overlap; this profiles the synthetic RNG workload, NOT full MatchEngine. Source inspection establishes actual one-shot call sites but not their fraction of production latency. Existing scripts/profile_match_engine_phases.py and scripts/benchmark_match_engine.py are the next production evidence path. Local clone failed (DNS/network inaccessible); relevant files read via GitHub API. The benchmark uses a faithful small transcription of the baseline wrapper, not imported production code in this run.

## Prototype
- baseline: original branch + lazy Random + random/uniform.
- direct: same derive, avoid ephemeral child wrapper, use Python Random.
- native: same derive; precompute fixed MT initialization once, perform standard MT19937 array seeding and calculate only the first two tempered words; no persistent generator, no full twist. ctypes boundary included.
- This is a one-shot API, not a replacement for stateful RNG. No negative or >128-bit arbitrary seed support promised (derived seeds are nonnegative 128-bit). No choice/randint/shuffle or repeated draws optimized. Native initialization must be done once before use; production would need a thread-safe initialization and platform/build/fallback design. Standard MT19937 init-by-array algorithm reference: https://www.math.sci.hiroshima-u.ac.jp/m-mat/MT/emt.html ; verify provenance/licensing before any external distribution per release gate. No third-party package added.

## Reproduction
From docs/diagnostics/engine_speed_05/ on Linux:
```sh
cc -O3 -fPIC -shared mt_first.c -o mt_first.so
python bench.py verify
python bench.py baseline --profile
python bench.py baseline
python bench.py direct
python bench.py native
```
For a real checkout, add --repo-root /path/to/checkout to each benchmark invocation to use the production RNG wrapper instead of the copied subset (not executed here). Run each timed mode in a fresh process, five times, with alternating order:
B D N / N B D / D N B / B N D / N D B. Timing starts before native library loading/prepare and includes seed derivation, wrapper setup, Python/ctypes calls, fixed tree construction and hashing outputs. Compilation is a one-time build outside timing, not runtime work. No cache/warmup exclusions. RSS is whole-process peak including interpreter/launch environment, not isolated kernel memory. Wall/CPU are workload only.

Environment: Linux 6.18.64 x86_64 glibc 2.41; AMD EPYC 9V74; CPython 3.13.5; GCC 14.2.0; shared container. 24 fixed match identities, 3 sets each, 20 rallies per set, 6 synthetic segments each, 4 one-shot leaves each = 34,560 draws (17,280 random + 17,280 uniform) per repetition. Same inputs, seeds, initial state and output order for all variants; no actual matches or sporting logic run.

| Variant | Wall seconds (5 raw samples) | Median wall s | Median CPU s | Median peak RSS KiB |
|---|---|---:|---:|---:|
| baseline | .242811, .255986, .270176, .271902, .251143 | .255986 | .255989 | 96264 |
| direct | .227790, .246404, .233547, .252467, .252588 | .246404 | .245825 | 96276 |
| native | .195407, .184564, .194091, .204417, .184552 | .194091 | .193533 | 96268 |

Native: 24.18% lower median wall, 24.40% lower median CPU, 1.319x throughput for this workload; direct: 3.74% lower median wall. No defensible RSS gain. All 15 runs produced identical SHA-256 b97637783826bf6e3af7d4946672ea7cfd05ae3b54b7e573fc25c1cef8eafa1f over all ordered IEEE-754 outputs. Native first-draw bitwise comparison also passed 100,012 seeds (100,000 fixed-seed pseudorandom 128-bit seeds + 12 boundary values including zero, word boundaries and max). This is finite test evidence, not a universal proof.

Local measured source SHA-256:
- mt_first.c c510a73d41ac8607ca2a869d9884675eb3f13bf5c68979a6c97848219132880e
- bench.py d7677fbe93b2bff4d80d5cb61b9819dc37736955545c5337a971471cda6f4c24

## Decision
Promising but bounded, not a season-scale breakthrough. Do not merge. No full MatchResult, replay, Save/restart or sporting equivalence benchmark executed. No production profiling or production tests executed, and no CI pass is asserted. Next evidence: run the existing actual MatchEngine phase profiler; classify provably one-shot call sites; compare full set/cases/ko128 fingerprints and timings on baseline and an integrated candidate, then native Tour Save/restart and Windows build/fallback. Reject if native packaging/maintenance or measured end-to-end benefit does not justify it. Keep stateful RNG unchanged. No shared workflow changes or night matrix dispatch.

## Follow-up: exact baseline source modules (stronger kernel evidence)

After initial measurement, reconstructed the full two source files locally from the GitHub file responses and verified their Git blob IDs against be945627 before executing:
- src/beta_engine/core/rng.py: 259b63595f1a3db922264ff450f9987b96dece29
- src/beta_engine/core/types.py: f893b7e8e2bb0a511fd25f1107c52f15f480c938

Both exact modules imported via the existing benchmark --repo-root baseline option using the minimal local source tree (namespace packages, not a complete checkout). Same C/Python benchmark files as in f8b099f9188516f4c461322aa16af034b0cee138. Same hardware, input, 5 fresh processes per variant, alternating order and timing boundary as above. Commands: python bench.py baseline --repo-root baseline --profile; python bench.py {baseline,direct,native} --repo-root baseline (repeat each 5x in the documented order). This supersedes the earlier transcription as the preferred kernel comparison.

| Variant | Wall seconds (5 raw samples) | Median wall s | Median CPU s | Median peak RSS KiB |
|---|---|---:|---:|---:|
| baseline | .267316, .263576, .252017, .274367, .263998 | .263998 | .264000 | 96392 |
| direct | .243701, .250769, .244239, .239356, .235691 | .243701 | .243704 | 96392 |
| native | .191446, .185950, .185679, .183680, .187781 | .185950 | .185952 | 96392 |

Native median wall reduction 29.56%, 1.420x throughput; median CPU reduction 29.56%. Direct median wall reduction 7.69%. All 15 additional runs matched the original full ordered draw digest b97637783826bf6e3af7d4946672ea7cfd05ae3b54b7e573fc25c1cef8eafa1f. Real-source cProfile: 0.495s total, 34,560 Random constructors 0.184s cumulative (seed 0.174s, C seed alone 0.135s), 44,736 branches 0.191s cumulative, derive 0.146s cumulative (overlapping). No RSS gain shown. Across both rounds 30/30 benchmark runs matched the digest, plus the separate 100,012-seed test. The scope remains a synthetic tree, not full MatchEngine; no claim about the proportion of production latency or full match equivalence. No production changes or complete-engine test performed.
