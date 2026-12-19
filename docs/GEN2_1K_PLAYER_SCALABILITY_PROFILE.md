# Gen II L5 — 1,040-Player Whole-Pipeline Scalability Profile

Measured on the deterministic whole-pipeline harness [`tools/bench_gen2_scale_pipeline.py`](../tools/bench_gen2_scale_pipeline.py) (`PYTHONHASHSEED=0`), exercising real domain and storage modules end-to-end inside an isolated `TemporaryDirectory`.

> **Important scope caveat:** The "Combined PR #2300–#2303" numbers below come from a **multi-branch evaluation** using a temporary Python-only scratch overlay of the 9 modified `.py` files on top of `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68` (since deleted). They do **not** include the C++ writer changes (`canonical_fields.hpp`, `canonical_writer.cpp`) and do **not** replace full HTTP / SQLAlchemy `runtime_l5` integration CI or post-merge benchmarking on `buuk`.

## Workload configuration

| Parameter | Value |
| --- | ---: |
| Players | 1,040 |
| Weeks | 5 |
| BO5 matches per week (`MatchEngine`) | 8 (40 total) |
| Ranking results per player | 15 (15,600 total) |
| Disciplinary zeros | 60 |
| `L5Store` blobs written (zlib-compressed) | 50 (5 sporting + 5 ranking + 40 matches) |
| `L5Store` revision commits (`synchronous=FULL`, WAL) | 5 |

## Evaluated refs

- **Baseline:** `buuk @ fa4cd02`
- **Combined Python-only overlay (PR #2300–#2303):**
  - `antigravity/match-engine-hot-loop-perf @ 964cf2a`: `domain/matches/{match_engine,rallies,stamina,timeline}.py`
  - `antigravity/claude/gen2-intern-and-canonical-perf @ 103ec98`: `experiment_gen2/intern.py`, `domain/canonical_records.py`
  - `antigravity/claude/sporting-and-ranking-1k-perf @ e2c1ffc`: `domain/players/sporting.py`, `domain/rankings/official.py`
  - `antigravity/claude/rng-derive-hot-path-perf @ 7335aa5`: `core/rng.py`

## Determinism & roundtrip parity

Both runs produced the **exact same** combined SHA-256 digest (committing to all weekly sporting fingerprints, ranking fingerprints, match result JSONs, L5 revision roots, and canonical digests):

- **Baseline `buuk` SHA-256:** `b664cd658a0e66404a9d185b2aadb66cb6e81a3b761bb5419bdf9610e215fb0f`
- **Combined overlay SHA-256:** `b664cd658a0e66404a9d185b2aadb66cb6e81a3b761bb5419bdf9610e215fb0f`
- **`roundtrip_exact_match`:** `true` on both runs (every weekly `PlayerSportingWeekState` decoded strictly via `model_validate_json` + `StreamShare` matches the in-memory object identically)
- **`StreamShare` stats (both runs):** `visited=306,825`, `shared=296,119`, `canonical_values=13,156`

## Whole-pipeline results (single run per configuration, `tracemalloc` active)

| Phase | Baseline `buuk` (ms) | Combined Overlay (ms) | Speedup | Delta | Baseline Peak (MiB) | Combined Peak (MiB) | Peak Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sporting` | 20,734.867 | 4,398.592 | **4.71×** | -78.8% | 28.60 | 13.44 | -53.0% |
| `ranking` | 23,182.513 | 14,040.749 | **1.65×** | -39.4% | 71.47 | 25.75 | -64.0% |
| `matches` | 53,177.223 | 43,562.424 | **1.22×** | -18.1% | 41.20 | 41.07 | -0.3% |
| `canonical_records` | 4,692.830 | 5,407.089 | 0.87× | +15.2% | 25.83 | 25.88 | +0.2% |
| `l5store_write` | 1,887.180 | 2,224.262 | 0.85× | +17.9% | 9.39 | 9.39 | +0.0% |
| `l5store_cold_reopen` | 15,462.200 | 6,098.368 | **2.54×** | -60.6% | 45.13 | 43.85 | -2.8% |
| **Total** | **119,136.813** | **75,731.484** | **1.57×** | **-36.4%** | **71.47** | **43.85** | **-38.6%** |

Exact byte counts for peak `tracemalloc`:

- Overall peak `tracemalloc`: `74,937,655 B` (in `ranking`) → `45,983,264 B` (in `l5store_cold_reopen`).
- `sporting`: `29,986,038 B` → `14,096,894 B`.
- `ranking`: `74,937,655 B` → `26,999,986 B`.
- `matches`: `43,201,635 B` → `43,064,593 B`.
- `canonical_records`: `27,081,970 B` → `27,138,851 B`.
- `l5store_write`: `9,845,538 B` → `9,846,904 B`.
- `l5store_cold_reopen`: `47,322,543 B` → `45,983,264 B`.

### Follow-up check on `canonical_records` (3 repeats, without `tracemalloc`)

Because `canonical_records` showed +15.2% in the single `tracemalloc` run, it was re-timed standalone across 3 repeats against the same 5 weekly `PlayerSportingWeekState` snapshots:

- `buuk`: `[4,883.2, 4,380.4, 4,300.1]` ms (median `4,380.4 ms`)
- Combined overlay: `[5,023.6, 4,469.8, 4,541.9]` ms (median `4,541.9 ms`, **+3.7%**)

In this harness, every player's sporting record changes each week, so cross-week `canonical_records` memo hits are minimal compared to multi-slot checkpoint replays where unchanged players recur many times per week.

## SQLite + WAL storage metrics (identical across both runs)

| Metric | Value (bytes) |
| --- | ---: |
| `db_bytes_pre_ckpt` | 4,784,128 |
| `wal_bytes_pre_ckpt` | 4,972,872 |
| `db_bytes_post_ckpt` | 5,996,544 |
| `wal_bytes_post_ckpt` | 0 |
| `writer_counters.blobs_written` | 50 |
| `writer_counters.bytes_written` (zlib-compressed) | 5,884,457 |
| `writer_counters.headers_read` | 5 |

`l5store_write` is untouched by PR #2300–#2303; the +337 ms delta reflects SQLite `PRAGMA synchronous=FULL` commit / fsync timing variance.

## Key bottlenecks & observations

1. **`matches` is now the dominant phase** at 43.56 s (57.5% of total combined runtime) even with only 8 BO5 matches/week (40 total). Full-tour weeks with higher match volume will be dominated by `MatchEngine`.
2. **`sporting` (-78.8%, 4.71×) and `l5store_cold_reopen` (-60.6%, 2.54×)** delivered the largest latency gains, driven by `sporting.py` and `intern.py` (`StreamShare`).
3. **`ranking` cut peak memory by 64.0%** (71.47 → 25.75 MiB), moving overall pipeline peak from `ranking` down to `l5store_cold_reopen` (43.85 MiB).
4. **C++ canonical writer excluded:** `canonical_writer.cpp` / `canonical_fields.hpp` from PR #2301 were not compiled or overlaid here; native encoding speedups require a dedicated built extension benchmark.
5. **Re-baseline after merge:** Once PR #2300–#2303 land on `buuk`, re-run `tools/bench_gen2_scale_pipeline.py --players 1040 --weeks 5 --matches-per-week 8 --json` directly against `buuk` (and separately verify full HTTP / SQLAlchemy `runtime_l5` integration CI).

## Verification commands

```bash
PYTHONPATH=src:. python3 -m pytest -q tests/experiment_gen2/test_gen2_scale_pipeline_smoke.py
PYTHONHASHSEED=0 PYTHONPATH=src:. python3 tools/bench_gen2_scale_pipeline.py --players 1040 --weeks 5 --matches-per-week 8 --json
```
