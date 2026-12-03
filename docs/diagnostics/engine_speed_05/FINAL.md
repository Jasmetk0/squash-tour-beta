# Final decision — experiment 05: RNG first-draw optimization (DO NOT MERGE)

**NEGATIVE / NO PRODUCTION CANDIDATE.** Stop this optimization direction according to the predeclared Round 6 screening rule. Preserve prototypes and evidence for the coordinator. No merge, no production or shared workflow changes.

## Final observed measurement

Tested head 55b10631628ce53b9487377b78a51b5d5efa55f0; [Fast CI run 47060937778](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060937778), [Backend PR critical job 144096037893](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060937778/job/144096037893). Successful: 1 passed, 6544 deselected, 1 warning in 73.49s. Six balanced order permutations, 18 fresh processes, six distinct fixed-input matches per corpus (three production, three Lab); 108 warmup + 108 measured match executions. All children matched the existing full-output golden ad84a849b87cb0647d3f3e305e4f1d7100f243bfc9e349058bd1b9ee506faeda, 353 rallies per corpus. Raw extracted rows and summary: round6_ci_raw.jsonl.

| Mode | Warm wall ms | Warm CPU ms | Setup + warmup wall ms | Total wall ms | Peak RSS KiB |
|---|---:|---:|---:|---:|---:|
| baseline | 919.713 | 919.647 | 1299.073 | 2218.813 | 362896 |
| direct | 913.932 | 913.882 | 1366.589 | 2277.792 | 362896 |
| scratch | 912.497 | 912.419 | 1357.888 | 2273.297 | 362896 |

Scratch warm reduction from ratio of aggregate medians 0.785%; **predeclared paired median** reduction 0.616% vs baseline, 5/6 wins; paired median regression 0.385% vs direct, 2/6 wins. Total median scratch regression vs baseline 2.456%, RSS unchanged. Neither paired effect meets 3% screening threshold; wins fail against direct. Screening_pass=false. CI passed correctness, not performance acceptance.

## Summary of the experimental trajectory

- Exact-source synthetic RNG tree: native V1 roughly 29.6% lower wall; subsequent V2 comparison 28.8% lower wall vs its own baseline. Microbenchmark benefits are not match or season benefits.
- Adaptive fallback: mixed operations agreed for 10,006 seeds; with 25% reused leaves median gain only 0.64%.
- V2: 100,012 further bitwise seed comparisons; identical output on the synthetic corpus.
- Round 4 real cold-path probe: 30 match executions, matching complete fingerprints; native +6.94% and scratch +7.01% slower. Seven transformed sites, 1,911 draws (18.34% of random+uniform call count), not runtime share. Cold timing includes first AST compilation and counter overhead.
- Round 5 warm-path probe: 81 match executions; scratch -6.53% warm, native -3.86% warm, noisy three-process samples. Scratch total -1.43%; native total +0.18%.
- Round 6 larger balanced probe: 216 match executions, failed the preregistered practical gate. Total across these three CI diagnostics: 327 match executions (repeated fixed fixtures, not 327 unique matches).

## Limits and recommendation

No evidence supports adding a C extension, global scratch generator, or the AST import hook to production. Keep existing deterministic RNG and branch semantics. This is a negative result for the tested implementations and reviewed seven sites, not proof that all RNG optimizations are impossible. No full season, Save/restart, concurrency, Windows/ARM or exhaustive seed guarantees; do not extend claims beyond the tested corpus. No further benchmarking justified without a new, materially different hypothesis and independent engine profile. Do not start further expensive runs for this direction.

The exact successful test remains in the immutable tested commit ([test source](https://github.com/Jasmetk0/squash-tour-beta/blob/55b10631628ce53b9487377b78a51b5d5efa55f0/tests/domain/test_engine_speed_experiment_05.py)). To avoid repeatedly triggering backend diagnostics for later documentation updates, archive the test alongside the prototypes as round6_manual_test.py (only ROOT adjusted to its new directory depth) and remove its automatic tests/domain entry. Manual reproduction in a full checkout: GITHUB_EVENT_NAME=experiment05 python -m pytest -v docs/diagnostics/engine_speed_05/round6_manual_test.py --maxfail=1. The archived path has not independently been executed; the original path was CI tested. No production code was changed. Draft stays open for coordinator review; DO NOT MERGE.
