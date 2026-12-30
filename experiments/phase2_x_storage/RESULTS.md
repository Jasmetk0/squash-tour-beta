# Measured results · X #2489 · HOLD

## Decision from the W52 run

Keep the single-match SQLite layout for a subsequent **read-only comparison**. Its median inflated bytes fell by 9.45× and record-read p95 improved by 3.14× against the laboratory whole-blob control. Closed storage grew 1.91%. Including a verified index lookup and reconstruction of the domain model, median latency improved from 98.13 to 81.54 ms, but p95 rose from 167.49 to 180.86 ms. There were only 16 of these validated observations per variant. This is insufficient to claim a faster Saved API, a tenfold reduction in typical decoded bytes or a change to the cost of full Replay.

The pack variants had lower isolated read latencies and smaller closed files than sql-1. All three wrote **one** pack of the same size, so this run cannot choose a segment threshold. No consistent validated tail-latency win emerged across those equivalent layouts. Stop the multi-file line here given the extra backup, orphan, durability and recovery obligations. A separate two-segment fault test crosses the 16 MiB boundary with 18 MiB of seeded, incompressible, non-sporting bytes.

XZ reduced closed bytes 35.3% relative to sql-1 at about 5.3× the single write cost. Keep it as a cold-storage comparator only. Bzip2 had worse record p95 than the whole control and a slower write. No new dependency was needed.

## W52 · synthetic PaddedPairCase

[Raw measurements](evidence/measure52.json) · [independent replay and reconstruction](evidence/proof52.json) · [faults](evidence/faults.json). Pin `9f8dd49cc413f1227fc71e53e485615be624da84`. The two series use a deterministic permutation of 40 matches, in opposite variant order. Per layout n=80 warm physical records, 16 validated single records, 2 batches of 8, 2 page requests, 2 fresh-interpreter probes. Write with readback and full verification each ran once. Cold p95 is simply the larger of two observations. Percentiles use nearest rank.

| Layout | Closed B | Decoded B p50 | Record ms p50 / p95 | Validated ms p50 / p95 | Cold ms p50 / p95 | Write ms | Verify ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| sql-0 | 5574656 | 6959752 | 31.09 / 40.74 | 98.13 / 167.49 | 30.44 / 46.20 | 2491 | 1172 |
| sql-1 | 5681152 | 736765 | 6.29 / 12.98 | 81.54 / 180.86 | 12.02 / 25.61 | 1904 | 1274 |
| sql-2 | 5640192 | 1583037 | 9.44 / 13.65 | 92.17 / 203.73 | 19.29 / 19.60 | 2018 | 1217 |
| sql-4 | 5595136 | 3119033 | 16.01 / 21.04 | 80.97 / 175.50 | 25.46 / 25.74 | 2008 | 1513 |
| sql-8 | 5595136 | 6197870 | 27.66 / 34.24 | 84.02 / 210.98 | 29.43 / 40.25 | 2172 | 1187 |
| pack-16 | 5404463 | 736765 | 5.37 / 9.09 | 83.02 / 155.46 | 9.89 / 14.95 | 1950 | 1144 |
| pack-64 | 5404463 | 736765 | 5.85 / 9.80 | 70.08 / 187.73 | 15.48 / 20.22 | 1933 | 1235 |
| pack-256 | 5404463 | 736765 | 5.20 / 10.51 | 95.38 / 204.65 | 10.95 / 16.33 | 2301 | 1541 |
| xz | 3674112 | 736765 | 8.35 / 15.42 | 75.42 / 280.66 | 13.95 / 35.22 | 10071 | 1303 |
| bz2 | 4231168 | 736765 | 24.53 / 51.45 | 86.42 / 265.74 | 27.72 / 54.62 | 6217 | 1929 |

The authentic source was a 5,431,296 B frozen backup, 1,326 pages of 4,096 B. Of those, 1,288 were in l5_blobs, four in its index. All 155 blobs were reachable. Of 45,884,414 B of distinct raw bodies, 39,774,585 B were referenced by at least two revisions. Counting each revision's dependencies independently would add 270,407,758 B. The seven distinct slots contributed 40,157,135 raw B. There were 2,148 rallies among the 40 published matches. The nested alternative had another eight matches. A second command seed for an already frozen slot did not change its results.

The benchmark physical input digest includes the body-free metadata image. The logical corpus digest covers the sorted original keys and authenticated roots with reachability counts. Different CLI runs must still compare views and replay. Even with identical domain bytes, different SQLite builds can lay out the image differently.

## Reduced workload · actual SQLite files

| Synthetic years | Unique outer IDs verified | Original B | DB B at reopen | Transactions | Cumulative put s | Full check s |
|---|---:|---:|---:|---:|---:|---:|
| 25 | 1987 | 29378776 | 4583424 | 4 | 3.18 | 1.32 |
| 50 | 3975 | 60252097 | 9347072 | 8 | 11.29 | 3.29 |
| 100 | 7950 | 120068130 | 18628608 | 16 | 42.41 | 5.48 |

The 100-year sample contains 7,600 small edition metadata records, 100 synthetic rosters and 100 containers with 150 newly identified samples. The latter cycle through 48 distinct physical match records with their original inner identities. Full bodies are on disk. This workload tests growth in object counts, a bounded amount of history and the cost of checking old data before append. It is not representative of the total volume of 100 playable seasons. Observed peak WAL was 8,108,192 B. The largest raw batch was 8,333,646 B. At least 2,599,510,016 B of RAM remained available at checks. The lifetime peak already includes corpus generation, so its flat value cannot establish constant memory.

The cumulative write cost grew from 3.18 s at 25 synthetic years to 42.41 s at 100. Full verification before each append intentionally catches damage to old frames. It is too expensive to propose as a production write design. Batching mitigates repeated work without weakening any check. There is no 250-year run or extrapolation to the historical S18 career.

## How to read the timing data

Windows 10 19045, i7-9750H, 12 logical CPUs, 15.85 GiB physical RAM, local 1 TB SSD on a RAID bus. Python 3.12.10 built with MSC 1943 AMD64, SQLite 3.49.1, zlib 1.3.1. Node 24.16.0 / SQLite 3.53.0 read dbstat on the offline copy, outside the paired measurements. No forced cache flush. The machine is different from the reference four-core, 8 GiB host.

* `sql-0` is the whole SQLite shadow control with the same verified directory and receipt mechanism. `sql-N` groups at most N accepted records. All use zlib 6 unless explicitly labelled. Pack size is a cap in MiB. The comparison includes all metadata and closes each writer before measuring closed files. The separate derived query index has its own byte count.
* Warm physical latency includes the directory and exact returned record checksum. Validated latency also includes posting lookup, native model parsing, rule checks and model digest comparison. Warm totals include setup, the whole record series, validation, batch and page. Two SQL statements per inline physical lookup versus one plus a file read for a pack. The timed queries do not measure SQLite cache misses or physical drive sectors. dbstat measures allocation. A separate cache probe follows below.
* `read_transfer` and `write_transfer` are actual Windows process I/O transfer counters. They include cache effects and other process I/O. `packed_body_bytes` records payload lengths. The write ratio divides observed put transfers by raw input bytes. It excludes later close or checkpoint traffic. Physical SSD amplification is unknown. Short CPU intervals have coarse Windows timer resolution.
* Cold interpreter probes open the store, verify the ledger binding and fetch one independently checked record. They do not run the full audit, reconstruct a domain model or guarantee cold OS cache. Spawn-inclusive timings are separate. Main-process peaks are cumulative high-water values including earlier phases. Fresh interpreters report their own peak. The separate Windows tree observer samples the sum of working sets every 0.5 s, potentially missing short peaks and counting shared pages in multiple processes. Job commit is a separate metric.

## Separate proof of recovery

Every original blob and the extra metadata image were checked in whole, single and pack16. Each variant matched **21 W52 and 10 W61** checkpoint audits. The new SQLite database came from pack16. The original source stayed unchanged. W52 had 12 selected Saved views, 462 page checks including 24 empty results and 312 detail checks. Its nested lineage replayed all 20 revisions following the initial revision, in 20 steps. A separate cold process replayed the source branch (10 revisions after the initial one, 14 steps), advanced one week, saved and replayed the extended lineage (11 and 15). All used the original root.

[W61/O37 recovery proof](evidence/proof61.json) covers 7 matches, 328 rallies, 6 views, 67 page checks including 12 empty results and 41 details. Cold Replay before and after the next Save went from 9 revisions after the initial one and 11 steps to 10 and 12. The dependency walk over this fixture found 112 of 114 physical objects. Two stored edition-state bodies, 11,548 B and 7,549 B, were outside that union. Both are preserved and checked explicitly. Absence from the walk alone does not establish a Portable bug or permit pruning. The native control and its rebuild have identical roots and ranking views.

## Repeat · W52 · PaddedPairCase

[Four paired series](evidence/bench52.json) on `3615dd1ff2f3f0c83bdfdaa787a57a5b3bf82e6a`. Each uses the same 40 matches. Per layout n=160 records, 32 validated single queries and 4 fresh interpreters. The entire CLI including generation ran for 252.59 s. The Windows job recorded up to 4 observed processes, a sampled 906 MiB in summed working sets and 883 MiB peak commit.

| Layout | Closed B | Decoded B p50 | Record ms p50 / p95 | Validated ms p50 / p95 | Cold ms p50 / p95 | Write ms | Verify ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| sql-0 | 5574656 | 6959752 | 30.52 / 37.59 | 84.92 / 163.23 | 36.41 / 41.70 | 2505 | 1269 |
| sql-1 | 5681152 | 736765 | 4.53 / 8.67 | 62.20 / 176.19 | 9.69 / 15.28 | 2283 | 1300 |
| sql-2 | 5640192 | 1583037 | 8.49 / 12.21 | 65.18 / 153.83 | 13.79 / 18.59 | 2607 | 1152 |
| sql-4 | 5595136 | 3119033 | 15.09 / 17.74 | 70.52 / 159.72 | 20.40 / 24.23 | 2014 | 1221 |
| sql-8 | 5595136 | 6197870 | 26.67 / 31.49 | 79.25 / 168.07 | 29.34 / 36.31 | 2373 | 1886 |
| pack-16 | 5404463 | 736765 | 4.72 / 8.71 | 63.50 / 160.81 | 9.48 / 15.98 | 2346 | 1548 |
| pack-64 | 5404463 | 736765 | 4.59 / 8.23 | 63.52 / 152.48 | 9.63 / 14.71 | 2074 | 1329 |
| pack-256 | 5404463 | 736765 | 4.59 / 8.35 | 64.24 / 155.69 | 9.58 / 18.02 | 1926 | 1267 |
| xz | 3674112 | 736765 | 6.86 / 11.44 | 56.49 / 177.51 | 11.41 / 19.76 | 9393 | 1374 |
| bz2 | 4231168 | 736765 | 17.47 / 31.39 | 67.30 / 190.17 | 20.39 / 39.80 | 6801 | 2259 |

Outside these paired series, all 40 published records were checked again in chronological order. Times in this table are **sums** in ms for those records.

| Layout | Posting | Record | Model and rules | Dump and hash |
|---|---:|---:|---:|---:|
| sql-0 | 22.49 | 1216.34 | 2440.25 | 359.44 |
| sql-1 | 23.62 | 229.53 | 2687.35 | 408.33 |

The larger W52 repeat reproduced the direction of both results. The validated median fell from 84.92 to 62.20 ms. All four paired eight-record batches were faster with single frames. Record p95 improved by 4.34×, but validated p95 rose from 163.23 to 176.19 ms. The two-match variant shows a lower validated p95 in this repeat and a higher one in the original run. Do not rank layouts by these small, variable tails.

## Repeat · W61 · RankedMain

[Four paired series](evidence/bench61.json) on `3615dd1ff2f3f0c83bdfdaa787a57a5b3bf82e6a`. Each uses the same 7 matches. Per layout n=28 records, 28 validated single queries and 4 fresh interpreters. The entire CLI including generation ran for 74.55 s. The Windows job recorded up to 4 observed processes, a sampled 497 MiB in summed working sets and 486 MiB peak commit.

| Layout | Closed B | Decoded B p50 | Record ms p50 / p95 | Validated ms p50 / p95 | Cold ms p50 / p95 | Write ms | Verify ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| sql-0 | 978944 | 3159225 | 13.86 / 16.22 | 55.50 / 131.55 | 10.80 / 20.96 | 230 | 197 |
| sql-1 | 999424 | 631190 | 3.72 / 7.30 | 47.72 / 126.63 | 8.80 / 13.08 | 231 | 135 |
| sql-2 | 987136 | 1283043 | 6.44 / 10.00 | 49.13 / 147.02 | 9.76 / 15.04 | 233 | 191 |
| sql-4 | 978944 | 3079607 | 13.33 / 15.30 | 53.19 / 153.70 | 9.82 / 20.53 | 232 | 133 |
| sql-8 | 978944 | 3079607 | 13.30 / 15.08 | 54.04 / 110.70 | 10.34 / 20.34 | 238 | 142 |
| pack-16 | 869431 | 631190 | 4.00 / 8.95 | 45.34 / 112.56 | 9.05 / 12.92 | 334 | 163 |
| pack-64 | 869431 | 631190 | 3.88 / 7.51 | 47.38 / 113.90 | 9.25 / 13.41 | 265 | 167 |
| pack-256 | 869431 | 631190 | 3.91 / 7.50 | 47.88 / 109.59 | 9.30 / 13.21 | 274 | 222 |
| xz | 741376 | 631190 | 5.55 / 10.51 | 48.60 / 147.78 | 10.68 / 15.93 | 1391 | 170 |
| bz2 | 815104 | 631190 | 14.59 / 27.52 | 56.02 / 171.84 | 19.93 / 41.31 | 779 | 239 |

Outside these paired series, all 7 published records were checked again in chronological order. Times in this table are **sums** in ms for those records.

| Layout | Posting | Record | Model and rules | Dump and hash |
|---|---:|---:|---:|---:|
| sql-0 | 2.72 | 73.21 | 321.24 | 47.05 |
| sql-1 | 2.91 | 29.52 | 345.76 | 48.28 |

The shorter W61 slots reduced typical decoded bytes by 5.01×. Validated p95 changed from 131.55 to 126.63 ms. These are repeated reads of just seven matches. In both calendars, model construction **including** nested domain checks dominates the measured phases for single frames. This does not isolate JSON parsing from rule evaluation, which must be preserved. There was no specific evidence justifying a C++ parser or an alternative native codec. No C++ compiler was found on PATH. The next comparison should attribute validated model costs against the real read service using unchanged controls before proposing any integration.

## W61 pager check

[Independent SQLite counter replay](evidence/pages61.json) · `21a41741c1bf13e9e8832a425f096ef3c53c9824`. SQLite 3.49.1, 4,096 B pages, cache_size −2000. For each width the probe traced the two SELECTs for every match, closed the writer and replayed all 14 statements through a fresh read-only C API connection. It verified the layout and body hashes on every response. Counts below are for seven records in Saved order and the immediate repeat.

| Width | First hits | First misses | Repeat hits | Repeat misses |
|---|---:|---:|---:|---:|
| Whole | 41 | 11 | 49 | 0 |
| 1 | 37 | 15 | 49 | 0 |
| 2 | 39 | 13 | 49 | 0 |
| 4 | 40 | 12 | 49 | 0 |
| 8 | 40 | 12 | 49 | 0 |

The single-frame layout had more pager misses on this small first traversal despite the lower decoded byte count. These counters cover the pager cache. They do not account for every direct or overflow read and cannot be multiplied by page size to infer physical drive traffic.

## Decision boundary

The raw reports identify their own commit and tree. The later directory split retains the same simple layout at the tested sizes. The 25,000-ID index regression uses synthetic rows only. Its large-directory path has no claim to a 25,000-match Saved integration. `test_evidence.py` compares the independently generated reports and all input digests. The evidence supports further read-only work within X. It grants no integration, migration, Portable change, calibration, tournament rights, or release approval. See [ADR X-01](ADR.md) for staging and rollback.
