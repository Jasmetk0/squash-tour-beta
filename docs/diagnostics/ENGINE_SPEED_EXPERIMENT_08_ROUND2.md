# Experiment 08 — round 2: native-fixture reproduction matrix

DO NOT MERGE. No change to production source, shared workflow or normal branches.

Read the continuation task in PR #1988. Starting head
9aad20010c8bc98e1b6f374b186c9faa443ef2fc; common baseline
be945627247998984b065050d9f473dd9bd172cd. The original local scripts' Git
blobs match the published blobs. A real Git checkout remains unavailable
(DNS resolution of github.com fails). Retained run 45568237849 has only
giant-saved-v2-performance-metrics-45568237849 (34,408 bytes), not a native
snapshot; run 43713955097 returned no artifacts. Do not treat either as a fixture.

New runner: scripts/experiment_cold_projection_matrix.py. Copies a stable
standalone source into a private directory, creates a private key, seals once,
runs alternating fresh-process baseline/projected pairs, verifies exact
response bytes across all runs, optionally checks independently retained
expected_inspection and fixture SHA, damages old and middle nodes in disposable
copies, rejects tampered and valid-MAC-but-wrong-build projections, rechecks
source hashes. Computes amortization with copy + preparation + full process
startup. Reports raw samples and JSON medians in results.json. Do not publish
the key or projection as artifacts. The synthetic and native damage paths are
separate. Native code path and its 409 behavior are not yet executed.

## Executed locally, synthetic regression only

Command:
```sh
python experiment_cold_projection_matrix.py fixture.db matrix_round2b --backend synthetic --build synthetic-v1 --pairs 3
```
Runner Git blob 32a08de03dea04e6d84ba7205aed725b115b822e.
Original fixture SHA256 2cb338145c7733a6e5f9e126d17b0c415848497cf82db7e5a94670088dd2f456.
Same synthetic 120-revision input as round 1. Linux 6.18.64 x86_64,
Python 3.13.5. Warm OS cache; separate interpreters. Three pairs, one prepare.
An initial execution failed at platform metadata serialization; fixed and
reran the entire matrix. Compilation passed. Independent retained native
metadata was not supplied (expected_metadata_checked=false).

| Mode | HTTP s median | operation wall s | process wall s | CPU s | peak RSS KiB |
|---|---:|---:|---:|---:|---:|
| A synthetic | .406769 | .407428 | 1.206582 | .405536 | 110052 |
| B projected | .029215 | .029793 | .685501 | .027102 | 105228 |
| Prepare | .381200 | .418885 | 1.250210 | .420367 | 110048 |

Copy .004743 s. All seven successful responses match the round 1 full
response SHA256 b8198cb62b8a0b5d6d91e18ac586cc27949a282616f48606dfcf034c79c918c2.
All six negative HTTP controls returned 409 (old/middle node A/B,
tampered projection and re-MACed wrong build). Source and snapshot SHA
unchanged. HTTP ~13.92x faster, but full process only ~1.76x faster.

| Opens of same snapshot | A total s | prepare + B total s |
|---:|---:|---:|
| 1 | 1.207 | 1.940 |
| 2 | 2.413 | 2.626 |
| 3 | 3.620 | 3.311 |
| 5 | 6.033 | 4.682 |
| 10 | 12.066 | 8.110 |

Model based on medians, not timed multi-open sequence. Break-even at three
opens on this run, not the two suggested by round 1 operation-only cost.
One open per Save is unfavorable on this example. The synthetic baseline
is NOT the production v2 algorithm. Copy cost is conservatively charged to
the projection; input/hash preflight and fixture generation are excluded,
and actual live Save overhead has not been measured. Do not extrapolate.

## Native reproduction without needing a giant retained artifact

On Linux with a clean checkout of this Draft and repository test dependencies
installed, use the actual global-slot Saved v2 fixture defined in
tests/api/conftest.py::prepared_slots_v2. It creates a real W52 Run, runs
actual global slots, confirms both editions and explicitly Saves through W6.
The existing fixture test asserts >=12 reachable revisions and v2 format.
No new workflow, no nightly matrix. In a disposable checkout, run:

```sh
export PYTHONPATH="$PWD/src:$PWD"
unset GLOBAL_SLOT_PREPARED_V2_DATABASE GLOBAL_SLOT_PREPARED_DATABASE
tmp="$(mktemp -d)"
python -m pytest -o addopts= tests/api/test_saved_v2_bounded_cold_lineage.py::test_saved_v2_fixture_is_a_long_native_lineage --basetemp "$tmp/fixture"
db="$(find "$tmp/fixture" -type f -name prepared-v2.db -print -quit)"
test -n "$db" && test -f "$db"
python scripts/experiment_cold_projection_matrix.py "$db" "$tmp/matrix" --build "$(git rev-parse HEAD)" --pairs 3
```

If project changed-module collection filters apply, use the existing acceptance
event convention per PRE_ALPHA_TEST_POLICY; a deselected test is not a pass.
The generated DB must be closed, stable, without WAL/journal/SHM sidecars.
For a retained long-run source, substitute before-restart.sqlite and pass
--metadata FIXTURE.json (same schema as scripts/measure_cold_tour_read.py).
The route is fixed to run/branch. Stop on any non-409 negative result, mismatch,
missing nodes or unexpected exit. Keep source immutable. Report results.json
only; not the DB, key or projection.

The production adapter invokes actual ApiServer for baseline/prepare, whereas
the projected endpoint is diagnostic loopback HTTP. It has not been tested on
this environment. Timing includes production server startup/teardown for A,
not the same app for B, so the end-to-end comparison is architecture-level.
Before proposing integration, require real HTTP DTO equality, old/middle
corruption, actual post-Save preparation cost, snapshot freshness and external
configuration binding, restore/fork/restart and WAL/concurrency tests.

Next step: execute the above actual fixture matrix on a connected checkout or
obtain one retained native snapshot plus expected metadata. Do not keep
re-running the same synthetic benchmark as a substitute for missing native
evidence. If real workload is one restart per changed snapshot, evaluate a
different incremental proof architecture rather than paying a full Inspect
at preparation each time.
