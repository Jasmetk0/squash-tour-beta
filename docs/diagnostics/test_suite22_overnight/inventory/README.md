# Test Suite 2.2 inventory

This audit is pinned to `buuk` commit `642e209574408af660c8c44713e6e6133812aad9`, tree `53382478a6d29c74a7f6ad8339449f47194ab633`. It precedes the inventory implementation and the parallel candidates. No selector, gate, sports rule or production path consumes the report. Every entry remains in scope pending equivalent evidence and owner approval.

## Current retention advice

Start with the [source review](SOURCE_REVIEW.md) or `python -m tools.suite_inventory review`. It extends the first pass to all 1,465 modules, support files and drivers, all 60 workflows and 49 individual Gen II cases. It updates 792 module classifications and 34 workflow classifications. The first-pass data below remains available to reproduce the collection, timings, dependency graph and classification changes.

## What was measured

| Scope | Modules | Cases | Interpretation |
| --- | ---: | ---: | --- |
| Default pytest roots | 810 | 7,859 | Default `testpaths = ["tests"]` at this commit |
| Default `pr_critical` | 573 | 5,159 | Ordered subset above, independently checked with pytest |
| Additional `tools/tests` | 3 | 40 | Explicit collection and actual local execution |
| Vitest list | 415 | 4,171 | Names, source locations and ordinals from one worker |
| Node test runner | 1 | 29 | Separate real run of the hybrid selector suite, 12 registration sites |
| Standalone unittest | 1 | 4 | Loader discovery only, requires traces from the verified-short benchmark |
| Other support and drivers | 235 | — | Includes fixtures, acceptance scripts and archived profiling code |
| Workflow files | 60 | 95 jobs | Job definitions before matrix expansion or conditional dispatch |

The [manifest](summary.json) describes the compressed [inventory](inventory.json.gz), with SHA-256 over uncompressed UTF-8 JSON. The digest checks consistency against the manifest. Authenticity requires a trusted checkout. [Review notes](review.json) cover every workflow and 191 selected source files, including all 50 highest observed critical module costs. [Local outcomes](local-results.json) retain the 40 pytest IDs and 29 Node rows with their command and environment. The two Linux runs establish their own outcomes. Windows packaging and final-head Actions remain separate. Four standalone methods in `tools/gen2_controlled_bench/verify_evidence.py` were discovered without running them. Their negative checks require generated trace files.

Across both pytest roots 7,899 nodes were collected. The 5,176 tagged `pr_critical` include 17 checks in `tools/tests/test_audit_earth_packages.py` outside the default matrix. No explicit workflow command names this module at this pin. The other 23 are named in `windows-preview.yml`. The current manual Full Test Suite uses default discovery and excludes `long_season`. Each of the six excluded nodes is an explicit W52, W61 or W80 variant in either the stock archive or the Saved v2 suite. Their workflows remain distinct. Manual operation was already policy.

## Reading the evidence

At the repository root with the locked Python environment, inspect a single source or workflow.

```sh
D=docs/diagnostics/test_suite22_overnight/inventory
python -m tools.suite_inventory show "$D" tests/api/test_saved_v2_long_seasons.py
python -m tools.suite_inventory show "$D" 'tests/api/test_gen2_internal.py::test_internal_gen2_migration_play_replay_and_gen1_fallback'
python -m tools.suite_inventory show "$D" 'web/src/components/SeasonArchivePanel.test.tsx::1'
python -m tools.suite_inventory show "$D" .github/workflows/saved-v2-acceptance.yml
```

For direct queries, the archive expands to one JSON object. The following prints every module referencing Gen II and the evidence behind the decision.

```sh
python - "$D" <<'PY'
import gzip, json, pathlib, sys
source = pathlib.Path(sys.argv[1]) / "inventory.json.gz"
with gzip.open(source, "rt", encoding="utf-8") as handle:
    inventory = json.load(handle)
for path, row in inventory["modules"].items():
    if "A" in row["roles"]:
        print(path, row["technology_hints"], row["review"] or row["role_evidence"])
PY
```

## Scope and limits

The graph covers tracked Python files including the PyInstaller spec, TS, TSX, MJS, Windows launchers, shell scripts and two native C++ files. It includes the source dependencies of tests and drivers. Raw assets and historical data are outside executable discovery. A referenced resource can be a leaf without a code record. Shell files expose basename leads and C++ exposes local includes. Neither parser executes or validates the external binary.

The inventory preserves the difference between a collected node, a static reference, a triggered workflow and an executed test.

- `modules[path]` holds framework, ordered cases, markers, review roles, technology hints, PR watches, command sites, calendar components and critical timing when known. `title_hint` uses the module docstring or first declaration as a navigation aid. Inspect the complete case list for purpose and scope.
- `graph[path]` records direct imports, external package names, source literals, possible filenames and unresolved references. `show` computes reverse links and the transitive closure, handling cycles. The closure deliberately includes weak edges and mock targets. Code can load through custom importers, environment branches and subprocesses. No absence of an edge authorizes exclusion.
- `graph[origin].contracts[symbol]` gives Python declaration, decorators, assertion and expected-exception lines, candidate callees and a digest over the body AST. Look up the origin through the case’s `definition`. The ID’s file can differ from its definition. Other module-level assertion lines cover helper bodies. Static anchors include dormant branches and do not enumerate all rejection paths.
- `fixtures` maps provider identities to declared scope and dependencies. Per-node `fixtures` are pytest’s resolved bindings including indirect setup and parameter pseudo-fixtures. `@request` is pytest infrastructure. `possible_fixtures` preserves separately discovered `request.getfixturevalue` candidates in tests and directly bound providers. The collector does not run conditional branches. It resolves literal names and simple named parameters, and records dynamic sites for inspection. At this pin there are 165 provider identities and 97 cases with potential dynamic bindings, including 90 cases with a possible `prepared_slots_w52` dependency, three Full Simulation variants and four storage and limit combinations.
- `workflows[path]` stores the on-event declarations, jobs, conditions, checkout options, matrices, filtered environment declarations, installation hints, commands and area filters. `pr_path_watches` is a reverse index only for supported positive path globs. Unsupported patterns are disclosed on the workflow. It does not evaluate events, negations, branch restrictions, working directories, matrix expansion or shell control flow.
- `command_sites` distinguishes direct commands, drivers, compile checks and references inside scripts or argument lists. Inspect each referenced job and step for its conditions. `collection_sites` captures broader dispatch, including default discovery, embedded pytest calls and critical runners. `calendar_plan` is loaded from the actual component map and checked against collected IDs. Collection-only probes can precede separate execution.
- Vitest cases are identified by file and one-based ordinal, with title and source position as evidence. Browser module mocks are indexed separately from imports. A component using a mock supplies client-side evidence. Real API, SQLite and Chromium acceptance remain independently necessary.

The [fixture audit](fixture-audit.json) matched all 159 repository fixture declarations to captured providers, including four autouse and four parametrized providers. Six additional providers come from pytest or plugins. The sole unlisted requirement in the resolved bindings was pytest’s implicit `request` for direct parameter values. It appeared in 3,248 parameter bindings. The only provider discovered exclusively through dynamic requests was `ready_slots_v2`.

Five dynamic call sites require reading the control flow. Three rows can reach the W52 seed beyond the 90 ordinary `prepared_slots` consumers. The global Full Simulation variant requests `global_slot_source`, which requires `prepared_slots`. Two oversize rows select it by storage parameter. All three are smoke cases outside default critical collection. The other oversize source, `ready_slots_v2`, differs from the longer `prepared_slots_v2` lineage. Do not equate their inputs or extrapolate critical grouping to these smoke cases.

The migration test binds `prepared_slots_w52` directly and runs outside the default critical marker. Its focused preflight and Gen II workflow are independent of shard placement. Of the 90 ordinary consumers, five are default critical cases in three modules. All 18 `storage_fault_seed` consumers across four modules are critical. Neither affinity implies that fixtures are shared across jobs or processes.

## Classification and evidence

Roles can overlap. A hand-reviewed entry is tied to both commit and tree. Otherwise the generator uses imports, explicit module references, calls, route fragments, storage switches, fixture and adapter links, and long-season markers. The first-level helper fallback is intentionally limited. Following every import of the Admin registry would incorrectly imply Gen II coverage for stock paths. The source graph remains available for deeper investigation. Role evidence describes a module surface and does not establish that every parameter ran every route.

| Role | Scope | Retention decision |
| --- | --- | --- |
| A | Gen II core and directly related tools | Preserve L5/K-27, migration, inherited L2 services and native writer controls |
| B | Shared Engine and product behavior | Preserve domain rules, product surfaces and client checks until an equivalent contract exists |
| C | Gen I and compatibility | Preserve ordinary Admin, inline Saved history, Saved v2, historical inputs and rollback |
| D | Migration and recovery | Preserve checkpoints, Restore, restart, fault, rollback and import paths |
| E | Extended acceptance | Preserve browser, platform, full-season and scale obligations |
| F | Diagnostics | Preserve integrity of selectors, fixtures, benchmarks and acceptance tooling |
| G | Proven retirement | No entries. No module met the equivalence standard |
| U | Unresolved | Keep for investigation when evidence is insufficient |

Seven pytest modules carry A. Their 49 collected cases include 34 default critical cases. The aggregate includes component-only assertions. Counting played L5 scenarios requires inspecting each node. The two A drivers in the source index provide bench or pilot evidence.

| Module under `tests/` | Cases | Critical | Contract that would be lost by a broad substitution |
| --- | ---: | ---: | --- |
| `api/test_gen2_internal.py` | 4 | 3 | Migration, stock first-slot oracle, dirty-input refusal, fallback and fresh-process replay are separate from the three serial-profile tests |
| `api/test_gen2_closed_editions.py` | 2 | 1 | Publication, reopen and damage to persisted closed editions |
| `api/test_gen2_inspection_integrity.py` | 14 | 14 | Nested content and lifetime of trusted inspection evidence |
| `api/test_gen2_inspection_workers.py` | 4 | 3 | Isolated plans, duplicate or invalid weeks and draft isolation |
| `infrastructure/test_gen2_history_directory.py` | 11 | 8 | K-27 ordering across pages, malformed yet correctly hashed directories and paired reads |
| `experiment_gen2/test_gen2_native_encoding.py` | 13 | 5 | Optional writer bytes, mismatch, fallback and isolation. Compiled coverage depends on the platform job |
| `experiment_gen2/test_gen2_hybrid_handoff.py` | 1 | 0 | Genuine writer changes between processes, draft recovery and replay |

The distinct stock persistence signal is broader than a filename prefix. Nineteen pytest modules and the API conftest import production Saved v2 hooks or store code directly. Inspect `technology_hints` and the underlying imports. Archives, storage faults, compact snapshots, Tour Save and Full Simulation also reference that persistence.

At this pin `saved_v2_store.py:74` defines `saved_v2.rope.1` for Gen I. In `src/beta_engine/experiment_gen2/`, `internal.py:48–98` backs up a read-only source, requires the exact clean Saved head and matching Tour state, imports via L2, migrates into L5, verifies reopen and SQLite integrity, and publishes a distinct file. `l2.py:471–509` calls `migrate.py:32`, which materializes the v2 envelope with explicit Run ownership or uses the original payload. `runtime_l5.py:313` derives L5Runtime from L2Runtime. The L2 path is live. A Gen II comparison cannot by itself establish the stock rope format, v1 fallback, admin compatibility or recovery of an existing career.

The six Saved v2 season cases include the W6 fast scenario and two separate integrity checks alongside the three long calendars. The helper at line 137 calls the real stock wide scenario, then the suite validates physical format, node digests, restored history and continuation. The stock wide suite separately exercises its default physical storage. On this tree the Saved v2 PR glob also watches `test_saved_v2_digest_reuse_http.py`. Its local seed has no direct fixture binding to the long scenario. That fact alone does not establish safe exclusion of a future change.

The [source traces](traces.json) link selected tests to helpers, routes, services and persistence by symbol and line. They cover Save, Restore, migration, Earth forks, Full Simulation, calendar width and ranking continuity. Branches and event hooks are possible paths. No execution frequency follows from these links.

The eight-player FIFA Earth case in `tests/application/test_earth_world_package_run_integration.py:591` advances the source before the fork. It reopens SQLite through another in-process API server, forks and advances the target from Week 2 to Week 3. It verifies isolation of the source. Post-fork source advancement, Restore and fresh-interpreter recovery each need separate evidence.

## Where similar tests diverge

- Of 28 cases in `tests/api/test_calendar_global_slots.py`, 26 depend on `prepared_slots`. Two fixed-width paths limit the effect of setting `GLOBAL_SLOT_CALENDAR`. The hash test at line 517 uses `prepared_slots_v2`, which builds W52 unless a separate database is supplied. The birth test at line 844 constructs `RunCalendar(52, 1, 2030, 3)` directly. Shared widths do not guarantee identical databases or environments.
- The [A84-01 contradiction](../../../PRE_ALPHA_CHECKPOINT_V84_2026_10_17.md) was [resolved in #1521](../../../PRE_ALPHA_CHECKPOINT_V85_2026_10_17.md). Both ranking modules now preserve strict extension. One checks a within-season successor and refuses rebasing or skipped weeks. The other crosses the final week into a new season and tests lineage even for a target inside both horizons. Keep both W52/W61/W80 groups.
- A source scan finds 89 pytest filenames containing `native`. Only `tests/experiment_gen2/test_gen2_native_encoding.py` is in the reviewed A set. The native fork runtime v2 envelope, Saved v2 rope and Gen II L5 are three separate contracts.
- The graph has 922 distinct direct import edges between collected pytest modules. Of 813 modules, 390 import at least one other such file. The largest providers are `test_saved_revision_history_api.py` with 177 importers and `test_calendar_tour_flow.py` with 77. A file that appears to contain only tests can change setup or execution elsewhere.
- `overlap.scenario_calls` includes the Saved v2 call into stock wide and two calls to the native Full Simulation rollover scenario. The W52 caller in `tests/infrastructure/test_native_runtime_canonical_single_pass.py:69` instruments parser work. The seven-week caller in `tests/application/test_native_terminal_tournament_index.py:183` checks old and new terminal projections. Nested calls do not generate additional pytest IDs.
- The three uncollected definitions in `overlap` have explicit adapters. `test_world_package_api.py` imports 52 cases and replaces two historical country create/edit assertions about `style_dna`. `test_initial_player_pool.py` imports 27 cases and replaces the rule about national innate talent. The adapters preserve shared helpers and enforce current rules. Keep both support files.
- Nine groups with matching AST bodies produced zero proven retirements. Two Admin branch groups bind different endpoints for full season, next tournament, next round and next week. The rollback group has three endpoints. Six Earth history groups have different country or territory parameters. The browser evidence pair mutates different sets of blocker and authoring fields. Body hashes omit decorators, closure bindings and fixture state.
- Two Vitest pairs would collapse if indexed only by title and location. In `web/src/components/SeasonArchivePanel.test.tsx:64` and `web/src/pages/RunsPage.test.tsx:105`, mixed `it.each` tables pass different values for `null` and `[null]`. The installed Vitest 4.1.12 runner uses the original row for the mixed-table handler while formatting both titles from `[null]`. Retain both. Direct `vi.mock` or `vi.doMock` sites occur in 226 of 415 Vitest files.

The existing six hybrid browser workflows already consult the Node impact checker. It provides no decision for Native Tour browser acceptance. Several Full Simulation variants exercise different clocks, stale owners, pending parents, recovery or a real browser handoff. The source guards cannot replace those scenarios. The historical push filters in `gen2-internal.yml` and `gen2-controlled-bench.yml` coexist with PR paths or manual dispatch. The latter uses a pinned comparison harness. Its orchestration, writer builder and supporting scripts are indexed as diagnostics. Two paths in `diagnostic-native-saved-writer-ab.yml` belong to separately checked-out historical generator and probe commits. An absent local path alone is insufficient reason to remove the workflow.

The [branch audit](branch-triggers.json) checked all five explicit filters against the exact branches in GitHub and their workflow definitions. Both dated branches still existed on 2026-12-14. Their tips were ancestors of the audited tree’s commit. Changing a push filter only on `buuk` would leave the workflow on each historical branch unchanged. Neither push path selects ordinary PRs.

| Branch | Commits behind audited `buuk` | Successful push at that tip | Other event on `buuk` |
| --- | ---: | --- | --- |
| `work/gen2-internal-integration-20261213` | 84 | [49100385370](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49100385370) | PR path filters |
| `work/gen2-controlled-bench-20261213` | 70 | [49137966092](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137966092) | Manual dispatch |

## Timing scope and dispatch

The [baseline](../baseline/README.md) contains the [workflow history](../baseline/workflows.jsonl), [jobs](../baseline/jobs.jsonl), [critical audit](../baseline/critical.json), [overlapping nodes](../baseline/overlap.jsonl) and [execution contexts](../baseline/contexts.json). Use `pr == 2192` and join jobs by run ID for this historical comparison.

The optional timing join uses [Fast CI 49381009552](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009552) on merge checkout `46ae97fa42324e0ea22ebc911b11b4aa1397a0a9`, PR head `71b859334d787f19433ae9d0016e545d54909a3d`. Its Git tree matches the audited tree. The commit IDs differ. Reuse here is limited to historical cost measurement. The run cannot satisfy acceptance of another checkout.

All 573 modules matched by complete, per-module ordered critical IDs. The 5,159 outcomes comprise 5,154 passes and five skips. The raw `results.json` digest is `c895eebe8e107f072e7a7cbd468fa482ee484291beb49c11c75aee2ae7d10c4f`. The phase sum is 11,236.708749 seconds. For comparison, this workflow took 1,513 seconds elapsed and 12,292 summed job seconds. Scheduling delays, worker overhead, CPU, billing and pytest phases have different meanings. There is no measured saving from publishing an inventory.

The 50 highest costs sum to 9,320.102575 phase seconds. All have retention notes. Across the complete matrix the annotated modules cover 9,781.202433 seconds, or 87.05% of observed phases. This percentage describes the time represented by source reviews. It cannot measure contract coverage or predict a saving.

`critical_seconds.observed_phases` sums pytest setup, call and teardown only for the marked subset. The repository’s v1 scheduling weights matched the case count in 564 modules and remain estimates. v2 weights also require the ordered-ID digest. Unknown or mismatched estimates are null. Absence of `critical_seconds` means the module was outside default critical collection. The [Saved v2 season run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49381009290) consumed 8,743 summed job seconds across its three widths. Do not assign those whole-job durations to individual pytest phases.

At the pinned revision, 113 pytest modules have a literal pytest command reference in a workflow declaring a PR event. Of these, 69 also contain default critical cases. A further 196 modules have neither of these direct signals. Matrix filters, `-k`, drivers, reused jobs, dynamic argument lists and branch conditions can all change the actual set. Frontend Fast CI explicitly names 14 Vitest files and computes changed or colocated candidates separately. These source-level counts cannot establish paid duplication or absence from every PR.

## Checks against false confidence

The [isolated probes](audit-probes.json) record fifteen checks on disposable test sources and evidence. A same-count W80 rename broke the component map. A missing critical observation, wrong tree, duplicate workflow key, unsupported retirement and ordinary missing fixture were rejected. A changed assertion altered the body digest. Weakening a called helper left the caller digest unchanged. Always review changes to helpers and fixtures alongside tests.

Two negative probes identified weaknesses during development. A direct Saved v2 consumer could receive a Gen II-only review and a missing dynamic fixture could disappear from the report. On repetition the first was rejected and the latter appeared as an unresolved candidate. These checks cover narrow cases. A plausible but incorrect human review, a conditional call and an unobserved runtime branch can still escape source classification. Roles never authorize skips.

Independent review also exposed three ways that local Git settings could hide changes. The collector now rejects `skip-worktree`, `assume-unchanged` and untracked tests hidden by `status.showUntrackedFiles`. All three probes reproduced the gap before the guard and failed closed on repetition. Use an isolated checkout with fresh dependencies. Ignored files and the surrounding process environment remain trusted inputs.

The [candidate verification](verification.json) compares exact IDs and bindings. On the isolated inventory candidate, removing the 13 newly added critical diagnostic IDs from the collected rows gave an exact match to the original 7,899 records including order, definitions, markers, fixtures, provider graph and calendar plan. The default critical count on this candidate alone is 5,172. The baseline report deliberately keeps the original 5,159. Other candidates need a fresh collection on their own exact commit.

The original inventory commit `caa881e713cb48a8d0298aafc7ee1c9ab1002bcf` passed the 13 new checks and a separate default critical collection. The subsequent checkout guard at `709cdc636300f9d74b0e486b2bd00d923ea8e6b3` adds assertions within the same test. The complete targeted group passed 39 checks. An independent review reproduced the hidden-file gap, confirmed its repair, matched 78 trace symbols and lines, verified timing and node identities and checked that the final 29 review additions affected only annotations and roles.

The quality review follow-up retains those 13 test identities and adds four diagnostics covering CLI arguments, committed versus scratch input, nonregular files and workflow syntax. The historical totals above apply to their stated revisions.

The [quality follow-up](qa-identity.json) collected 7,916 cases across both
pytest roots and 5,176 by default under the critical marker. The candidate
adds 17 diagnostic cases to the baseline. Its default critical count happens
to equal the number of originally marked cases across both roots. Those
are different sets. The extra Earth cases still need their own discovery fix.
All original ordered bindings and markers survived filtering the additions.
The [CLI probes](qa-cli.json) and [archive check](qa-archive-check.json)
record the exact pins. The [previous replay](replay-qa2.json) at generator
`20aca466b80c8af3e293ecb8db6028b36e35d93f` rebuilt the archive and
manifest byte for byte from the retained collections. The delivery commit
`8313ebf038f6e255e5e0ccdd96ec06efb32d3ac4` has the same tree,
`7610a9932e7993a3b96ad2ed519afa6212cd95ca`. Its 17 focused tests passed.
No earlier archived pass is transferred to a later revision.

### Focused diagnostic modules

The [module split and replay](replay-qa3.json) compare `85b6f12f55146ba3b64c7633d386f4e7418b9f5a`
with generator `9474b5d733f848576f5f2ea6f72a3f8c7654809b`. The 17 new diagnostic
tests now occupy five files. Thirteen changed their path prefix. The receipt
maps each function to both files and verifies identical syntax trees for
all 17 tests and three helpers, including 92 assertions. All 17 passed
in default order, in reverse order and in separate module processes.
Two fresh collections preserved the original 7,899 ordered pytest records
and 5,159 default critical IDs after excluding those additions. Restoring
only the diagnostic paths and order reproduced the earlier 7,916-record
metadata digest, including fixtures and markers.

The new scan reproduced all 2,577 source records. The two parser versions
emitted identical bytes for 884 tracked TypeScript and MJS sources.
Each version also rejected six invalid inputs on both Node 20 and Node 24.
Rebuilding with the retained collections and fresh workflow extraction
reproduced the committed archive and manifest byte for byte.
All 12,070 case lookups and 5,861 negative lookups agreed.
These are inventory queries. The full replay reused the original Vitest list.
A separate CLI build ran both collectors on the small synthetic checkout
from `qa-cli.json` and reproduced that report exactly.

## Reproduction on a trusted Linux checkout

Use an isolated, complete Git checkout. Collection imports project code and frontend setup, so run only with trusted sources. The version manifest records CPython, pytest, PyYAML, Node, TypeScript, Vitest and lock hashes. The local Node version differs from the hosted Node 20 job. This inventory makes no hosted frontend pass claim.

The generator resolves relative paths from its own repository root. It accepts that checkout itself or a complete trusted clone under `work/` as `--root`. Choose a fresh directory under `work/` for `--output`, outside the nested source checkout and any `.git` metadata. Optional timings and local review files also belong under `work/`. Two read-only exceptions allow `--review` to read this committed `review.json` and `show` to open this committed inventory. The same query works on a generated report under `work/`.

Use ordinary files and directories without `..` components or symlinks. Install dependencies directly in the audited checkout, including its own `web/node_modules`. The collector sends its JSON to the parent process, which creates fresh reports with exclusive writes. These checks assume a trusted, stable workspace. Keep other writers away from the work area during collection. Local hard links and concurrent ancestor replacement remain outside this check.

```sh
D=docs/diagnostics/test_suite22_overnight/inventory
S="$PWD/work/suite22-source"
git clone --shared --no-checkout . "$S"
git -C "$S" checkout --detach 642e209574408af660c8c44713e6e6133812aad9
python3.11 -m venv work/suite22-venv
P="$PWD/work/suite22-venv/bin/python"
"$P" -m pip install --only-binary=:all: --require-hashes -r "$S/.github/requirements/fast-ci-linux.lock.txt"
npm ci --prefix "$S/web" --ignore-scripts --no-audit --no-fund
PYTHONPATH=src:. "$P" -m pytest tests/tools/test_suite_inventory*.py
PYTHONPATH=src:. "$P" -m tools.suite_inventory build --root "$S" --review "$D/review.json" --output work/suite22-fresh
```

This rebuild intentionally omits observed phases until trusted timing data is supplied. For a different source tree, omit `--review` and `--timings` and regenerate both separately. The tool refuses a dirty or incomplete checkout, stale annotations, skipped collectors, unresolved ordinary fixtures, missing calendar selectors, divergent critical order or mismatched timing modules. If a previously tracked test is deleted and committed, default discovery alone cannot prove its loss. Compare successive signed-off case sets and code paths as well.

For exact historical replay, the merge commit object must exist locally. Use the independent verified measurements if available. The following reconstructs the equivalent timing input from the archived module costs for reproduction only. It adds no independent evidence.

```sh
git -C "$S" cat-file -t 46ae97fa42324e0ea22ebc911b11b4aa1397a0a9
"$P" - "$D" <<'PY'
import gzip, json, pathlib, sys
source = pathlib.Path(sys.argv[1]) / "inventory.json.gz"
with gzip.open(source, "rt", encoding="utf-8") as handle:
    inventory = json.load(handle)
data = dict(inventory["timings"]["observation"])
data["modules"] = {
    path: {
        "nodeids": [case["id"] for case in row["cases"] if "pr_critical" in case["marks"]],
        "phase_seconds": row["critical_seconds"]["observed_phases"],
    }
    for path, row in inventory["modules"].items() if "critical_seconds" in row
}
with open("work/suite22-replay.json", "x", encoding="utf-8") as handle:
    json.dump(data, handle)
PY
PYTHONPATH=src:. "$P" -m tools.suite_inventory build --root "$S" --output work/suite22-replay \
  --review "$D/review.json" --timings work/suite22-replay.json
diff -u "$D/summary.json" work/suite22-replay/summary.json
```

Matching the manifest requires the same versions and architecture. The build uses both explicit pytest roots, a second default `-m pr_critical` collection and Vitest list with one worker. The supplemental Linux checks are separate from that command. Reproduce them in the audited checkout with the same environment.

```sh
(cd "$S" && PYTHONPATH=src:. "$P" -m pytest --collect-only -o addopts="" -q tests tools/tests)
(cd "$S" && PYTHONPATH=src:. "$P" -m pytest --collect-only -o addopts="" -q -m pr_critical)
(cd "$S" && PYTHONPATH=src:. "$P" -m pytest -vv -o addopts="" tools/tests --durations=10)
(cd "$S" && node --test --test-reporter=junit web/scripts/ciHybridBrowserImpact.test.mjs)
```

All material is internal engineering evidence. No customer data, career files, copied historical packages, binary runtime, dependency upgrade or distribution approval is included.
