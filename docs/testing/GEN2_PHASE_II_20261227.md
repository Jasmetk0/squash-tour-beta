# Gen II Phase II · later Saved states on Windows

Local candidate for review, HOLD. Independent of the two PR #2472
quality patches. Base `31f0876e8a18c72537858a1a0c91d229c4e9c75d`,
[Phase I](GEN2_DEEP_PERFORMANCE_20261227.md). Windows x64, i7-9750H,
16 GiB, CPython 3.12.10, Pydantic 2.12.5. Zig C++17 with -O3,
-DNDEBUG, -fno-fast-math and -ffp-contract=off. No new dependencies,
external assets, archive formats, quality rules or release clearance.

## Where the time went

The W13 profile includes cold open, preview, execute, Save and closing.
Phase I used a command-only profile for W05. With cProfile the full W13
interval took 80.02 s, including 50.80 s in open and 45.34 s decoding the
checkpoint. Seven slot applications took 13.26 s, 11.50 s in 105 match
calculations. Rally validation took 16.96 s inclusive across old and new
results. Internal times include 8.33 s in native model encoding,
7.89 s validating JSON, 4.55 s compacting values and 3.91 s in SHA-256.
The timings overlap. Python worker and wait frames are not additive.
The first control without cProfile spent 0.018 s in the journal and
0.824 s in L5 Save. The W18 control spent 63.52 s opening and 0.59 s
saving. The largest remaining opportunity is decoding and validating
the complete active window while retaining all historical evidence.

## Changes and attribution

* Consecutive requests for archived decisions walked the same segment
  and inflated every large receipt before the target again. The open
  store now remembers up to 1,024 literal command prefixes, each at most
  256 characters, under the existing archive-facts switch. A prefix is
  only a negative filter. A partial or escaped match cannot rule out the
  target. A matching receipt still goes through the full decoder. When
  only authentication is requested, a previous strict text read suffices
  to identify the receipt bytes. In both paths, the existing prove_row
  still reads SQLite and authenticates the packed body. A difference
  requires complete inflation and digest comparison. No directory,
  segment membership, receipt value or validation outcome replaces the
  current row. Pending writes, Replay and verification take the full
  read path. No new trust in persisted hints. Portable Careers work was
  coordinated separately and has no overlapping files.

### Component measurements

On each original Saved database, select the last command of the last
six closed receipt segments. For each, look up the receipt, authenticate
it again and repeat the lookup, checking the same digest and model.
Use the real read-only L5 store and loaded directory with an isolated
runtime fixture. Start with empty facts each leg, ABBABAAB order.
A bypasses just the new prefix memo and preserves packed proof recording.
B authenticated 146 unchanged rows per leg at W13 and 142 at W18.

| State | A wall s | B wall s | A CPU s | B CPU s |
|---|---:|---:|---:|---:|
| W13 | 0.901 | 0.387 | 0.902 | 0.383 |
| W18 | 0.867 | 0.376 | 0.863 | 0.375 |

### Writer experiment excluded from the candidate

The same 65,507,862-byte 80-match slot from the W05 witness was
validated, compacted and encoded with both builds in one process,
separate plan caches, ABBABAAB repeated twice. All 16 outputs matched
the original bytes. Mean wall time 342.0 vs 340.1 ms does not establish
a speedup. In a second comparison with external working set sampling,
mean additional memory was 122.50 vs 121.85 MiB, wall time 358.2 vs
365.2 ms. The direct-mapped 4,096-entry prototype was discarded.
It would have replaced the growing object index. The evidence did
not justify changing the Phase I writer.

With both the prefix index and prototype writer, W13 averaged 58.34 s
vs 59.68 s, W18 averaged 91.31 s vs 86.62 s. The W18 slot phase alone
took 13.19 s on the second combined run vs 9.33 s on that control.
All of these experiments matched all six L5 tables. The figures below
use the original Phase I writer on both sides.

## Rejected and isolated trials

* Compacting newly decoded results in batches of eight took 55.00 s
  vs 57.06 s for the first W13 control but raised peak from 1,607.75 to
  1,632.82 MiB. Batching plus the bounded writer still reached
  1,627.57 MiB. Both trials were discarded. Live Phase I batches stay.
* With only the bounded writer W13 took 55.11 s and 1,583.25 MiB.
  Adding a C++ monotonic allocator for compaction indexes took 55.06 s
  and 1,581.26 MiB, CPU 58.66 vs 58.19 s. Dropped as inconclusive.
* The isolated writer on W18 gave 78.68 and 91.11 s against 80.00 and
  85.18 s controls. Peaks were 2,277.71 and 2,273.90 vs 2,273.20 and
  2,275.51 MiB. Concurrent local work affected timings, especially
  the second writer leg. No claim of a W18 speed or peak improvement
  from that change alone.

## Reproduction and limits

Make fresh file copies of each closed fax.sqlite and fax.meta.json for
each leg. Confirm the input SHA-256 below before copying. Use a fresh
process per copy, PYTHONHASHSEED=0, BETA_ENGINE_MATCH_WORKERS=0,
SQUASH_GEN2_PROFILE=fast, SQUASH_GEN2_MAX_READERS=1,
SQUASH_GEN2_MATCH_WORKERS=0, SQUASH_GEN2_ARCHIVE_READERS=0 and
SQUASH_GEN2_SLOT_WORKERS=1. Verify the native extension against the
sources first. Configure the normal benchmark runtime and call
`tools.bench_fax_v03_full_season.run_benchmark` with db_path set to
the copy, planned_seasons=1, sport_rng_v3=True, open_next_season=True,
verify_reopen_restore=False and target_ordinal=74 or 79 respectively.
These are one-week segments opening W14 or W19. Both use FAX 1040,
seed 2030001, W61, offset 37, sport-rng.v3 and sport-math.v3.candidate.1.
Stop below 1,050 MiB available or above 2,650 MiB process RSS.
The measurements exclude copying and imports. They include the same
lightweight command trace in both builds. A cold open means a new
runtime and process, without purging Windows file caches.

## Full paired measurements

Each row is a fresh process. A is Phase I, B changes receipt reads alone.
Wall, CPU, first open, four resolve-live-entry commands, seven slot
commands and L5 Save are seconds. Phase timers overlap. Peak and process
read/write transfer counts are MiB. Transfer counts include non-disk I/O.
For the final comparison B ran first and A followed from the same input.
Other local processes were active on this shared machine.

| Week | Leg | Wall | CPU | Open | Entry | Slots | Save | Peak | Read | Write |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W13 | B1 | 52.40 | 56.00 | 35.21 | 3.09 | 10.17 | 0.75 | 1575.09 | 175.21 | 28.76 |
| W13 | A1 | 53.40 | 57.03 | 35.63 | 3.55 | 10.13 | 0.76 | 1578.32 | 175.21 | 28.76 |
| W18 | B1 | 76.30 | 81.00 | 60.94 | 1.94 | 7.44 | 0.59 | 2276.96 | 276.48 | 20.47 |
| W18 | A1 | 77.35 | 82.05 | 61.09 | 2.80 | 7.52 | 0.58 | 2274.33 | 276.48 | 20.47 |

Four live Entry commands took 13.1% less time at W13 and 30.6% less
at W18 in these pairs. Full intervals were 1.9% and 1.4% shorter.
Peak memory fell by 3.2 MiB at W13 and grew by 2.6 MiB at W18.
There is no demonstrated general RAM reduction.

The earlier controls ranged from 57.06 to 62.30 s at W13 and
80.00 to 93.24 s at W18. A single additional pair cannot resolve
small timing differences. Do not extrapolate to season throughput or minimum RAM.
The useful comparison is the controlled receipt test alongside the
Entry command timings. Keep cold validation in capacity planning.

## Equality witnesses

All six L5 tables, including compressed blobs, matched row for row
between all legs of a given input. Every command compared the operation,
revision, root and canonical result digest. Config, combined and Saved
state digests, ranking fingerprint, sporting totals and serialized byte
counts matched. Each newly played match ID was unique across slots.
The log check authenticated each new slot against its digest and
counted all three nonempty streams for every match.

### W13 from rev-000196 to rev-000209

13 commands, 105 new matches, 5,501 rallies, 10,897 timeline entries and 10,897 stamina transitions. SQLite after checkpoint 270,794,752 bytes, 2,030 blobs. Native writer traffic 2,076,853,662 bytes.

* Input DB `99accb57eb3a659610d2e15505ff9d3ef6c88a89ef32125f7127c9b2f9d14ee2`
* Trace `f311f7bd0c9869ee1971839b1b39ed4b8fd19595a929a6d68ce6ae8c8d5d7e65`
* Root `71f7e91cc52ce419ed1bc1329cef43a835a8bb5deedefd210b23fee845e0e9e7`
* Ranking `5171771b7354448d1835f68a89d7eeb45134d82376231832124cc09f026fc70a`
* New slot chain `b459420b039b8a7654eeea85f6d2ed71ea24f0241205c200087b935716900ec1`

### W18 from rev-000258 to rev-000272

14 commands, 56 new matches, 3,107 rallies, 6,158 timeline entries and 6,158 stamina transitions. SQLite after checkpoint 340,697,088 bytes, 2,400 blobs. Native writer traffic 3,080,704,980 bytes.

* Input DB `ca7abefedf6f7af03da9414939fc55d80f84cdd6bdab162fdeb95ee8ff86e364`
* Trace `666ec48a2629f004ef0799e10aee021c3f85b04a4012d7cc62004ce293adea6f`
* Root `3b5dc3667073fcb3224b8e8441bcd08acd3cd4da1a24fbd00dd6f76b8efcf666`
* Ranking `c25c0ca5aa042a38dd9c872740b2e6097f58675c0e2ea578aa98b0938006af19`
* New slot chain `4c824a7371447633a8ddd781421babae8dce3240cafb5831d7ce8d34b23ef8db`

## Verification boundary

The measured production commit is
`ddc6507acfd121bd9fdde730173916c964e5cff2`. The native source tree is
identical to Phase I. The Windows build check identified SHA-256
`752326d1ba4bc377259a28e9c0ac6b268b07ce2dd47103b4a0f89d7652b816f2`.

* 148 focused tests passed for receipt reads, archive facts, history
  guards, native encoding and canonical hashes. Cases include a changed
  compressed envelope with identical content, a different payload,
  trailing bytes, malformed receipts whose ID is requested later,
  escaped and long IDs, verification mode, pending writes and Replay.
* 179 tests passed for native and reference numerics, resumed fixtures,
  complete matches, slot bytes, compaction, rally simulation and stamina.
  The additional deterministic sample at 3, 4 and 8 places covered
  signed ties, adjacent doubles, subnormal and normal powers of two,
  near-cutoff values, non-finite inputs and seeded decimal boundaries.
  Of 2,002,158 calls, 1,604,500 returned a native value. Each matched
  Python round by float.hex. The other 397,658 requested fallback.
* 22 more tests passed with 198 warnings. These exercised frozen
  checkpoint.v1 and logical-week.v2 Saved witnesses, short sport-rng.v3
  W52 and W61 fixture careers, Fork, Restore, Replay, recovery from
  faults, match ordering and weekly composition. The later one-week
  benchmarks themselves do not include a separate Restore or root Replay.
* Ruff E9/F/B023 on touched Python and whitespace checks passed.
  No RNG, default (logical-week.v2), sporting rule, fidelity, archive
  schema, CI policy or calibration change. No full reference season,
  release gate, cross-platform or remote CI claim.
