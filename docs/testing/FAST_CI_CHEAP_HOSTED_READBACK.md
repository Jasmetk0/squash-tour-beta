# Fast CI Final: offline validation of a future cheap hosted drill

Use this **only after** the owner has reviewed the exact workflow and
separately approved disposable hosted acceptance. The tool reads retained
JSON; it cannot start CI, read credentials, change repository settings, or
make a result required. Existing test fixtures establish verifier behavior,
not actual GitHub acceptance.

From an independently reviewed candidate, pin repository, PR number,
workflow ID, trusted expected GitHub App ID, event head/base, and the
Actions run ID and attempt. Pin the actual tested PR merge commit from
the dispatcher/log evidence, not from an arbitrary same-head run. Save the
following **read-only** REST responses in a single JSON object using the
keys below. Keep all required responses from the same observation window;
a later base or head change expires a previous positive observation.

| Bundle key | GitHub REST response, relative to `repos/{owner}/{repo}` |
| --- | --- |
| `run` | `actions/runs/{run_id}` |
| `jobs` | `actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100` |
| `merge_commit` | `git/commits/{pinned_merge_sha}` |
| `pr` | `pulls/{pr_number}` |
| `live_base_ref` | `git/ref/heads/{base_ref}` |
| `checks` | `commits/{check_attachment_sha}/check-runs?check_name=Fast%20CI%20Final&filter=latest&per_page=100` |

Keep the API envelopes and do not synthesize missing IDs, states or
counts. `check_attachment_sha` is the actual PR-head or exact synthetic
merge SHA where the provider exposes the required check. If more than
one matching result comes back, the review is blocked. Never use an
attachment SHA as a substitute for the checked-out merge proof. The
readback confirms the named check's observed attachment, separately
from the actual git commit's ordered parents, and associates the check
to the exact Actions job using its `check_run_url`, suite and trusted App.

```bash
python tools/verify_fast_ci_hosted_readback.py capture.json \
  --repo "$REPO" --pr "$PR" --workflow "$WORKFLOW_ID" --app "$TRUSTED_APP_ID" \
  --run "$RUN" --attempt "$ATTEMPT" \
  --head "$EVENT_HEAD" --base "$EVENT_BASE" --merge "$TESTED_MERGE" \
  --base-ref "$BASE_REF" --case docs-positive
```

| Case | Expected observation |
| --- | --- |
| `docs-positive` | Scope plus docs quick check and Final pass, no frontend or backend compute |
| `frontend-positive` | Actual frontend test selector, build and freshness guards, then Final pass |
| `frontend-failure` | Actual named frontend test step fails, Final fails, and backend stayed skipped |
| `cancelled` | Cancelled workflow leaves a real failed/cancelled Final check. Missing, skipped, neutral and successful checks are not valid cancellation evidence |
| `stale-base` | Same PR head, moved live base agreed by both provider responses, a recorded named freshness guard failure and failed Final |

Keep the emitted verdict and SHA-256 of the supplied capture. The checksum
identifies the captured bytes; it does not prove that the local file came
from GitHub. All captures require trusted acquisition, actual run linkage,
and separate review of which ref/commit GitHub would require. The tool
does not try to infer why an absent or ambiguous provider response failed;
treat that as missing acceptance evidence, not permission to relax the
checks. If GitHub omits an attempt/job link, do not synthesize it.

This narrow receipt intentionally does not cover mixed/full matrix
acceptance, signed test outcomes, runner image compatibility, fork
provider behavior, rerun jobs retained from an older attempt, delegated
browser artifacts or merge queue. It changes no workflow and cannot
authorize an adoption or protection change. See
[the adoption scope](FAST_CI_FINAL_ADOPTION.md).

GitHub response references: [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs),
[jobs and the job-to-check link](https://docs.github.com/en/rest/actions/workflow-jobs),
[check runs](https://docs.github.com/en/rest/checks/runs), and
[required-check handling of skipped/neutral states](https://docs.github.com/en/pull-requests/managing-pull-requests/managing-protected-branches/about-protected-branches#require-status-checks-before-merging).
