# MatchEngine Deterministic Hot-Loop Optimization (Issues #1911 / #1917)

Base commit: `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`  
Branch: `antigravity/match-engine-hot-loop-perf`  
Scope: `src/beta_engine/domain/matches/` only (plus reproducible benchmark, regression test, and this report). No changes to `src/beta_engine/core/rng.py`, probability formulas, RNG call order, float operation order, or sporting rules.

## SHA-256 Determinism Proof

Benchmark workload: `tools/bench_match_engine.py` — 64 deterministic BO5 matches (3,961 rallies) generated via `hashlib.sha256` / formula profiles (no `random`), covering varied styles, archetypes, modifiers, stamina profiles, gameplan strategies/horizons, and seeds. Every `MatchResult.model_dump_json()` payload is length-prefixed and hashed into a single SHA-256 digest.

- **Baseline 64-match SHA-256:** `cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9`
- **Optimized 64-match SHA-256:** `cf2420584b5d7b9f8ebb03134e30e508e49e0a6cffa19518e2176e1523620ad9`
- **Fast 8-match regression SHA-256 (`tests/domain/test_match_engine_hot_loop_determinism.py`):** `1cfd5e5c343d5e23e865bf602fece85f8707ed4f3d89a8ec5c9158c2517e96fd`
- All existing golden fingerprints in `tests/domain/test_match_engine_performance_equivalence.py` remain unchanged and pass.

## Before vs After Benchmark (64 BO5 Matches, 3,961 Rallies)

All runs executed with `PYTHONHASHSEED=0` via `tools/bench_match_engine.py`.

| Metric | Baseline (3 repeats) | Final (3 repeats) | Improvement |
|---|---:|---:|---:|
| Repeat 1 wall (s) | 16.617 | 12.837 | -22.7% |
| Repeat 2 wall (s) | 17.679 | 12.431 | -29.7% |
| Repeat 3 wall (s) | 18.784 | 12.597 | -32.9% |
| **Median wall (s)** | **17.679** | **12.597** | **-28.7% (1.40x speedup)** |
| **Median matches/sec** | **3.620** | **5.080** | **+40.3%** |
| **Median rallies/sec** | **224.0** | **314.4** | **+40.4%** |
| Profiled wall (s, 1 run) | 25.370 | 19.845 | -21.8% |
| Profiled function calls | 16,623,948 | 13,051,935 | -3,572,013 (-21.5%) |

*(Note: Uncontended Step 3 repeats measured `[12.003, 12.042, 11.746]` s, median `12.003` s / `1.47x` speedup; the final 3-repeat batch started with a brief 2 s overlap from the 8-match digest check.)*

## Top cProfile Hotspots (64 BO5 Matches)

| Function | Baseline calls / time | Final calls / time | Change |
|---|---:|---:|---:|
| `json/encoder.py:iterencode` | 39,354 / 3.211 s tottime | 19,677 / 1.634 s tottime | **-50.0% calls, -49.1% tottime** |
| `SchemaSerializer.to_python` | 39,354 / 1.833 s cumtime | 19,677 / 0.925 s cumtime | **-50.0% calls, -49.5% cumtime** |
| `SchemaValidator.validate_python` | 273,994 / 7.360 s cumtime | 273,738 / 2.901 s cumtime | **-60.6% cumtime** |
| `pydantic/main.py:__init__` | 273,994 / 7.637 s cumtime | 273,738 / 3.248 s cumtime | **-57.5% cumtime** |
| `match_engine.py:_simulate_hidden_control_rally` | 3,961 / 8.452 s cumtime | 3,961 / 7.495 s cumtime | **-11.3% cumtime** |
| `enum.py:__get__` | 1,371,958 / 0.950 s cumtime | 988,328 / 0.645 s cumtime | **-28.0% calls, -32.1% cumtime** |
| `stamina.py:validate_transition` | 15,716 / 1.749 s cumtime | dropped out of top 15 | **eliminated from top 15** |
| `builtins.max` | 744,946 / 0.350 s tottime | dropped out of top 15 | **eliminated from top 15** |
| `_hashlib.openssl_sha256` | 39,355 / 0.387 s tottime | dropped out of top 15 | **halved (~19,677 calls)** |

Remaining top cost outside `src/beta_engine/domain/matches/`: `core/rng.py:derive` (246,382 calls, 2.294 s cumtime) and `Random.seed` (189,226 calls, 1.720 s cumtime), intentionally untouched by this slice.

## Kept Optimizations

1. **Single-pass validation and hashing for engine-constructed logs** (`rallies.py`, `timeline.py`, `stamina.py`, `match_engine.py`):
   - Root cause: On Pydantic 2.14.3, passing freshly validated/hashed `RallyEvent`, `MatchTimelineEvent`, and `StaminaTransition` tuples into `MatchRallyLog(...)`, `MatchTimelineLog(...)`, `MatchStaminaLog(...)`, and `MatchResult(...)` triggered full re-validation of every child event — defeating `content_hash.hash_check_deferred` and causing `model_dump(mode="json")`, `JSONEncoder`, and `sha256` to run **exactly 2x per event** (39,354 vs 19,677 hashes in 64 matches).
   - Fix: Added internal `_construct_from_engine` helpers on `MatchRallyLog` and `MatchTimelineLog`, used `model_construct` + explicit chain validation in `MatchStaminaLog.build`, and used `MatchResult.model_construct(...).validate_rally_log_result()` in `MatchEngine._build_result`.
   - Safety: Public `create(...)`, `cls(...)`, and `model_validate(...)` paths keep complete validation and tamper-rejection checks unchanged (verified by `test_constructed_logs_preserve_schema_and_reject_tampered_payloads` and `test_tampered_stored_events_are_still_rejected`).
2. **Hoisted lookup tables & branch-based hot helpers** (`match_engine.py`, `stamina.py`):
   - Hoisted `EFFORT_LEVEL_INDEX`, `STYLE_PACE`, `TERMINAL_ERROR_TRIGGERS`, and `_MATCH_LIMITS_RECOVERY_VERSIONS`.
   - Consolidated multiple passes over `segments`, `events`, and `pressure_samples` into single passes (`_simulate_hidden_control_rally`, `_rally_log_counts`, `_summarize_events`, `_complete_control_workloads`).
   - Replaced `max(lo, min(hi, x))` in `_clamp` with exact `-0.0`-preserving comparisons.
   - Replaced per-segment dict/list allocations in `_rally_phase_pace`, `_segment_shot_count`, `_segment_elapsed_seconds`, `_control_terminal_detail`, `_stamina_reserve`, and `_next_control_state`.
   - Computed `recovery_efficiency` (`match_fill ** 0.7`) once per player recovery transition instead of once per stamina dimension.
   - Fast-pathed aligned stamina bar validation in `StaminaTransition._validate_player_step` without list/set allocations (`_validate_participants`, `_bars_aligned`).
   - Branch-simplified `_control_pressure_factor` (also satisfies `ruff` `FURB136`).

## Rejected & Reverted Experiments

1. **`model_construct` on small leaf/inner rally models** (`PlayerControlSegmentWorkload`, `RallyEffortChange`, `RallyControlSegment`, `RallyControlTrace`, `PlayerRallyControlWorkload`, `PlayerStaminaWorkload`):
   - Micro-benchmark showed pure-Python `model_construct` is slower than Pydantic 2.14 Rust `validate_python` on small models (`PlayerControlSegmentWorkload`: 0.256 s vs 0.124 s for 50k instances; `RallyControlSegment`: 0.160 s vs 0.150 s for 20k instances). Reverted.
2. **`pydantic_core.to_json` fast path in `content_hash.py`**:
   - Found byte mismatch on `1e-05` (`0.00001` vs CPython `1e-05`), requiring float-range and recursive type/key checks.
   - Alternating 3-pair 64-match A/B test gave median `12.498 s` (fast path) vs `12.469 s` (original `_EVENT_HASH_ENCODER`) — no real gain. Reverted `content_hash.py` cleanly.

## Verification

- `tools/bench_match_engine.py --repeats 3` — exact SHA-256 parity across all runs.
- `pytest tests/domain/test_match_*.py tests/domain/test_rally_*.py -q` — executed after final edit.
- `ruff check` and `python3 -m py_compile` on all touched/created files — passed.
