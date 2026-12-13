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

This diagnostic replays B/S/C/C/S on a single runner, 256 players, 8 simultaneous editions per week, 5 W52 weeks. S and C alternate in mirror order. The baseline B is the independent proof reference. The benchmark modifies no engine files, schema, transaction logic or persisted values.

The harness adds one observer per Save on its own runtime instance, forwarding all arguments and the return value unchanged. The observer disappears in a finally block. The four measured intervals are the engine timer through COMMIT, entry checks and dispatch into the observer, the bound _after_save method and the tail until Save returns. Dispatch overhead belongs to the gaps around _after_save. Inputs include per-Save pending text counts, UTF-8 bytes, shallow Python string memory, and the change in compressed blob counters. No reference to pending strings survives the measurement preamble. The journal and final roots, preview, result, match, command and replay evidence remain mandatory.
