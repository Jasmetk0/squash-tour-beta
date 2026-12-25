# Gen II deterministic numerical kernels · Draft / HOLD

The [consolidated candidate](GEN2_RNG_V3_INTEGRATION.md) routes match RNG only. All numerical trials below remain isolated.

Follow-up to #2459 at `0eb417fb68955020809871795f86f61766811d93`. **Candidate only.** No production caller, Saved field, installed extension, RNG default or sports parameter changed. Arithmetic and stream routing are separate decisions. Keep the #2457 fixtures and all historical policies unchanged.

## Candidate contract

[Python source](../../src/beta_engine/core/numerics_v3.py) defines `sport-math.v3.candidate.1`. Its target is the existing finite binary64 Gen II calculation, including its rounding points. The existing [Decimal reference](../../tools/rng_v3/reference_math.py) remains independent of the kernel.

1. Preserve the domain expression order and the actual binary64 inputs, including 0.7, 2.2 and π. Require nearest/ties-even binary64, gradual underflow, no reassociation, extended temporaries, FMA contraction or fast math. No probability epsilon, quantization or calibration changes. Keep strict comparisons, ordered cumulative weights and the model's existing CPython decimal-place `round` operations. For example, terminal probabilities and stamina penalties round to 8 places, recovery to 4, perceived overall to 6 and readiness to 12.
2. Use signed integers scaled by S = 2^160. Encode x by flooring xS. Floor each fixed-point product after scaling down, including for negative products. Horner evaluates coefficients from highest degree down, starting at zero. Coefficients are floors of S times their rational values. Convert the final integer ratio to binary64 once. Python integer true division rounds to nearest, ties even. Preserve overflow errors. Bounded LRU tables store only numeric function results.
3. For log, normalize the positive dyadic ratio to [1,2), split at the lower multiple of 1/32 and use the exact numerator and denominator for the residual ratio. Compute log(n/d) from t = (n−d)/(n+d) via 2t times the 13-term series in t² with coefficients 1/(2i+1). The 32 log anchors and ln(2) use 56 terms. Add integer multiples of the fixed ln(2). For log1p add the denominator to the numerator before normalization.
4. For exp, choose the nearest cell of width ln(2)/32, ties toward +∞. Use Euclidean division of the cell by 32 to get exponent and table index. Subtract the floored cell offset and evaluate the degree-18 Taylor polynomial. Multiply by the corresponding degree-40 anchor and apply the power of two by shifting the numerator or denominator. For expm1 subtract one before binary64 conversion. For |x| < 2^-60 log1p and expm1 return x, including signed zero. For x ≤ −38 expm1 returns −1. The exp input guard is [−750,710], with binary64 overflow still possible. The hazard functions reject invalid domains.
5. For stamina use exp(e × log(fill)) entirely in fixed point until the final ratio. Accept fill in [0,1] and only the two existing exponents. Zero maps to zero. Use the same function in live calculations and stamina validation.
6. For Box–Muller use the existing hashed 52-bit inputs and binary64 arithmetic outside the elementary functions. For cosine reduce [0,2π] to the nearest quadrant with the fixed π literal in the source. Evaluate 20 signed sine or cosine terms in the squared residual, then restore sign. For the radius use floor integer square root of the Q160 radicand times S, then divide by S. The supported radicand interval [2^-53,80] covers the model grid.
7. Replace built-in sum in the selected match, perception and Turn Pro modules with exact dyadic accumulation, preserving integer counts and rounding once for floating totals. Explicit sequential updates, including annual hazard accumulation and per-state cumulative weights, remain in source order. No change to development's rational age or integer roll comparisons.

[Optional C++ acceleration](../../tools/rng_v3/math_fast.hpp) uses Clang signed 384-bit integers, the very same Python coefficient tables, arithmetic right shifts and guarded conversion with sticky bits. The approximate exponential cell must pass exact integer bounds. A hardware square root is accepted only when the Q160 floor root lies strictly between its rounding midpoints. Out-of-range fast calls return to the Python kernel. Integer accumulation admits up to 4096 terms, nonzero magnitudes 2^-100 to 2^20. The standalone trial explicitly requires a capable Clang build when acceleration is requested. Other compilers retain the portable Python path. No new dependency or compiled artifact is distributed.

## Acceptance and evidence

[Tests](../../tests/core/test_numerics_v3.py) pin literal decisions and digests. The [exercise](../../tools/rng_v3/math_trial.py) runs in a fresh process. To avoid production hooks it binds five infix powers in two temporary copies of the original match modules, checking each source location. Host and candidate run through the same call sites, including the stamina audit. Scoped module bindings select the operations. Normal caches are isolated by mode. Do not import this harness into a concurrent application.

* The 9,227 sample grid gave zero candidate differences from the 96-digit oracle on Windows. Local host disagreements were 1 log, 7 exp, 1 log1p, 674 expm1, 6 powers, 0 square roots and 34 cosines. The Clang path and Python were also compared at 513 exponential cell boundaries and both neighbours. These finite comparisons do not prove universal correct rounding.
* At p=0.688 the middle control draw now selects −2. The neutral terminal stress input now rounds to 0.20012000. The fixed W52 draw at observation seed 55 now equals the threshold and does not trigger Turn Pro. W61 and the two recovery neighbours retain their earlier reference values. The observation with seed 446 gives readiness 0.363739937138. See the [original inputs](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md#numerical-findings).
* Six real match simulations with the existing production input snapshots preserved **all 315 rally events**. The full MatchResult digest remains `93532bb903dea2b806dc443b0ef74c915b48de5d9c71e6467a745d79c5359584`. [Raw data](GEN2_SPORT_MATH_V3_20261225.json) also record the complete rally-log digest. The two-match regression pins both digests separately. Nothing is pruned or rounded for comparison.
* For 16 synthetic players per calendar, the opening operation selected p02–p15. In a separate all-amateur week-1 scenario the genuine keyed draw selected p08 for week 2 in both W52 and W61. Five W52 and six W61 weekly chances changed bits against host math. Observations, decisions and resulting lifecycle records agreed. The candidate matched the independent reference including chance bits. Injected boundary draws are separate from these operations.

### Cost

Windows x64, i7-9750H, CPython 3.12.10, Zig 0.13 Clang C++17 O3. Six alternating pairs after warmup per backend. Both timed arms use the same standalone v3 match RNG, inputs and seeds. Oracle comparisons use the independent Python RNG. Each timed match batch includes snapshots, full simulation and result dumps. Each player batch starts with a fresh normal cache, then exercises W52 and W61 with shared observation keys. Cache clearing and result comparisons are outside timing. Only chance bits may differ in timed player comparisons. The separate oracle check includes them.

| Arithmetic | Host → candidate median batch ms | Median paired change |
| --- | ---: | ---: |
| Six matches, Python | 517.05 → 604.51 | +15.96% |
| Six matches, accelerated | 507.49 → 507.58 | +1.24% |
| Players, Python | 23.45 → 49.95 | +107.97% |
| Players, accelerated | 22.76 → 29.06 | +23.71% |

The median of paired ratios differs from the ratio of medians. Accelerated match pairs ranged from −3.8% to +5.8%. An accelerated player pair reached +140%. These are short local trials. Replaying the captured call arguments outside the engine cost the following median wall times across five passes, including Python dispatch.

| Operation | Calls / distinct inputs | Python ms | Accelerated ms |
| --- | ---: | ---: | ---: |
| exp | 8415 / 4543 | 30.49 | 4.26 |
| stamina power | 4398 / 2467 | 26.42 | 3.68 |
| log | 2124 / 314 | 1.66 | 1.00 |
| reduction | 3661 / 1448 | 6.95 | 1.04 |

Keep the Python option for independent checks. Prefer testing the accelerated option before considering broad use. Neither timing justifies silently changing an existing career. Further player optimization and verification on independent machines remain open.

## Reproduce and integrate

From the repository root with backend dependencies installed, use a fresh checkout per ABI. On Windows set `$env:PYTHONPATH="src;.;build/rng-v3"`. On Linux x64/aarch64 use `export PYTHONPATH=src:.:build/rng-v3`. First run without any optional test flags.

```sh
python -m tools.rng_v3.compare_transforms
python -m pytest -q -o addopts= tests/core/test_numerics_v3.py
python -m tools.rng_v3.math_trial
```

For the accelerated experiment put a trusted Zig executable on PATH. The builder now accepts only a boolean `--zig`, fixed optimization flags and an allowlist of Unix compiler names. The original arbitrary executable argument flagged by SonarCloud has been removed. No rule exclusions. For a capable Linux Clang use `CXX=clang++` without `--zig`. Repeat with O2/O3.

```sh
python tools/rng_v3/build.py --zig --opt 3
python tools/rng_v3/build.py --zig --loader --opt 2
python -m tools.rng_v3.math_trial --benchmark --native
python -m tools.rng_v3.math_trial --benchmark --native --accelerate
```

Set `TEST_V3_MATH_FAST=1`, `TEST_RNG_V3_NATIVE=1` and `TEST_RNG_V3_LOADER=1` as environment variables and run the [previous expanded suite](GEN2_PORTABLE_MATCH_RNG_V3_20261225.md#independent-reproduction) with `tests/core/test_numerics_v3.py` appended. Omit the first flag on compilers without 384-bit integers. Local runs passed on CPython 3.12.10 and 3.12.16 with O3 and 3.13.6 with O2. Python 3.13 is an experimental standalone target. No local 3.11, MSVC, Linux or ARM result.

**Coordinator gate.** Keep this HOLD. Review the operation list, measure supported targets and pin a separate historical arithmetic choice before routing. Inject operations explicitly in live calculations, validators, worker startup and independent Replay. Never deploy the shadow-module harness. The combined loader rehearsal still covers only RNG. A future accelerated math build needs its own verified API and coefficient identity, known answers and fallback. Re-run #2457 unchanged and exercise stepwise play, gameplans and authenticated histories before activation. This trial covers selected modules and finite synthetic snapshots. Other model reductions, native toolchains and whole-career portability remain open.
