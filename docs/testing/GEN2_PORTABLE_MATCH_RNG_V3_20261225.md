# Portable match RNG candidate · 25 December 2026

**Draft / HOLD** on `buuk` `c0adda32e6f395b9d2a374657316fba438ca16db`. Companion to [#2453](https://github.com/Jasmetk0/squash-tour-beta/pull/2453). No engine dispatch, build hooks, changes to the production extension, Saved fields or default selection. The Python class is imported explicitly. The C++ file builds a separate test module outside the package. Only tests and measurements inject a factory into the existing match context.

The [numerical kernel trial](GEN2_SPORT_MATH_V3_20261225.md) extends the boundary diagnostics below. Its arithmetic stays independent of RNG and Saved policy selection.

## Proposed contract

* Use an exact unsigned 128-bit `Seed`, including zero. Reject negative, oversized, boolean and coerced seeds. This covers all 16-byte child seeds. A native generation request can still have its narrower range.
* Each child is BLAKE2b with digest size **16** interpreted as an unsigned big-endian integer. Input bytes in order are ASCII `sport-rng.v3/match`, NUL, the 16-byte big-endian parent, the ASCII SeedScope value, NUL, then zero or more tagged coordinates. Tag `i` precedes an eight-byte signed big-endian integer. Tag `s` precedes a four-byte unsigned big-endian **byte count** and strict UTF-8 bytes without normalization. Empty string, no coordinates, embedded NUL, pipe, text and integer are unambiguous. This namespace is separate from the coordinator's SHA-256 player streams.
* Derivation never draws. One existing BLAKE2b operation per child, none per raw word. The C++ experiment reuses [match_rng.hpp](../../src/beta_engine/experiment_gen2/match_rng.hpp) for BLAKE2b, MT19937 initialization/tempering, first draw, batches up to 32, ordinary small ranges and uniform scaling. The batch is equivalent to taking the first draw from each named branch. There is no shared stream between jobs.
* MT19937 uses the existing init_by_array convention, least significant 32-bit seed word first, omitting leading zero words except one for zero. [Python](../../src/beta_engine/core/portable_rng_v3.py) includes an independent integer implementation. The normal no-extension path accelerates only words and 53-bit draws with CPython's `_random` after comparing four seed widths across two state wraps. A missing or disagreeing primitive selects the slow reference. This check is finite. Keep the literal tests on every supported interpreter.
* A unit draw uses the high 27 and 26 bits of two successive words, concatenated and divided by 2^53. For `randbelow(n)`, 1 ≤ n ≤ 2^64, take bit_length(n) bits, whole low words first, retaining the **high** bits of the final partial word. Reject the entire attempt when ≥ n. Thus even n=1 consumes words and 2^64 uses 65 bits per attempt. `randint` includes both signed 64-bit bounds. `choice` indexes a nonempty built-in list, tuple, str, bytes or range with representable length. `shuffle` uses descending Fisher–Yates on an exact list.
* For `uniform`, support binary64 or exact integers of magnitude ≤ 2^51. Reject nonfinite spans before drawing. Evaluate subtraction, multiplication and addition separately in binary64, round-to-nearest ties-to-even with gradual underflow. Reversed and equal bounds consume a draw. Rounding can reach the endpoint. Disable fast math and FMA contraction.

## Independent checks

The [tests](../../tests/core/test_portable_rng_v3.py) freeze word/float literals, signed and wide ranges, rejection cursor, shuffle order, child keys, boundary lengths, two 4,096-step mixed-stream digests and complete production-input MatchResult hashes for bench-0 and bench-1. The stream digests pack binary64, unsigned 32-bit word and unsigned 64-bit result in big-endian order per step. Initial vector capture used the existing CPython 3.12.10 integer-seeded stream and separate struct-packed child messages. Tests use literal expectations throughout. Match results include all logs. Serial order is reversed for the two spawned workers.

Rechecked [#2457](https://github.com/Jasmetk0/squash-tour-beta/pull/2457) at `cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d` in its own unchanged worktree on Windows x64. Both fixture pairs passed all four cases on 3.13.6 (49.08 s) and 3.12.16 (46.70 s). On 3.12.16 the packaged runtime initially failed both positive cases before Replay because L5 requires `DLLs/libcrypto-3.dll`. An isolated copy with its own `libcrypto-3-x64.dll` copied under that expected name passed. No edits to that runtime installation, engine, hashes or fixtures. No other local OS was available. These results concern the original Saved paths, independent of this unconnected candidate.

## Reproduce

From the repository root with backend dev dependencies installed, use the following PowerShell commands. For Linux set `PYTHONPATH=src:.:build/rng-v3` and export `TEST_RNG_V3_NATIVE=1` for the native tests. Build separately per ABI. The default builder expects MSVC on Windows or C++17 on Linux. For a local Zig installation put Zig on a trusted PATH and append `--zig` to the build command.

```powershell
$env:PYTHONPATH = "src;.;build/rng-v3"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py
python tools/rng_v3/build.py
$env:TEST_RNG_V3_NATIVE = "1"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng.py tests/core/test_rng_derive_parity.py
python -m tools.rng_v3.probe_math
python -m tools.rng_v3.benchmark --native --reference
```

## Initial Windows x64 results at `75d176c73`

[Raw paired measurements](GEN2_PORTABLE_MATCH_RNG_V3_20261225.json) on an Intel Core i7-9750H, CPython 3.12.10, Zig 0.13.0 C++17 with `-O3 -fno-fast-math -ffp-contract=off`. Each pair alternates legacy-first and candidate-first across six rounds after warmup. Both C++ variants use the same compilation of the existing header. No compiled artifacts or toolchain are shipped. Rates below use the median elapsed wall time and include Python call overhead.

| Operation | Python old | Python v3 | C++ old | C++ v3 |
| --- | ---: | ---: | ---: | ---: |
| Unit draws/s | 7,845,947 | 12,618,562 | 20,621,958 | 20,796,362 |
| Integers/s, inclusive −1…24 | 2,219,460 | 2,191,075 | 17,179,179 | 17,121,822 |
| Child seeds/s, segment and index | 637,519 | 498,417 | 677,436 | 633,795 |
| Child plus first draw/s | 118,503 | 121,919 | 359,758 | 352,852 |
| Seven-child segment batches/s | 16,222 | 19,446 | 119,065 | 117,648 |
| Matches/s | 8.712 | 9.594 | 10.936 | 11.958 |
| µs per rally including match overhead | 1,951 | 1,985 | 1,554 | 1,593 |

The typed seed call costs about 2.01 vs 1.57 µs in Python and 1.58 vs 1.48 µs in C++. Repeated draws do not hash. The benchmark uses six identical input cases per pass, five BO5 and one BO3, with snapshots, simulation and result dumps timed. Hashing the results is outside timing. Legacy yielded 353 rallies, v3 yielded 315. Complete six-result hashes agreed between Python and C++ within each version on every repetition. The higher matches/s reflects different trajectories. Time per rally calculated from median elapsed time rose 1.8% in Python and 2.5% in C++. The median of individual paired changes was +2.1% and +3.3%, respectively. Neither calculation removes differences in rally complexity. These short measurements cannot establish a general speedup or a regression of a particular size.

Without the extension, the candidate normally uses the checked CPython word primitive. A separate two-pair fallback check on the identical 68-rally case gave 7.44 matches/s accelerated and 0.61 matches/s with only Python integer operations. The latter is a correctness reference and an expensive fallback.

The candidate suite passed 28/28 without the extension and 41/41 with it on **each** of Windows x64 CPython 3.12.10, 3.12.16 and 3.13.6. Including the 13 existing core RNG tests gave 54/54 on 3.12.10 with the extension. The 3.13 build is experimental only. Production native target support stays unchanged. No Linux, ARM or MSVC result is claimed. [Fast CI for #2457](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822948071) passed separately from the explicit fixture tests.

## Remaining arithmetic and integration work

The [host probe](../../tools/rng_v3/probe_math.py) matched on Windows x64 CPython 3.12.10, 3.12.16 and 3.13.6 for logit, logistic, fractional stamina powers, W52/W61 hazard transforms and Box–Muller samples. With seed 2 and bounds −0.38, 0.38, separate rounding gives `0x1.62e773de3409ep-2`. One final rounding gives `0x1.62e773de3409dp-2`. Comparing against the first value with strict less-than flips the result. The test pins the separate result.

1. Keep the native creation/origin version gate and player streams with the coordinator. Apply [the frozen Saved suite](https://github.com/Jasmetk0/squash-tour-beta/blob/cec2b2b3cf9fe2481915d3ed1e2c9a9d220fad2d/docs/testing/GEN2_LEGACY_SAVED_RNG_20261225.md) unchanged before and after routing. Absent v3 must keep legacy child framing, recorded metadata and checkpoint sensitivity.
2. Agree on stable sporting IDs and explicit alternative seeds before activation. MatchEngine.simulate currently includes context.match_id and both player IDs. Prove these independent of storage and technical identities. Cover stepwise play, gameplans and any direct DeterministicRng constructors separately. Context injection exercises the full-match path only.
3. Before shipping any compiled path, integrate through the verified production loader with source/ABI checks, a known-answer gate and independent Python Replay. Never load the experimental module in the application. Test Windows/Linux, x64/ARM where supported, compiler flags, and serial/parallel histories with the same effective policy.
4. Compare the probe **and** decision thresholds. The match engine uses exp/log in scoring and control weights. Stamina uses powers 0.7 and 2.2. Turn Pro uses log1p/expm1 and self-perception uses log, sqrt, cos and exp. A last-bit difference can cross a threshold or change a saved float. Resolve any such differences under the versioned model before claiming whole-career parity. No numerical policy changes here.

## Readiness follow-up · HOLD

This is still an opt-in experiment. The optional [selector](../../src/beta_engine/experiment_gen2/match_rng_v3.py) has no application caller. Its only native entry is the existing verified `native_module()`. A disposable copy of that package can register `match_rng_v3(Seed)` and `MATCH_RNG_V3_API = 1` using [writer_test.cpp](../../tools/rng_v3/writer_test.cpp). The build record covers the combined binary and all copied C++ sources. The production writer, loader, installed package, version routing and #2457 fixtures are untouched. Do not copy the disposable binary into the application.

The loader checks the platform, writer and file identity first. The selector checks the v3 API, CPython minor and literal substream, batch, mixed-cursor, shuffle, integer, unit and unfused scaling answers. Missing, disabled, unsupported, failing or incompatible builds select `PortableRngV3`. Replay bypasses native selection. Select once per v3 batch, before any draw. Never switch streams mid-match. The existing switch and legacy factory remain independent. Before integration, register the reviewed code in the real writer build, include its sources in the production digest and keep the above checks. Admit only the coordinator's explicitly recorded v3 origin. Run the unchanged #2457 histories and compare complete independent Python Replay, Restore, Fork and continued simulation after routing.

### Identical-work comparison

The first run above compared different trajectories. The [new data](GEN2_PORTABLE_MATCH_RNG_V3_PAIRED_20261225.json) compare **v3 at 75d176c73 vs dfc316ca9** on the same host, CPython 3.12.10, compiler and O3 flags, same six cases in six alternating pairs. All four variants repeated the same 315 rallies and complete result SHA-256 `93532bb903dea2b806dc443b0ef74c915b48de5d9c71e6467a745d79c5359584`. The benchmark aborts on a different result. Timing includes the same snapshot, simulation and dump work.

| Median rate or duration | Python before → after | C++ before → after |
| --- | ---: | ---: |
| Units/s | 13,474,426 → 13,029,429 | 22,617,271 → 22,709,037 |
| Integers/s | 1,868,893 → 2,165,538 | 18,684,255 → 18,619,893 |
| Child seeds/s | 494,249 → 595,104 | 593,514 → 1,161,734 |
| Branch plus first draw/s | 114,229 → 113,555 | 352,381 → 355,242 |
| Seven-child batches/s | 19,253 → 19,832 | 115,783 → 116,634 |
| Matches/s | 9.777 → 9.797 | 11.291 → 12.045 |
| µs/rally including overhead | 1948.252 → 1944.213 | 1686.946 → 1581.422 |

The native typed seed conversion dominated the initial microprobe. It now constructs an integer directly from 16 big-endian bytes. Python packs signed coordinates and caches at most 256 UTF-8 frames of strings up to 64 characters. No seed, generator or draw is cached. Small Python ranges keep their inline rejection loop. Across the six pairs, median elapsed change for derive was −14.7% Python and −48.7% native. Every pair improved. Per rally the median paired changes were −2.3% and −3.5%, with individual pairs reaching +5% and +7%. Small operations were noisy, including a lower Python unit rate in an unchanged method. No claim that the earlier legacy difference is eliminated. Typed derive timings do not predict branch or batch speed.

A final CodeScene pass unified the Python word interface and split the hazard probe. A focused repeat of the Python integer operation against 75d176c73 (six alternating pairs, 150,000 calls each) gave 2,216,003 → 2,230,543 calls/s. The expanded suite and probe were repeated on all three interpreters. The paired table above retains its original run.

### Numerical findings

[Recorded Windows probe](GEN2_PORTABLE_MATCH_RNG_V3_EDGES_20261225.json) and [boundary calls](../../tools/rng_v3/decision_edges.py) use actual domain methods, one synthetic prospect, one development record and the first benchmark stamina profile. This is a single-process diagnostic with temporary substitutions, separate from a career replay. It injects rolls to exercise comparisons. No claim that a particular natural seeded draw occurred.

* At base probability 0.688, starting at control −2 with equal effort, roll 6775155159528317 / 2^53 gives −1 locally and −2 with reference log/exp. The two adjacent grid points agree. At neutral terminal control and input `0x1.99d8846600bafp-3`, rounding to eight decimals gives 0.20012001 vs 0.20012000. The latter is a synthetic rounding stress input.
* Half stamina against full changes the game probability from 0.56340679 to 0.51379865. Six of 2,050 sampled powers differ from the high-precision reference before rounding. For the half-full state two adjacent synthetic elapsed times starting at `0x1.bba3030fbfb59p-9` produce explosive recoveries 0.0001 and 0.0002. This brackets the four-place rounding boundary. No observed stamina mismatch between local runtimes.
* W52 Turn Pro with observation seed 55, age 17 and a home opportunity gives weekly chance `0x1.1f194885ab781p-6` locally and `0x1.1f194885ab780p-6` with reference log1p/exp/expm1. The latter is exactly on the 52-bit draw grid. Injecting that draw yields entry locally and no entry at reference equality. W61 agrees for this case. With seed 446, ordered addition vs exact reduction before rounding gives readiness 0.363739937137 vs 0.363739937138. This exposes sensitivity to float summation across Python implementations. Box–Muller still uses host log, sqrt and cos.
* W52/W61 development uses rational age and integer remainder. At age 27 the injected rolls 1097 and 1098 give attributes 101 and 100. One week later 1097 gives 100. Run the existing kernel equivalence suite too, since injected rolls bypass its fast hash branch.
* CPython 3.13.6 `math.fma` confirmed the single-rounding sentinel above. Strict O2 combined writer and O3 standalone builds both repeated the first match digest. These are different builds of the same compiler family.

[Reference transforms](../../tools/rng_v3/reference_math.py) use exact binary64 inputs and explicit 96-digit Decimal contexts with half-even rounding, then round each transcendental back to binary64. The power probe uses exp(exponent × ln(fill)) at that precision. The perception probe uses an exact rational sum. These are isolated numerical references for the v3 decision, with no change to calibration. Only match log/exp and weekly hazard transforms are substituted in `reference_log_exp`. Powers and summation are compared separately. Finite probes cannot guarantee correctly rounded libm or whole-engine portability. Before activation, specify versioned operation order, reduction, transform implementations and output rounding for all authoritative paths. Resolve differences against fixed vectors, including saved values even when decisions agree. Keep the slow reference outside rally loops.

### Independent reproduction

Use a fresh checkout per interpreter/target and the same backend dependencies. Supported native targets remain release CPython 3.11/3.12 on Windows x64 and Linux x64/aarch64. Use MSVC /O2 /fp:strict on Windows or put Zig on a trusted PATH and append `--zig` to both builds for the local variant. Repeat with GCC and Clang on Linux, also swapping O2 and O3. Keep fast math disabled, FMA contraction off and the default binary64 rounding environment. Record compiler, flags, CPU and interpreter. Never reuse build records across targets.

```powershell
$env:PYTHONPATH = "src;.;build/rng-v3"
$env:TEST_RNG_V3_NATIVE = "0"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng_v3_numerics.py
python tools/rng_v3/build.py --opt 3
python tools/rng_v3/build.py --loader --opt 2
$env:TEST_RNG_V3_NATIVE = "1"
$env:TEST_RNG_V3_LOADER = "1"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng_v3_loader.py tests/core/test_rng_v3_numerics.py tests/core/test_rng.py tests/core/test_rng_derive_parity.py tests/domain/test_calendar_sporting_week_kernel_equivalence.py
python -m tools.rng_v3.probe_math
```

```sh
export PYTHONPATH=src:.:build/rng-v3 CXX=g++
TEST_RNG_V3_NATIVE=0 python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng_v3_numerics.py
python tools/rng_v3/build.py --opt 3
python tools/rng_v3/build.py --loader --opt 2
export TEST_RNG_V3_NATIVE=1 TEST_RNG_V3_LOADER=1
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng_v3_loader.py tests/core/test_rng_v3_numerics.py tests/core/test_rng.py tests/core/test_rng_derive_parity.py tests/domain/test_calendar_sporting_week_kernel_equivalence.py
python -m tools.rng_v3.probe_math
```

For identical-work timing, create a separate detached checkout with `git worktree add --detach ../rng-before 75d176c738b79b8b608c3a0d027ffbd44d5320ce`. Build its standalone module with the same interpreter and compiler. Copy its `src/beta_engine/core/portable_rng_v3.py` and matching `build/rng-v3/_rng_v3*.pyd` or `.so` together into a trusted local `build/old` directory in the new checkout. Run `python -m tools.rng_v3.benchmark --native --baseline build/old`. Compare paired elapsed arrays, digests and rally counts. Compare probe fields across hosts excluding metadata and FMA availability. Treat changed decisions or literal vectors as blockers for integration. Preserve all earlier references.

Windows x64 local results on 3.12.10, 3.12.16 and 3.13.6 were 40 Python-only tests and 85 expanded tests each. The combined CPython 3.12 writer passed through the verified loader on both 3.12 interpreters, including a complete match against Python Replay. Altered record, changed source and disabled cases fell back before import. On 3.13 the standalone module ran and the production loader correctly stayed on Python. Probe outputs matched apart from interpreter and FMA availability. No local 3.11, MSVC, Linux or ARM run. The copied writer emitted an existing signed-comparison warning in canonical_models.hpp. No external release or binary distribution.
