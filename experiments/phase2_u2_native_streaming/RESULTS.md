# U2 · interim results · integration HOLD

**Retain stock.** U2 has no native timing, engine parity or compiler
acceptance result. The saved cloud configuration was discoverable, but
this session had no remote command executor. The local machine and Actions
were excluded. See [reproduction](README.md) and [restart](RESUME.md).

## Evidence ledger

| Scope | Status | What ran |
| --- | --- | --- |
| Repository | Checked | GitHub readback of all 32 U2 files through f579c2f6. Seven commits, all additions in this experiment, zero push workflow runs returned. |
| JS calculations | PASS | Re-evaluated the committed scripts from GitHub in an isolated V8 context with in-memory inputs and captured output. baseline, capacity, model and vectors matched the four JSON files byte for byte. No shell process or exit code. |
| Lexical model | PASS | [3,222 inputs](evidence/model.json), 104,912 candidate hits, 4,358 layouts, four FF bypasses. Compared recognition against a separate regex and checked mask and stream lengths. |
| Handcrafted wire cases | PASS in JS | [16 vectors](evidence/vectors.json) with stored DEFLATE blocks. Separate parser verified the member length, complement and Adler-32. Six reconstructed exactly. Ten malformed column payloads rejected. |
| Python, Bash and Node CLIs | NOT RUN | Syntax, packaging, exit codes and runtime behavior remain unverified. JS used an in-memory module harness. |
| GCC and Clang, ASan and UBSan, ABI, cross-build bytes | NOT RUN | No compiler or toolchain versions measured in this session. MSVC and Windows NOT RUN. |
| New I1 corpus, CLI, interrupted copy, domain oracle | NOT RUN | No new SQLite copy, manifest, proof, sporting trace or replay executed. |
| New U2 time, memory, disk, profiles, scaling | NOT RUN | No samples or exit codes. [Machine-readable ledger](evidence/status.json). |

The first aggregate check assumed the W61 observation field closed_bytes
always described the source. It failed. U recorded the **capsule** size
there. The corrected calculation checks that field against capsule_bytes
and requires the restored size to equal the original. This was an analysis
error, with no change to U or its observations.

## Prior U results recalculated, no new career run

[Derived JSON](evidence/baseline.json) reads the individual CP-005
[W61 file trials](../phase2_u_lossless_footprint/evidence/fast.json),
[W52 detail trials](../phase2_u_lossless_footprint/evidence/fastquery.json),
[encoder pair](../phase2_u_lossless_footprint/evidence/encoder.json),
page balances and input receipts. W61 recorded AMD EPYC 9V74, Linux
6.18.64, four-CPU quota, 16 GiB cgroup, Python 3.11.16, SQLite 3.53.1 and
zlib 1.3.2. These versions belong to the historical W61 run only.
Small generated fixtures have 48 matches on W52 and seven on W61.

| U time, wall ms | Stock median | UC4 median | ABBA B/A | BAAB B/A |
| --- | ---: | ---: | ---: | ---: |
| W61 verified archive copy | 23.26 | 203.55 | 9.966 | 7.952 |
| W61 one slot | 7.45 | 12.57 | 1.427 | 1.950 |
| W61 three slots | 13.08 | 15.36 | 1.208 | 1.159 |
| W61 decode all | 16.55 | 20.13 | 1.255 | 1.152 |
| W61 full stock recovery | 1,459.47 | 1,574.63 | 1.035 | 1.107 |
| W52 encode one slot | 72.70 | 83.02 | 1.146 | 1.136 |
| W52 one detail | 604.70 | 582.07 | 0.931 | 1.009 |
| W52 four details | 460.09 | 433.54 | 1.008 | 0.933 |

Four timed samples per arm, two stock A/A controls, quartet ratios of summed
times. CPU, sample variance and A/A values are in JSON. No p95 claim.
W61 UC4 would have to remove 4.37 ms from the one-slot median to reach
110% of stock. The corresponding W52 encoder gap is 3.05 ms. Neither
detail series improved consistently across both orders. W52 separate pure
Python/native UC4 medians were 223.61/84.50 ms at identical frame digest.
One cannot subtract results across different pairs to predict a new time.

On W52 the original closed file was 5,431,296 B and UC4 3,780,608 B.
Body savings of 1,668,323 B lost 17,635 B to other payload and page layout.
On W61 the two files were 897,024 B and 692,224 B. Other bytes absorbed
2,925 B of 207,725 B body savings. W61 needed a further 19,456 B for 25%
before page rounding. Observed savings were 30.39% and 22.83%. Stock and
UC4 trade size for latency. The extra cost of a base read rules out assuming
the earlier hybrid is a free improvement. U2 has no shared base mode.

## Capacity with no full-season simulation

[Scenarios](evidence/capacity.json) use the four successive S1–5 main-file
increments from [U FAX5](../phase2_u_lossless_footprint/evidence/fax.json).
S0 was incomplete, overall **FAIL**. The increase was 3,159,597,056 B,
99.43% attributed to the blob family including indexes. There are no
individual body measurements for this workload. Use the S5 pre-checkpoint
main size of 4,011,352,064 B consistently. Mean subsequent growth is
753.31 MiB per independent tail per season.

| Logical seasons | Stock GiB | Hypothetical cold GiB | Stock and backup | Add cold stage | Add restored proof |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 3.736 | 3.736 | 7.472 | 11.208 | 14.943 |
| 25 | 18.449 | 14.771 | 36.898 | 51.668 | 70.117 |
| 50 | 36.840 | 28.564 | 73.680 | 102.244 | 139.085 |
| 100 | 73.623 | 56.151 | 147.245 | 203.396 | 277.019 |

Only future increments get a hypothetical 25% discount. The last three
columns are cumulative simultaneous space, before journals, WAL, scratch
and filesystem overhead. At 100 seasons, a 1.5× future growth scenario
reaches 108.566 GiB stock. Three independent post-S5 tails reach 213.396 GiB
at the original rate, or 318.227 GiB at 1.5×. This sensitivity explores
changes such as a larger active population. No population elasticity,
branch-sharing ratio or probability distribution was inferred. The converter
does not admit files of those sizes.

## Pending decision

Measure the same closed inputs and the reserved synthetic split before
ranking UA1. Include the extra trial deflates, prefix scan, zlib recreation,
typed verification, graph walk, binding copies, page rounding, recovery and
fallback frequency in that decision. The prefix rule is uncalibrated.
Prefer stock for working data. A cold-storage case needs measured space
savings, tolerable verified read and recovery tails, and repeatable parity.
No season or player-facing speedup is established.
