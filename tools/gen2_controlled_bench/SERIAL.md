# Phase 2 serial verification

This branch extends #2161 at `f722f77f72daf9de52848cd54cdde02c40c73cff` for one read-only diagnostic workflow. Runtime code runs from separate pinned checkouts. The workflow at `.github/workflows/phase2-abc.yml` contains the exact CLI, SHA and locked Python environment for all three jobs. Each additional candidate should use a fresh branch with the same prefix and its own pinned engine SHA. No user database or historical package enters this test.

## Interpretation

Pass `--serial-results` and `--candidate SHA`. All participant processes run with zero workers, no shared ranking, and a fresh copy of the same migrated SQLite file for each trial. The reusable `matrix.py` retains its existing default modes when `--serial-results` is absent.

| Arm | Engine | Serial result reuse |
|---|---|---|
| A | #2031 original L5, legacy layout | off |
| B | #2145 integrated L5/K-27 | off |
| S | candidate control, same SHA as C | off |
| C | candidate L5/K-27 | on |

The B engine tree `c176f97d67bbbf5305d7844ca3a928b099996cc0` is also the entire `src` tree at `buuk@8b3d82421865dd508b99688b03926dd210caa303`. Between these two references, CI, tests, tooling and documentation changed. The configuration, schedule helpers and dependency lock remained identical.

Each scenario uses one runner. The 1,040-player job has three blocks (BSC, CBS, SCB), placing each arm first, second and third once and balancing mean position. The 256-player season uses BCACB to bracket A between repeated B and C. The 32-player boundary uses BCSSCBA to compare all four arms and exercise five checks that deliberately invalidate evidence. Save, recovery and replay checks are mandatory in every trial.

## Save evidence

Each Save is keyed by its actual revision ID in the raw weekly JSONL. Its action is the operation that requested the Save. The driver labels a bundle of submit, approve and draw as `entry`. Save wall and CPU span the call. The native `through_commit` timer ends immediately after COMMIT, before the runtime updates the in-memory Saved view. The wall time less that timer also includes entry checks and instrumentation overhead. Wall minus CPU includes scheduling and waiting and cannot by itself diagnose a storage bottleneck.

Per-trial files include Save distributions overall and by action, indexed operations, restart CPU and wall samples, and the two serial counters for play and replay. The evidence checker rejects unmatched revision IDs, incomplete latency samples, inactive C, activation on controls, worker traffic, or divergent reuse counts during replay. `serial_summary.json` reports individual observations, arithmetic means and maximum minus minimum by arm. `p95_ms` is the nearest-rank p95 per trial. Save calls within a trial are correlated. Interpret small differences alongside between-trial spread, per-action totals and CPU. An operating system page cache can survive a process restart.

Compare C versus B for the end-to-end change, S versus B for the inactive path and C versus S to isolate the flag. Only the logical history and identities are comparable across A's storage layout. All other arms also verify every B Saved root. See `README.md` for the shared synthetic Tour schedule, RSS conventions, proof scope and timing boundaries.
