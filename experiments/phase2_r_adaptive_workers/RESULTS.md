# R5 · Results and review

**Decision for #2492 · Retain stock. Integration HOLD.** These treatments can avoid waste and use real workers. The experiments do not establish a robust net benefit from moving the launch later or paying for a predictor. A rollout would also change when the application competes for memory. Treat the policy, worker guards and measurements as a lab only.

## Experiment

* Engine `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`. Matched comparisons use lab `ee47283f2a22b1901e88769ed0d7d68d8f50b43c`. R5 publication adds offline analysis and evidence. See [manifest](evidence/manifest.json), [commands](README.md) and [version-specific measurements](PROFILE.md).
* Windows 10 build 19045, i7-9750H, 12 logical CPUs, 16227 MiB installed usable memory, CPython 3.12.10. Windows x64 Zig/Clang 0.14.1 compiler SHA-256 `1ddf230367e07738c4a769eae66c1db7469e37bd520e81c86356453d0db2b9fd`. Source digest `667650b784118567fef4710c2cc56ef172214c2821bed720a69e2e94fa09bbe6`. The actual imported `_g2_canonical.cp312-win_amd64.pyd` SHA-256 was `ac4dc2c036500643ed3364648e693e102016bc5409a96689a12fe8b07afd26fe`. Only Zig rows contain this extension. Python fallback uses a separate archive. Profiled child traces check the native RNG binding and hash when a worker packs a result. In unprofiled legs the explicit import probe runs in the parent.
* Real Cup and FAX use L5 through SQLite. The BO5 batches use the real frozen worker path without the database. Only the R2 replay is a simulator. All policies are trained or parameterized on bank 802 before testing on 804. Cup seeds are world-generation inputs. The synthetic bank labels refer to deterministic indices of distinct contexts.
* Each balanced series contains serial, A, stock, B, then B, stock, A, serial. Each arm gets two fresh Windows Jobs. There is no discarded warmup. Same engine and profile switches, matched input and fit, 20 ms requested polling. Only adaptive legs install the guard and policy. Parent-side digest rechecking and differences in launch timing are both in the treatment. Changing memory headroom can change actual admission across modes. No artificial memory was granted.
* Two observations per cell can expose reversals but cannot estimate a tail reliably. No p95 below 20 observations. Each cold wall includes Python startup, imports, workload, evidence reads and teardown. Archive generation and validation, FAX construction and copying to each fresh directory occur outside the timed Job. The supervisor runs legs sequentially. Background load is uncontrolled. The paired order mitigates simple drift. It cannot remove competing CPU, I/O, memory or thermal effects.

## Balanced comparisons

All times in ms. Variance is sample variance of cold wall in ms². Op is the median sum of timed commands or frozen batches. CPU values are medians. Memory maxima over both runs show sampled summed working sets, sampled private usage and peak Job commit separately. Working sets can double count shared pages. Spawn and Accepted are totals across both legs. Scheduler is median partial policy and maintenance time. It excludes some shutdown, dispatch and validation costs. Zero for stock and serial means no R decision timer. Other cores estimates median external busy logical cores from host busy time less Job CPU over wall.

### fax1 · zig · 2030001

| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| serial | 27936 / 47037 | 37486 | 182414374 | 13566 | 36023 / 0 | 620 / 617 / 619 | 0 | 0/64 | 0.00 | 6.9 |
| A | 28349 / 35992 | 32170 | 29210326 | 10483 | 31906 / 0 | 621 / 619 / 619 | 0 | 0/64 | 0.68 | 5.9 |
| stock | 25808 / 27383 | 26596 | 1239774 | 9206 | 26234 / 3039 | 616 / 609 / 615 | 2 | 32/64 | 0.00 | 4.2 |
| B | 26060 / 27497 | 26779 | 1033065 | 9581 | 26703 / 7852 | 748 / 677 / 686 | 7 | 34/64 | 1.20 | 4.3 |

### medium · zig · 804

| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| serial | 11052 / 10437 | 10745 | 189046 | 6979 | 10547 / 0 | 353 / 344 / 346 | 0 | 0/128 | 0.00 | 4.4 |
| A | 11316 / 14932 | 13124 | 6536478 | 5652 | 12352 / 7516 | 663 / 594 / 595 | 4 | 50/128 | 0.82 | 5.1 |
| stock | 9198 / 12944 | 11071 | 7018978 | 6756 | 9906 / 8898 | 608 / 539 / 539 | 4 | 57/128 | 0.00 | 5.7 |
| B | 14021 / 15583 | 14802 | 1218636 | 6272 | 13641 / 6859 | 594 / 540 / 542 | 3 | 50/128 | 0.85 | 6.4 |

### large · zig · 804

| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| serial | 16398 / 22481 | 19440 | 18502477 | 14837 | 19195 / 0 | 592 / 583 / 584 | 0 | 0/256 | 0.00 | 4.0 |
| A | 12655 / 17171 | 14913 | 10199010 | 7210 | 11734 / 18680 | 874 / 808 / 809 | 6 | 227/256 | 1.27 | 3.8 |
| stock | 9995 / 22331 | 16163 | 76088064 | 10738 | 14461 / 10672 | 819 / 753 / 753 | 4 | 121/256 | 0.00 | 4.6 |
| B | 12755 / 15353 | 14054 | 3377052 | 5857 | 11422 / 20422 | 876 / 810 / 812 | 8 | 227/256 | 1.18 | 3.5 |

### cup · zig · 802

| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| serial | 19924 / 10201 | 15062 | 47265987 | 1217 | 12406 / 0 | 231 / 219 / 221 | 0 | 0/6 | 0.00 | 8.1 |
| A | 17525 / 13892 | 15709 | 6596164 | 1438 | 13664 / 0 | 231 / 220 / 221 | 0 | 0/6 | 3.43 | 9.3 |
| stock | 17283 / 14205 | 15744 | 4737045 | 1431 | 13656 / 0 | 231 / 219 / 221 | 0 | 0/6 | 0.00 | 9.4 |
| B | 14958 / 16202 | 15580 | 773207 | 1289 | 13719 / 0 | 231 / 219 / 221 | 0 | 0/6 | 3.71 | 9.6 |

### cup8 · zig · 802

| Mode | Cold 1 / 2 | Median | Variance | Op | Parent / child CPU | WS / private / commit MiB | Spawn | Accepted | Scheduler | Other cores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| serial | 11533 / 11544 | 11538 | 67 | 1701 | 11203 / 0 | 254 / 244 / 247 | 0 | 0/14 | 0.00 | 5.5 |
| A | 14581 / 11345 | 12963 | 5237837 | 1873 | 12508 / 0 | 255 / 248 / 248 | 0 | 0/14 | 4.52 | 6.6 |
| stock | 15237 / 12397 | 13817 | 4031327 | 2039 | 13031 / 2672 | 434 / 381 / 381 | 3 | 0/14 | 0.00 | 6.4 |
| B | 12402 / 11096 | 11749 | 853373 | 1353 | 11312 / 0 | 254 / 245 / 248 | 0 | 0/14 | 2.88 | 5.7 |

## Interpretation

### Short operations

The eight-player Cup has three matches and 130 rallies. All eight timed runs stayed in the parent, including stock. The first serial wall was almost twice its reverse-order partner. This measures a noisy serial fallback. In the 48-player Cup, four, two and one matches in successive slots produced 319 rallies. Stock admitted no child in one leg and three in the other. Those three used 5344 ms of combined CPU with zero accepted matches. A and B launched none. B was close to serial on median cold wall. A was 1425 ms slower than serial. Even saving all launches did not consistently recover serial speed.

The last Cup8 Preview/Execute/Save took 362/410 ms serial, 437/515 stock, 365/348 A and 282/277 B. This is a different fixture and timing boundary from Y2. The stock process had started work on earlier commands. Use the complete cold wall to avoid treating moved costs as gains. The [R0 pilot](README.md) independently found zero accepted work after two stock launches on each backend.

### Synthetic 64 and 128

The 64-match bank retained 3597 rallies per run. In the first arm set A had the shortest operation at 4357 ms against stock 5055 ms. It still lost on cold wall by 2118 ms. Stock accepted 57 with four helpers, A 50 with four, B 50 with three. None admitted helpers in the reverse set. Serial won that set. A cold median was 18.5% slower than stock, B 33.7% slower.

At 128 there are 7277 rallies per leg. B had the shortest median wall and both policies beat serial in both directions. Each achieved 227/256 accepted. The key counterexample is the first direction with four launches for all three worker modes. Stock accepted 121 and finished in 9995 ms. A and B accepted 114 each and finished in 12655 and 12755 ms. In reverse stock admitted zero, A two and B four. The apparent median gain over stock mixes different capacity decisions and background conditions. B's two legs used a median 31844 ms of tree CPU against 19195 serial. First-direction B used a parent peak WS of 594 MiB and a sampled descendant peak of 285 MiB. Its parent and sampled child private peaks were 586 and 227 MiB. Use the concurrent tree maxima above instead of adding independent peaks. The wall improvement over serial is real for these observed runs, with a CPU and memory cost. A predictor advantage over A or stock at matched admission is unproven.

### FAX W61 · S1 W3

The eight matched L5 legs replay the same private opening through three entry commands and a real 32-match slot. All agree on 1570 rallies and the same complete evidence as the earlier Python pilot. B accepted 17 in each direction and needed seven launches. The slot itself took 3373/4125 ms against 3731/2795 stock. Stock admitted none, then two helpers which covered the full 32. B finished 252 and 114 ms later on cold wall, a median penalty of 183 ms (0.7%). B cost about 18% more total CPU, reached 748 versus 616 MiB sampled tree WS and 686 versus 615 MiB peak Job commit. A was denied by budget twice. With Zig costs, even an unconstrained A would defer a cold batch of 32. B requires at least three eligible helpers to predict a gain there.

The reverse serial leg saw about nine external busy cores against 4.7 in the first. Its 47037 ms cold wall helps explain the apparent median serial penalty. Serial versus A under these conditions provides no causal estimate of scheduler value. The decisive comparison here is B versus stock with similar measured external load. A fraction of a second either way is weak evidence at n=2. There is no reliable latency gain to compensate for the extra work.

The first Python FAX set on the R5 pin stopped after three completed arms. Serial, A and stock agreed with the original 32-match pilot. A's decision saw insufficient budget. Stock accepted all 32 with three helpers. B reached the 60 s ceiling with a single process recorded. Forced termination left zero survivors, but Windows reported tree CPU 78.125 ms below parent CPU. Both the incomplete result and all speed contrasts from that set are excluded. There is no evidence identifying the scheduler as the cause of the delay.

### FAX W61 · three consecutive slots

A separate profiled sequence continued through 32, 16 and 40 simultaneous matches. All four fresh runs agreed on the complete ordered outputs of 88 matches, 4619 rallies, command receipts, roots and the reopened history. This was a single forward pass. The times diagnose the policy. They do not form another paired estimate.

| Mode | Cold ms | Commands ms | Tree CPU ms | Commit MiB | Launches | Accepted by slot |
|---|---:|---:|---:|---:|---:|---|
| serial |39541|14131|40781|942|0|0 / 0 / 0|
| A |42048|14696|50938|938|3|0 / 0 / 27|
| stock |41908|11745|57531|925|4|32 / 16 / 40|
| B |47027|17507|70531|937|8|17 / 0 / 28|

Stock kept four ready workers throughout. A skipped the first two slots on startup cost and paid for three workers on the last. B launched four twice, with a cooldown refusal at the middle slot. The 1 s idle rule can expire across command finalization and Save even when the next user action is immediate. The measured outcome argues against this lifecycle on the present pin. A future isolation experiment could distinguish actual user inactivity from time spent by the parent finishing a turn. Eight launches here mean two successive generations. No generation exceeds four.

### Warm work, transfers and retention

For the profiled Python 802 stock ladder, the parent spent 26.7 ms launching two children. They greeted at 2139 and 2145 ms. The parent observed the first after 2203 ms. It completed six matches itself and accepted 0/0/1/8/16/32 from workers across widths 1/2/4/8/16/32. The warm 32 took 4992 ms against 6253 serial, after an earlier loss at 16. The eligibility test itself cannot recover time spent waiting for imports. Earlier launch buys overlap.

For 57 accepted responses, 26,347,125 packed bytes crossed the worker boundary. Child timers sum to 14136 ms of match play and 4185 ms of packing including 2908 ms of fingerprints. Parent send, receive and decode totaled 11, 115 and 2579 ms respectively. The 16704 ms aggregate dispatch-to-compute interval includes transfer and queueing. Different children overlap. Adding these values to get wall time would count work twice. Retaining full comparison evidence for the 32-wide batch took another 845 ms within cold wall. The [pause pilot](PROFILE.md) also measured four completed but unused packs.

In the verified FAX A pilot the slot spent 526 ms in Preview, 11021 in Execute and 219 in Save. Input preparation took 64 ms over 64 calls. The 6388 ms observed decode timer includes independent verification. The recorded seven parent-only matches exclude verifier recomputations. Profile-off zeros in phase counters mean the hook was absent.

### Pressure and turnover

The separate profiled 803 control repeated widths 1/2/4/8/16/32 on Zig through serial, cap1, stock and cap4. All four preserved 63 complete matches and 3630 rallies. Each had zero capacity on every sample, with 555–1334 MiB available before the legs. The one-helper ceiling stayed serial as required, also observed with higher requested limits. This case cannot isolate the effect of the one-helper ceiling alone. The stock minimum and injected tests establish that rule.

The stress input uses 64, then six repetitions of 16/4/2/1, or 202 BO5 matches over 25 turns. Prefixes repeat intentionally. A/B take an additional repeating cap of 2/2/1/0/2 and queue depth one. The cap only reduces the engine allowance. Stock retains its own queue and admission, so this is a resilience test. The first serial attempt reached 60 s with one process, zero survivors and invalid ending CPU accounting (−31.25 ms). A new preflight showed 3533 MiB free after the low-memory period. The repeat uses the same workload, order, model, hooks and ceiling.

The complete repeat passed 4/4 with identical 202 results and 12555 rallies per leg. Serial, stock, A and B finished in 48290, 46075, 48185 and 35240 ms respectively. Stock and A admitted none. B initially had 3054 MiB free, versus 904 before A. It launched two helpers, accepted 51 of the first 64, retained all 51 completed packs, then hit cooldown at width 16 and budget refusals at the following 4 and 2. There were no further launches, duplicate results or survivors. The partial decision timers summed to 14.16 ms for A and 15.72 ms for B. Because both caps and headroom differ, this is evidence for bounded fallback with complete logs. It does not rank the policies.

### Limits from actual compute share

In the profiled serial Python FAX pilot the match compute timer covered 4445 of 40028 ms. Removing even that entire 11.1% at unchanged other cost gives a whole-leg upper bound of about 1.125×. The serial Cup pilot gives 257/7067 ms in Python and 158/6387 ms in Zig, corresponding to 1.038× and 1.025×. Timings are wall, not CPU shares. The same calculation on synthetic Python 803 gives a much larger 12531/17075 ms, approximately 3.76×. Tournament transactions, history reads, lifecycle work and imports make it unsafe to extrapolate the batch result to a season. No claim for 25 seasons.

### Failures, exclusions and transfer

* [Incomplete attempts](evidence/incomplete.json) preserve the R0 permission error, R1 ladder deadline, worker-ID correlation failure, the incomplete R5 FAX/Python arm set and the initial pressure failure. A negative child CPU value in a failed Job is invalid accounting, not saved CPU. See [R1](PROFILE.md) and [R4](FAULTS.md) for early preflight and test problems, budget skips and targeted recovery. R4 forced-loss cleanup needed a test synchronization fix. The previously skipped cases were individually verified on Windows.
* [The R3 pilot](evidence/fax-verify-pilot.jsonl) used a distinct pre-cache lab revision. Python serial, A and stock agreed on 32 matches, 1570 rallies, all receipts, persisted results, RNG coordinates, complete history signature and reopen. A accepted 25 with three launches and stock 32 with two. Verify recalculated results in the parent. Its timings cannot establish speed. R4 separately verified Replay and Fork/Restore on a short Cup. Neither alone is a long-career regression.
* [R2](POLICY.md) trained on Python 802 and evaluated 803 with a 1928 ms stock forecast error. Estimated adaptive times tied and lost to modeled stock. The Zig model remains a fit-only artifact. The observed R5 trials use its frozen costs. No fitting on the scored outcomes.
* **NOT RUN** on physical 8 GiB hardware, MSVC, Linux or a verified compatible real ATP L5 fixture on this base. Synthetic ceilings do not substitute for the target computer. No historical input extraction. No full-season run, release certification or production activation. See [integration proposal and rollback](INTEGRATION.md).
