# Experiment 06 / round 21 — isolated-patch audit and integration priorities

**DO NOT MERGE. Evidence and tooling only.** Common baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `35c5f51001f47c9248fb893239591d490e511a75`. No new runtime change, no new speed or RAM claim. Do not merge this cumulative experiment branch into production.

## Actual source-level isolation audit

Retrieved each of the 14 independent runtime commits using the GitHub commit endpoint, including its parent SHA and per-file unified patch. Compared each modified src/tests hunk's old lines (context plus removals) against the full file text retrieved at the pinned common baseline. Verified declared old/new hunk line counts, exactly one matching old-line sequence in baseline after the preceding hunk, and ascending hunk location. This is intentionally a **text-level preflight**, not execution of git apply or a full checkout. The all-in-one request hit a connector call limit; the audit was completed in four smaller batches, without counting the failed request as evidence.

| Round | Independent runtime commit | Unique matching hunks in baseline (1-based start lines) | New src/tests paths |
|---:|---|---|---:|
|1|affd82b1b4f0c715f4b00301688136211d68f058|169|1|
|2|8ba323e576b9fa03bbd1d1d3279f08c54a9a17a4|18, 290|2|
|3|6e8f5b64d39b45fd491666756101866670dfc8e9|158, 178|1|
|5|7f4edb17d84695c0be2f8c37c428fbb7c5946c60|12, 35, 46, 71, 92|1|
|7|86a6fbcc24cd566fdf63952bee08b9bcd02f8b26|244|1|
|8|88bffab0067192b0d9dd83e386ae2db09896255f|197|1|
|10|5d7786f957eb11ee569b2d94e8610f491fd77b1d|23, 50, 60|2|
|11|4589b3ee68ddc75f2e80ce24a13fe718112e7d0f|16, 99, 163|1|
|12|a24cd1ce72c1273d70d94939508b6d40fffeaff0|277, 312, 411|1|
|14|bf46adf2047fe63f9bcc428f6859e7d7ec39fa36|1032, 1110|1|
|15|adc48671bde0e11f758d62c7863a7ad083193a73|405|1|
|18|344c5e9504543cc0891e4656f477d6df97d6300a|173, 192, 304|1|
|19|c9d64f9cbe8d60bff60f6b7859cc578e1a2d6292|224|1|
|20|35c5f51001f47c9248fb893239591d490e511a75|883, 897|1|

Result: **14/14 modified files, 30/30 hunks uniquely matched**. Full baseline and parent trees were retrieved without truncation. All 16 new src/tests paths (14 experiment test files and 2 runtime helpers) were absent at baseline and present at parent. All 10 distinct existing domain test paths selected by the expanded runner exist at both refs. This does not establish added-file contents, dependencies, patch application, actual test pass, runtime equivalence or absence of regression. No exact all-14 execution in local Git.

Separate negative control: the one modified runtime hunk from round 16 (`79224b4a779aff701ab72fd8a2d0b666082a739b`) has no exact old-context match on the common baseline. Hybrid round 16 depends on round 15, and is correctly excluded from independent runner mapping. A pure hybrid A/B must combine only those two changes to the Tour function and test, not the entire cumulative branch.

## Recommended integration order (engineering judgment, not measured engine ranking)

| Gate | Candidate | Reason / decision |
|---|---|---|
| P0 | R2 ranking input hashing | Strongest evidence of full isolated domain calculation (R6, 50k results -15.14% wall, -34.10 MiB peak). Compare exact ranking/lineage and actual workload. |
| P0 | R7 disciplinary zero index | Actual domain calculation at 100 zeros -49% wall; realistic nonzero distribution unknown. Retain zero-free controls. |
| P0 | R5 replay FIFO | 5.37x synthetic sustained churn; profile real eviction/churn and memory, verify memo ownership/eviction and no hidden direct writers. Hot workload control. |
| P1 | R3 terminal roster | Real player models in R4; 7 matches 3.49x, 0.218 ms absolute per call. Check small batches and actual frequency. |
| P1 | R20 completed tournament slot index | 34.38 ms saved per synthetic warm projection at 250 legacy Editions, 1.47 ms at 50. Important only if actual ledger memo misses/legacy mix are substantial. Test malformed source rejection. |
| P1 | R18 group evidence reuse | Eliminates duplicate builder calls, but timing uses stand-ins. Real group-only and hybrid authority before claiming benefit. |
| P1 conditional | R15 stream hash | Large synthetic warm case -36.31 MiB; small case possible regression. Run actual size/hit telemetry; R16 hybrid not superior. |
| P1 conditional | R8 attribute sharing | R8 retained-history -41.88 MiB; R9 JSON reload destroys sharing. Measure actual owner boundaries, not only in-process synthetic retained histories. |
| P2 conditional | R10 v11 prefixes / R12 v12 hash reuse | Substantial isolated historical hash gains but actual path frequency and source size unknown; current global v13 coverage must be measured first. |
| P2 | R14 slot sequence / R11 Health empty copy / R19 key lifetime | Small absolute savings or inconclusive time/possible regression. R19 savings overlap R2; do not sum them. |
| Separate owner | R1 ordinal | Independent confirmation only; coordinating assignment says #1982 owns the same optimization. Do not integrate duplicate. |

No multiplication of microbenchmark speedups or addition of RSS deltas. First run the selected isolated correctness gate, then use an actual short existing fixture, identical source revision/input/seed, complete canonical output and authoritative restart/replay equivalence. Record wall/CPU/peak RSS and actual call counts. Measure full operation before attributing user-visible gain. Inconclusive or low-frequency candidates should not be automatically integrated.

## Runner update and reproduction

Expanded `scripts/run_isolated_engine_experiment.py` with rounds 18, 19, 20. It now covers all 14 independent source commits and explicit experiment test files. This is a mapping update to the runner tested on a miniature repository in round 13; no new local runner self-test or actual Squash Engine pytest run in round 21. Use a compatible local dependency environment and a full clone. Run one bounded gate at a time; no automatic matrix.

```bash
git fetch origin experiment/engine-speed-20261203-baseline experiment/engine-speed-20261203-06
python scripts/run_isolated_engine_experiment.py 2 --output /tmp/exp06-r02-preflight --patch-only
python scripts/run_isolated_engine_experiment.py 2 --output /tmp/exp06-r02-tests --timeout 180
```

For a different round change the number and output path; the runner applies the selected commit's src/tests delta only. If conflicts, missing tests, failure or timeout occurs, retain result.json/patch/logs and stop; never import prior prototypes to hide a failure. The common baseline is not modified.

## Existing CI observation

On parent `35c5f51001f47c9248fb893239591d490e511a75`, [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47117218242), [Overlapping Cross-season Signed](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47117219692), [Four Editions Consecutive Weeks](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47117218177), and [Two Signed Seasons](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47117218299) were in progress at inspection. No result or newly dispatched workflow claimed. The previously documented baseline legacy Session mock issue from round 17 remains outside this branch's scope.

**Next:** run R2 or R7 on a full checkout with real input if available; otherwise one distinct source-level hypothesis or stronger correctness evidence rather than repeating old synthetic timing. No shared workflow/base changes. Draft remains open.
