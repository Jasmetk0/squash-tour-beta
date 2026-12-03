# Round 2 — stateful fallback and narrow integration bridge (DO NOT MERGE)

Previous experiment: f8b099f9188516f4c461322aa16af034b0cee138, evidence head 50c784af5e034374a845fd9ef0be6ec2020ecf28. Same local machine, same exact baseline RNG/types blobs described in RESULTS.md, same compiled C kernel. Complete Git checkout remains unavailable (github.com DNS resolution failed again); no actual MatchEngine run or CI success is claimed here.

## Adaptive diagnostic

native_adapter.py patches only the experiment process's RNG class within a bounded context. First random/uniform uses C; subsequent stateful operation lazily materializes Python Random and consumes the previous first draw before proceeding. Negative and >128-bit arbitrary seeds fall back to Python, as do nonstandard uniform argument types. No overlapping contexts, no escaped RNG instances after restoration; not a production adapter, no concurrency or serialization claim. Mixed validation: 10,006 root seeds, including 6 edge seeds and 10,000 pseudorandom 128-bit seeds. For each, compare random, derive, uniform, randint, choice, shuffle, child branches, multiple draws and direct generator access. All outputs equal; JSON digest 7c98f7b77141109eb21120e5f4ed5141d4c2952e44bf66a67e3baa3cdc3876c7. Equality here is ordinary Python equality; the earlier first-draw check separately established bit equality.

Commands from this directory, ROOT pointing to checkout or the reconstructed two-module source tree:
    cc -O3 -fPIC -shared mt_first.c -o mt_first.so
    python verify_adapter.py verify --repo-root ROOT
    python verify_adapter.py baseline --repo-root ROOT
    python verify_adapter.py native --repo-root ROOT
    python verify_adapter.py baseline --repo-root ROOT --mixed
    python verify_adapter.py native --repo-root ROOT --mixed
    python verify_narrow.py ROOT

Five fresh processes per variant per workload, alternating BN/NB/BN/NB/BN. Wall and CPU include installation/loading/prepare, whole tree construction, draw and ordered output hashing. Compilation outside timed work. RSS is whole-process peak KiB. 34,560 leaf RNGs, either one draw each or 25% receiving a second random draw, 43,200 total. This is a synthetic workload; the uniform intervals and digest differ from round 1 intentionally.

| Workload | Variant | Raw wall ms (5) | Median wall ms | Median CPU ms | Median RSS KiB |
|---|---|---|---:|---:|---:|
| one-shot | baseline | 251.558,264.008,246.449,255.548,252.412 | 252.412 | 252.414 | 96140 |
| one-shot | adaptive | 202.830,203.506,218.060,214.090,214.554 | 214.090 | 214.092 | 96144 |
| 25% reused | baseline | 278.978,247.319,258.445,250.831,247.884 | 250.831 | 250.826 | 96140 |
| 25% reused | adaptive | 248.043,246.948,259.799,251.111,249.218 | 249.218 | 249.183 | 96140 |

One-shot median reduction 15.18%; mixed 0.64%, not a meaningful gain given variation. No RSS reduction. All 10 runs per workload agree on full ordered binary-double digest: one-shot 191cd7b3c9cc8ddaaa52c4faa8437ee499148ea46215ca8aae008e13178bf329; mixed a938d5ab81a80f0456c6f71537d4b1c444fa2bcb619d8f22b122d4cd01338cb1.

## Narrow candidate: no adaptive state overhead

match_ab.py is an experimental import hook, not a production rewrite. It transforms only immediate RNG branch(...).random()/uniform(...) calls in the actual match_engine.py module, including a single starred uniform range. It derives the same seed and invokes the C first-draw helper. Escaping branches and stateful operations are unchanged. Static source inspection shows direct uses at lines 1702, 1706, 2401, 2406, 2457, 2669, 2726 in baseline match_engine.py; the runner reports actual transformed sites. Source-specific assumptions: actual DeterministicRng receivers and ordinary numeric intervals; never use the AST pattern as an unreviewed general-purpose rewrite. The verify_narrow.py check actually ran against the exact RNG modules: 1,000 seeds, three transformed expressions including starred uniform range, unchanged randint and reusable RNG expressions, all equal. Python compile checks passed. This is not a full-engine integration test.

Full-checkout runner is prepared but NOT executed:
    python docs/diagnostics/engine_speed_05/match_ab.py --scenario single --pairs 3 --repeats 3
    python docs/diagnostics/engine_speed_05/match_ab.py --scenario set --pairs 3 --repeats 1
    python docs/diagnostics/engine_speed_05/match_ab.py --scenario cases --pairs 3 --repeats 1
It invokes the existing complete-result benchmark in three isolated fresh-process variants (baseline, adaptive, narrow), rotates order, reports full per-run fingerprints, work counts, scenario timers and totals including import/prepare, refuses a fingerprint mismatch, and prints medians. Compilation is a one-time separate build. No shared workflow changes; no expensive jobs dispatched. Do not treat prepared commands as passing tests.

Decision: deprioritize global adaptive RNG substitution (almost no gain with 25% reuse); next test narrow version on real matches, only integrate if measured total improvement and exact full fingerprints justify platform/maintenance cost. Save/restart and Windows remain unverified. Keep Draft open, DO NOT MERGE. No production changes.
