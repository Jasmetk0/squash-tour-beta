# Engineering quality policy

Code Health 10.0 is a target. Every integration requires evidence that the final
PR head preserves security, deterministic execution, data integrity, historical
compatibility and test contracts. Apply this policy to the complete diff from
the current PR target to the final PR head, including any transferred or renamed
responsibility. Record the base and head SHAs next to the evidence.

## What blocks integration

| Scope | Automatic CodeScene checks | Required review |
| --- | --- | --- |
| Engine, API, native extension, shipped CLI, frontend and unclassified paths | Hotspot decline and critical Code Health rules | Review each new file below 10.0 and each reported decline. Block an actual critical finding or a material regression even when the automatic check passes. |
| Discovered Python and frontend test modules outside the strict acceptance paths | Hotspot decline | Preserve the independence and coverage of the assertions, isolated state and failure detection. Block regressions that hide a failure, deselect required cases or weaken contracted evidence. Review test structure findings in context. |
| CI runners, collection hooks, test setup, shared acceptance helpers, artifact validation, acceptance scripts and tools that operate on real data | Same checks as shipped code | Block incorrect pass/fail reporting, unreliable selection, authority or safety regressions. |
| Explicitly listed local diagnostics | Hotspot decline | Review structure in context. Keep file operations, scope and reporting accurate. |

[CodeScene configuration](../.codescene/custom-quality-gates.json) uses the first
matching path. Only `scripts/profile_native_full_simulation_step.py` has the
diagnostic rule in this rollout. The strict rules for `tests/api/**`,
`tests/experiment_gen2/**` and the executable Country history witness
precede the standard test module patterns. This keeps modules that both
collect as tests and run as evidence-producing subprocesses under the
strict rule. Collection hooks, `tests/support/**`, `web/src/test/**`,
`tools/run_pr_critical_lanes.py` and `web/scripts/**` also use strict
review. Keep acceptance infrastructure in those strict paths.
All path rules enforce the project's configured refactoring and supervision
goals. The rollout preserves existing hosted goals and checks their actual
configuration before the first approved run. The numeric new-code threshold
is a review target. The reviewer must use the full-scope CodeScene report or a pinned local
report to see new files below target and declines outside hotspots.
[CodeScene path-based gates](https://codescene.io/docs/guides/pr-integration/integrate-into-ci-cd.html#custom-quality-gates-advanced-config-as-code).

### Review evidence

For each new file below target and each reported decline, record the path,
specific finding, affected responsibility, consequence, and decision. The
decision is one of **fix**, **evidence shows no material regression**, or
**defer non-blocking debt**. Reference the assertion, code path or existing test
that supports the decision. For deferred debt, add an owner and a review
checkpoint to the existing backlog. A missing decision is pending review. An
improvement in another file has no bearing on the decision.

Treat reachable security flaws, corrupt or incompatible Saved history,
non-deterministic effective results, invalid sporting outcomes and missing
or unreliable acceptance evidence as blockers. Unresolved plausible
security risk remains open until the trust boundary is verified. For a tool
finding, absolute score and line count are signals. Examine the actual control
flow, coupling, duplicated authority and the effect on future modification.
Avoid moving the same problem across files or changing an established interface
to improve a score. Start debt work with frequently edited, high-consequence
paths and review the backlog at integration checkpoints.

### SonarQube Cloud

Keep the existing **Sonar way** gate and its evaluated conditions. Use the
latest PR analysis. Scope local IDE output to the files and rules it actually
checks. Record each Cloud issue individually. Fix genuine defects and leave
unresolved security risks open. An authorized reviewer can mark an individual
issue `False positive` when its input contract or control flow proves the
reported defect absent. Record that proof on the issue. Reopen the issue if
the evidence or its boundary changes. A designation of non-blocking debt
does not override a cloud gate. Keep production, test and tooling files in
analysis. A missing coverage result carries no coverage evidence.
[Sonar issue dispositions](https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/issues/editing).

## Rollout and rollback

1. Review the versioned config separately from production changes. In
   [CodeScene project configuration](https://codescene.io/projects/88726/config/delta-analysis),
   an authorized project reviewer records the current profile, threshold,
   exclusions and goals before rollout. The last published profile was
   `The Bare Minimum`. Verify that the deployment accepts the branch file.
   The documented PR integration reads it from the PR branch.
2. Before updating a PR head, agree on the final base/head, all required
   acceptance evidence and the authorized run. Verify the check displays the
   intended configuration and covers each path scope. Compare the published
   results with local evidence. Missing, skipped, pending and failed checks
   do not satisfy the project's merge policy. Keep the existing applicable
   acceptance and security requirements, including CodeQL.
3. Add a dedicated GitHub ruleset for `refs/heads/buuk` only after verifying
   the required check names and GitHub App sources on the rollout PR. Start
   disabled and validate the contexts, including their delivery on docs-only
   PRs. Activate only with approval. Keep the existing `Protect buuk`
   ruleset. Configure per-scope acceptance through its verified results on
   the final head. GitHub required checks by themselves do not verify that
   a scoped job actually ran or that the reviewer completed the findings
   record. [GitHub rulesets](https://docs.github.com/en/rest/repos/rules).
4. To roll back, disable the new GitHub ruleset first, then revert the policy
   configuration commit. Confirm that the last verified CodeScene project
   profile is active again. If a hosted field was explicitly changed,
   restore its recorded value. Any remote revert or adjustment requires its
   own approval. Reopen an individual Sonar disposition if its proof was
   wrong or its trust boundary changed.

## Proposed archive CLI trust boundary

The internal archive CLI is for a trusted local operator. The operator selects
the archive and starts the command under an OS account with only the file
access needed for that operation.

Remote services and LLM-driven automation must never pass unchecked
local paths to an archive process with broader file permissions. The managed
HTTP import accepts archive bytes and supplies its own upload stream. Preserve
that boundary for remote input. If a separate wrapper is approved later, it
must validate input and enforce its own file access scope before opening a
file. Archive format, regular-file and identity checks protect what was
opened. File authorization belongs to the caller's trust boundary.

The deployment owner must confirm how the CLI is invoked and which account has
access before closing SonarCloud S8707. This proposal records the intended
boundary for review across the CLI, HTTP service and any supported wrapper.
