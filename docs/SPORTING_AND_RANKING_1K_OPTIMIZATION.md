# Sporting Development & Official Ranking 1,000+ Player Optimization

**Branch:** `antigravity/claude/sporting-and-ranking-1k-perf`
**Base commit:** `fa4cd02dc5227768f75b3d12d3501a40ded30a68`
**Scope:** Exact replay-preserving optimization of `src/beta_engine/domain/players/sporting.py` and `src/beta_engine/domain/rankings/official.py`.

## Summary of Changes

### `src/beta_engine/domain/players/sporting.py`
- Precomputed `_ATTRIBUTE_ROLL_META` (`(name, is_physical_or_move, name.encode())`) at module load.
- Kept public `_roll(*parts, modulus)` byte-identical while replacing its generator with `map(str, parts)`.
- Hoisted policy parameters, timing shifts, and a shared week-level `hashlib.blake2b` prefix hasher outside the player loop in `weekly_player_development_update`.
- Replaced 59,280 per-week O(57) `player.attribute_value(attribute)` scans with aligned `zip(attrs, _ATTRIBUTE_ROLL_META)` iteration (with fallback to `attribute_value` on non-canonical/reordered records).
- Skipped BLAKE2b hashing whenever `threshold == 0` or both directions are `0`, and split guaranteed (`threshold >= 10000`) from rolled (`0 < threshold < 10000`) attribute loops without per-attribute helper tuples.
- Skipped `player.model_copy` when no attributes changed in development or when `(current_form, match_sharpness, long_term_fatigue)` are unchanged in recovery.
- Replaced O(P^2) `context.match_count(player_id)` calls in `between_week_state_update` with a single O(P) dict lookup.
- Added pre-sorted plain-dict fingerprint builders matching `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=True)` (falling back to `model_dump(mode="json")` for non-exact/extra-field models).

### `src/beta_engine/domain/rankings/official.py`
- Replaced the per-call JSON roundtrip (`OfficialRankingSnapshot.model_validate_json(previous.model_dump_json())` and `DisciplinaryZero.model_validate_json(...)`) with stateless strict Python structural/type/invariant validators that fall back to `model_validate_json(obj.model_dump_json())` on any failure, preserving exact Pydantic `ValidationError` rejection on tampered `model_copy`/`model_construct` inputs.
- Grouped `active_zeros` in O(Z) via a dict instead of O(P * Z) scanning.
- Replaced `model_dump(mode="json")` inside `input_fingerprint` and `OfficialRankingSnapshot.fingerprint` with pre-sorted plain-dict builders matching `ensure_ascii=True` and omitting `first_publication_week`/`closing_eligibility_ordinal` when `None` and `disciplinary_zeros` when empty.
- Passed the precomputed `all_exact` flag into `_compute_input_fingerprint` to avoid a second full scan of players and results.
- Constructed internally validated `OfficialRankingRow` and `OfficialRankingSnapshot` instances via `model_construct` (with fresh mutable `_fields_set` copies) only when all inputs passed exact validation; public `OfficialRankingSnapshot(...)` and `load_official_ranking_snapshot(...)` remain 100% strict.
- Decomposed `calculate_official_ranking` and validators into small single-purpose helpers.

## Reproducible Benchmark Results

Command (`PYTHONHASHSEED=0`, 3 repeats, median wall time, peak `tracemalloc` across repeats):

```bash
PYTHONHASHSEED=0 PYTHONPATH=src python3 tools/bench_sporting_ranking_scale.py --repeats 3
```

Workload:
- **Sporting:** 10 weeks x 1,040 `PlayerSportingRecord` players (ages 17-34, mixed Early/Standard/Late Bloomer, active/inactive match counts, form != norm; 5,421 attributes changed over 10 weeks).
- **Official Ranking (no zeros):** 5 chained weeks x 1,040 players (1,036 active rows) x 15,600 `OfficialRankingResult`s.
- **Official Ranking (with zeros):** Same plus 60 `DisciplinaryZero` records across active, future, and expiring windows.

| Workload | Metric | Baseline | Optimized | Speedup / Change |
| --- | --- | ---: | ---: | ---: |
| Sporting dev (10 w x 1,040) | Median wall time | 36.9441 s | 7.9720 s | **4.63x faster** |
| Sporting between-week (10 w x 1,040) | Median wall time | 0.6313 s | 0.2691 s | **2.35x faster** |
| Sporting total (10 w x 1,040) | Median wall time | 37.6896 s | 8.2412 s | **4.57x faster** |
| Sporting total | Peak tracemalloc | 53.20 MiB | 25.42 MiB | **-52.2%** |
| Official Ranking, no zeros (5 w x 1,040 x 15,600) | Median wall time | 22.2115 s | 13.1682 s | **1.69x faster** |
| Official Ranking, no zeros | Peak tracemalloc | 71.18 MiB | 25.97 MiB | **-63.5%** |
| Official Ranking, 60 zeros (5 w x 1,040 x 15,600) | Median wall time | 21.8675 s | 13.2430 s | **1.65x faster** |
| Official Ranking, 60 zeros | Peak tracemalloc | 70.93 MiB | 25.86 MiB | **-63.5%** |

### Component vs Whole-Week / Season Context
- All timings above include Python `tracemalloc` overhead (which amplifies allocation-heavy baselines and still reflects real allocation reductions).
- At **1,040 players**:
  - Sporting development + recovery drops from ~3.77 s/week to ~0.82 s/week (saving ~2.94 s/week, or ~180 s per 61-week FAX season / ~153 s per 52-week Earth season in isolated benchmark conditions).
  - Official Ranking drops from ~4.44 s/week to ~2.63 s/week (saving ~1.81 s/week, or ~110 s per 61-week FAX season / ~94 s per 52-week Earth season in isolated benchmark conditions).
- These are isolated pure-domain component measurements, not full-engine end-to-end persistence/simulation timings (which also include DB I/O, match simulation, lifecycle, and checkpointing).

## Determinism & Parity Evidence
- **SHA-256 parity:** 100% exact match between baseline and optimized runs across every week's `fingerprint` and `model_dump_json()` SHA-256 for all three benchmark suites (10 sporting weeks, 5 ranking weeks without zeros, 5 ranking weeks with 60 zeros).
- **ASCII escaping preserved:** `_fingerprint` and `_sorted_fingerprint` both use `ensure_ascii=True` matching `json.dumps(..., sort_keys=True, separators=(",", ":"))`. Verified with non-ASCII player, policy, edition, and zero identifiers in `tests/domain/test_sporting_ranking_perf_parity.py`.
- **Tamper rejection preserved:** `model_copy(update=...)` mutations on `previous` snapshots, rows, counted results, weeks, policies, and `disciplinary_zeros` continue to raise Pydantic `ValidationError`; scope/week mismatches continue to raise `ValueError("... preceding week ...")`.

## Remaining Caveats & Constraints
- The single test `test_retained_attribute_copy_hints_never_share_models_or_mutable_replacements` requires `sqlalchemy` (not installed in this local environment) and was deselected locally; all other 106 tests in the targeted domain suites pass.
- Remaining cost in `official.py` is dominated by C-level `json.dumps(..., ensure_ascii=True)` encoding of 15,600 results and Python structural validation across `previous` + `results`.
- `official.py` still passes a fresh mutable `set(_ROW_FIELDS_SET)` / `set(_SNAPSHOT_FIELDS_SET)` to `model_construct` because Pydantic's `model_copy(update=...)` mutates `__pydantic_fields_set__`.
- Shared-source legacy persistence tests requiring `sqlalchemy`/`httpx` were not run locally.
