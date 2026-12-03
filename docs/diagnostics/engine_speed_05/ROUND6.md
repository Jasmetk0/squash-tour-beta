# Round 6 — warm evidence and Python-only discrimination (DO NOT MERGE)

## Observed Round 5

Tested head b4c79275970363bdd70110623b339a33d1f008bc. [Fast CI run 47060110938](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060110938), [Backend PR critical job 144093271193](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47060110938/job/144093271193), success; 1 passed, 6544 deselected, 1 warning in 34.12s; diagnostic test 10.72s. Raw nine child rows and summary extracted from the job log in round5_ci_raw.jsonl. Every corpus had 208 rallies and complete fingerprint 239046bbd909d50e1dcb238beb7ced48a82c82459f993c16727c4d53a6396a73; 54 measured plus 27 warmup matches. All output digests matched, including existing golden single case. Same seven transformed sites.

| Mode | Warm wall ms | Warm CPU ms | Setup + warmup wall ms | Total wall ms | Peak RSS KiB |
|---|---:|---:|---:|---:|---:|
| baseline | 311.269 | 311.230 | 485.881 | 1108.438 | 362804 |
| scratch | 290.942 | 290.943 | 515.899 | 1092.608 | 362804 |
| native V2 | 299.239 | 299.234 | 511.943 | 1110.444 | 362804 |

Warm medians of the two-corpus means in each of three independent processes. Scratch -6.53% warm, -1.43% total; native V2 -3.86% warm, +0.18% total. Per-process means in rotation order: B 311.269/294.697/341.747 ms; S 290.942/288.345/307.993 ms; N 290.178/299.239/302.926 ms. Limited sample with noisy baseline; not a robust estimate of production benefit. No memory benefit. Round 4's cold regression remains valid. Native packaging and maintenance are not justified by this result; deprioritize native direction.

## Next bounded experiment

Use the repository's existing golden first-six varied match corpus (three production-input matches, three Lab matches). Assert the existing complete-result golden ad84a849b87cb0647d3f3e305e4f1d7100f243bfc9e349058bd1b9ee506faeda from tests/domain/test_match_engine_performance_equivalence.py. Three modes: unmodified baseline, narrow direct (same AST import hook as scratch but fresh Python Random(seed) for each transformed draw), narrow scratch (one private reseeded instance, sequential benchmark process only). No C compilation or packaging. Same source hash guard and seven sites. Stateful branches remain untouched. Six balanced blocks covering every order permutation, 18 fresh processes, one six-match warmup and one six-match timed corpus each: 108 warmup and 108 timed matches. Measure total including warmup/setup separately; record CPU, RSS, exact fingerprints, actual rally count. All raw rows printed. No timing threshold in CI success.

Screening rule predeclared for the next run: scratch must show at least 3% median paired warm wall reduction against BOTH baseline and direct, and win at least five of six blocks against each, before spending more time on integration. This is a practical screening gate, not a statistical confidence claim. A failure is an inconclusive/negative optimization result, not a correctness failure. If positive, still require operation-local ownership (no process-global scratch in production), thread/concurrency and stateful tests, complete edge corpus with step-wise persisted states, and actual Save/restart before production integration. If not, stop this direction and preserve evidence. No season-scale claim.

**Status:** runner/test generated from the prior CI-tested source and inspected statically. Not executed locally because full checkout is unavailable. Existing Fast CI should run this isolated changed test; no shared workflow edits, nightly runs, or production source changes. Draft remains open, DO NOT MERGE.
