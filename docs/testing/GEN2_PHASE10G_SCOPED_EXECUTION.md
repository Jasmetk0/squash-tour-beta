# Phase 10G: shared-W52 fixture and larger scoped execution

This is a local Linux diagnostic, not a workflow change or a proposed trust
boundary for Fast CI Final. See [Phase 10F's probe](GEN2_PHASE10F_TEST_SUITE.md)
and [Fast CI Final adoption](FAST_CI_FINAL_ADOPTION.md).

The Phase 10F reference arm for the seven W52 cases was externally killed;
its scoped-only pass could not demonstrate paired behavior. This follow-up
compares fresh sequential subprocesses on the same clean Git checkout and
locked test environment. The seven selected critical cases cover exact result
bytes and canonical slot assembly, rejection/rollback evidence, local fork
report-only behavior, and reopened Working Inspect. The real session-scoped
W52 SQLite seed feeds the slot/Inspect cases through private copies; fixture
teardown verifies its bytes remained unchanged. The separate migration smoke
is not marked critical and is not part of this pair. No fixture is reused
from a prior run or from a private career. Comparing the exact ordered case, resolved fixture/marker,
actual fixture setup and phase digests does not imply the separate generated
SQLite files are byte-identical across arms; it tests behavior, not technical
Saved IDs.

## Exact checkout and incomplete arm

Phase 10F runtime parent `2b882c273a64ec9b05e13d572ac59c12bacbe0c0`.
Measurement-only runner commit `a7e72ff3e9d1c3e004bc689b300f0d47b6129489`,
tree `e57d6d9edfd9f80f892f962ed8323359ecc07dfa`. This composes the prior
probe at `df62a9171c0bf03537b6ce409b7c5c5568f949a6` without modifying
runtime or test-selection semantics. Python 3.11.18, SQLite 3.55.0 on Linux;
the Fast CI lock verified and pip's dependency check returned no conflicts.
The full plan reproduced 5,779 unique critical IDs, with 5,159 frozen IDs and
620 additions, and the same exact ordered roster digest as Phase 10F:
`9dba0b0f05394dc3d9fffb0e9ecfc414e0c67aedb6355968d01950331366fd11`.
Local plan digest `cece3fc5c9eb46536e1d8002e73bfd61b9873baac8e5ad31bf760f9b6d5b560c`;
initial full plan 60.54 s collection, 62.39 s pytest wall.

One early reference arm under competing synthetic workloads reached six
passing case progress marks and ended with SIGKILL (shell exit 137). No
complete reference or scoped twin report was produced by that attempt.
The nearest host sample showed about 1.3 GiB available; the exit by itself
does not identify the cause. The aborted arm is excluded from all paired
timing and phase outcomes and is not mixed with any older scoped report.

## Completed shared-W52 pair

Both arms passed all seven tests in the same execution order with **21
passing phases** (7 setup, 7 call, 7 teardown). The full-reference process
collected the entire critical selection before selecting the two complete
modules; scoped started fresh and collected only those modules. Actual
ordered case, resolved fixture/marker, fixture execution trace and phase
digest matched exactly.

| Arm | Collection | Pytest wall | Remaining wall | Parent peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Full reference | 60.54 s | 144.96 s | 84.43 s | 662.9 MiB |
| Scoped | 6.87 s | 84.29 s | 77.43 s | 551.6 MiB |

Observed total pytest wall was **1.72× faster**, with most difference
in discovery. This is one serial pair with concurrently running project
work elsewhere on the host. Aggregate system `oom_kill` did not increase
during this pair; that does not retrospectively diagnose the original failure.
Measured startup/collection order can include cache temperature effects, and
the local process peak is not a peak for the whole process tree.
[Structured evidence](evidence/gen2-phase10g-scoped-execution-20261217.json).

## Completed 49-case application/domain pair

A separate same-shard sample ran complete modules for native prospect
intake (16 cases), mixed global-slot scheduling (4), and Official ranking
(29). Both fresh arms passed all 49 cases and **147 phases** in identical
order, with matching actual fixture trace and phase digests. This time the
scope-limited arm ran first.

| Arm | Collection | Pytest wall | Remaining wall | Parent peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Full reference | 63.45 s | 67.48 s | 4.04 s | 370.5 MiB |
| Scoped | 3.62 s | 6.53 s | 2.91 s | 164.3 MiB |

The **10.34×** measured pytest wall ratio applies only to these cheap
selected modules, where full-repository discovery dominates. The
fixture-heavy W52 pair above is the more relevant signal for expensive
shards; neither pair predicts the workflow's longest shard or hosted cost.

## What this permits next

- Keep the audited whole-repository planner and inventory witness unchanged.
- Prefer local opt-in diagnostic use while reviewing actual worker runtime,
  fixture/environment ownership, and manifests. The new comparison command
  can summarize 1:1 or balanced multi-run references; it requires identical
  plan/case/actual fixture-trace/phase digests and complete passing test
  phases. It refuses plans, collection-only results and incomplete pairs.
- Treat measured time differences as local discovery/setup observations.
  Run both arms separately for repeatability; sharing a host with another
  benchmark makes wall/CPU inside either arm descriptive, not isolated
  hardware characterization. Do not equate any test collection saving
  with simulator throughput.
- No hosted dispatch, default change, branch protection, Merge Queue
  adoption, registry changes, or removal of any stock compatibility coverage.
  Keep actual Windows and authorized reference FAX gates independent.

## Reproduction on a clean locked checkout

Use a fresh scratch directory and generate a plan for the actual checked-out
commit. When an equivalent tree is republished under a different Commit ID,
generate a new plan rather than copying the old one; the critical witness and
ordered roster hashes can still be checked separately. Do not retry repeatedly
under pressure.

```sh
PY=/path/to/locked-venv/bin/python
out=$(mktemp -d)
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export GITHUB_EVENT_NAME=pull_request
"$PY" -m tools.check_fast_ci_python_lock
"$PY" -m pip check
"$PY" -m tools.compare_scoped_critical plan "$out/plan.json" --report "$out/full.json"
for arm in reference scoped; do
  "$PY" -m tools.compare_scoped_critical "$arm" "$out/plan.json" --report "$out/$arm.json" \
    --probe tests/api/test_gen2_internal.py \
    --probe tests/api/test_native_working_checkpoint_fingerprint.py || exit
done
"$PY" -m tools.compare_scoped_reports "$out/reference.json" "$out/scoped.json"
```

For the independent 49-case application/domain sample, use the same commands
with fresh report paths and replace the probe modules with:

- `tests/application/test_calendar_native_prospect_intake.py`
- `tests/application/test_mixed_global_slot_schedule.py`
- `tests/domain/test_calendar_official_ranking.py`

These modules were chosen together because they share one audited partition;
neither arm reduces their internal cases. The 49-case sample is not a
second independent proof for the shared W52 fixture and is not an all-shard test.
