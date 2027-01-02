# U2 · Linux results · 2 January 2027 · integration HOLD

**Retain stock for working data.** Both native variants preserved the verified
history. Both saved the same number of SQLite pages. UC4 took less time to
encode than UA1 on both regenerated inputs. Neither reached the exploratory
write goal of 1.10 times stock. Treat UC4 as a cold archive research candidate.

## Tested revision and evidence

[One authorized job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/53292610624/job/165040248393)
ran from 11:43:58 to 12:07:19 UTC on Ubuntu 24.04, attempt 1.
[Workflow](https://github.com/Jasmetk0/squash-tour-beta/blob/8b73e1af0e26f3ef8ab6ff7ca3f0c7d131d5cbca/.github/workflows/u2-2498-10c5753e.yml)
`8b73e1af0e26f3ef8ab6ff7ca3f0c7d131d5cbca` checked out
[`10c5753e39f3a3315c765b16b1c4797bd7b620c3`](https://github.com/Jasmetk0/squash-tour-beta/commit/10c5753e39f3a3315c765b16b1c4797bd7b620c3) directly.
The separate I1 worktree used `836e2281ea38ac667b2d9be35febacff4c8d0d9d`,
X `5d4b5d905272a063625f0c1383f2cf9d913aaf51` and the unmodified U subtree.
This was the owner's single exception to the cloud-only protocol. No
additional run or retry is authorized. Later commits do not inherit this PASS.

[Aggregate log extract](evidence/actions-53292610624.json) retains all 49 exit
entries, including nested commands, tool versions, receipts, continuation
digests, summaries, sample variances, fallback fractions and native counters.
All exit codes were zero. Full worker observations are in the temporary
[artifact](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/53292610624/artifacts/18465155647) through 9 January UTC.
No databases, raw traces or binaries are included. GCC 13.3.0 and Clang 18.1.3
passed C++17, ASan/UBSan and identical cross-build output with zlib 1.3.
Python 3.12.10, SQLite 3.45.1. The native driver checked 19 inputs across
three strategies and 1,309 mutations, 948 rejected in agreement with U.
The six unittest invocations ran 6, 6, 2, 6, 9 and 9 cases respectively.
Windows and MSVC remain untested.

## Equality on newly generated X/I1 fixtures

| Scenario | Stored matches / rallies | Branches | New matches / rallies per continuation | Trace bytes | Repacked before / after |
| --- | ---: | ---: | ---: | ---: | ---: |
| W61 | 7 / 328 | 1 | 4 / 209 | 10,808,204 | 0 / 0 |
| W52 | 48 / 2,522 | 3 | 10 / 536 | 73,484,812 | 0 / 0 |

Both inputs have fresh file receipts. The published W52 view has 40 matches
and 2,148 rallies. The table counts the entire stored inventory. The original
and three independent reconstructions (stock, wide, adaptive) matched on
canonical bytes, compressed envelopes, typed rows and the full continuation
trace including rally detail. Original-root Replay, Fork, Restore, a slot,
Save, restart and subsequent Replay all passed. A transformed object was
verified through the index for each fixture. Source receipts remained unchanged.
Physical SQLite page layout can change during reconstruction.

## Closed file costs

| Input | Original B | Stock copy B | UC4 and UA1 B | Saving vs original | Saving vs copy |
| --- | ---: | ---: | ---: | ---: | ---: |
| W61 | 897,024 | 888,832 | 684,032 | 23.744% | 23.041% |
| W52 | 5,431,296 | 5,439,488 | 3,792,896 | 30.166% | 30.271% |

Times in seconds are medians, stock copy / candidate. Pack and unpack include
verification and publication. CPU uses the CLI process clock. The final
column gives the sampled peak RSS / PSS in MiB across that candidate's
pack and unpack process trees. The largest sampled proof tree used
655.61 MiB RSS on W52, separate from the timed conversion pairs.

| Input | Variant | Pack wall | Pack CPU | Unpack wall | Unpack CPU | RSS / PSS |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| W61 | wide | 1.973 / 2.321 | 1.872 / 2.220 | 1.984 / 2.303 | 1.884 / 2.203 | 194.30 / 174.54 |
| W61 | adaptive | 2.002 / 2.421 | 1.885 / 2.319 | 1.990 / 2.321 | 1.890 / 2.218 | 194.46 / 174.69 |
| W52 | wide | 4.519 / 7.201 | 4.401 / 7.089 | 4.481 / 6.902 | 4.367 / 6.787 | 259.89 / 240.36 |
| W52 | adaptive | 4.505 / 7.786 | 4.383 / 7.674 | 4.493 / 6.944 | 4.377 / 6.826 | 259.85 / 240.34 |

## Verified codec operations

Each series ran serially with an A/A control, then ABBA and BAAB in fresh
workers. Medians below use four stock / four candidate observations per
variant, in ms. The two paired ratios per operation are in the JSON.
There are too few samples to report p95. Legacy is CP-005 Python UC4,
wide is native UC4 and adaptive is native UA1. Savings and fallback weights
use actual compressed stock bytes. The encoding timer includes regeneration
of the stock envelope in both arms. Decode includes byte and digest checks.
Recreating the original envelope is timed separately. For W52 wide that
additional step took 500.27 ms at the median.

| Input | Variant | Encode | Decode | Read one | Read three | Body saving | Stock fallback by bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W61 | legacy | 68.53 / 293.92 | 17.48 / 139.34 | 2.696 / 29.750 | 11.834 / 129.767 | 27.394% | 12.51% |
| W61 | wide | 68.30 / 143.45 | 17.35 / 16.97 | 2.649 / 2.898 | 11.642 / 11.013 | 27.394% | 12.51% |
| W61 | adaptive | 68.64 / 235.06 | 17.34 / 15.45 | 2.666 / 2.719 | 11.665 / 10.996 | 27.406% | 12.51% |
| W52 | legacy | 500.37 / 2171.59 | 120.34 / 1047.38 | 5.461 / 57.843 | 41.715 / 407.811 | 31.984% | 2.35% |
| W52 | wide | 507.05 / 1063.13 | 120.05 / 119.63 | 5.482 / 5.570 | 41.435 / 42.765 | 31.984% | 2.35% |
| W52 | adaptive | 504.83 / 1657.50 | 119.39 / 119.85 | 5.411 / 5.538 | 41.575 / 41.202 | 31.988% | 2.31% |
| 1 MiB | wide | 18.35 / 42.30 | 4.25 / 4.56 | 0.241 / 0.264 | 2.954 / 3.056 | 9.866% | 25.76% |
| 1 MiB | adaptive | 18.68 / 58.12 | 4.47 / 4.52 | 0.245 / 0.268 | 2.984 / 3.077 | 9.865% | 25.76% |
| 32 MiB | wide | 547.20 / 1334.79 | 128.10 / 131.04 | 0.257 / 0.308 | 2.993 / 3.168 | 14.861% | 1.97% |
| 32 MiB | adaptive | 545.61 / 1877.14 | 129.23 / 130.90 | 0.258 / 0.317 | 2.945 / 3.161 | 14.861% | 1.97% |
| 100 MiB | wide | 1710.98 / 4165.13 | 398.66 / 404.95 | 0.254 / 0.311 | 3.031 / 3.178 | 14.962% | 1.58% |
| 100 MiB | adaptive | 1684.33 / 5819.42 | 396.13 / 400.76 | 0.253 / 0.304 | 2.964 / 3.129 | 14.962% | 1.58% |

The read probes are warm, fixed slots in digest order on I1. Synthetic
probes use the same prefix at different sizes. These do not measure random
disk seeks. W61 wide read-one ratios spanned 1.084–1.172. The 100 MiB wide
pair reached 1.209–1.237. Neither supports a uniform 10% read bound.

The 1 MiB series used training inputs. Held-out 32 and 100 MiB share a prefix.
Sampled peak RSS/PSS in MiB across stock and candidate workers plus monitor
rose from 94.82/75.38 to 96.81/77.29 for wide, and 93.75/74.15 to
94.91/75.54 for adaptive. The 25 ms sampling interval can miss peaks.
The larger series measures 100 MiB per worker, with roughly 14.96% savings
for both variants. The 5/25/50/100-season FAX5 projections below remain
capacity scenarios only. No full season, cold-cache or physical laptop test ran.

## Engineering decision

In separate native profiles W52 wide used 140 zlib calls (396.01 ms in
compression) and adaptive used 300 (972.97 ms). W61 used 98 (52.07 ms)
and 204 (137.06 ms). Adaptive saved only about 0.004 percentage points
of W52 body bytes over wide. On W61 91.23% of objects fell back to stock,
representing 12.51% of stock bytes. The priority is to bound work on losing
trials while preserving the original-envelope check, winner order, typed
inventory, independent reader and full domain proof. No integration change.

## Prior evidence at the original handoff

The following ledger records the earlier session before the owner authorized
the single job. The measurements above supersede its pending Linux entries.

### Historical evidence ledger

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

## Pending decision at the original handoff

Measure the same closed inputs and the reserved synthetic split before
ranking UA1. Include the extra trial deflates, prefix scan, zlib recreation,
typed verification, graph walk, binding copies, page rounding, recovery and
fallback frequency in that decision. The prefix rule is uncalibrated.
Prefer stock for working data. A cold-storage case needs measured space
savings, tolerable verified read and recovery tails, and repeatable parity.
No season or player-facing speedup is established.
