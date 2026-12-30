## Native career, season and following acceptance — 13 November 2026

The Ready/manual `Native career season and follow acceptance` workflow runs the
actual new lifecycle/never-pro, career, follow/fork and short-clock seasonal
HTTP/SQLite contracts, plus all four CS/EN Admin reader scripts against production
API/SQLite in Chromium. It covers shared client changes as well as owned readers.
Its skipped Draft jobs are not passes. Browser artifacts include the real temporary
SQLite databases, logs and screenshots. No API mocking is used by these browser jobs.

The wide two-season W52 archive test remains in the complete/manual test scope;
the iteration workflow adds its W6 case, not a fabricated W52 pass. A read exceeding
the normal 120-second transport bound remains a performance failure, rather than
being hidden by a test-only timeout increase. Existing native/global-slot/reference
acceptance and full pre-alpha release checks remain independently required.

---

# Pre-alpha test and internal release policy

This file records the current engineering test policy for Squash Engine pre-alpha work.
It is an implementation/development policy, not sporting product canon.

The [engineering quality policy](ENGINEERING_QUALITY_POLICY.md) defines static
analysis and the required review of new code and quality regressions. Execution
evidence for the applicable gates below is required on the final PR head.

## Historical Run-to-Lab copies — 22 October 2026

Changes to the historical Lab adapter, Player Session boundary or historical
source controls require the additional `Historical native Run copies / three
Labs / real HTTP Chromium restart` Ready/manual job. It runs actual reachable
source/dependency rejection and all three Lab APIs, then real Admin source
selection, a born native W52 player, delayed import delivery, independent Session
Save, SQLite reopen and exact replay. One immutable production fixture is reused
through isolated SQLite backups; proof validations and negative checks remain.
This complements the existing Lab workflow gate and relevant native/Saved gates.
As elsewhere, final evidence must match the final head; Draft skips are not passes.

## Isolated Lab workflow acceptance — 22 October 2026

The scoped `Test Lab Session and Run Proposal Browser` Ready/manual workflow
runs genuine Match, Tournament and Player Lab calculations, persistent sessions,
a concurrent second session writer, delayed delivery of a real Save response,
non-Lab SQLite isolation, a separately reviewed Lab-to-Run proposal, normal Save
and physical database reopen. It fabricates no API result. Focused frontend tests
cover delayed replies, lost sessions, reload consent, exact uncertain-command
retry and blocked duplicate in-flight calculations. Existing Lab API/application
regressions retain real transaction rollback and immutable Saved assertions.
This gate does not replace relevant Run/native fork/browser acceptance, and its
Draft skip never counts as an executed pass.

## Native fork iteration and unrelated catalog work — 21 October 2026

The real public native fork scenario runs in its own parallel Ready/manual job,
including birth, actual MatchEngine, independent Saved histories, points,
restore/restart, nested forks, Viewer and strict extension. Fast CI also includes
the small v2 format guards. Neither replaces existing original-source and native
Tour acceptance; skipped Draft gates remain non-passes.

Run overview defers the large global World source catalog until the Admin uses
that selector. The dedicated Package setup still loads it normally. Browser
scenarios that actually copy a World source focus that selector before selection;
Branch-only navigation no longer triggers unrelated Earth catalog computation.
The registry also reuses its one freshly validated country config when computing
that same response's semantic fingerprint. There is no cross-request country
cache or change to fingerprint values. Browser shutdown explicitly drains its
real API thread and reports a bounded teardown failure instead of leaving native
work running during interpreter destruction.

## Native Full Simulation task acceptance — 23 October 2026

Native v2 task changes require `Pre-alpha Native Full Simulation`: real HTTP/SQLite
control, final-closure, recovery, independent fork/horizon/restore scenarios; the
short/W52/W61/W80 complete week-to-season matrix with actual MatchEngine/points;
and the genuine Chromium Admin flow. Unit DTO/ranking/client contracts are separate
evidence. Every new native runtime/helper is watched by that workflow. Its Draft
skips do not count as passes. Shared legacy control/persistence changes also retain
their existing FAX task/browser and native Tour/Save acceptance gates.

Since 24 November 2026 its `native-task-controls` job also runs
`tests/api/test_native_full_simulation_prepared_step.py`: the one-snapshot child
step against the original complete path (byte-equal rows on original, native
fork and global-slot Tour v5), a concurrent commit, changed HEAD/Working Draft/
parent, pause and lease expiry between the read and write phase, restart after
the step commit before the Task Center result, and exact retry of a frozen
pending child. `scripts/profile_native_full_simulation_step.py` is diagnostic
only; its timings are never a pass criterion.

## Draft feedback and review acceptance — 21 October 2026

During implementation, keep the PR in Draft. Fast CI and CodeQL still run on
each applicable push. The dedicated pre-alpha API/browser and Earth acceptance
jobs defer expensive execution while the PR is Draft; their skipped checks are
**not integration evidence and do not permit merge**. Local focused tests remain
required for changed behavior.

Marking the PR Ready for review triggers `ready_for_review` on every relevant
acceptance workflow. The existing path filters, scenarios, negative checks,
timeouts and artifacts remain unchanged. Subsequent commits to a ready PR run
those gates again. Manual `workflow_dispatch` always executes acceptance, even
on a Draft branch. Before merge, inspect the latest SHA and require all relevant
acceptance jobs to have actually executed successfully; Draft skips never satisfy
that gate. Full release/checkpoint regression remains mandatory separately.

Batch changes and local fixes before publishing a stable review candidate. Do
not toggle Draft merely to hide a failure, bypass branch protection, or cancel
a required final acceptance. Configuration-only or documentation-only follow-up
commits still follow the latest-head rule; prepare their evidence before pushing.

Explicit test-file commands in PR automation must bypass the changed-module
collection filter for that process, using the existing acceptance event convention.
Otherwise an unchanged requested file can be deselected and pytest exits with 5.

### Separate shell contracts from population scale

The Shell browser uses 64 real players for navigation, Health, original matches,
points, horizon extension and Save/replay contracts. Its existing assertions and
real production stack remain; only the fixture cardinality is parameterized. The
separate large-cohort browser still verifies 1,000 actual players, Adopt/Save,
ranking and restart, and the native W80 browser still uses 1,000 players. Neither
large-population gate is removed or made optional for its relevant ready PRs.

For an internal release/checkpoint, also run the complete Shell scenario with
`--population-size 1000`. This is available directly alongside the 64-player
iteration mode; it is not a claimed 1,000-player pass when only 64 executed.

## Native Tour long-running acceptance gate

The production HTTP/SQLite configured-Tour scenario runs in the dedicated
`Pre-alpha Native Tour API Acceptance` workflow, in parallel with Fast CI,
when the native Tour, Saved restore, persistence, relevant player/ranking domain,
API or test code changes. It includes two real tournaments, Manual Save,
extension, atomic rollback, replay, restart, historical restore and corruption
rejection. The test remains part of the Full Test Suite.

This acceptance is **not optional** for relevant PRs: neither green Fast CI nor
the native Chromium browser matrix substitutes for a failed/pending native Tour
API acceptance. Never remove its negative checks or declare a PR merge-ready
until all three relevant gates are green on the *same latest commit*.
Unlike the HTTP acceptance workflow, Fast CI's `pr_critical` selector must
exclude this full 20+ minute production lifecycle scenario, so fast feedback
does not wait for a second serial execution of the same expensive flow.

## Native post-admission competition acceptance

Changes to native post-admission competition also require all three real
HTTP/SQLite cases in `test_calendar_native_post_intake_tour.py` (Earth, FAX,
extended) and `native_post_intake_tour_browser_acceptance.py` with real Chromium.
The dedicated jobs pass their own process-level acceptance event so the ordinary
changed-module PR filter cannot deselect an unchanged mandatory case. They do
not replace the original full native Tour/season API, birth cases or browser
matrix. Fast CI stays focused; the multi-season release suite is separate from ordinary PRs.

## Pull-request development

### Confirmed native birth acceptance

Changes to the coupled native birth/Tour writer also require the dedicated
`Native birth Week/Season` HTTP/SQLite matrix in the native Tour API workflow.
Earth, FAX, extended W80, short-year Season boundary and real pre-birth Edition
Entry/award scenarios run independently in parallel. This is mandatory alongside
the original native Tour/season/browser gates, not their replacement. The birth
module is `smoke`, excluded from Fast CI's tiny `pr_critical` selection, but remains
in both its dedicated production gate and the Full Test Suite. Do not weaken
rollback, Signed replay, Viewer isolation, restart, restore or corruption checks.
Native runtime capability changes additionally run their real HTTP readiness
scenario and the separate `Native birth readiness / real Chromium` gate. This
must execute against the actual backend; mocked UI tests/build do not replace it.

### Isolated native Tour API-client edits

Six legacy hybrid/Full Simulation browser workflows also watch the shared
`web/src/api/client.ts`. A native Tour wrapper edit formerly triggered all six,
even when no legacy hybrid execution path changed. Their bounded selector now
uses the TypeScript parser and the actual PR base/tested Git tree to recognize
only isolated `inspect/preview/execute/saveCalendarTour*` function declarations.
Every shared client declaration must be unchanged. Production consumers in both
trees must preserve the native page's exclusive use; namespace/dynamic consumers,
extra subsystem changes, missing Git evidence or unfamiliar syntax run the full
browser. Manual dispatch and selector/workflow/dependency edits also run it.

These are **scoped-out unrelated scenarios**, not evidence that their browser
tests executed. Every decision records its reason and compared commits in the
workflow summary. The original commands, assertions, timeouts and artifact uploads
remain in place when selected. The native Tour API, season API and W52/W61/W80
browser workflows are outside this exception and remain mandatory as before.
See [implementation and measured scope](CI_NATIVE_TOUR_BROWSER_SCOPE.md).

During ordinary pre-alpha construction:

- run only the tests that are relevant to the code changed by the pull request;
- keep Fast CI short enough to remain useful as merge feedback;
- long, unrelated or already-proven regression tests may stay hidden from automatic PR CI;
- a PR must not be presented as merge-ready while any test that is required for that PR is red;
- adding a new focused test for the changed behavior is preferred over re-running the entire historical suite.

Applicable Fast CI backend jobs run the full `pr_critical` selection, including
for test-only changes. Test modules can share fixtures and helpers across files.
Dedicated acceptance workflows use their explicit pytest paths and markers. The
complete `Full Test Suite` workflow is manual-only.

### Several pytest processes per runner

A standard runner has four CPUs and one pytest process keeps one of them busy.
Both workflows therefore start several ordinary pytest processes side by side:

- Fast CI runs three complete critical partitions on every runner
  (`tools/run_pr_critical_lanes.py`). Each partition keeps its own process,
  runner qualification and telemetry artifact, and the aggregate still verifies
  every partition of the audited plan.
- The Full Test Suite assigns whole test files to lanes by their measured seconds
  (`tools/run_test_lanes.py`, `tools/test_file_seconds.json`). The measurements
  decide only where a test runs. Every lane compares its selection with the
  complete collection, and `tools/diagnostics/check_test_partition.py` proves by
  test identity that every collected test ran once and has an outcome.

The lanes of one runner share its 16 GB. The runner samples the memory of every
test file, and files with a large measured peak go to different runners.

`gen2-integration-regression.yml` calls the Full Test Suite and runs the Gen II
contracts once per switch mode, each mode in the lanes of one runner. A push runs
the complete suite only if its last commit message contains `[full regression]`.

Refresh the measurements from the artifacts of a complete run with
`python tools/run_test_lanes.py --measure <artifacts>`.

Lanes share one checkout, so a test must not write into it. A lane fails and
names the test file when `git status` changes while its tests run. Give every app
under test its own configuration paths below `tmp_path`.

"Hidden" does not mean deleted. Deferred tests remain in the repository as regression
coverage and can still be run explicitly when a change touches their behavior.

## Internal release / checkpoint

Whenever we deliberately declare an internal build to be an official project version
(for example a pre-alpha checkpoint/release), the narrow PR policy is suspended for the
release gate.

Before that version is accepted:

1. run the complete backend regression suite;
2. run the complete frontend test/build gate that applies to the version;
3. run the mandatory end-to-end acceptance flows from Master §31.3;
4. include any explicit smoke/performance/recovery checks assigned to that release;
5. do not call the version released while required checks are red.

This is intentionally different from everyday PR development: broad regression cost is
paid around explicit release/checkpoint boundaries rather than on every small merge.

## Current pre-alpha release gate

The first pre-alpha release gate follows Master §§31.3, 31.28, 31.37 and 31.41 and must include:

- an editable copy of the versioned FAX reference template completing a full season through Season Transition into next Season Week 1; do not mutate protected built-in/Official sources;
- an Admin Run created by selecting and importing compatible ATP packages, completing two real W52 seasons and opening Season 3 Week 1, with explicit Save, application shutdown, reopen and continuation after the first season transition. Verify calendar, tournaments, ranking, career continuity and both completed seasons;
- keep the two-season scenario as an intermediate acceptance flow within the full ATP 2000–2026 release scope under [the owner's 16 December decision](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7787556011) and Master §§4.12 and 31.41;
- empty Run -> two manual players -> one standalone match;
- save/reopen/replay integrity required by those flows;
- correct data selection and dependency handling for full, custom and compact branch exports and independent recovery from a full archive;
- the modest Windows PC performance measurements specified in Master §31.41. Numerical thresholds follow the first repeatable measurement;
- the complete regression suite, not only PR-selected tests;
- one actual automated reference FAX run completing at least the first 25 full seasons (2000/01–2024/25, 61 weeks each) through Season 25 closure, with 76 World Tour editions per season (75 plus Finals) and at least 1,000 initial players, as specified by [Master §31.28](../SQUASH_ENGINE_MASTER_VISION.md#3128-úplná-konsolidace-rozhodnutí-po-v71-2-10-2026-v72) and [D3A](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8228156590);
- the Run-calendar and extension compatibility acceptance in Master §31.37.

The 50 × 61 FAX configuration is available for extended validation. Keep the 80-edition workload as a separate regression and W80 as the distinct 80-week calendar case. Each Run has its own configured horizon.

ATP Earth 2000–2026 is a supplementary long-career reference candidate spanning 27 historical seasons. It requires approved historical templates, rights for the intended use and a complete package. Synthetic runs provide technical evidence. Historical acceptance requires evidence from the historical package. [Master §31.41](../SQUASH_ENGINE_MASTER_VISION.md#3141-rozsah-první-hratelné-pre-alphy--rozhodnutí-v89-a-upřesnění-atp-ve-v90)

Use a small 30-week real integration fixture for fast feedback on simulation, Save/restart and the transition into Season 2. Keep W52 and W61 real-package/reference coverage and W80 nonstandard calendar coverage. The 25-season FAX endurance case is release evidence.


## Hard rule for sharing PRs with the user

A pull request must **not** be sent to the user as ready to review/merge, and its link
must not be surfaced as the next merge action, until every required check for that PR
has completed successfully.

Concretely:

- queued or in-progress required checks are not green;
- any failed, cancelled or timed-out required check blocks sharing the PR for merge;
- after a fix, verify the checks on the **latest PR head commit**, not an older run;
- only when all required checks on that latest head are green may the PR be presented
  to the user as ready to merge.

The assistant may continue repairing the PR privately while checks are red. The user
should only receive the PR as a mergeable handoff after this green-only gate is met.


## Canonical source-sized Q/Main acceptance — 6 November 2026

Native Tour Ready/manual acceptance adds parallel Gold24/Q16 and Platinum32/Q24
real HTTP/SQLite cases. They explicitly author a disposable Unranked single-week
source/future announcement, retaining source geometry. Require normal publication,
partial Next Match Save/restart, actual remaining slots, confirmation and transition.
The Ranked and source gates and the 25-season pre-alpha release gate also apply. Small source/version
contracts stay in Fast CI; the long new cases are smoke/full-suite tests in their
dedicated matrix, avoiding duplicate execution in Fast CI. Existing relevant native
Tour, Full Simulation and fork gates remain required.

## Reproducible Fast CI dependencies

Fast CI installs the Linux x86-64 CPython 3.11/3.12 wheels from
`.github/requirements/fast-ci-linux.lock.txt` in a fresh environment. It checks
wheel hashes, installed metadata and the runtime requirements in `pyproject.toml`.
When a runtime requirement changes, update the lock and verify both Python jobs.
The separate Windows packaging and acceptance workflows retain their own
installation policies. Fast CI uses `web/package-lock.json` without npm lifecycle
scripts; the normal frontend build and tests still run.
