# Phase 12 — FAX shard timing refinement (partial, 2026-12-18)

Baseline: [#2269 Fast CI run 50364748188](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50364748188), head `958775f6e8b420e437a570ceda7aa2d2c7b5b88e`. Preflight selected exactly 5,889 cases, including 68 added FAX regressions. 11 shards completed successfully, 5,144 selected cases. Shards 4 and 7 (745 cases) rejected before pytest: runner image 20261129.15.1 versus 20261214.36.1, with different platform, Python native libraries and C++ tools. Schema 5 correctly rejected non-kernel drift. All 11 successful shards matched the collection host; no live cross-kernel witness yet. Only failed jobs were retried once. Other success/skipped gates do not establish full FAX reference acceptance.

| Shard | Cases | Test process wall (s) |
| ---: | ---: | ---: |
| 0 | 297 | 927 |
| 1 | 391 | 861 |
| 2 | 385 | 1220 |
| 3 | 348 | 1016 |
| 5 | 508 | 937 |
| 6 | 724 | 868 |
| 8 | 393 | 1068 |
| 9 | 407 | 703 |
| 10 | 597 | 772 |
| 11 | 465 | 939 |
| 12 | 629 | 1009 |

Successful shard wall range 703–1,220 s. The observed max is not yet a full-matrix result. Most expensive single case remains the legacy FIFA Earth fork (780 s in shard 0); shard 2 combines storage-fault recovery plus other modules and has the longest observed elapsed time. The previous timing estimate was not accurate enough.

## Recalibration

- Parsed all 5,144 successful verbose result IDs, including separately printed stdout/terminal statuses. Independently computed SHA-256 of exactly ordered JSON case IDs using the same canonical ASCII encoding; all 11 match their audited partition digests. Timestamp intervals sum within 0.66 s of each reported phase total. These are elapsed approximations, not exact per-module phase measurements.
- Update 535 complete modules (13 newly measured). Retain prior estimates for the 95 earlier modules lacking complete observation, including the closure module fallback. Keep W80 closure case weight and update W52 from its exact measured top-test phase duration. No selection, proof, test body or fixture lifetime changes.
- For the seven known shared fixture consumers, top fixtures show exactly one setup on each observed relevant shard. Normalize standalone estimates by subtracting the first owner's observed setup, then adding the median setup to every consumer. Median prepared_slots 47.717 s (2 samples), storage_fault_seed 54.270 s (1 sample). The current allocator still discounts repeated setup for appropriately sized groups. Shared attribution is a placement model derived from existing seed contract and observed ordering; rerun exact calibration after all 13 pass.
- Add advisory telemetry: per-module selected/completed counts and exact total test-phase seconds; per-partition forecast and two reviewed shared seed setup costs with active test ID. This is not a new acceptance proof, and cannot waive any CI failure.
- Validate the new planner using a single collect-only diagnostic and focused controls before any next full matrix. Report projected times separately from measured wall. Retain the prior matrix's exact head and avoid restarting running shards. No merge or product change.

## Focused verification

[Run 50371609296](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50371609296), verification head `3f61482c44a8984d357884656ccd2f5297c9eee6` over the unchanged implementation `3ca72be98bcd4704cfd32d5a891dbfaa64fdc660`: **249 passed in 12.50 s**, followed by a successful full collect-only audit. The original 5,889-case ordered selection digest `60fd7a4723c80a6b1dd7c0b9c1cb1697d363841880cb269ea2a02c48ee4b8f88` is unchanged. 632 modules; 13 partitions with counts 355, 421, 394, 540, 287, 472, 306, 487, 402, 465, 437, 522, 801. All predicted test-phase workloads are 896.917–896.918 seconds (approximately 14:57). This is an allocator estimate, **not measured runtime**; host variability, incomplete previous timing coverage, and non-test wall time remain. The first verification job passed all 249 focused tests but the diagnostic assertion attempted to read an identity-only partition-digest field; only the separate verification harness was corrected. No live acceptance rule changed.

Revisit the forecast after the exact original candidate's failed-job-only retry, then schedule one qualified full matrix on a reviewed integrated head. Do not treat an approximately equal forecast as evidence of equal realized wall times.

## Completed baseline and second recalibration

The one failed-jobs-only retry **succeeded**. [Attempt 2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50364748188/attempts/2) exact head `958775f6e8b420e437a570ceda7aa2d2c7b5b88e`, diagnostic base `97e08cbfee89dd580b75b66ae3e335406c692709`, merge checkout `7258439ba994bf0285612773f71c3ac367204e54`. The aggregate verifier reported 5,889 distinct nodes, 0 overlaps, 5,884 passed, 5 skipped; both Backend PR critical and Fast CI Final succeeded, including delegated browser evidence readback. The matrix artifact is 17260726770. This is not a full reference FAX season run and the PR base is not buuk.

Shard 4: 391 cases, process wall 914.358 s; shard 7: 354 cases, 771.062 s. Shard 7 had a reviewed kernel-only difference; five same-run witness cases passed and the aggregate verifier accepted its receipt, bound to this run, attempt, partition, checkout and collection. Non-kernel host image drift still fails closed. All 13 ordered selections were independently checked against their original partition digests; the two new phase timing approximations differ from telemetry phase sums by 0.384 and 0.304 s. Complete selected-module counts reconcile to 5,889 across 632 modules. No stale whole-module fallback estimates remain for this selection. W80 closure case 525.797 s and W52 507.658 s use exact top-test phase measurements. The original matrix elapsed range remains approximately 703–1,220 s. The former 14:57 forecast was based on partial recalibration; the new calibration needs its own collect-only report and later one qualified full matrix on a reviewed integration head.
