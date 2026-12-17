# Phase 10J · evidence for independently captured local CI arms

The local comparator already rejected repeating the same input path. It now
also rejects identical capture IDs at different paths: copying a valid
reference/scoped pair cannot double its reported sample count. Every report
produced by the local runner carries schema 2 and a fresh UUIDv4 capture ID;
the comparator requires these IDs to be distinct across both modes, in
addition to existing plan, ordered cases, fixture origin, phase and timing
checks. An ID is an accidental duplication guard, **not** authenticity or
proof of independent hosts. Older checked-in evidence remains historical
but cannot be fed to the new comparator; capture a fresh pair instead.
No runner, workflow, branch protection, selection or engine change.

## Exact local verification

Runtime code checkpoint:
`ac6613982a8601ccf5a07b0e7d02fe3fcd76c29b`. Subsequent changes are evidence
documentation only. **29 focused comparator/runner tests passed** in
1.42 s on locked Python 3.11.18. Ruff and whitespace checks passed.

A fresh full audited plan followed by one scoped/reference CLI pair on
`tests/domain/test_run_calendar_horizon_limits.py` selected 12 cases in
both arms. Both emitted schema 2 with different IDs and matched all
36 ordered passing setup/call/teardown phases and fixture provenance.
The respective local wall times were 0.520 and 9.993 s; this mostly
measures collection of one small scope, not a whole-suite/hosted speedup.
The same pair copied to two extra filenames was rejected with exit 2
and no comparison output. [Raw bounded evidence](evidence/gen2-phase10j-scoped-captures.json).

## Future Fast CI gate stays off

Read-only refs were still `buuk@fa4cd02d`, `#2257@f21a2333`,
and `#2261@c2b20fa8`. Follow the existing
[exact hosted adoption checklist](FAST_CI_FINAL_ADOPTION.md) and
[Phase 10I merge-tree conflict inventory](GEN2_PHASE10I_SCOPED_EVIDENCE.md).
First reconcile #2257's gate/workflow semantics on the final product
base, review the exact planned and executed IDs, then request separate
permission for cheap scope/failure/freshness hosted validations and
one full mixed proof. Require the exact `Fast CI Final` check on the
current synthetic merge SHA and expected App. This work does not
authorize a matrix rerun, required check, or merge-queue activation.
