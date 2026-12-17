# Proposed required check · Fast CI final

**Design only, 16 December 2026.** No final-job or protection change. The backend evidence in [#2223](https://github.com/Jasmetk0/squash-tour-beta/pull/2223) and frontend evidence in [#2229](https://github.com/Jasmetk0/squash-tour-beta/pull/2229) are combined in [draft #2257](https://github.com/Jasmetk0/squash-tour-beta/pull/2257) (head `f21a233338a613a0487f24126363b9198e2c446b`). At initial hosted review the [selector audit](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936483) passed: 5,268 identical critical IDs across reference, production-only, test-only, mixed and invalid-base probes; all 5,159 reviewed IDs retained; 17 Earth tools cases remained explicit-only until #2216. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936804) passed the routing, backend preflight, frontend build and security jobs; all thirteen execution shards succeeded, but the backend aggregate failed (see the 17 December diagnosis below). Do not equate this evidence with the final required check or adopt new protections yet. One coordinator edits [ci.yml](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/.github/workflows/ci.yml). Keep the existing event-wide pull_request trigger without path filters. Keep dedicated product acceptance, human review and owner control independent.

## Why the existing aggregate is insufficient

Backend PR critical runs only on the backend path. Docs-only quick check currently echoes a message. The docs_only filter means at least one path matched, not that every path is documentation. A PR can contain Markdown plus an unrecognized runtime input. A failed Git diff in the existing frontend pipeline can yield an empty changed-test list. A green final check must not certify any of these by omission.

## Contract for one final job

Append a single stable job named **Fast CI final** with no matrix, checkout, secrets, write access or execution of PR-supplied scripts. Use a small inline evaluator with untrusted values passed as environment JSON, no expression interpolation into shell code. Review changes to the evaluator and path policy against the trusted base. Never use pull_request_target to run PR code.

```yaml
# Dependency shape only. Add the evaluator and tests before deploying.
fast-ci-final:
  name: Fast CI final
  if: ${{ always() }}
  needs: [changes, python312-world-package-security, backend-preflight,
          focused-backend-contracts, backend-critical-shards, backend-tests,
          frontend-checks, docs-only-check]
  runs-on: ubuntu-latest
  timeout-minutes: 2
  permissions: {}
```

1. Require changes success. Validate every known routing flag strictly, completeness of the changed-file set including both rename sides, base/head and actual tested merge identity. No blank defaults. Independently validate the route against the reviewed policy. An unreadable or truncated diff, zero recognized routes, new job without a policy, unknown path or contradictory flags must fail until explicitly mapped. A designated broad fallback is acceptable only if it actually covers the path.
2. Require exactly success from each applicable dependency and exactly skipped from intentionally excluded dependencies. A cancellation, failed prerequisite, missing result, wrong skip or unexpected execution fails. Never use continue-on-error to conceal a required failure. Reject a cancelled workflow even when other results are green. If the final job never reports, protection must remain unsatisfied.
3. Validate backend-core implies backend. Require the aggregate to verify the complete collection, planned partitions, per-shard identity, same workflow run and attempt, actual checkout, no missing/overlapping IDs and explicit skip accounting. A successful matrix summary alone cannot prove coverage. Require execution evidence for the relevant reusable workflow jobs.
4. For frontend require build, baseline tests and explicit evidence for each selected test or a proven empty changed set. For dedicated Earth checks require actual execution attestations from the appropriate steps, including calibration and realism when selected. Distinguish the Python environment route from core. Preserve the independent World Package security job.
5. For docs-only require every file to be classified as documentation under reviewed rules. Add a lightweight link and scope check. For exempt browser-only paths require evidence of the exact owning workflow at the same checkout or a mapped dedicated check. Do not treat a green Fast CI result as proof those browsers ran.

| Change or injected condition | Expected outcome |
| --- | --- |
| Markdown only | changes and validated docs check succeed, expensive jobs skipped |
| Web only | frontend required, backend omitted only if no backend selector matches |
| Backend core | backend preflight, focused preflight, matrix and aggregate required |
| Dedicated Earth path | dedicated checks plus backend when routed, full matrix whenever core also matches |
| World package or ci.yml | union of backend, web and any explicitly selected security or Earth requirements |
| Python lock or pyproject | backend, environment and Python 3.12 security, plus applicable routes |
| Docs plus code | union of code requirements, no docs-only shortcut |
| Unknown path, missing diff, suppressed test, missing proof, stale SHA, duplicate partition, cancellation | final result must not be green |

## Adoption

Use fixture-based unit tests for the evaluator and selection proof, then observe an unrequired check on representative real documentation, mixed, backend and frontend PRs. Verify a known failure on disposable inputs. Confirm the exact emitted check name and GitHub Actions source are unique in the ruleset picker. Test the latest merge checkout after a base update. If merge queue is used, implement merge_group routing and event-specific identity first. The current workflow assumes a PR event. Keep the existing protections until Radim authorizes the new requirement. Retain the last working check during rollback. Never bypass an independent failed release or acceptance workflow.

[GitHub required checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) · [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)

## 17 December · #2257 exact failure and bounded next change

[Fast CI 49895936804 aggregate log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49895936804/job/153784032974) rejects `pytest-shard-3-attempt-1` in `compare_run` → `environment` of `tools/verify_critical_matrix.py`. This is a genuine red proof, not a passed aggregate. Independent log readback for collection plus all 13 shards:

| Evidence field | Collection and all shards |
| --- | --- |
| Merge checkout | a492b94442655ae78aa42443d25124ef87826f15 |
| Python / pytest / SQLite | 3.11.18 / 9.2.0 / 3.46.1 |
| Lock digest | 4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f |
| Installed distribution digest | 1c3df0103fdfb461b25fa0e3c2798be7c608239300d4c143411d99dbd4eaa18e |
| Settings digest | fd3c3b0cb75684b85a39ddc152ff710f542e1e65ec92797c75cb86852f53a329 |
| Runner family in job logs | ubuntu-26.04 across all 14 |
| Runner image revision | collection + 10 shards 20261129.15.1; shards 3, 6, 7 20261214.36.1 |
| Declared selection | 5,268 collection; sum of shard selected_cases 5,268 (not verified coverage) |

The current proof compares the ephemeral image revision for equality. The environment otherwise matches on every logged functional identity field, and all 13 shard jobs succeeded. A weekly hosted image rollout is not necessarily a change to the Python sporting/test contract, but equality on these fields alone does not prove equivalence of every OS-dependent tool. Keep the existing check red until a reviewed correction passes; do not manually mark it green or rerun a whole matrix hoping for a uniform host.

**Proposed bounded repair within #2257, not implemented:** distinguish functional CI identity from benchmark identity. Add a validated runner-family/OS-release fingerprint (record actual distribution ID/version and architecture, never assume ubuntu-latest means one stable distro); retain exact Python, pytest, SQLite, implementation, optimization, dependency/lock/settings, checkout, event, run/attempt, node witness and phase/skip integrity. Require a nonempty validated provider image revision and retain it per collection/shard; for the functional matrix only, permit differences in actual hosted patch-image revision when OS family/version and all required functional fields match. Any new/changed OS family, invalid/missing identity, mismatched execution flags, lock, versions or settings still fails. Consider explicitly pinning the already-observed distro family only after confirming runner availability; changing distros is a separate acceptance. Benchmark A/B stays stricter: same host/workload/engine build and controlled repetitions, report exact runner images; never compare speed using mixed revisions as equivalent proven hosts. For tests relying on system binaries/native libs, record required tool versions or keep separate dedicated acceptance. No broad weakening of provenance or skip rules.

Add positive regression to `tests/tools/test_fast_ci_evidence.py` reproducing the two recognized same-family revisions from the logs. Retain the existing negative runner-image None/"different" cases and all current fault mutations. Add wrong distro/architecture, empty/malformed revision, missing family, one changed functional identity field, stale run/attempt and newly missing node. Verify strict distinct comparison for performance claims (not a functional gate). Focused proof tests first; run the full critical selector/matrix once on the final post-runtime-integration candidate, ensuring the new Native Cup critical node remains included. Do not merge old #2257 against a stale selection; rebase/reconcile after #2261 and rerun exact fresh witness/coverage. One projected extra hosted wave only when the tested final tree is ready; no dispatch issued by this review. Coordinator owns #2257; no simultaneous edits to #2261.

**Required-check adoption:** live branch metadata reports `protected: true`, but detailed legacy protection read returned HTTP 403 (connector permissions); therefore its exact required-check list is unverified. Confirm GitHub Settings → Rules/Branches with Radim before any change. Never rely on the absence of a combined status or a skipped check to infer there are no rules. The proposed stable `Fast CI final` remains a subsequent dedicated implementation: test positive and negative fixtures, observe real docs/web/backend/mixed routes, verify non-green on missing or cancelled prerequisites and verify latest-head identity. Owner approves rules after observation; no current protection changed.
