# Round 4 — bounded real MatchEngine probe through existing Fast CI

DO NOT MERGE. Previous head d20431c673c82500fce2ababaa60d006bab4f82a, base be945627247998984b065050d9f473dd9bd172cd. Local full checkout still unavailable (git ls-remote: DNS failure). No shared workflow modification or manual nightly run. A single pr_critical test on the experiment branch uses the existing Fast CI changed-test selector; the ordinary backend check is expected to run on the next PR synchronize event. It does not change production code or other branches.

## What was implemented

- round4_match_probe.py reuses actual scripts/benchmark_match_engine.py production input path: fixed single benchmark match plus first two varied fixtures. Three real matches per child, full canonical output fingerprint, individual single-case fingerprint, actual rally count.
- Three fresh-process modes: baseline (unmodified), narrow scratch (Python Random reseeded per one-shot, private to sequential child), narrow native V2. Same inputs and seeds; stateful and escaping branches remain untouched. Existing AST hook is guarded by exact MatchEngine Git blob 65844bf1ae8e156a7fe0359000f6b59936afb251. Candidate counts actual transformed calls and fails if none execute. The counter adds small measurement overhead to the candidate.
- Three rotations (B,S,N / S,N,B / N,B,S), nine timed children, 27 real matches planned. A separate baseline cProfile child repeats the three matches and logs actual call counts and exclusive/cumulative timings for RNG Python frames, not added to unprofiled measurements. Cumulative times overlap and cannot be summed. Timing includes corpus construction, actual simulation, serialization and digest; total includes source check/import/hook setup after script imports. Compilation is a one-time separate build. RSS is whole-process peak KiB.
- tests/domain/test_engine_speed_experiment_05.py builds only in pytest tmp_path, invokes all children with fixed PYTHONHASHSEED, bounded timeouts, prints raw EXPERIMENT05_CHILD rows and EXPERIMENT05_SUMMARY in CI logs, and requires identical full fingerprints and rally counts across every child, plus equal nonzero transformed counts. No noisy latency assertion. Only Linux supported in this diagnostic.

## Local validation actually executed

Python py_compile passed for both new files. V2 rebuilt with -O3 -Wall -Wextra -Werror -fPIC -shared. Against the two exact baseline RNG modules, each new narrow helper passed 2,000 derived seeds x random and uniform = 4,000 bitwise checks per mode (8,000 total), including its counter. The complete production corpus and test have NOT been executed locally. CI outcome and real timings pending; no claims of a match speedup or integration success.

## Reproduce / retrieve

From complete checkout on Linux:
    GITHUB_EVENT_NAME=experiment05 python -m pytest -v tests/domain/test_engine_speed_experiment_05.py --maxfail=1
Read EXPERIMENT05_CHILD and EXPERIMENT05_SUMMARY in the existing Fast CI Backend PR critical job for this head. Report raw timings/fingerprints even if a candidate loses. If all modes match and savings are material, expand to set/cases (including persisted step-wise states) before considering production integration. If narrow coverage or savings are small, close this optimization direction as negative rather than optimize more microbenchmarks. No Save/restart or Windows evidence yet. Draft remains DO NOT MERGE.
