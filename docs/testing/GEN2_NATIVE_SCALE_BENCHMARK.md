# Native Gen II scale probe

This is a local benchmark and a small correctness witness, not a workflow or a release
gate. It creates a new L5 career through the existing native creation CLI, runs one
synthetic ranked Cup through the real loopback Admin API, advances a configurable
number of Saved weeks, restarts in a new OS process, reads authenticated history,
Restores the pre-play draw, and verifies all commands and revisions with independent
anchor-free replay. No production knobs or tests change. The probe accepts no source
database, export or credentials. All careers and packages are generated under an
owned temporary directory; the JSON report contains metrics, not player records.

## Run it

Use Linux with /proc, the repository's locked Fast CI Python dependencies and Git.
From this checkout, using the Python interpreter in that environment:

```sh
export PYTHONPATH="$PWD/src:$PWD"
python -m tools.gen2_controlled_bench.native_scale --players 8 --draw 4 --width 4 > a.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 4 --width 4 > b.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 4 > c.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 4 --weeks-after 2 > d.json
```

A→B isolates population, B→C changes bracket size and played matches, and C→D
adds two Saved history transitions, including a Season Transition. Early fixtures
use a four-week synthetic year so year/season rollover can be exercised cheaply.
Hold the other switches, checkout and runtime constant. Roster/edition shape and
history necessarily change in the targeted comparisons; use match and rally counts
rather than assuming they are identical. For before/after optimization trials,
run identical cases sequentially A/B/B/A on the same host and inspect both orders.
For nontrivial timing conclusions, isolate the machine from other runs and record
CPU quota, power and thermal controls; one local pass is correctness evidence and
a rough cost breakdown, not a precision estimate or an optimization result.

The frozen native creation contract accepts one ranked 4/8-player Main-only
edition. This varies roster size, one edition's number of slots and matches, and
the number of Saved history/season transitions. It does not test higher edition
density, qualification or package composition. Use the existing
[controlled migration matrix](../../tools/gen2_controlled_bench/README.md) for a
different, explicitly migrated dense-calendar workload; its numbers do not
substitute for a native density test. Add further exact native scenarios when
Phase 10C makes them available. The fixture uses the checked-in fictional world
metadata to generate players, not any saved FAX world, ATP data or real career.

## Interpret the JSON

- Every successful operation records elapsed wall time and client CPU. Command
  phases identify preview, execute, Saved publication and subsequent inspection.
  The Linux live server CPU field uses process CPU ticks (typically 10 ms
  granularity), so a near-zero short operation can round to zero. CLI create and
  audit phases report reaped-child CPU; total CPU adds process and child CPU
  once. Startup, graceful termination, probe checks and cleanup contribute to
  the overall totals. The Python benchmark module's initial import is outside
  those totals; the CLI/server subprocess imports are inside.
- A restart is a new process, but not a cold OS/disk cache. Readiness includes
  child launch, native application setup and a health check. Its first
  `inspect` is separate. The audit includes a standalone CLI process, which
  starts again at the parentless root without a replay anchor.
- RSS is Linux per-process high-water, not an instantaneous sum of tree
  residents nor incremental memory. The runner, two native server lifetimes
  and maximum of reaped children are reported separately.
- File lengths include SQLite, WAL and SHM at explicit checkpoints, not bytes
  written or allocated filesystem blocks; these are sampled boundaries, not
  peak WAL. The final blob payload bytes are sums of compressed L5 blob bodies
  in SQLite. They are not equivalent to database size or live-state size.
- Operation counts describe entry-point operations/rounds, not raw SQL query
  counts. Native replay must describe precisely the committed steps and
  revisions. Verification also checks match/rally evidence, ranked scores and
  championship winner, cold Saved equality, old-head retention after Restore,
  matching restored sporting state at the target, no lingering Working Draft,
  native-only tables and SQLite integrity. A mismatch exits nonzero and does
  not emit a successful JSON report.
- The report carries the source commit, tracked-dirty flag, harness and
  generated package digests, Python/SQLite/kernel versions and CPU affinity.
  Server/CLI children use a fixed Python hash seed, no inherited G2/SQUASH
  runtime overrides, and explicit benchmark inputs. IDs and physical SQLite
  bytes are not asserted equal across separate creation trials.

## First verified local runs — 17 December 2026

The four commands above ran in sequence on the same x86_64 Linux cloud
environment (kernel 6.18.64, CPython 3.11.18, SQLite 3.55.0, affinity nine logical
CPUs). Installed versions passed the Fast CI lock check and `pip check`. The
exact tested local source revision was
`e91740bb66d313d3e5c7b45f2792c661c7f352fb` with no tracked edits, on pinned
native test/runtime base `5fce044a065ba3b538cd6bebcce24bcce1c7914b`. The harness
SHA-256 was
`7c64236abd104347aa1010c1512c91f96e5ad4759ef5d52c9fd1b59bbd3baedc`.
This section only adds result documentation; no benchmark or runtime code
changed after the recorded runs. A draw larger than the roster was rejected
with exit 2 and no successful report.

| Case: players / draw | Reached | Played matches / rallies | Anchor-free commands / revisions¹ | Wall / CPU (s) | Max child RSS (MiB) | Closed DB / sampled max WAL / stored blob bodies (KiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A: 8 / 4 | S1 W4 | 3 / 139 | 10 / 9 | 20.09 / 19.71 | 202.2 | 460 / 812.8 / 325.8 |
| B: 32 / 4 | S1 W4 | 3 / 171 | 10 / 9 | 19.31 / 19.14 | 202.4 | 668 / 989.8 / 519.5 |
| C: 32 / 8 | S1 W4 | 7 / 432 | 11 / 10 | 26.85 / 26.82 | 261.2 | 1,084 / 1,464.6 / 931.6 |
| D: 32 / 8 + two Saved transitions | S2 W2 | 7 / 432 | 13 / 12 | 25.39 / 25.14 | 260.2 | 1,236 / 1,738.2 / 1,050.9 |

¹ Revisions after the parentless root, including the new Restore. The closed
DB is the file size after the Restore process shuts down, before independent audit.
The largest reaped child RSS is not summed process-tree memory.

| Case | New server readiness / first inspection (s) | Sum of Save endpoint wall (s) | Restore endpoint wall (s) | Independent CLI replay wall (s) |
| --- | ---: | ---: | ---: | ---: |
| A | 3.39 / 0.70 | 0.086 | 0.236 | 3.78 |
| B | 2.87 / 0.34 | 0.069 | 0.276 | 4.97 |
| C | 3.32 / 1.03 | 0.146 | 0.349 | 6.16 |
| D | 3.06 / 1.06 | 0.195 | 0.372 | 5.84 |

There are two successful anchor-free histories at different depths with the same
32-player/8-draw play input (C, D), and D really crossed into S2. Both the added
round (B→C) and the additional Saved transitions (C→D) changed measured
storage; files are not assumed byte-identical across repeats. Wall time is plainly
not monotonic with workload in these single observations, and some other
verification ran on the shared machine. Use these samples for shape and order of
magnitude, not a percent improvement or a scaling law. The probe already
separates startup and first Saved inspection, then Save, Restore and independent
replay; repeat matched deeper workloads before changing any runtime hot path.
No reference FAX/ATP, browser, same-state post-Restore resimulation, qualification
or native calendar density acceptance is claimed.

## Three-season horizon probe

The standalone harness now accepts `--seasons 2` (unchanged default) or
`--seasons 3`. Both edition week calendars are built with the exact selected
horizon. The maximum width and horizon keep the acquired lineage within the
200-row read; do not extend either without revisiting that bound.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_scale \
  --players 128 --draw 8 --width 4 --seasons 3 --weeks-after 6 > e.json
```

With CPython 3.11.18 on the same host, exact clean local code revision
`d195d72a849c6025cbf5de39920ec0dd34723663`, harness SHA-256
`d39af88e882bbd18613c66b1431bf2f21ff25069163de0fa1d29bfffbd6c2858`,
reached **S3 W2** (two real rollovers). 7 matches, 365 rallies, fresh-process
inspection, actual Restore and independent replay of 17 commands / 16
revisions passed. One observed run: 24.38s wall, 24.12s CPU, 264,768 KiB
maximum waited-child RSS; closed SQLite 2,797,568 B, sampled max WAL
3,567,952 B, compressed stored blob bodies 2,552,612 B. The fresh server
became ready in 2.24s, Restore took 0.63s and independent replay 5.31s.
This is one different generated workload, not an A/B or a comparison to FAX.

On the first harness-only attempt, the CLI correctly rejected the Edition
Package before writing a database: it still carried the default two-season
calendar. Aligning the two authored calendar fields fixed the benchmark,
without changing native verification. An out-of-horizon request for six steps
at two four-week seasons still exits 2 and emits no success report.

## Matched Saved-history depth and ledger profiling

`--profile-ledger` is a benchmark-only diagnostic. The play server and
anchor-free CLI audit are unchanged. Only the fresh restart wraps the actual
configured Admin app and writes its existing L5 counter deltas to an owned
local file. No production endpoint, verifier, default worker budget, or
database schema changes. The benchmark checks the trace order and counter
monotonicity, and the warm follow-up must return exactly the cold published
view. The run emits a digest of the realized published match summaries and
another of the sorted player/points rows, in addition to the package digest.
Compare those digests before treating generated scenarios as matched.

Repeat the W52 workload at two depths while holding everything else constant:

```sh
export PYTHONPATH="$PWD/src:$PWD"
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 52 --profile-ledger --weeks-after 0 > a1.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 52 --profile-ledger --weeks-after 24 > b1.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 52 --profile-ledger --weeks-after 24 > b2.json
python -m tools.gen2_controlled_bench.native_scale --players 32 --draw 8 --width 52 --profile-ledger --weeks-after 0 > a2.json
```

All four passed on 17 December 2026 on the same host and pinned dependencies
described above. The exact clean measured local revision was
`932643264e3b13a54b2cceaece86de1a02926f20`. Its two harness file digests
(`native_scale.py`, `native_history_profile.py`) were
`e7bc997e1384403dfdad909335333ec4cf39ed779b561bd3d9ce65f62d2e3bd9` and
`eb5243fa957e50b7e41121c8980248b14cab0cf74ab742d7ed5eff4e68fa262b`.
All runs retained one generated Cup with **7 matches / 341 rallies** and
identical public summary and ranking-points digests:
`497a6dba30ee7871b74698bcaee4f70f8fc015f33e1df4575970e4c29e120659` and
`3d346d9170165672c2af00857db4b82fd61a544bd992a22189699b797710576c`.
They are independently recreated Runs with matched published sporting
summaries, not byte-identical persisted histories. Only B advanced another
24 weeks (from S1 W4 to S1 W28) and wrote an explicit Save after each one;
those extra weeks also maintain normal Lifecycle, Health and ranking rules.

| Leg | Replay commands / revisions | Total wall / CPU (s) | Max child RSS (KiB) | Closed SQLite / sampled max WAL (bytes) |
| --- | ---: | ---: | ---: | ---: |
| A1 | 11 / 10 | 16.857 / 16.440 | 242,440 | 978,944 / 1,363,752 |
| B1 | 35 / 34 | 22.698 / 23.303 | 242,620 | 2,916,352 / 4,173,592 |
| B2 | 35 / 34 | 22.520 / 23.003 | 244,952 | 2,924,544 / 4,165,352 |
| A2 | 11 / 10 | 15.501 / 15.274 | 243,036 | 978,944 / 1,363,752 |

| Leg | Restart ready (s) | First Saved read (s) | Warm Saved read (s) | History headers (s) | Restore review (s) | Restore (s) | Anchor-free replay (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 | 2.0886 | 0.5375 | 0.0140 | 0.0032 | 0.0015 | 0.3265 | 3.8523 |
| B1 | 2.1392 | 1.4369 | 0.0132 | 0.0052 | 0.0025 | 0.2967 | 4.8356 |
| B2 | 2.0953 | 1.2816 | 0.0121 | 0.0044 | 0.0027 | 0.3529 | 4.8707 |
| A2 | 1.9955 | 0.7396 | 0.0132 | 0.0033 | 0.0023 | 0.2692 | 3.4576 |

Same-process store counters, identical across repetitions except an 8-byte
difference in B startup:

| Phase | Authenticated header reads A → B | Verified blob inflations A → B | Parent verified uncompressed bytes A → B |
| --- | ---: | ---: | ---: |
| Startup | 12 → 36 | 33 → 129 | 460,154 → 488,070 / 488,062 |
| First Saved inspection | 1 → 1 | 17 → 133 | 5,825,550 → 133,328 |
| Warm Saved inspection | 0 → 0 | 0 → 0 | 0 → 0 |
| Authenticated history list | 10 → 34 | 1 → 1 | 2,847 → 2,847 |
| Restore review | 10 → 34 | 2 → 2 | 6,754 → 6,754 |
| Restore commit (same original draw) | 46 → 142 | 85 → 85 | 1,013,767 → 1,013,767 |

These counters count repeated verification as work, not unique content or
SQLite I/O; no claim about all internal models reconstructed. The authenticated
cold projection acquired one edition/row in every leg while its closed prefix
contained 5 events in A versus 29 in B. `inspection_workers.py` can move work
to separate readers at 24+ events; their ledger counters are **not included**.
The parent-byte drop and the slow cold B reads are consistent with that code
path but do not establish worker use or saved CPU. Measure a same-Saved-input
forced-serial/allowed-worker crossover before tuning that threshold. Main
Restore's additional 96 header reads for 24 added revisions, with unchanged
verified blob bytes, is a concrete repeated-lineage profiling target, not a
license to skip, weaken, or cache authentication across unverified writes.
Warm inspection stayed near 13 ms and did no new tracked store reads.

The ABBA order checks repeatability but does not remove contention from other
verification on the host. Timings include the opt-in wrapper; these are
diagnostics, not speedup or an algorithmic scaling law. CLI replay includes
process startup. Maximum RSS is per reaped child, not a concurrent tree sum;
WAL size is a sampled file length, not an actual peak or bytes written. The
shape still supports a single Main-only Edition. It does not show multiple
Editions, Phase 10C qualification, FAX/ATP, or post-Restore resimulation parity.

For the follow-up controlled same-byte reader split, see
[Native cold reader crossover](GEN2_NATIVE_READER_CROSSOVER.md). It distinguishes
actual worker execution and aggregate cold CPU from parent-only counters.
