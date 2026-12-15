# Admin browser inputs and launch checks

**Proposal for owner review.** Start at `buuk` `642e209574408af660c8c44713e6e6133812aad9`. The code ends at `a0c7932a3fcd8d8d7a568b5c26ae9ffb418a79b1`. The only workflow edits are 18 added positive paths in 14 existing jobs. Remove those lines to reproduce the original files byte for byte. The Draft gate, Ready and manual entry points, Full Test Suite, browser commands, shared selector for six hybrids, timeouts and production code are unchanged. No runner saving is claimed. Existing floating Actions and browser dependencies can change results between runs. This internal CI change introduces no product dependency, content or data change and grants no release clearance.

## Why those paths matter

An isolated helper edit can miss dispatch entirely. A selector inside the job cannot repair that omission. These are standard Admin and compatibility scenarios. Their names alone provide no evidence of a Gen II run.

| Added script under `scripts/` | Current execution path | Additional Ready jobs for an isolated edit | Historical job seconds |
| --- | --- | ---: | ---: |
| `admin_first_tournament_smoke.py` | Shared server, setup and checks via direct calls or `--serve`. Saved Group and Saved Player Replay already match. | 14 | 4,067 |
| `admin_world_country_checks.py` | Large Initial Cohort checks countries and digest around Save and restart | 1 | 192 |
| `full_simulation_server_tasks_browser.py` | Boundary Targets calls its `serve` | 1 | 249 |
| `real_hybrid_first_ranking_week_browser_checks.py` | Hybrid Format progression reaches ranking | 1 | 233 |
| `real_hybrid_full_simulation_task_browser_checks.py` | Hybrid Format progression reaches the task. Multiround uses a different path. | 1 | 233 |

Count each workflow once on mixed edits. [Hosted observations](hosted.json) include run, job, attempt, tree, parents and command comparisons for 14 successful PR jobs from five PRs. All workflow bytes match the base. Four #1576 jobs used an older smoke script. The 4,067 seconds (67.78 runner-minutes) are a reference for possible **added** work. They include 3,218 browser step seconds, 264 embedded pytest step seconds including shell overhead, and seven selector seconds. Job time runs from start to completion. Wait from job creation to start sums separately to 596 seconds. Workflow elapsed includes other overhead. Billing and runner CPU are unknown.

## Replay and actual selection

[Path replay](paths.json) uses first-parent merge differences through the base with 50% rename detection, both names, and matches before Draft or step conditions. Segment matching and picomatch 4.0.4 agreed for 11,373 paths across 29 browser workflows. GitHub's 300-file boundary remains unverified for #1303.

| Merges | Edited 14 before → after | All 29 before → after | Removed |
| --- | ---: | ---: | ---: |
| Last 118 | 48 → 48 | 328 → 328 | 0 |
| Last 611 | 987 → 1,206 | 2,246 → 2,465 | 0 |

None of the five scripts changed in the last 118 merges. Of 219 additional matches on 20 older PRs, 176 predate the workflow. Historical references expose 43 gaps on 16 PRs, including 10 pairs involving changes to `create_smoke_app` (#1442), `setup_run` (#1496) or `verify_viewer` (#1690). This replay cannot establish which jobs actually ran.

[Hybrid records](hybrid.json) preserve 206 local selector probes and 18 historical run records. On two #1560 heads, the existing selector isolated `previewCalendarTourNativeBirthSporting`. The six Chromium steps skipped each time. The jobs still took 187 and 182 seconds including 18 selector seconds each. On #1548 the event base preceded the checkout's first parent. The extra workflow and selector changes correctly kept all six browsers. Successful attempts took 2,163 job seconds. Run `39292226735` also incurred a 160-second failed attempt with a connection reset fetching `/hybrid-ranking-policy`. Different inputs prevent a causal time comparison.

## Guard and limits

[Checks and mutations](checks.json) pin path checks at `80cf51ae`, exact launch arguments and hybrid ordering at `2078af1d`, and duplicate launch and Python optimization checks at `a0c7932a`. The policy retains all 34 parameter IDs and explicitly names 16 Admin workflows so deletion fails. It covers 104 required paths. The 216 path and gate controls include every single omission. The command checks rejected 424 malformed variants and retained 48 positives. Independent review confirmed 260 rejections including 44 earlier misses. An arbitrary earlier step changing `GITHUB_ENV` remains outside this assertion. Inspect setup, environment and script semantics separately.

Fast CI runs the policy in backend preflight and the critical suite on `backend_core`. The policy file here selects it. **Workflow-only changes and isolated smoke or world helper edits do not select that backend at this base.** The separate matrix proposal at `c1822271` covers these inputs. The browser filters here remain independent.

```sh
PYTHONPATH=src:.:tests/api GITHUB_EVENT_NAME=critical_partition_acceptance \
  python -m pytest -o addopts= -q tests/application/test_ci_acceptance_phase_policy.py \
  tests/application/test_admin_group_browser_ui_contract.py
node --test web/scripts/ciHybridBrowserImpact.test.mjs
```

All 54 local Python cases passed at each code pin and matched the corresponding IDs in #2192 run `49381009552`. The final pytest run took 288.62 s on a contended CPU. The unchanged Node suite passed 29 cases at the path pin using a sibling install with identical lock bytes. A separate eight-process ABBA/BAAB comparison over identical corrected YAML timed warmed policy bodies for 16 workflows. Mean CPU was 0.0932 → 0.0968 s, wall 3.029 → 3.235 s and peak RSS 27,304 → 27,394 KiB. These local measurements exclude imports and provide no hosted estimate. Run all 14 affected browsers on the approved Ready or manual candidate. No local Chromium acceptance or transfer of historical passes is implied.

## Deferred decisions

[Remaining inputs and costs](followups.json) separates the optional 18 eager-import paths in eight jobs. Each of four missing imported symbols blocked launcher startup before argument parsing. The isolated proposal `97373e11` also passed policy controls on the final guard as `1ac1e6554067874b9e9b0091f457b83745b9d30b` with 34 policy cases and 18 single-removal controls. Neither variant is included. All seven extra historical matches preceded the workflows.

Review dependency and data costs separately. Eight edited jobs miss the web manifest and lock (2,001 reference seconds per isolated edit). All 14 miss pyproject, Vite, TypeScript, both world directories and tuning. Adding globs disables the hybrid exception under the current parser. Three Full Simulation jobs also miss the SQLite engine. Four embedded pytest path gaps cover 11 critical cases observed on #2192. The remaining Native process inputs are listed in the replay. No broad expansion or retirement is proposed here.
