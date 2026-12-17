# Phase 10F — Real synthetic native W52 timing

These measurements are **generated Gen II test careers**, not private FAX, historical ATP, a continuous 1,000-player acceptance, or a Windows reference. The fixture uses the existing signed Category: the terminal Main at W52 publishes at actual S2 W1, with earlier mixed windows in W4 and W20. In total the broadest admitted mixed source on `f773910352d5a2ff9e6bb7f7b4610bde6ee1820c` has exactly three disjoint windows, six Editions and 36 played matches. No admission rule was relaxed for benchmarking.

## Real complete year and failed larger attempt

All verified cases created their own L5 SQLite store, advanced every actual calendar week with Preview → confirmed Execute → explicit Save, inspected Saved state after a fresh process restart, and matched independent anchor-free replay and persisted full rally, timeline and stamina records. The terminal Main finished at W52; all 42 published contribution rows were bound to the active original fields, and points first appeared in S2 W1. Timestamps below are local Linux CPython 3.11.18/SQLite 3.55.0 measurements, with one diagnostic inspection reader and usual product code. Resource contention and different seed/roster shapes make these **descriptive scales, not paired speed comparisons**.

| Generated players | Sport evidence | Year Save + restart / replay | Total wall / CPU | SQLite peak sampled file / WAL | Live server peak RSS |
| --- | --- | --- | --- | --- | --- |
| 64 | 36 / 1,931 rallies | S2 W1 + all 82 commands, 70 successor revisions | 138.90 / 132.13 s | 10,313,728 / 4,264,232 B | 279.3 MiB |
| 256 | 36 / 2,103 rallies | S2 W1 + all 82 commands, 70 successor revisions | 214.49 / 213.34 s | 25,481,216 / 4,618,552 B | 320.1 MiB |
| 1,000 | 24 matches actually verified through W20 cohort, no W51 evidence | HTTP server disconnected during a subsequent Execute; no complete replay | not available | partial observation only | not available |

A different 64-player generation in the paired tool below finished 1,930 rallies, despite the same source hash, Run ID and initial seed. The two independent generations have different Saved UUIDs; that fact does not prove what caused the difference. Their respective committed histories each replayed exactly. Never use separately created careers as an equality arm. The true benchmark pair below uses **one identical SQLite file** and verifies full match JSON bytes, not just match counts or winners. The exploratory 64 run's raw report has `tracked_changes=true` because diagnostic tooling was edited while its original wrapper sampled Git state at exit; `src/` was untouched, and the original running wrapper and tagged tree are `e45762c1c9b46ba77d86078f09c625ea9d69b00c`. Subsequent wrappers pin Git and benchmark identity at start and recheck before report publication.

The 1,000-player traced attempt (`0bae702b`) reached the W20 mixed cohort, its 24th match and a real Save at 138.466 s. A later socket closed without a response before W51. The original driver did not retain the process exit code. This is **not proof** of OOM or a Gen II storage defect; do not report CPU or peak RSS for the failed whole arm. The original temporary fixture was cleaned up; its verified W20 revision is an evidence identifier, not a resumable checkpoint. The current tool preserves the failure tail and partial serialized stage diagnostics, and offers `--segmented` (normal exact Saved restart every 10–12 weeks) as a targeted isolation option; this is not a change to product behavior.

## What the real server spent time on

On 256 generated players, active HTTP requests took 87.14 seconds exclusive traced thread CPU in total. Canonical serialization took 15.67 s, response construction 11.45 s, and the 36 actual `MatchEngine.simulate()` calls 5.36 s. For the 18 physical Slot Execute requests alone, simulation used 5.36 s of 15.00 s; serialization took 1.97 s. Weekly Execute requests took 25.95 s, including 10.21 s canonical serialization and 2.57 s history semantics. Logical L5 SQLite statements/fetches/cursor operations occupied about 0.41 s over play. The elapsed total also includes other requests, launch and tool time, independent audit and full match retrieval. Fresh Ready was 3.46 s, then cold HTTP inspect 6.69 s and warm inspect 0.325 s. The separate replay took 47.00 wall / 45.50 CPU seconds. Reading all full match records individually afterward took 48.45 wall / 48.36 CPU seconds. The 64-player control had 5.64 s cold inspect and 0.032 s warm; no instrumentation in that arm.

In the cold restart group of the 256 run (cold/warm inspect plus the Saved lineage listing), strict history event model validation took 4.35 s of 6.70 s exclusive CPU, projection 1.85 s and digest/decompression 0.39 s. It authenticated 280 blobs/136,821,442 decoded bytes. During play the instrumentation observed 17,634 reads / 177,317,285 decoded verified bytes and 1,057 writes / 24,327,749 compressed bytes; this includes repeat reads on the same Saved store. Linux charged 9,027,584 physical read bytes and zero write bytes to the traced play process after Ready; logical IPC/SQLite byte counters and actual SQLite/WAL growth are preserved in raw evidence. Surface pressure from repeated strict decode/marshalling rather than changing SQLite durability or default worker count. The separately reviewable batch match detail experiment takes a conservative first step without relaxing verification.

Durations are exclusive measured event-loop-thread CPU for selected calls; the residual includes unwrapped Pydantic parsing, framework/command logic and instrumentation overhead. Startup and independent subprocess replay are separate wall/CPU entries. `sqlite_*` covers the L5 connection wrapper, not arbitrary SQLAlchemy or kernel work. Kernel `/proc/PID/io` reported host accounting, not an SSD forecast. SQLite/WAL file sizes and ledger's verified/decoded bytes are different things; RSS HWM is a single process, and sampled tree RSS is not a sum of peaks over time.

Saving does not compress an already-staged digest a second time on the measured early 1,000-player prefix: 406 `_put_blob` compression spans and 406 actual writes. A new SELECT or optimistic cache to avoid duplicate compression was therefore not implemented. Removing any semantic validation, historical Health, exact ledger bytes, or forcing parallel workers would address the wrong evidence.

## Reproduction

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.native_year --players 256 --trace --progress /tmp/native-year-progress.jsonl
```

All benchmark sources create disposable, synthetic data in a new temporary directory. No real-career path is accepted by the user-facing benchmark command. The source pin dirty check excludes untracked local outputs. Raw machine-readable evidence accompanies this note; there are no SQLite saves or private names in Git.

- [64-player complete run](evidence/gen2-native-year-w52-64-20261217.json)
- [256-player complete traced run, gzip lossless](evidence/gen2-native-year-w52-256-20261217.json.gz)
- [1,000-player partial attempt, not accepted](evidence/gen2-native-year-w52-1000-partial-20261217.json)
