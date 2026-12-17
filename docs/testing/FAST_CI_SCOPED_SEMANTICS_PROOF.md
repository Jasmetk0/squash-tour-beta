# Scoped Fast CI semantics: a local-only paired probe

This is a non-default sibling of the existing [scoped collection candidate](FAST_CI_SCOPED_COLLECTION_CANDIDATE.md),
not a substitute for its whole-suite witness, the strict backend matrix verifier,
or the [Fast CI Final provider acceptance](FAST_CI_FINAL_ADOPTION.md).
Nothing in the existing planner, workflow YAML, hosted runner image rules,
or branch protection selects this probe.

## Run one bounded comparison

Use the repository's existing locked Fast CI CPython 3.11 / pytest 9.2 environment
and a clean full checkout. Choose at most two tracked test modules with
`pr_critical` cases. Use a fresh directory outside the checkout:

```bash
PY=/path/to/locked-venv/bin/python
export PYTHONPATH="$PWD/src" GITHUB_EVENT_NAME=pull_request PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$PY" -m tools.prove_fast_ci_scoped_semantics --out /tmp/unique-local-proof \
  tests/domain/test_calendar_global_slot_contracts.py \
  tests/infrastructure/test_resilience_v3_desktop_backup.py
```

A uses ordinary broad pytest discovery and then executes only these complete
modules in recorded order. B is a separate fresh pytest process using the
existing ScopedPartition guard, collecting the same module list only. The
semantic witness binds marker arguments (including values and reasons inside
`pytest.param`), CallSpec values, indices and fixture scope, provider names,
declared dependencies and parameters, and runs before any fixture setup. For
supported types the encoding is typed/order-preserving; arbitrary Python
objects, callables and unknown values do not get an optimistic digest.

Both arms must complete. Compare ordered fixture setup/finalization and every
test phase, allow only the same strictly recognized conditional skips, refuse
xfail/xpass, and reject partial phase traces. A matching pair does not certify
that every runtime value or side effect was identical: comparison observes
registered fixture requests and phases, not arbitrary return values or all
unexecuted import-time semantics. Raw arm files/logs and temporary directories
remain local debug evidence. Share only the reviewed aggregate/provenance;
do not upload arbitrary fixture inputs or test logs.

The regression mini-suite exercises omitted-module import side effects:
identical IDs and marker names can hide changed indirect parameter values,
`skipif` conditions, or reason kwargs; B refuses fixture entry. A separate
control leaves both collection signatures unchanged but alters a fixture's
computed value. Only actual execution detects that failure. A passing control
and incomplete-execution/unplanned-skip rejection remain separate tests.

## Verified local result, 17 December

Clean executable checkpoint `2f6646eb872843ffb3060b5a3871ec3e7fd07acc` (tree
`372d44cc0a458398224487903c51d6305d0452ad`) on the same input tree as published
`c9b3b17bb9da5b31666dfd48d92e16bca89f67d3` plus this proof. Locked CPython
3.11.18/pytest 9.2.0, x86-64 Linux, SQLite 3.55.0. Both selected module arms passed
10 tests with the same one planned `bounded_tmpfs` skip (not a pass). All 11
ordered IDs and semantic signatures matched
(`e737551799d1fe56881e99c203f2bc49b2fa090df3e2a58d6e0d8ff2533575ca`),
alongside 10 fixture starts, 10 fixture finalizations and all 33 test phases.
The ordinary broad arm reported 8,515 deselected tests; they were not run.

In this one shared-host run, collection was 47.49s to 1.10s and process wall
52.69s to 2.82s. Native validation work shared the host, A ran first and only
two modules were executed; these numbers are diagnostic and not a CI savings
or complete shard result. The first local implementation correctly failed to
produce evidence when pluggy needed a hashable observer while restricting
hooks across nested conftests. Identity equality fixed that observer bug;
the subprocess regression now includes nested-conftest detection. The clean
proof/plan targeted suite passed all 39 tests; Ruff and Git diff checks passed.

## Minimum remaining acceptance (no jobs dispatched)

1. **Keep the default intact.** Review this local witness and its negatives
   separately from any routing change. On an existing exact candidate, reuse
   still-applicable broad/frozen selection evidence; repeat a full audit only
   when selection inputs, test fingerprint/tooling or the exact relevant
   source changed. Do not extrapolate two complete test files into a 13-shard
   runtime pass.
2. **Fast CI Final provider gate:** after separate owner approval, use a small
   disposable candidate that selects one existing delegated browser owner
   (e.g. Entry Timing), without activating backend/cloud-heavy checks unless
   the actual diff proves they are required and separately approved. Observe
   the exact head/base synthetic merge, live owner receipt, and published
   archive ID/digest. Confirm a ready owner via a Final-only recheck and
   observe one owner partial retry or real cancellation; no stale success
   may be reused. A real fork provider receipt is a separate small check only
   if claiming fork support. Reuse an already applicable docs-only/Fast CI
   success if its relevant workflow inputs are identical; use cheap local
   negatives for malformed, wrong-attempt or expired metadata instead of
   damaging provider evidence.
3. **Scoped adoption gate, independently:** after owner approval, trial one
   representative **existing** exact shard as a non-blocking shadow alongside
   the ordinary result on the same hosted candidate and matching locked
   runtime/image. Keep independently audited plan, producer attempt/checksum
   and provider archive identity, existing strict shard verifier, and an
   ordered equal runtime outcome with all fixture phases and skip reasons.
   A sampled hosted shard is a decision point for a wider pilot, not authority
   to replace the ordinary matrix. Unsupported semantic values, altered
   import behavior, coverage shifts or unclear fork/retry state mean keep
   broad discovery. Do not repeat the expensive matrix solely to observe
   runner images; do not make a check required from local evidence.
