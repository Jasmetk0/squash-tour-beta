# Native padded Q/Main load: two simultaneous 20-match Editions

This measures the exact narrowly admitted synthetic `PaddedPairCase`, based on [the 40-match runtime commit](https://github.com/Jasmetk0/squash-tour-beta/commit/6cdb1ee3ce8003f95a951cb840a54a1571ed8d03). Each Edition uses 13 Main entrants including four Qualifiers, and 12 real Qualifying entrants in four padded sections. Byes are structural advances, not matches. This is a separate, denser cohort than the [six 4/4/1 Edition Native W52 benchmark](GEN2_NATIVE_YEAR_BENCHMARK.md); don't interpret time deltas between those different populations, geometries, checkpoints and instrumentation as optimization results.

Each proven case admits 42 distinct actual professionals, stages the standard reviewed and confirmed `next-slot` operations for six shared slots `[8, 8, 10, 8, 4, 2]`, preserves every actual Qualifier winner in the Main, and publishes 42 contribution rows after the match week. Saved charts reopen after Qualifying and again after the Main and ranking Save. Every persisted rally, timeline and stamina record is hashed, and the same authoritative pre-slot snapshot is checked for **all** results in each simultaneous slot. An independent replay begins at the signed native root without a cached anchor. No generation or calendar policy is overridden.

| Shape | Completed evidence | Local total wall / CPU | Main process HWM | SQLite / sampled peak WAL |
| --- | --- | ---: | ---: | ---: |
| 128 generated, session played at W52 | 40 matches / 2,184 rallies, S2 W1 publication, 62 commands / 58 successor revisions | 245.58 / 247.17 s | 554.7 MiB | 14,798,848 / 4,400,192 B |
| 512 generated, session played at W4 | 40 matches / 1,957 rallies, S1 W5 publication, 14 commands / 10 successor revisions | 233.54 / 236.73 s | 585.2 MiB | 7,385,088 / 3,559,712 B |

The 512-player shared-week run attributed 5.49 s to MatchEngine out of 12.47 s exclusive trace CPU in the six Slot Execute requests. Its separate root replay took 24.36 s; exact ordinary full detail extraction took 118.07 s. Only the 128-player case advances a full year; the 512-player case isolates the shared week at the larger population and is **not** a large full-year baseline. There is no claim of admitted arbitrary density, cross-season same-Edition play, external packages, a real FAX season, Windows/SSD performance, or product default switch.

In the late 128-player case, `MatchEngine.simulate()` used 5.01 CPU seconds of 11.17 attributed CPU seconds inside the six measured Slot Execute requests (44.9%). The uppermost shared slot actually played ten matches, not fake Bye matches. Outside that hot path, the 30 measured Main-stage HTTP requests used 36.46 seconds event-loop-thread CPU; projection alone took 12.25 s. This shape makes sport simulation material during intensive play, while API projection and strict stored-history verification still dominate parts of the end-to-end user workflow. Ordinary full historical match reads, independently hashing 40 real records after restart, took 114.91 s; the corresponding replay was 33.69 s. These two measurements are different gates. See the separately published opt-in exact match batch experiment for a separate, paired control; the scenarios here use normal individual match reads.

Process CPU, sampled RSS, syscall and observed logical/charged disk counters, SQLite/WAL snapshots and operation lists are in the raw reports. Host `/proc` disk counters include communication and caching effects and aren't device throughput. A lane can stop before its next phase if the local available-memory guard trips, retaining only an isolated generated career when explicitly requested. The 512 run did not start while the initial available-memory gate was red; it started once the other jobs released memory. No existing test/API time limit or branch defaults were changed; the driver allows up to 600 seconds for its separate independent replay subprocess.

- [128-player late W52 raw evidence](evidence/gen2-native-padded-w52-128-20261217.json)
- [512-player W4 raw evidence](evidence/gen2-native-padded-w04-512-20261217.json)

## Measured tree provenance

- Exact Sport runtime/fixture: `6cdb1ee3ce8003f95a951cb840a54a1571ed8d03` (tree `434788b1c2e00884706610f49abddd913ae7c8b5`).
- Benchmark base containing the identical Sport patch plus the independently reported full-year harness on `dot/phase10f-perf-f773`: `248328319efc3926c8d1adfbedee72f724106521` (tree `de862199224075da5063112757c4d4884f24346b`).
- Both experimental benchmark commits remain preserved on `dot/phase10f-padded-year-local`: exact 128 pin `a929e216f85f11fd619ef3b0d8540113a90b2a06` (tree `3d5261975b2810eb57ecd8d430f41e0ca8e8b11f`) and guarded 512 pin `3c15e0dc33bdeb841a1656711b071bd88d30550d` (tree `d3a73141b579ea76bccc829268c16d1d80b40f21`). The publication slice changes only tools, docs and evidence.

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_padded_year --players 128 --play-week 52
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_padded_year --players 512 --play-week 4 --min-available-mib 1600 --retain-generated
```

The `--retain-generated` flag creates a fresh local temporary directory and never accepts or exports an existing career. Raw evidence in Git contains metrics/digests only, not SQLite or player records.
