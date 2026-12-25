# Portable match RNG candidate · 25 December 2026

**Draft / HOLD** on `buuk` `c0adda32e6f395b9d2a374657316fba438ca16db`. Companion to [#2453](https://github.com/Jasmetk0/squash-tour-beta/pull/2453). No engine dispatch, build hooks, changes to the production extension, Saved fields or default selection. The Python class is imported explicitly. The C++ file builds a separate test module outside the package. Only tests and measurements inject a factory into the existing match context.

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

From the repository root with backend dev dependencies installed, use the following PowerShell commands. For Linux set `PYTHONPATH=src:.:build/rng-v3` and export `TEST_RNG_V3_NATIVE=1` for the native tests. Build separately per ABI. The default builder expects MSVC on Windows or C++17 on Linux. For a local Zig installation append `--zig path/to/zig.exe` to the build command.

```powershell
$env:PYTHONPATH = "src;.;build/rng-v3"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py
python tools/rng_v3/build.py
$env:TEST_RNG_V3_NATIVE = "1"
python -m pytest -q -o addopts= tests/core/test_portable_rng_v3.py tests/core/test_rng.py tests/core/test_rng_derive_parity.py
python -m tools.rng_v3.probe_math
python -m tools.rng_v3.benchmark --native --reference
```

## Windows x64 results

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
