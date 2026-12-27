# Gen II performance on Windows · 27 December 2026

**Local candidate · HOLD.** Based on #2472 at
`640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0` (A), above `buuk`
`c0adda32e` (#2421). No merge or remote checks of this branch.
No new assets, external code, dependencies or release clearance.

## What was measured

The [earlier measurements](GEN2_NATIVE_RNG_PERF_20261226.md) ruled out
an ASCII-only second-pass comparison and a flat model table. The
[morning run](GEN2_MORNING_VALIDATION_20261227.md) found mixed timings
for shorter history prefetch. Read-ahead, workers and the bounded segment
cache stay as they were. The [research in #2463](https://github.com/Jasmetk0/squash-tour-beta/pull/2463)
informed the slot-local index, bounded batches and buffer trials.
The existing writer already grows geometrically and caches decimal texts.
Deflate already splits large inputs. No new archive format or parallel
publisher was needed. All players still receive complete match logs.

A fresh cProfile on A covered the 11 commands and Saves of the historical
W05 below. Seven slot applications took 24.13 s inclusive, of which
21.15 s was match calculation. Set simulation took 16.15 s, including
6.53 s of hidden control rallies. Self times included 3.86 s for 145,884
native model encodings, 2.63 s for Pydantic validation, 1.89 s for SHA-256,
1.49 s for 2,047,684 calls to round and 0.80 s for native compaction.
The writer recorded 941,247,111 bytes across the benchmark. This is
serialization traffic. Times overlap. The journal took
0.021 s and Save 1.11 s in L5 timers. The largest observed working set
jumped from 516 MiB before checkpoint encoding to 704 MiB during the
independent ledger pass. Changes to transaction durability, archive
authentication or sporting validation were unwarranted.

## Candidate B

* The active match arithmetic scope admits a compiled shortcut for
  CPython decimal rounding at 3, 4 and 8 places. It is selected with
  the existing C++ mode. If an exact binary64 product could be on either
  side of a decimal halfway point, the rounded product must equal that
  representable halfway point. Those cases go to CPython. Integers,
  unsupported precisions and non-finite or out-of-range values also
  fall back. The final division preserves signed zero. Verification
  checks the float representations. Replay uses Python rounding.
* The observer for a fresh serial slot takes only the first result for
  each scheduled ID. It compacts in batches of eight, retaining the actual
  roots only until acceptance or rejection. The final pass skips value
  compaction only for those same objects. Short tails, substituted
  objects, partial slots, worker results and cold decode keep their
  existing handling. No result or digest is reused for a different match.
* Native ASCII slot bytes remain immutable from each serialization
  through checkpoint hashing, ledger comparison, staging and compression.
  The two serializations still run independently and compare full content
  before the journal. Non-ASCII takes the strict UTF-8 decode path.
  Readers of staged content still receive strings. The physical SQLite
  writer, zlib parameters, hashes and transaction boundaries are unchanged.

## Paired results

Windows x64, i7-9750H, 16 GiB, CPython 3.12.10, Pydantic 2.12.5,
Zig 0.13 C++17 with `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off`.
Fresh processes and copies of each closed SQLite file and its metadata,
fast profile, one reader, one slot worker, match workers and archive
readers disabled, PYTHONHASHSEED=0. Each leg starts at rev-000104 and
ends at rev-000115 (S1 W06 open). Seed 2030001, W61, offset 37, 1,040
players. Use `tools.bench_fax_v03_full_season.run_benchmark` with
target ordinal 66, verify_reopen_restore=False. Historical input has
planned_seasons=4 and absent weekly_rng. V3 uses planned_seasons=1,
sport_rng_v3=True, open_next_season=True. Never compare between contracts.

Wall and CPU include open, commands, Save, result fingerprints and summary.
They exclude imports and input copies. Working set is process peak in MiB.
Open and Save are L5 timers, slots include their per-command Save. Windows
process I/O includes unrelated interpreter traffic. OS caches were warm.

| Input | Leg | Wall s | CPU s | MiB | Slots s | Open s | Save s | Read B | Write B |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 | A | 27.954 | 29.797 | 702.75 | 19.156 | 2.668 | 1.068 | 36800304 | 42224069 |
| v1 | B | 27.260 | 29.250 | 676.69 | 18.023 | 2.726 | 1.065 | 36981530 | 42454517 |
| v1 | B | 25.036 | 27.188 | 676.78 | 16.690 | 2.442 | 1.022 | 36804458 | 42224072 |
| v1 | A | 26.114 | 27.953 | 706.25 | 17.557 | 2.742 | 1.017 | 36800304 | 42224072 |
| v3 | A | 25.402 | 27.312 | 670.71 | 17.965 | 2.421 | 0.985 | 42417386 | 41835625 |
| v3 | B | 23.972 | 25.703 | 659.14 | 16.848 | 2.372 | 0.931 | 42423539 | 41835625 |
| v3 | B | 24.561 | 26.359 | 659.38 | 17.071 | 2.374 | 0.955 | 42423539 | 41835624 |
| v3 | A | 25.174 | 27.406 | 672.44 | 17.838 | 2.511 | 1.025 | 42417386 | 41835625 |

Both orders improved. Mean wall fell 3.28% / 4.04%, CPU 2.27% / 4.85%,
slot time 5.45% / 5.26% and peak working set 27.77 / 12.32 MiB (v1 / v3).
Save timing was mixed. No disk reduction. The legacy legs include a
change in host speed between pairs. These are bounded observations on a
shared machine, with no extrapolation to a whole season or worker pool.

## Attribution and rejected trials

* The first rounding-only prototype reduced mean W05 slot time from
  19.18 to 18.63 s in ABBA. The final fast path avoids the extra
  verification wrapper outside verify mode.
* Allocating large native output directly as resizable CPython bytes
  gave 709 vs 704 MiB in the first pair. Dropped.
* Immediate per-result compaction saved 37–38 MiB but worsened both
  slot timings. Unfiltered batches also processed historical results
  and took 19.92 / 19.42 s vs 19.12 / 19.22 s. Both dropped.
* With the schedule filter and rounding, before byte staging, mean slot
  time was 18.38 vs 19.19 s and peak 676.78 vs 703.21 MiB. Do not add
  percentage gains from different comparisons.
* For byte staging alone, decode the same saved 80-match slot from
  rev-000106 (65,507,862 ASCII bytes). Compare forced text T with
  native bytes B in TBBTTBBT order using the same writer and event.
  Run both encodings, checkpoint update, independent ledger check,
  staging and L5 SQLite flush at level 1, check stored bytes and roll
  back each transaction. Mean wall fell from 1.237 to 1.198 s, CPU
  from 1.664 to 1.602 s. Three of four wall pairs improved while the
  last worsened by 0.011 s. This measurement isolates one component of Save.

## Identity and recovery

SHA-256 of input SQLite, command trace and Saved head follow. The trace
is compact UTF-8 JSON of ordered [revision ID, action, root, canonical
result hash] rows. Each pair checked all results, sporting counts, Saved
state digest, integrity data and all rows of l5_meta, l5_blobs,
l5_revisions, l5_branches, l5_drafts and l5_index. Compressed bytes
matched. Each newly played match had a unique ID and nonempty rally,
timeline and stamina logs under authenticated slot and checkpoint hashes.

| Evidence | Historical v1 | Opt-in v3 |
|---|---|---|
| Input | `72d44cfb6954355c9b37e91ae859bc992064f2bd82fde270789741cf58779526` | `b5646031ccfbf7f8daae3395ef0867cf52fa38290993663fc07a07a5ead2a1b8` |
| Trace | `f4fe1713f93a4c37fa1c6a8807b1c84ae449225b1d31c6815f19fa7f1dedbd31` | `934d7061edfef4e40647786242f51917b9bef3b6a19acb86345bd4a7a4735509` |
| Root | `df26f1cef26c4bb58d6d8ce9b5dde8187bf5dad4e8e4870e826ab7ea7a0dc4d6` | `4638888051d627283c79c8c3ed3f53b97e9673c413c52855428a39ecdd957fea` |
| DB bytes / blobs | 152182784 / 1711 | 149426176 / 1483 |
| New matches / rallies | 182 / 9726 | 182 / 9781 |
| New timeline / stamina | 19270 / 19270 | 19380 / 19380 |

Two further v3 copies tested correctness with concurrent local work.
Cold reopen of the W06 result took 11.50 s, checkpoint audit 3.14 s,
backup 0.62 s and Restore to rev-000104 on that backup 6.51 s.
Independent prefix inspection (`tools.rng_v3.accept_fax` with
`--prefix --rollover --logs`) authenticated 87 checkpoint events and
all 458 matches, 23,574 rallies and 46,690 timeline and stamina entries
each. Replay from the root with no anchor reproduced 115 steps to
rev-000115 in 163.94 s. The inspected file remained byte-identical.
These recovery timings only provide context for the correctness checks.

A separate deterministic sample of 750,000 signed boundary, neighbour,
small-exponent and uniform inputs at the three precisions produced
585,688 native answers equal to Python by float.hex and 164,312
fallbacks. No RNG selection, seed, calibration, arithmetic version,
match rules or quality controls changed. The default remains
logical-week.v2. Complete W61 Finals and rollover are still outstanding.

## Local verification

* 176 focused tests passed with the standalone Clang numerical module
  and the v3 native fixture enabled. They include precision boundaries,
  Python fallback, full match output, resumed fixtures, compaction,
  journal rejection, rollback, mutation and mixed slot encodings.
* 22 more tests passed with native v3 integration enabled, including
  frozen v1 and v2 Saved witnesses, short W52 and W61 fixture careers,
  Fork, Restore, Replay, corrupt inputs, real draft recovery, opposite
  match order and week encoding contracts. These are short fixtures.
* Native build identity, Ruff E9/F/B023 on touched Python files and
  git diff whitespace checks passed. These local runs do not establish
  Linux, MSVC, large worker pool or full reference season performance.
