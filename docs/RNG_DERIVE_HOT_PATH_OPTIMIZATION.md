# DeterministicRng `derive` Hot-Path Optimization

Base commit: `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`  
Branch: `antigravity/claude/rng-derive-hot-path-perf`  
Scope: `src/beta_engine/core/rng.py` only (plus `tools/bench_rng_hot_path.py`, `tests/core/test_rng_derive_parity.py`, and this report). No changes to `derive_child_seed`, seed derivation material, RNG draw sequences, `domain/matches/`, or sporting rules.

## SHA-256 Determinism Proof

- **RNG micro-benchmark (`tools/bench_rng_hot_path.py`):** 250,000 `derive()` calls (mix of 0, 1, 2, 3, and 4 parts modeled after MatchEngine call patterns) + 50,000 `branch()` calls, using no `random` module.
  - `derive_sha256` (before & after): `c3ecbe668ee48a9a501ad6aef18dea15ee4b8e0e80999b1c97b4de13ae5eeeb0`
  - `branch_sha256` (before & after): `b969ac22721c74771d22cf196b137ca25eeee681b36ca50921c98cdad2772190`
  - Combined `sha256` (before & after): `fb0080f4497648ef7a3dd0f3cf8c67a8c26791cea6734f5a60a9eb3331c26f9c`
- **64-match BO5 MatchEngine corpus (3,961 rallies, `PYTHONHASHSEED=0`):**
  - Evaluated via read-only scratch copy of `tools/bench_match_engine.py` from `antigravity/match-engine-hot-loop-perf` (PR #2300; never committed to this branch).
  - Baseline, this branch alone, and combined read-only overlay with PR #2300 `domain/matches/` all produced the exact same digest: `cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9`.

## Component Benchmark (`tools/bench_rng_hot_path.py`, 3 repeats, `PYTHONHASHSEED=0`)

| Metric | Baseline (median) | Optimized (median) | Change |
|---|---:|---:|---:|
| `derive` (250k calls) wall (s) | 0.934837 | 0.555432 | **-40.6% (1.68x)** |
| `derive` throughput (calls/s) | 267,426.2 | 450,099.8 | **+68.3%** |
| `branch` (50k calls) wall (s) | 0.249406 | 0.179423 | **-28.1% (1.39x)** |
| `branch` throughput (calls/s) | 200,476.4 | 278,671.3 | **+39.0%** |
| Total (300k calls) wall (s) | 1.204850 | 0.745133 | **-38.2% (1.62x)** |

Raw repeat times (s):
- Baseline `derive`: `[1.010986, 0.874932, 0.934837]`; `branch`: `[0.249406, 0.238944, 0.270013]`.
- Final `derive`: `[0.555432, 0.550997, 0.565710]`; `branch`: `[0.197747, 0.176511, 0.179423]`.
- Post-ruff-cleanup re-run (`.encode()` + sorted `__slots__`): `derive` `[0.618916, 0.611155, 0.613512]` s (median `0.613512` s, **1.52x**), `branch` `[0.195363, 0.194571, 0.203131]` s (median `0.195363` s, **1.28x**), identical SHA-256 `fb0080f4497648ef7a3dd0f3cf8c67a8c26791cea6734f5a60a9eb3331c26f9c`.

## Whole MatchEngine Benchmark (64 BO5 Matches, 3,961 Rallies, `PYTHONHASHSEED=0`)

Initial standalone baseline (3 repeats): `[16.354, 16.075, 16.746]` s (median `16.354` s).

Final alternating 3-pair A/B/C comparison (to control for VM CPU jitter):

| Variant | Pair 1 (s) | Pair 2 (s) | Pair 3 (s) | Median (s) | vs `base` |
|---|---:|---:|---:|---:|---:|
| `base` (`buuk @ fa4cd02`) | 16.480 | 17.543 | 16.667 | **16.667** | — |
| `opt` (this branch alone) | 16.100 | 15.971 | 16.527 | **16.100** | **-0.567 s (-3.4%, 1.035x)** |
| `comb` (this branch + PR #2300 `domain/matches/`) | 12.294 | 12.618 | 12.689 | **12.618** | **-4.049 s (-24.3%, 1.32x)** |

All 9 alternating runs matched SHA-256 `cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9`.

### Caveat on Whole-Engine Gain & `cProfile` Overhead

In the 64-match MatchEngine workload, `derive` is called 246,382 times during `run_benchmark(cases)` (246,830 including 448 setup calls in `build_cases(64)`) across 47,369 distinct `(seed, scope)` pairs:
- Arity distribution: `0` parts: **0**, `1` part: **167,764**, `2` parts: **79,002**, `3` parts: **64**.
- Reuse distribution: 770 single-use calls (0.3%) vs **246,060 reused calls (99.7%)**; max reuse per `(seed, scope)` is 194.
- Because `derive` is a smaller fraction of whole-engine wall time (~0.9 s unprofiled on `buuk`), the **1.68x** component speedup translates honestly to **~0.57 s (-3.4%)** on the uncontended 64-match MatchEngine benchmark (every alternating pair improved).
- Note on `cProfile`: CPython's profiler adds per-call tracing overhead to the extra `copy`/`update` C-method calls (and to an earlier helper-function design), so unprofiled alternating wall-time measurements are the authoritative metric. In the final run, `_build_pipe_hasher` ran only 47,241 times (down from 246,382 helper calls in the first draft), and `digest()` / `from_bytes()` stayed at 246,382 calls (no eager zero-part digests).
- In the combined read-only overlay with PR #2300 (`domain/matches/`), median wall time was `12.618 s` (note PR #2300's standalone doc reported `12.597 s` in its final batch and `12.003 s` uncontended, so VM jitter on this host is ~0.3–0.5 s for a 64-match run; no separate PR #2300-only run was performed in this exact A/B/C loop).

## Kept Optimization (`src/beta_engine/core/rng.py`)

1. Added `__slots__ = ("_generator", "_prefix_hashers", "_seed", "_seed_text")` to `DeterministicRng`.
2. Populated `_prefix_hashers` lazily (`None` until first `derive()` call) so draw-only leaf RNGs allocate no cache dict.
3. Keyed cached `blake2b(f"v1|{scope_value}|{text}|".encode(), digest_size=16)` pipe hashers by `scope.value` (`str`) rather than Enum identity, and cached rare 0-part `Seed` results lazily under `(scope_value,)` tuple keys (cannot collide with any `str` key).
4. Inlined the cache-hit lookup inside `derive()` so only cold misses call `_build_pipe_hasher()` (47,241 calls vs 246,382 in 64 matches), and avoided computing 0-part digests eagerly (0 calls in 64 matches).
5. Fast-pathed 0-, 1-, and 2-part derivations (`copy()` + `update()`), falling back to `"|".join(map(str, parts))` for 3+ parts; bound `_blake2b` and `_int_from_bytes` at module scope and used positional `"big"` in `int.from_bytes`.
6. Left `derive_child_seed`, constructor signature, properties, `branch()`, and `random.Random` draw sequences untouched.

## Rejected Variant Notes

- **Shared `_scope_prefix` helper called on every `derive` + eager `(zero_seed, pipe_hasher)` tuple:** First draft added 246,382 Python helper calls and 47,241 wasted zero-part `digest()` / `from_bytes()` / `Seed()` calls in 64 matches (`cProfile`: `derive` cumtime rose from 2.335 s to 2.651 s, and initial `opt` median trailed noise). Replaced with inlined cache lookup and lazy zero-part caching.
- **Cached `bytes` / `str` prefix + fresh `blake2b(...)` per call:** Measured `0.724 s` / `0.745 s` vs `0.555 s` for `pipe.copy()` + `update()` on the 250k `derive` micro-benchmark.

## Verification

- `tests/core/test_rng.py`, `tests/core/test_rng_derive_parity.py` (`pr_critical`), `tests/domain/test_match_engine.py`, `tests/domain/test_match_engine_performance_equivalence.py`.
- `/opt/pipx/bin/ruff check` and `python3 -m py_compile` on all touched/added files.
