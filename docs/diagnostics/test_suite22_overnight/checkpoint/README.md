# Immutable checkpoint input for the decoder equivalence tests

## Contract and change

The smoke module `tests/api/test_checkpoint_decode_cpu_reuse.py` exercises strict JSON decoding, canonical hash agreement, event-prefix reuse and its limits. It belongs to manual full pytest at this base. None of the 38 existing cases runs in the PR critical shards. The new fixture tests have their own critical marker.

The old fixture repeated a real HTTP first match from the same prepared W52 global-slot database for 23 consumers. Each test asserted decoder or memo behavior on that text. No assertion observed differences between separate match launches. The candidate builds one checkpoint per successful module instance. That includes a private SQLite copy, a real Inspect, a real next-match Execute and a real query for the v13 checkpoint. The only shared data are a digest and the immutable string. The other 15 cases do not request it.

Each consumer still makes a private SQLite backup and checks the bytes of the committed image plus sorted engine settings against the initial digest. Missing or changed inputs stop setup. A committed write in a WAL counts even when the main file has the same hash. The reader uses a read-only URI, rejects existing target sidecars and creates the target exclusively. Where the W52 provider supports immutable cloning it delegates to that provider. Module setup clears the process memo in a finally block. The existing function fixture clears it before and after every test. No cache crosses processes.

[scope.json](scope.json) compares the ordered collection, markers, fixture chains and the syntax trees of all 22 original test functions including 60 assert sites. The 23 affected cases gain exactly one dependency. The source and product dependencies remain pinned. At this measured stage no smoke case was removed, reclassified or moved. The later [W52 input check](../w52-inputs/README.md) adds a second execution on relevant provider changes and manual dispatch. It leaves the existing full suite intact.

| Variant | Commit |
| --- | --- |
| A, original | `642e209574408af660c8c44713e6e6133812aad9` |
| B, changed producer | `87dcded783070056a9a8ea3b4d842a97985da382` |
| B with 13 fixture regression cases | `e5ce933f6e64148ccb7e1e8050fdeed8414e6a02` |

## Paired component experiment

[series.json](series.json) gives the complete lists of IDs, phases, payload digests and resource observations. Four separate Linux CPython 3.11.16 processes ran pytest 9.2.0 with the repository's hashed Fast CI lock. Each run had a fresh copy of the same genuinely generated 25,632,768-byte W52 source. The source and copy digests were verified before and after use. Its SHA-256 was `2609504e48c45db77553811e2123c5999fd981a531c8b7a17e222bdaf984abc0`. CPU 4 was shared with other work at low scheduling priority, so elapsed time is sensitive to contention. CPU time comes from the sum of process user and system time. Block counts are Linux resource counters, not bytes or billed IO.

| Run | Order | Pass | HTTP builders | Setup s | Wall s | CPU s | Peak KiB | In blocks | Out blocks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 | Forward | 23 | 23 | 1,585.641 | 2,366.013 | 246.299 | 566,300 | 2,856 | 1,244,056 |
| B1 | Forward | 23 | 1 | 42.897 | 536.917 | 76.052 | 357,944 | 5,056 | 1,256,360 |
| B2 | Reverse | 23 | 1 | 99.478 | 908.572 | 78.227 | 356,348 | 784 | 1,256,496 |
| A2 | Reverse | 23 | 23 | 1,862.490 | 2,749.533 | 254.086 | 570,896 | 84,448 | 1,244,832 |

The 92 returned inputs were each 736,645 UTF-8 bytes, three events, SHA-256 `28e1a1160e63989465bf25b2ec1172a16a8a9cb6ca645f59921b4209752f97c1`. This includes 46 original independent executions and two new builds. Every setup, call and teardown passed. Mean CPU was 250.193 s versus 77.139 s (−69.17%). Mean peak memory fell 37.19%. Writes increased 0.96%. The input block counters vary substantially with cache state. The observed 71.74% elapsed difference cannot be extrapolated to dedicated runners. We assign zero Fast CI runner savings to this experiment.

## Isolation and residual risks

[isolation.json](isolation.json) includes separate single-case and overlapping process runs. An induced call failure left the following consumer healthy. A changed database or relevant setting blocked the next setup. A first interruption probe patched the wrong module and never fired. Its replacement targeted the collected fixture function's globals and both dependent setups raised the intended interruption. The cold path generated a fresh W52 Run, passed all 38 cases and returned the same bytes to every consumer of that Run. Its digest differed from the earlier frozen Run. Generated identities make equality across different careers an unsafe assumption.

The [independent audit](independent.json) and successive [initial](checkpoint-qa-571ae155.json), [read-only](checkpoint-qa-5c151d52.json) and [final](checkpoint-qa-87dcded7.json) probes record the found hazards, fixes and limits. The tests assume private pytest directories and process isolation. Windows file locking, adversarial filesystem races and simultaneous mutation of a single test process remain outside these measurements. There are fewer incidental observations of intermittent match-generation failures. Preserve dedicated live-match, restart, Restore and storage tests.

To exercise the whole module, run the following from the checkout root with the locked dependencies. Leave prepared database environment variables unset for the cold check. For paired runs, supply a fresh copy of a known genuine W52 seed to each process via `GLOBAL_SLOT_PREPARED_DATABASE`. Use the exact ID lists in [series.json](series.json) and capture the returned raw string in a fixture-setup observer.

```sh
PYTHONPATH=src:. python -m pytest -q --durations=0 tests/api/test_checkpoint_decode_cpu_reuse.py
PYTHONPATH=src:. python -m pytest -q tests/api/test_checkpoint_input_isolation.py
```

The decoder fixture and its controls can be reverted together with the later W52 gate that expects the module-scoped input. The release suite remains independent.

## Paired fault injection

[faults.json](faults.json) gives the exact test names, source lines, original assertions and hook counts on both commits. In a separate diagnostic process per checkout, we first checked the input digest and empty memo. Temporary in-memory substitutions then altered only the selected call. The normal test fixtures and production data setup remained in place.

| Single injected defect | Intended rejection | A | B |
| --- | --- | --- | --- |
| Return another Run only on the decoded path | Decoded model disagrees with the ordinary parse | L172 | L242 |
| Never use a known event prefix | Repeated decode must skip all event encodings | L295 | L367 |
| Drop event content from link keys | Mutated history must agree with the full hash | L344 | L416 |
| Collapse all Run and Branch authority keys | Pipe-containing IDs must hash independently | L405 | L477 |
| Silently discard remembered states | Memo size must be positive and bounded | L415 | L487 |

All ten expected calls raised AssertionError at the same expressions. All 20 setup and teardown phases passed. The source and both private copies retained their original bytes. The first two reporting attempts on B were interrupted in Python's character diff of a large model. The paired diagnostic used pytest's plain assertion reporting on both sides with Python assertions enabled. The regular healthy suite used the normal assertion handling. No runtime modifications or fault hooks ship with the tests.
