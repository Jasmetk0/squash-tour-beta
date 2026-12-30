# Phase II Z results · retain stock

**LAB DONE / integration HOLD.** The C++17 writer made larger ranking calls
cheaper by encoding sorted current records directly into bounded ASCII byte
chunks. It still reads every supplied record. The rolling ledger could not
eliminate the history checks. No full-career improvement has been measured.

## What was measured

- Branch base `ecdf78ffa25f32352c27218dd91f1fd3f3369db0` (#2487).
  All engine executions used the separate I1 archive
  `836e2281ea38ac667b2d9be35febacff4c8d0d9d` (src tree
  `375ec9fb3f8a31972f5d35e0f2e275c0b72d616f`). Y2
  `43e940ba3d018c02669fb6ff0e34493ad9d63bcd` provided the read-only Cup
  driver, sporting oracle and exact frame comparator. The engine sources and
  normal test suite were unchanged. [Reproduction](README.md).
- Windows x64, i7-9750H, 6 cores / 12 threads, 15.85 GiB visible memory,
  Micron 2200 SSD, CPython 3.12.10, Pydantic 2.12.5. Zig 0.14.1 (Clang)
  compiled the optional lab module. [Build receipt](evidence/build.json).
  MSVC and a physical 8 GiB machine were **not run**. Free RAM fluctuated.
  The lab serialized builds and measurements. Other desktop load was not controlled.
- Gen II profile off, stock compiled canonical writer off, no match workers,
  fixed hash seed 0. Only the candidate function changes. The L5 projection,
  K-22 composition, authenticated lifecycle, Preview, Execute, Save and reopen
  paths still run. The Y wrapper compares full frames before any aggregate is accepted.
  The pure benchmarks start with resolved model inputs and finish at return
  of the complete validated snapshot. Loading the lab envelope, externally
  serializing the final snapshot, independent checks and engine wrappers
  are separate.

## Short generated careers on I1

| Clock and population | Comparisons with stock | Steps per pair | Matches / rallies per leg | Stock candidate share |
|---|---:|---:|---:|---:|
| W52, 8 | batch, ledger, C++ | 12 | 3 / 144 | 0.087% |
| W61, 8 | batch, ledger, C++ | 12 | 3 / 165 | 0.079% |
| W4, 8, including S2W1 | batch, ledger, C++ | 13 | 3 / 139 | 0.123% |
| W61, 1,040 | C++ | 12 | 3 / 123 | 0.540% |

[Small cases](evidence/cup.json) and [large case](evidence/large61.json)
give 10 successful comparisons and 123/123 matching frames. Each leg starts
with a new SQLite database. The shared case uses seed 802, logical-week.v2
and a fictional four-player Main. Each comparison includes full ordered
matches and rally logs, requests, receipts, publication rows, immediate
candidate and adoption proof bytes, checkpoints, revision roots, Save and
reopen. Earlier [instrumented stock samples](evidence/initial.json) are
separate. The first sandbox W52 attempt could not open the private SQLite
creation directory. The authorized desktop rerun succeeded.

The first three pairs of scenarios used an earlier build of the same
C++ source (binary SHA-256
`1b3aaa03f3694033d311a425453f9e3c662b61143f61faf91d73c4290903e0ef`).
Support for two adversarial inputs was tightened afterwards. The larger pair
and the isolated timing series used the rebuilt extension. The [native notes](NATIVE.md)
explain the staging fix. Tests cover both exceptional inputs separately.

**Impact.** The share column divides measured pure calculation time by
summed instrumented operation times, including creation and reopen. The
large stock leg spent 138.88 ms in eight calls over 25.716 s. The W4 publication
command alone used 56.80 ms of 2,814.15 ms for its two candidate calls.
The source step took 5.25 ms, previous ownership 8.22 ms, roster construction
17.53 ms, K-22 15.23 ms and receipts 0.23 ms. The bridge's inclusive 196.44 ms
overlaps other measurements and observation work. Do not sum nested timings.

For that command, f = 0.02018 and the isolated W4 cost ratio is
11.974 / 17.212. Holding other costs fixed, Amdahl gives
1 / (1 − f + f × ratio) ≈ 1.0062×, or **about 0.61% less elapsed time**.
Even removing all candidate work from this particular full short leg would
save at most 0.54%. The other leg took 17.508 s. The much larger observed
difference between those single runs cannot be attributed to this kernel.
No season-level share is available. The [separate FAX5 report](https://github.com/Jasmetk0/squash-tour-beta/issues/2493#issuecomment-8236989620)
used Ubuntu and the fast profile, with a final reporting failure. Its
times are excluded from all estimates here.

## Complete ranking calls

Values below are median **wall ms per call** over separate processes.
The last column is elapsed time saved against stock, with negative values
showing a regression. The C++ arm includes A's Python preparation, selection,
sorting, previous snapshot checks and model creation.

| Resolved input | Stock | A | Warm B | A + C++ | Saved |
|---|---:|---:|---:|---:|---:|
| [W52 W4, 8 players, 4 results](evidence/small.json) | 0.576 | 0.500 | 0.843 | 0.702 | −21.9% |
| [W61 W2, 916 players, no results](evidence/opening.json) | 12.071 | 10.684 | 11.071 | 7.276 | 39.7% |
| [W61 W4, 917 players, 4 results](evidence/published.json) | 17.212 | 14.423 | 25.059 | 11.974 | 30.4% |
| [Synthetic 1k × 10 seasons, 10,240 results](evidence/deep.json) | 178.218 | 180.222 | 258.723 | 74.250 | 58.3% |
| [Synthetic 1k × 100 seasons, 102,400 results](evidence/century.json) | 1,244.945 | — | — | 734.360 | 41.0% |

The first four series used AA, ABBA, BAAB with A here denoting the
original and B the native arm, then stock/batch/ledger/native and the
reverse order. That gives 8 stock, 6 native and 2 each Python control
processes per series. Calls per process were 80, 5, 4 and 2 respectively.
The final series used AA, ABBA, BAAB only, 6 stock and 4 native processes
with one timed call each. Each process warmed its arm, then checked every
timed result against I1 outside the timed interval. For the ledger, priming
from the actual preceding input is excluded each time. This favors the ledger.
The paired command traces separately exercise cold starts and repeated clocks.

The raw reports include per-process wall and CPU totals, loader timings,
input/output envelope sizes, input hash, full snapshot fingerprint, peak
working set and peak commit. On W61 W4, stock/native mean CPU per call was
18.07/11.72 ms, maximum WS 62.14/61.75 MiB and maximum commit 52.06/54.09 MiB.
On the 100-season synthetic series these were 1,557/664 ms, 428.66/428.73 MiB
and 422.64/422.17 MiB. The ranking arms have no descendants. OS high-water
marks include warm-up, reference and comparison overhead. They are distinct
from incremental allocations. Windows CPU ticks make short calls noisy.

The second stock process relative to the first varied by +15.7%, +12.6%,
−20.5%, +10.0% and −12.1% respectively. At 100 seasons the original
ranged from 1.020 to 2.694 s and native from 0.423 to 1.046 s.
Both orders favored the native arm at this depth, with a large load shift
between blocks. All samples are retained. The Python controls have particularly
low replication. There are too few independent samples for meaningful p95.
The large real cases clear the nominal 20% ranking target on this host,
but the small-case target remains unproven.

## Where the time goes

The [instrumented report](evidence/profile.json) is separate. Its cases 0–3
are W52 W4, W61 W2, W4 S2W1 and synthetic 10-season respectively.
`calls` entries are function, invocation count, self ns, inclusive ns and up
to three largest callees. Heap sites are file, line and surviving bytes.
The phase probes time components independently. They overlap, so their sums
are not a new end-to-end timing. The direct stock call graph and candidate
phase breakdown are separate observations.

At 10,240 synthetic results, 9,259 were expired, 960 active and 949 counted.
The strict input envelope was 4,095,619 bytes and the compact returned snapshot
420,298 bytes. The historical input proof alone was 3,675,171 bytes.
The three-sample phase medians give the following picture.

| Phase | ms |
|---|---:|
| Lab wire dump / revalidation | 28.59 / 233.84 |
| A preparation including previous validation | 48.74 |
| Previous validation / fingerprint alone | 18.35 / 9.32 |
| Duplicate check / result ownership | 2.24 / 1.46 |
| Ordinal projection / eligibility / grouping | 9.82 / 3.63 / 0.30 |
| Best N / tie profiles and global ordering | 0.40 / 3.97 |
| Row construction / snapshot validation | 6.36 / 6.06 |
| Canonical output serialization | 10.65 |
| Separate bridge source receipts on all supplied results | 182.78 |
| Historical sort / JSON-mode model dumps / ASCII encoding / SHA-256 | 3.54 / 41.98 / 41.42 / 7.79 |
| Complete Python proof / complete C++-assisted proof | 87.83 / 20.65 |
| Native arm marshal / C++ and bytes copy / return checks / hash | 2.35 / 9.93 / 0.017 / 8.06 |

The separate receipt probe deliberately feeds the entire synthetic history.
In the real W4 publication the bridge received four awards. Its receipt time
was only 0.23 ms. No bridge or K-22 behavior is replaced.

The 512-record native chunk probe produced 178,126 bytes per call. Across
500 invocations it used 250 ms process CPU and 253.26 ms wall time.
[Source and guards](NATIVE.md) retain Python integer arithmetic and Python
lexicographic order. The extension streams at most 512 records or 1 MiB per
chunk. Whole-model dictionaries and a single giant encoded buffer are avoided.
Extra traced peak heap for the 10-season call was 18.17 MiB stock, 17.54 A,
17.54 B and 5.51 native. On the tiny case it instead rose from 0.033 to
1.023 MiB. The one-time native loader median was 2.16 ms on W61 W4.
At that size one typical call saved 5.24 ms before loading. The small W52
case showed no amortization.

## Crossover and retention

A separate [synthetic sweep](evidence/sweep.json) used four awards, one
disciplinary zero and a populated previous snapshot at seven player counts.
Ten fresh processes ran AA, ABBA, BAAB with sizes traversed alternately
forward and backward in each arm. At 8 players medians were almost equal
(1.438/1.436 ms). At 32 they were 2.640/1.958 and at 512 they were
20.359/19.081. The ranges overlapped at every size and the relative gain
was non-monotone. The separate real tiny case regressed. A fixed production
threshold would be speculative.

For selection alone, the profile sweep kept eight players and varied awards.
With Best 15, full sort beat heap at maximum active group sizes 31 and
121 (0.198/0.230 and 0.589/0.673 ms). At 480, heap won (2.64/2.23 ms).
At 1,919 it lost again (15.02/16.10 ms). Best 50 favored heap at 1,919
(17.51/11.14 ms). At K ≥ group size Python's partial selection can itself
choose sort. These five-batch medians describe one distribution. The
experimental auto heuristic is not an acceptance rule.

[All 18 capacity cells](evidence/matrix.json) completed. Each is a separate
process for a 1k, 5k or 10k roster and 1, 5, 10, 25, 50 or 100 synthetic
seasons. Seed 2494 generates 1,024 awards per season, independent of roster
size. This is a fixed-volume stress fixture, with expirations, unranked
awards, abandoned status, retirements, a zero and a preceding snapshot.
The generator yields records in order. Only one cell's history and its
temporary calculation objects are needed in memory. All four outputs were
compared in that cell. Its sequential timings are diagnostic only. At the
largest cell the input envelope held 38,166,330 bytes, output 1,232,383
bytes, 102,400 results, 101,419 expired and 950 counted. Peak WS and commit
for the whole child were 463.39 and 454.21 MiB. No budget stops occurred.

B maintains active results and an expiry queue, but still verifies full
input prefixes and rechecks the index against current data. W4 rollover
on the small clock produced four advances, five previous-tip mismatches and
one cold start. A repeat of the same target is not an advance. A public
contract requiring the exact full sorted proof means at least linear reading
of its bytes without additional trust. [Algorithm costs](ALGORITHMS.md)
include copying, retention, validation and the separate K-22 limitation.

## Boundaries for Radim

For FAX the evidence supports an encoding improvement on a generated W61
roster and a low measured share in the first few commands. There is no paired
full reference season, 25-season endurance or Replay evidence here. For ATP
2000–2026 the lab exercised W52 clock semantics only. No historical edition,
policy, release clearance or package-level performance is inferred. True
W52/W61 season-end and multi-year career captures were unavailable within
the short-run scope. A real short W4 season transition and sparse synthetic
W52/W61 closing-to-opening pairs cover different questions. One hundred
synthetic seasons measure a full input handed to a pure function. In I1,
K-22 already distinguishes that historical archive from the live projection.
See [integration decision](INTEGRATION.md).

## Acceptance and negative evidence

- Focused laboratory suite on I1 with the rebuilt module available, **89 passed,
  0 failed, 0 skipped**. Ruff passed for the laboratory. No full regression gate.
- [Differential report](evidence/differential.json), 59 pinned cases, 1,024 seeded
  calls and 42 ordered steps in each of batch, heap, ledger and native.
  Each matched 949 complete snapshots and 176 ordered rejections. That is
  4,500 comparisons, with fallback allowed on unsupported shapes. Separate
  native probes and pair counters distinguish actual encoding from fallback.
- Additional [sparse cases](test_boundaries.py) check each of 100 closing
  and opening boundaries for both W52 and W61. An expired correction alters
  the new input proof and leaves sporting rows unchanged. Intervening weeks
  and matches are not generated.
- Independent adversarial review reproduced two [small witnesses](test_witnesses.py).
  A malformed numeric Edition ID could preempt the stock duplicate-zero
  rejection. The compact path now defers that damaged shape to stock. A sum
  of two valid 4,300-digit awards can be returned by I1 but fail when converted
  to text. The ledger now drops its optional tip, preserving the original
  return and later serialization failure. No interpreter limits were raised.
- Tests also cover type-only transient changes, invalid previous snapshots,
  prefixes, foreign scope, calendar extension, expiry, corrupt queues, restart,
  cancellation, ABI mismatch, repeated calls, multi-chunk overflow, Unicode
  and exact bytes. Early negative-control witness output was made more precise.
  Interrupt and allocation failures are controlled injections. No deliberate
  memory exhaustion, production activation or change to a quality gate.
