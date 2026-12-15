# Browser script trigger review

**No workflow changes.** At `642e209574408af660c8c44713e6e6133812aad9`, 29 workflows launch Python browser commands. I found **28 missing active workflow/path pairs across 24 workflows** and **18 additional pairs where a helper is imported at startup but its scenario is inactive**. In total 25 workflows have a gap. No path omission here proves a product regression.

[Summary](summary.json) lists exact missing paths, Draft policy and job counts. [Graph and history](browser.json) records 39 shell command templates after expanding the Claude script names, 30 distinct Python entry files and 43 reachable script files. Call sites come from the source and workflow arguments. No Chromium session or CI job ran for this diagnostic. All 29 have manual dispatch.

## Admin routes

Fourteen workflows omit `scripts/admin_first_tournament_smoke.py`. Each has one browser job and waits for Ready or manual execution. Each row below names the routes in addition to the Saved Group workflow, which already covers this file. Paths are relative to `scripts/`.

| Workflow | How the common smoke code is reached | Additional active missing trigger |
| --- | --- | --- |
| Six hybrids below and `prealpha-real-cyclic-tie-browser` | `admin_saved_group_browser_smoke.py` imports the smoke module at line 24, calls setup at 112 and starts itself with `--serve` at 61, calling `create_smoke_app` at 791 | Ranking and task helpers on Hybrid Format only, below |
| `prealpha-full-simulation-boundary-targets-browser` | Direct setup import at 17 and a self-restarted server using `serve` from the tasks script at 18 | `full_simulation_server_tasks_browser.py` |
| `prealpha-full-simulation-controls-browser`, `prealpha-full-simulation-server-tasks-browser` | Direct imports at 23 and 20, including `create_smoke_app` for their own server | None |
| `prealpha-large-initial-cohort-browser` | Launches the smoke script with `--serve` at 39–40 | `admin_world_country_checks.py` imported at 22 and called for both package digests and country validation |
| `prealpha-selected-append-browser`, `prealpha-week2-ranking-integrity-browser` | Both import at 20 and launch `--serve` at 82 and 174 respectively | None |
| `prealpha-shell-browser` | YAML line 113 directly starts `--serve`. The two calendar checks imported by the separate shell script already have triggers | None |

`admin_first_tournament_smoke.py` imports the three Saved replay, Tour and country helpers only inside `run_acceptance` at 539–544. The Saved Player Replay workflow passes all three options and covers those files. Calling `setup_run`, importing browser utilities or running `--serve` never calls that acceptance function.

## Eight shared group launchers

The launcher imports smoke, completed-group, progression, first-ranking and cyclic-tie helpers unconditionally at 24–30. An error in any import can break every launcher. Only the indicated branches actually execute the scenario-specific code.

| Mode | Scenario calls in addition to common smoke | Missing active files beyond common smoke | Missing startup imports with inactive scenarios |
| --- | --- | --- | --- |
| Hybrid Format, `--hybrid-progression` | Progression, first ranking, Full Simulation handoff and explicit Week 2 target | First ranking and task | Completed-group, cyclic-tie |
| Hybrid Multiround | Progression, first ranking. No task handoff | None | Completed-group, cyclic-tie |
| Real Hybrid Week, Second Week, Same Parent Restart | Progression, first ranking, Full Simulation task and requested continuation | None | Completed-group, cyclic-tie |
| Week 61 Save Boundary | Same continuation plus boundary helper which imports task at line 12 | None | Completed-group, cyclic-tie |
| Real Cyclic Tie | Cyclic browser and subprocess-only cyclic fixture | None | Completed-group, progression, first ranking |
| Saved Group Edition | Completed group and reconstructed match | None, smoke covered | Cyclic-tie, progression, first ranking |

Hybrid Format needs both `real_hybrid_first_ranking_week_browser_checks.py` and `real_hybrid_full_simulation_task_browser_checks.py`. Its callback reaches the real task at 386–393 and 442–445. The launcher passes it at 410, and `real_hybrid_progression_browser_checks.py` invokes it at 44–45. Multiround explicitly leaves the callback unset. The later four modes also pass a worker transition callback at 439. The first-ranking helper invokes that callback at 141. Only the Week 61 route imports the boundary helper at 633.

Preserve the six selectors and the exact single-quoted, wildcard-free path blocks. The unchanged `ciHybridBrowserImpact.mjs` passed [128 controls](selector.json) on the six original workflows and in-memory variants with either active additions or all additions. All 18 isolated native wrapper controls still skipped the unrelated hybrid. Each of the 28 standalone and 28 mixed script cases selected the browser. Own-workflow edits, shared client edits and manual probes also selected the browser. These use synthetic client inputs with Node 24.19.0 and TypeScript 5.9.3. Hosted Node 20 and browser acceptance remain separate.

## Native process helper cost

Nineteen Python scripts directly import and call `stop_process` and `wait_http` from `scripts/native_tour_browser_acceptance.py`. The module also prepends the repository root to `sys.path` at import. Its own Tour scenario is guarded by `main()`. The Native Tour browser workflow and Claude readers already match the path. Claude's wildcard covers 4 browser, 14 API and 3 long-season jobs. These are existing triggers.

The following ten workflows miss the process helper. The table shows potential additional jobs for an isolated edit on a Ready PR and representative job seconds measured in #2192 where available. Other jobs include independent HTTP, SQLite, calendar and fork gates. Job times include installation and setup. They exclude queue, billing and any prediction of elapsed time.

| Workflow | Draft runs | Browser jobs | Other jobs | #2192 browser s | #2192 other s | Run |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `edition-entry-timing` | Yes | 1 | 0 | 81 | 0 | 49381008980 |
| `lab-workflows-browser` | No | 2 | 0 | Unknown | — | — |
| `prealpha-native-full-simulation` | No | 1 | 11 | 149 | 4095 | 49381009299 |
| `prealpha-native-global-slots` | No | 2 | 7 | 284 | 6080 | 49381009065 |
| `prealpha-native-groups-global-slots` | No | 2 | 3 | 321 | 3306 | 49381009267 |
| `saved-branch-export-browser` | Yes | 1 | 0 | 178 | 0 | 49381009294 |
| `saved-branch-import-preview-browser` | Yes | 1 | 0 | Unknown | — | — |
| `saved-revision-branch-review` | No | 1 | 4 | 151 | 716 | 49381009150 |
| `viewer-exact-player-comparison-browser` | Yes | 1 | 0 | Unknown | — | — |
| `viewer-saved-public-roster-browser` | Yes | 1 | 0 | 75 | 0 | 49381009147 |

The four mixed workflows cost 905 browser and 14,197 other job seconds in #2192. Seven of the ten have measured data, totaling 1,239 browser and 14,197 other seconds, or 257.27 runner-minutes. Three timings are unknown. Automatically adding ten whole workflows would expose an isolated script edit to 13 additional browser and 25 additional backend jobs. Five additional jobs also run on Drafts.

A future shared helper extraction could separate process controls from changes to Tour assertions. Preserve timeouts, process-group cleanup, server-failure checks and import behavior. All 19 callers already insert the repository root. Check the effect of removing the second insertion. Keep existing Tour and reader gates. Assess a way to invoke all affected browser jobs on helper edits while retaining every existing API and manual trigger. No extraction or policy change was made here.

## Historical path replay

The input uses first-parent Git diffs with 50% rename detection, retaining both names. I checked the current simple globs with a second segment matcher. Counts are path matches before Draft rules and hybrid selection. The one change exceeding GitHub's 300-file path cap, #1303, touched no helper listed here.

| Sample | Current path matches | Adding active paths | Also adding startup paths |
| --- | ---: | ---: | ---: |
| 611 merges from #1212 through #2192 | 2,246 | 2,472 | 2,479 |
| Last 118 from #1827 through #2192 | 328 | 328 | 328 |

The wider model adds 233 matches on 23 PRs. **190 predate the workflow concerned**. In 43 cases on 16 PRs the then-current YAML existed, its paths missed the change and a direct smoke invocation or script reference was present. All 43 concern the Admin smoke script. The [historical comparison](history-admin.json) intersects changed top-level function ASTs with imported and referenced names, the server entry point and local references.

| PR | Changed referenced function | Historically unmatched consumers |
| --- | --- | --- |
| #1442 | `create_smoke_app` | Large Cohort, Selected Append, Shell, Week 2 |
| #1496 | `setup_run` | Three Full Simulation scripts, Cyclic Tie, Week 2 |
| #1690 | `verify_viewer` | Week 2 at lines 227 and 238, before and after restart |

Those ten are the strongest leads. Nine more pairs coincide with parser or dispatch edits. The rest still load the file, so a syntax error or import side effect matters. Name overlap cannot establish semantic independence.

The native script was introduced in #1542 and changed again in #1643. Everything preceding `def main()` is byte-identical across those versions. Replaying current paths adds three browser-only matches on #1542 and four on #1643. None of those seven workflows existed then. Other changed files already match the mixed workflows in today's model. The isolated-edit cost above must not be multiplied by two and called historical spending.

## Limits

The script graph covers explicit Python browser commands from `scripts/` and `web/acceptance/`, including subprocesses, matrix script expansion and `tools/desktop/launcher.py`. It excludes Windows release orchestration, product-code closure and non-Python launchers. The standalone Earth initial-population browser script has no direct launcher in this set.

[Separate support leads](support.json) list 49 distinct workflow/test-support imports in these active Python paths, 37 outside the respective path filters. One concrete case is `tests/infrastructure/real_four_player_cyclic_tie_evidence.py`, imported inside the real cyclic fixture, exclusively in the cyclic subprocess. No other group or hybrid mode calls it. Test-support leads require their own semantic review before changing any workflow.
