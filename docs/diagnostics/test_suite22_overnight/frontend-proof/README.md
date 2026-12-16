# Fast CI frontend Git proof

**Current candidate.** See the [receipt follow-up](receipt/README.md) at `b4218661a10a265780e449f35dfe2a8e6bde144c` for the final command, 35 focused cases, 884-path comparison and independent fault results. The original implementation and limits below are kept as observations at their own pins.

[PROVISIONAL] Code `a3c6d03e7587f07f9a667c2568c5933164437f54` on `642e209574408af660c8c44713e6e6133812aad9` repairs a silent failure in the changed-test step. The new deletion rule and added scope require owner approval before adoption. No production source, dependency, manual suite or release gate changes.

On the baseline, a Bash process substitution combined `git diff`, `grep` and `|| true`. A Git failure could leave `mapfile` empty while the changed-test step reported success. In the [paired local replay](replay.json), a Git command that issued no data and exited 91 produced a successful old step with zero test commands. The candidate attempted full Vitest and failed the step even when the npm stand-in returned success. This comparison covers the changed-test step. The workflow defines the stable tests and build in separate steps.

## Selection decisions

The [workflow](../../../../.github/workflows/ci.yml) keeps the existing frontend trigger and job condition, the exact 14-file stable command, install, build and tracked-write check. A stable target selected by the changed-test step still runs twice. Sorting and uniqueness within that step are preserved. The exact path `web/scripts/ci_frontend_changed.py` joins both existing backend lists so changes to the helper exercise the [critical tests](../../../../tests/application/test_fast_ci_frontend_git.py). No new pattern matches unrelated scripts.

| Verified input or failure | Changed-test behavior |
| --- | --- |
| Added or modified `web/src/**/*.test.ts` or `.test.tsx` | Pass that materialized file to npm. |
| Added or modified TypeScript source | Run its tracked `.test` counterpart with the same extension if present. Log a proven absence. |
| No applicable TypeScript path or no corresponding same-extension test | Retain the stable checks and build. No affected test is inferred from imports. |
| Removed or renamed TypeScript source | Keep surviving explicit targets, including a test left behind by a removed source. Add full Vitest even when no target survives or the focused command fails. |
| Direct test renamed by Git to a materialized direct TypeScript test inside `web/src` | Run the new target and full Vitest. |
| Direct test deleted or renamed outside the direct-test scope | Run surviving targets and full Vitest, then reject the step. |
| Missing, failed, malformed, incomplete or inconsistent Git scope | Attempt full Vitest and reject this step even if npm succeeds. |
| Altered helper or successful exit without its completion record | Attempt full Vitest and reject this step. |
| Failed test command, changed checkout or stale PR | Reject the job. No earlier evidence supplies credit. |

The baseline passed an absent direct test as an npm filter. The initial draft `917041bd2b3e39f5f6ed6b2d0a5320488ff4c384` instead requested full coverage of the remaining files. A passing run of those files cannot establish that the deleted contract survived. The new proposal rejects unpaired removals, including a delete and add that Git cannot pair. A recognized rename still needs review for changed assertions. The candidate provides no automatic override. Any exception for a legitimate consolidation would need owner-approved evidence of equivalent coverage.

A separate [independent Vitest 4.1.12 demonstration](deletion-cli.json) used the first draft's unchanged test command and lock in a disposable Node project. Its only passing synthetic test was unrelated to the removed path. The absent filter alone exited 1. Both the combined absent and present filters and the full remaining run exited 0. This isolates why a successful runner exit cannot prove preservation. It did not run the product's React, jsdom or setup code.

## Proof boundaries

The checkout uses depth two without persistent credentials. The workflow compares the helper with the exact checkout blob and runs that blob using the runner's Python 3 in isolated mode. The [helper](../../../../web/scripts/ci_frontend_changed.py) checks the event pins, exact parent order, head object, index flags and checkout status. It reads checked, NUL-delimited Git output, counts a rename once against the event count, and cross-checks every expanded status and path against a second tree diff with rename detection disabled. A different changed-file count, including when GitHub detects a rename and local Git does not, rejects the step. The event count alone cannot authenticate individual paths or rename pairings.

The helper creates a fresh checkout-SHA record only after successful commands and a second checkout check. Nothing reads it outside that step. After the build, a separate read-only step requires the same checkout, an open PR, the same head, target branch and base commit, and the matching live branch tip. The token is scoped to the API step. API errors fail the job.

The local tests establish which Git inputs the step accepts and which npm arguments it requests. They do not establish that every requested case ran. A deliberately forged valid-looking record from committed repository code remains outside this check. A failed checkout, installation, stable run or interpreter launch can stop the job before fallback. Live identity is checked at the time of the API reads. Later movement requires fresh evidence.

## Local evidence

- [Focused checks](verification.json) passed all 15 new controls and six existing draft, preflight, Python 3.12 command and reader-scope checks. Local elapsed time was 36.543 seconds including 18.58 seconds reported by pytest. Child CPU time was 4.414 seconds and peak child RSS was 57,456 KiB. Ruff and actionlint passed.
- [Static workflow tests](static.json) rejected all 13 in-memory mutations, including disabled execution, duplicate step names, a lost baseline target and a missing backend trigger. Clean controls passed before and after.
- [Command comparison](replay.json) covered 29 paired changes and faults, plus seven live-identity scenarios. Only the fresh open PR passed the latter group. Local wall time was 70.385 seconds with 4.500 seconds of child CPU and 28,168 KiB peak child RSS.
- [Six extra path controls](paths.json) verified that a regular file and a basename starting with two hyphens pass literal relative paths. New symlinked sources or tests, a source type change to symlink and a filename containing a line break all triggered full scope and failed the step.
- The [earlier draft comparison](revision.json) found unchanged results in 33 of 34 shared scenarios. The lone change closed the unpaired deletion case. A mixed deletion and a rename to an ordinary source were added to the final replay.

The focused suite, paired command and path replays used one shared Linux CPU at nice +13. Reported block I/O reflects process counters. This is functional verification with variable scheduling delay.

The replay uses the field `reported_empty` to record the exact baseline message `No changed or colocated frontend tests found.` The candidate uses different wording. The replay used real disposable Git trees and literal Ubuntu Bash commands. It substituted only the old Actions base SHA expression, provided the old fetch with a locally available base object and injected the named Git command faults. npm captures its arguments. GitHub CLI returns synthetic responses. A successful stand-in for an absent file means only that the historical command requested that filter. Neither an installed Vitest result nor a live API read is inferred.

Repeat the committed tests on Ubuntu with the Fast CI lock, Git, Bash, cmp and mktemp. Run `python -m pytest -o addopts= -q tests/application/test_fast_ci_frontend_git.py` from the repository root. The two static checks have no Windows exclusion. The 13 Bash fixtures require a Unix runner.

## Limits and rollout

The broader experiment `65dd868393676e8ae5a603f58520acc570e666af` remains separate and inactive here. The candidate keeps the original same-extension policy. Indirect consumers, alternate extensions, setup changes and other test names may still need the wider selection proposal. An incoming rename to this scope is treated as a newly materialized input. A Git rename does not verify preservation of an individual test or assertion.

When evaluating a combination with #2223, retain the helper path in the backend anchor for both effective backend lists, exclude that same path from `outside_critical` and rerun the literal workflow controls on the combined checkout. No prior result may substitute for that run. Keep the [pre-alpha policy](../../../PRE_ALPHA_TEST_POLICY.md) and [release gate](../../../PRODUCT_RELEASE_COMPLIANCE_GATE.md) independent. No product content or new distribution is involved. The helper trigger can start backend checks. Unknown scopes and real removals can add the full frontend cost. Queue time, billed runner minutes and any improvement to CI elapsed time remain unmeasured.
