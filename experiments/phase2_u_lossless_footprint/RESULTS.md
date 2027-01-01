# U · lossless footprint results · 1 January 2027

**Retain stock.** The hybrid crossed the exploratory 25% threshold in both
short cases. Shared bases made the affected reads more expensive. UC4 is the
simpler independent candidate to keep for further evaluation. There is no
measurement of these codecs on the five-season FAX database.

[Reproduce](README.md) · [Offline ledger](evidence/report.html) ·
[Format](FORMAT.md) · [Decision and migration risks](INTEGRATION.md)

## Closed file sizes

Each column uses one frozen stock file across all arms. The reference is
the actual I1 L5 compressed content-addressed file. The stock capsule with
the same metadata, table rebuild policy and VACUUM had exactly the original
file length in each case. Each other arm includes its version, typed
inventory, per-frame dictionaries, links, index pages and unused space.
WAL, SHM and freelist were zero. Sizes exclude optional external evidence
and the 32-byte binary receipt (64 hex characters) that must be retained
separately for a capsule. A receipt per file changes neither conclusion.

| Mode | W52 B | Saved | W61 B | Saved |
| --- | ---: | ---: | ---: | ---: |
| Stock | 5,431,296 | — | 897,024 | — |
| UB1 · stable edges and preset dictionary | 5,353,472 | 1.43% | 847,872 | 5.48% |
| UT1 · repeated tokens | 5,029,888 | 7.39% | 786,432 | 12.33% |
| UC1 · 1 MiB field streams | 4,059,136 | 25.26% | 720,896 | 19.63% |
| UC4 · 4 MiB field streams | 3,780,608 | 30.39% | 692,224 | 22.83% |
| Hybrid · UC4 plus small stock-base links | 3,715,072 | 31.60% | 647,168 | 27.85% |

The hybrid's stock-to-candidate ratios were 1.462× and 1.386×. The
[W52](evidence/pages52.json) and [W61](evidence/pages61.json) inventories
reconcile body, other SQL payload, unused space and page overhead. Hybrid
saved 65,536 B over UC4 in W52, of which 53,271 B were stored bodies. W61
saved 45,056 B more, of which 25,047 B were bodies and 19,846 B were unused
space. This dependence on page occupancy makes the smaller sample a weak
basis for forecasting. Compare outputs on the same SQLite build.

## Where the bytes went

| Quantity | [W52](evidence/w52.json) | [W61](evidence/w61.json) |
| --- | ---: | ---: |
| Unique blobs / revisions / branches | 155 / 21 / 3 | 114 / 10 / 1 |
| Distinct slot bodies / matches / rallies | 7 / 48 / 2,522 | 3 / 7 / 328 |
| All stored / canonical body bytes | 5,215,492 / 45,884,414 | 758,484 / 6,090,792 |
| Slot stored / canonical bytes | 4,244,017 / 40,157,135 | 548,759 / 5,103,647 |
| SQL payload / unused / page overhead | 5,309,011 / 113,453 / 8,832 | 803,370 / 90,804 / 2,850 |
| Of which overflow pages | 5,042,176 | 655,360 |
| Unexplained file bytes | 0 | 0 |
| Bytes per match / rally / revision | 113,152 / 2,154 / 258,633 | 128,146 / 2,735 / 89,702 |
| Bytes per published week / initial player | 1,086,259 / 42,432 | 224,256 / 37,376 |

X's PaddedPairCase published 40 matches and 2,148 rallies. The additional
eight matches are from a different future. The generated Main published
7 matches and 328 rallies. The player/week normalizers are 128/5 and 24/4.
These are whole-file averages including setup, evidence and all futures.
The X builder ran real engine commands with deterministic fixture IDs.
The original X results used a different engine pin. The W52 view digest
differs, so we compare each recovered view only against its own I1 original.

Counting stored bodies once per recognized revision reference gives
37,083,412 and 3,441,308 B. On [W52](evidence/sharing52.json), 99 bodies
were shared across branch owners and 68 across five Saved weeks. Counting
each body once per branch would already overstate disk usage by 7,459,528 B.
Counting once per week would overstate by 5,096,104 B. These are overlapping
counterfactuals. On [W61](evidence/sharing61.json), 45 bodies were shared
across four weeks. Two bodies (3,013 B) are outside the recognized walk,
consistent with X's recovery note. Both survived reconstruction. Each
fixture has just one season group. Cross-season body reuse remains unknown.

The [W52](evidence/anatomy52.json) and [W61](evidence/anatomy61.json)
diagnostics count original lexical bytes after verifying stock serialization.
W52 slot keys consumed 21,278,781 B across 1,337,467 occurrences and 561
distinct names. The 529,650 decimal lexemes included 164,777 distinct
spellings. Lowercase 64-hex strings, immediate _id values, literals and
other strings are separate lexical buckets, not semantic claims of identity
or randomness. Within-slot repeat occurrences consumed 33,091,235 B, versus
787,511 B of first occurrences in a slot already seen in an earlier slot.
The category and exact token both have to match. The diagnostics retain
sets of all distinct tokens and are limited to these small fixtures.

Another partition of those same W52 bytes gives 25,514,850 for rally,
8,487,705 for stamina and 3,486,567 for timeline log values. The rest is
2,668,013 B. These are raw sizes. A compressed byte can depend on several
fields. A large raw name count alone does not measure removable bytes.
UT1's modest disk gain supports this distinction. UC1 moves repeated
field values together, keeping all original digits and positions. The
[window probe](evidence/windows.json) found 3,568,243 / 2,968,204 /
2,685,052 B of W52 slot bodies for 256 / 1,024 / 4,096 KiB blocks.
That result motivated the separately tagged, verified UC4.

## Integrity evidence

* Original X generator, all four initial controls and both follow-ups
  completed with exit 0. [W52](evidence/proof52.json) and
  [W61](evidence/proof61.json) show exact typed table, canonical byte and
  original envelope comparison, including the UB1 negative control.
  All reported repacked counts are zero.
* UT1 and UC1 were selected first. UC4 and hybrid subsequently passed the
  same continuation checks on each calendar. See [UC4 W52](evidence/wide52.json),
  [UC4 W61](evidence/wide61.json), [hybrid W52](evidence/hybrid52.json),
  [hybrid W61](evidence/hybrid61.json). Restore into the original schema,
  Replay the longest lineage, Fork, Restore, play, Save, reopen, compare
  ordered matches and replay the new branch. Trace comparisons used all
  bytes before recording only sizes and digests. W52 had 20 then 15 Replay
  steps, 10 new matches, 536 rallies, 73,484,812 trace bytes. W61 had
  11 then 12 steps, 4 new matches, 209 rallies, 10,808,204 trace bytes.
* UC4 native output also matched Python's frame and fallback decisions on
  every original blob. Hybrid was restored by the Python reference. The
  engine exercised only reconstructed stock files. No raw careers or
  temporary domain traces are published.
* Early failures included quoted DDL after a table rename and missing
  locator table recreated empty. Exact schema checks, the stored inventory
  and original schema reconstruction corrected both. A corrupt-frame test
  initially missed the actual zlib exception and failed 1/58. It now checks
  rejection and absence of an output. A failed hard-link publish is injected.
  No claim of device power-loss recovery follows.

## Latency and cost

Linux 6.18.64, AMD EPYC 9V74, quota 4 CPUs, 16 GiB cgroup, CPython 3.11.16,
SQLite 3.53.1, zlib 1.3.2 and GCC 14.2. Run each comparison serially,
one interpreter per arm. A/A two controls followed by ABBA and BAAB
(n=4 per paired arm). Timings are wall medians in ms. Parent samples
single-process workers every 50 ms. Startup and initial fixture preflight
are outside timers. The source and OS page cache can be warm. No tail
quantile is estimated. See raw series for every CPU time, sample SD,
range, process exit and resource high-water observation.

| W61 series | Stock / candidate slot | Stock / candidate three slots | All bodies | Full reconstruction |
| --- | ---: | ---: | ---: | ---: |
| [UC1 Python](evidence/python.json) | 7.0 / 70.7 | 12.6 / 113.8 | 15.8 / 118.5 | 1,452 / 1,612 |
| [UC1 native read](evidence/native.json) | 7.1 / 8.6 | 12.6 / 12.4 | 15.9 / 18.2 | 1,423 / 1,638 |
| [UT1 native read](evidence/native.json) | 6.9 / 8.6 | 12.8 / 15.1 | 15.9 / 18.9 | 1,484 / 1,500 |
| [UC4 native](evidence/fast.json) | 7.5 / 12.6 | 13.1 / 15.4 | 16.6 / 20.1 | 1,459 / 1,575 |
| [Hybrid native](evidence/hybrid.json) | 7.6 / 10.6 | 12.5 / 19.9 | 16.1 / 22.8 | 1,624 / 1,612 |

The W61 read timers include indexed lookup, inflation, reconstruction,
digest and UTF-8. Full reconstruction includes writing a new stock database,
checking original inventory and running the independent accounting CLI logic.
Stock here is the comparable stock-envelope copy path. For UC4 median CPU
was 203.5 ms to make the lab copy, 20.1 ms to decode all bodies and
1,560.1 ms to reconstruct. Median wall to make the copy was 203.6 ms
versus 23.3 ms for the stock copy. This comparison includes reading,
re-encoding, comparison and VACUUM. It is not a measurement of stock Save.
Hybrid batch SD was 17.3 ms with one 53.3 ms sample. Do not rank small
differences across series. UC4 A/A one-slot median was 8.7 ms, SD 2.3 ms.

UC4 sampled process peaks were 166,416 KiB RSS and 160,806 KiB PSS.
Hybrid peaks were 167,360 and 161,751 KiB. Cgroup memory readings include
other activity and page cache (about 3.5 GB). Sampled work-directory
highs for UC4 and hybrid were 1,761,864 and 1,573,920 B, excluding the
source. Journals can be transient. DELETE mode left no WAL. Peaks can fall
between samples. These measurements do not set safe disk reservations.

[W52 original series](evidence/query.json) and [UC4 follow-up](evidence/fastquery.json)
use the same known first slot (6,959,752 canonical B). Each batch reads
one slot, invokes the stock checkpoint-event decoder and serializes the
first one or four match details. Timed outputs were compared to originals.
The single result always precedes the four-result timer. Compare paired
arms within the same operation. Allocation and collection order can make
the second timer shorter. This does not measure branch lookup or Saved API p95.

| Pair | One detail | Four details | Encode one whole slot |
| --- | ---: | ---: | ---: |
| Stock / UT1 | 599.6 / 597.3 | 450.5 / 469.9 | 71.8 / 175.6 |
| Stock / UC1 | 599.3 / 600.3 | 451.6 / 464.1 | 74.5 / 219.1 |
| Stock / UC4 | 604.7 / 582.1 | 460.1 / 433.5 | 72.7 / 83.0 |

UC4's one-detail sample SD was 13.0 ms vs 27.0 ms stock, with 53.6 ms
A/A SD. No latency win is established. The [separate profile](evidence/profile.json)
motivated accelerating only the field scanner and mask expansion. The
[same-width encoder comparison](evidence/encoder.json) isolated UC4
Python 223.6 ms (SD 5.4) vs C++17 84.5 ms (SD 8.0), 2.65× at identical
frame bytes, including binding, copies and zlib. One-time library loading
is inside a fresh worker. This justifies retaining the native experiment.

### Cost of the extra base

[W52](evidence/links52.json) reads the same 89 affected small bodies per
pass. Ten warm passes per process averaged before taking the four-process
median give 2.06 ms UC4 versus 3.98 ms hybrid. Uncached references request
103,683 B from ten stock anchors. [W61](evidence/links61.json) had 71
affected bodies, 12 anchors, 54,655 B and 1.47 versus 2.54 ms. The anchor
byte count is logical traffic, not physical I/O. Both arms verify SHA.
The dependency cost is measurable even when the file is in cache.

## Existing FAX evidence and capacity

[Verified ZIP aggregates](evidence/fax.json) come from run 52846958979,
artifact 18282813937, 10,541 bytes. GitHub digest and ZIP CRC matched.
No separate manifest was present. Workflow head b4b75efc2 differs from I1
only by its workflow. All six season rows bind I1 and S5 agrees with the
final head and pre-checkpoint file. S0 complete=false, S1–5 true. The
wrapper requires all six. **Overall FAIL** despite 26,290 persisted matches
and 380 confirmed editions. The process JSON has no return code.
The reason S0 was incomplete remains unverified.

[Measurement code](https://github.com/Jasmetk0/squash-tour-beta/blob/836e2281ea38ac667b2d9be35febacff4c8d0d9d/tools/measure_gen2_long_career.py)
includes indexes in table sizes. Its dbstat view includes committed WAL
pages. S5 main 4,011,352,064 B plus WAL 11,033,392 B became 4,014,288,896 B
with WAL 0. Signed differences between main and dbstat are explicit.
The S1→5 main increase was 3,159,597,056 B. The blob family grew by
3,141,697,536 B, approximately 99.43% of that increase. This locates growth
inside the blob family. It does not distinguish its slot shares, page waste,
compression level or duplicate substructure without the database itself.
The small cases suggest slot data dominates. They cannot prove that for FAX5.

Average main growth S1→5 was 753.31 MiB per season. Add the minimum,
mean or maximum of the four observed deltas to S5 for each subsequent year.
These are conditional sensitivity bounds, not confidence intervals.
An illustrative 25% reduction applies only to future mean additions in
the last column.

| FAX seasons | Low GiB | Mean GiB | High GiB | Future additions × 0.75 GiB total |
| --- | ---: | ---: | ---: | ---: |
| 25 | 18.38 | 18.45 | 18.53 | 14.77 |
| 50 | 36.69 | 36.84 | 37.01 | 28.56 |
| 100 | 73.30 | 73.62 | 73.99 | 56.15 |

A 50% larger future growth rate would instead reach 108.57 GiB at 100.
Branches, changing populations, compaction, backup copies and policies can
all move the result. For ATP, use annual match-volume ratio × effective
stored bytes per match ratio × 753.31 MiB as a workload sensitivity only.
The bytes ratio includes other overhead amortized over matches. At 1.5×
the matches, ratios 0.8 / 1 / 1.25 give approximately 88 / 110 / 138 GiB
of additions over 100 seasons, before setup or backups. Those ratios are
hypothetical. No ATP format, loss of detail or LT-13 decision is assumed.

[Reduced scale test](evidence/scale.json) writes actual SQLite files at
1/5/10/25/50/100 synthetic steps. Seven complete W61 match documents rotate
inside an ordinal wrapper, one match per synthetic season, for 69,754,789
raw B at 100. Every insertion and the oldest and newest records after
reopen were verified. At 100 the closed totals including digest index were
7,503,872 B stock, 6,688,768 B UT1 and 5,165,056 B UC1. Hard caps were
1 GiB address space and 64 MiB per database, one temporary database at a
time. Peak RSS was 170,208 KiB. This isolates representation scaling.
It exercises neither a hundred sporting seasons nor a growing L5 graph.
