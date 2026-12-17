# #2257 owner reconciliation, Git-only candidate

Base: `314d00a523ab5dc8b214cbc104a0f405b2504290`; reviewed owner: `f21a233338a613a0487f24126363b9198e2c446b`. This is a linear, isolated candidate based on the accumulated product/CI tree, **not** a merge into either branch. No source owner ref, branch protection, workflow, lock or runtime was changed.

The nine Git text conflicts do not represent nine missing features. Compared against the exact owner and candidate pins:

| Conflict | Semantic resolution |
| --- | --- |
| `.github/workflows/ci.yml` | Keep current workflow byte-for-byte. The owner sequence (stable baseline, changed tests, build, live-base validation) remains represented by the single proven selector/legacy fallback, distinct build receipt, and freshness guard. Do not reintroduce the separate redundant baseline invocation or remove exact final/independent browser proof. Owner's broader docs pattern would allow non-Markdown beneath docs; retain reviewable path classification and fail-closed fallback. |
| `web/scripts/ci_frontend_changed.py` | Keep Git path/count/rename/checkout validation, broad frontend dependency fallback and exact combined-run case proof. Make the reviewed 14-file baseline mandatory and regular/materialized on the compatibility path as well. Vitest path filters can otherwise run the remaining baseline files with a zero exit status. |
| `tests/application/test_fast_ci_frontend_git.py` | Keep owner roster and scenarios plus negative cases where one baseline file is absent or replaced with a tracked symlink, despite successful diagnostic full execution. |
| `tools/pytest_telemetry.py`, `tests/tools/test_fast_ci_checkout.py` | Keep original image captured at test start and fail a leak, rather than reading a post-test environment value as proof. |
| `tools/verify_critical_matrix.py`, `tests/tools/test_fast_ci_evidence.py` | Keep explicit hosted-image validation, attempt-pinned receipts following result publication, and additive Portfolio critical sentinels. Retain the immutable historical 5,159-ID witness. |
| `tests/tools/test_fast_ci_scope.py`, `tests/tools/test_fast_ci_preflight_wiring.py` | Keep existing owner tests where their semantics survive, with stricter base API/ref agreement, exact per-area receipts, delegated browser ownership, unselected-job checks, and cancellation/rerun controls. |

Published hosted evidence is not established by these local tests. Exact runner identity, real Actions artifact metadata/readback and independent browser-provider execution still need hosted acceptance on an authorized pinned tree. Branch protection must not be changed before that acceptance. A synthetic Git merge-tree against the owner is not a clean merge certificate; integration should consume the linear reconciliation candidate rather than reapplying a superseded owner patch.

Local evidence: 507 tests passed in the full five-module owner scope (frontend literal Git, checkout, evidence, preflight wiring, scope); Ruff and `git diff --check` passed. No hosted Actions ran.
