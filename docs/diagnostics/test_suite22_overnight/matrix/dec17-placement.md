# December 17 Fast CI timing-only calibration

This changes only module cost estimates used for placement. It does not change tests, fixture construction, configured runner count, pytest selection, CI verdict policy, or product code.

## Evidence and bounds

* [#2257 Fast CI run 49895936804](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936804), merge checkout `a492b94442655ae78aa42443d25124ef87826f15`: all 13 shards produced 5,268 distinct executed IDs in 581 complete modules. The aggregate failed because the hosted image differed, so these are timing observations, not acceptance. Per-shard pytest elapsed 581–1,038 s, totaling 11,229.3 s (not billed time). Collection took 21–39 s per shard. The two native tournament closure cases on shard 0 consumed 1,002.95 s of test phases together. Shard 1 also contained an 804.36 s Earth integration module. The 177 s Saved v2 builder on shard 11 already shares within its module; shrinking its fixture would not solve the observed critical path.
* [#2261 Fast CI run 50017254371](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50017254371), merge checkout `63a2cbd1713aa0ba18eed99deb6b52b16cd84ffb`: 5,670 distinct IDs in 615 complete modules. This different tree and schema-v1 timing provides a cross-run replay only, not a second run of #2257.
* All 28 collection and shard artifact ZIPs passed their GitHub SHA-256 checks; schema-v2 raw event digests matched their summaries. Per run the union of shard node IDs exactly matched the collection with no duplicates, and each module stayed whole.

## Calibration and replay

1. Read `events.jsonl` in the archive for each shard and record the `selection` IDs and per-module sum of regular `phase` seconds, never summing nested reports or fixture time on top. Verify those IDs form the exact collection and record matched case counts.
2. Keep the existing estimate where the new measured time is below 5 s; retain the storage-fault consumer estimates because those modules already paid for one shared setup. For the three W52 consumers, subtract any actual `prepared_slots_w52` setup time charged to the owner module and add the planner's standard 41.855 s single-setup estimate. This restores equivalent standalone weights before the existing planner discounts a shared build. Do not separately count the nested `prepared_slots` setup event.
3. Run the existing 13-shard planner with unchanged real test counts and existing fixture consumer maps. The old weights reproduce both observed module placements. Compare estimated phase sums using each run's own times, its mean measured non-phase overhead per shard, and one measured mean W52 setup per resulting shard containing a consumer.

| Evidence | Old → calibrated W52 builders | Modeled longest pytest shard | Modeled total pytest process time |
| --- | ---: | ---: | ---: |
| #2257 timing source | 2 → 1 | 1,036.69 → 1,036.69 s | 11,229.31 → 11,182.29 s |
| #2261 different-tree replay | 2 → 1 | 1,006.74 → 955.66 s | 10,790.74 → 10,744.93 s |

In #2257 the duplicate builds took 46.09 and 47.93 s; the replay models avoiding one, not speeding up either build. Estimated shard spread (standard deviation) falls from 145.08 to 56.59 s. There is no measured hosted wall-clock speedup, no isolated billing estimate, and no implication for service or FAX runtime. The whole-module closure dominates; splitting its cases would change a validated evidence constraint and should not be combined with this recalibration. Twelve partitions did not improve the conservative cross-run critical-path projection. Verify actual savings in a future already-planned hosted Fast CI, not an extra matrix solely for weights.
