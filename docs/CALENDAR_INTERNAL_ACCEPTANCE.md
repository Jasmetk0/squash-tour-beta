# W80 and Run horizon internal acceptance

This layer continues the verified W30 candidate
`4178ef1f229bd039aa600a32c8e557fc63445804` (#2093), whose completed matrix was
10 passed / 16 pending / 5 blocked. Its integration base advances to
`buuk 674e17efc7ad745eba161169dca327fdcbaa6633`, the merge of #2078.
Previous candidate evidence remains attached to its original SHA. Execution
results for the new candidate belong in its final PR evidence section and
workflow artifacts after the actual checks finish.

The bounded goal is to execute the existing `w80` and `calendar_extension`
matrix contracts with exact source/input/command evidence. Master §§6.10,
31.37 and 31.41 and `PRE_ALPHA_TEST_POLICY.md` define the requirements.
The complete calendar-semantics row and the whole release gate remain separate.

## Saved-history continuation

The next layer adds three separate history components and requires all 25
existing cases before closing the history row. The original calendar contracts
below remain unchanged. The shared workflow now executes 12 components:
11 pytest jobs (38 cases) and one Chromium job, alongside the fresh Windows
baseline. See [the exact history scope and evidence boundary](HISTORY_INTERNAL_ACCEPTANCE.md).

## Commands and immutable inputs

Use a clean checkout at the exact full candidate SHA. Install the existing
reviewed dependencies shown in
`.github/workflows/calendar-internal-acceptance.yml`. Linux API components use
the existing Fast CI wheel lock; Chromium uses the Linux/Python 3.11 browser
acceptance lock and the existing web lock. Source imports use `PYTHONPATH=src`.
Every component output must be new and outside the checkout.

~~~bash
python -m tools.run_calendar_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --component w80-worker --output /tmp/squash-calendar-worker-001 --environment-note "Actual host CPU, RAM, storage and runtime"
~~~

Repeat with the relevant component ID and a fresh output directory.
The dedicated workflow runs Draft PR changes to this tooling and supports
manual dispatch. It leaves ordinary Fast CI and existing partial workflows
unchanged. All jobs check out the PR's actual head, or the manually selected
ref's commit, rather than borrowing a merge-ref result.

The component input records the exact plan, immutable source identities and
effective fixture configuration. Its result binds that input to the command,
observed result, candidate SHA and hashed artifacts. Environment metadata retains
actual installed Python package versions and the browser's Node/Chromium version
commands, alongside host information. A green synthetic guard
test is not product execution evidence.

## Component map

The calendar portion contains **13 existing production API test cases**: one W80 worker case and
12 extension cases. Eight independent API jobs retain their existing original
test assertions. The browser is a ninth component.

| Component ID | Existing executable scope |
| --- | --- |
| `w80-worker` | `test_native_full_simulation_tasks.py::test_native_task_actual_match_points_all_weeks_and_real_season_rollover[w80]`: four-player native fork, actual Cup, all remaining weeks and Season Transition. |
| `extension-saved` | All six cases from `test_run_calendar_extension_commit_api.py` and `test_calendar_sporting_horizon_extension.py`: all-Branch review/Save, stale review, real scored/exhibition sport, immutable history, exact retry, restore and rejection of unsaved/corrupt state. |
| `extension-final-short-original` | `test_native_final_week_closing.py::test_real_final_week_edition_closing_save_restart_and_extension[short-original]`. |
| `extension-final-short-fork` | The same final-week case with `[short-fork]`. |
| `extension-final-w52` | The same final-week case with `[w52]`. |
| `extension-final-w61` | The same final-week case with `[w61]`. |
| `extension-final-w80` | The same final-week case with `[w80]`, followed by the additional cold-process probe. |
| `extension-final-best-one` | `test_native_final_week_closing.py::test_real_two_editions_outgoing_best_one_counts_one_result_per_player`. |
| `w80-browser` | Unchanged `scripts/native_tour_browser_acceptance.py --width 80 --offset 80 --players 1000`, using real Chromium and an isolated SQLite root. |

The W80 worker uses `RunCalendar(80, 80, 2100, 2)`. The 1,000-player browser
uses `RunCalendar(80, 80, 2030, 3)`. These are distinct fixtures and Runs:
their evidence is composed by scenario requirement, never presented as one
continuous user journey.

The API subprocess receives an explicit acceptance event so the ordinary
changed-module PR selector cannot deselect unchanged required tests. Validation
requires the exact expected JUnit cases with successful execution. Missing,
skipped, deselected or failed cases cannot satisfy the row.

## What W80 proves

The worker case traverses the actual native calendar through S2W1, with real
MatchEngine results, 220 Cup points, explicit Saves, manual result/season
approvals and unchanged original task/source evidence. Its sporting fixture is
small and sparse; it does not represent a full FAX World Tour or ATP package.

The unchanged browser case operates the real Admin against a W80 calendar with
1,000 actual players. It creates two eight-player Editions, plays all fourteen
matches through the production global-slot path, verifies points/replay,
explicitly saves and continues after a physical backend-process restart.
It finishes at **W6**. It does not traverse all eighty weeks through Chromium.

The browser's changed PID and unchanged Saved/checkpoint/Tour fingerprints
establish its own physical restart. The worker's original pytest
`ApiServer` reopen creates a fresh app/repository in a thread. That original
reopen alone is not a new OS-process proof.

The new adapter additionally runs two fresh backend processes against the
retained W80 worker database and the W80 final-week database. It records
process identities and database/input identities and independently validates
the read-only Saved/history/task/season observations. These probes do not
advance sport, rewrite hashes, repair SQLite or substitute for the original
worker and browser assertions.

Restart evidence uses `prealpha_calendar_restart.v2`. Both backend processes
open the same retained database. The main file and WAL, including absence
of a WAL, must agree before the first start and after each stop. The final
component manifest must also cover any SHM file. SQLite verification reads
a separate copy to avoid changing that index during repeated validation.
Older reports remain evidence for their original checkout only.

Each requested Saved detail must identify the requested Run, Branch and
revision, including an ancestor shared across a fork. Both complete histories
must agree with the retained lineage. The active Saved state binds the Tour,
the confirmed four-player draw and the individual 100/60/30/30 awards. The
closed-season archive and detail must agree with that same source. The last
published weekly ranking may precede the final and is a distinct observation.
The worker closes on a signed transition. The extension must retain its
original terminal marker and closing ranking even after a later transition.
The component verifier also compares the recorded database location with
the execution root, checks Linux process provenance, checks probe and
command times within one second for duration rounding and verifies that
the component manifest accounts for every restart artifact. Each process
must have its own port-specific log, sequential captures and separate
source copies. Extra files, duplicate source paths and hard links invalidate
the restart bundle. The retained SQLite files must also have one link each.
Full component validation compares both World copies to the tracked files
from the exact commit via Git tree and blob reads. Export attributes cannot
substitute or exclude files. The commit and blobs must be available locally. The standalone restart reader checks the copies against
each other and the included manifests. The recorded timers cover the restart command and its
probe, with each process and its sequential GETs nested inside. Byte snapshots
cannot exclude a transient write restored between observations.
These fixture-specific checks do not define a general points policy.

## What extension proves

An explicit reviewed extension affects every Branch in the Run. It preserves
their current sporting positions, immutable historical revisions, recorded
calendar envelopes, command identities and already played results.

The existing cases exercise explicit confirmation, stale-review rejection,
unchanged ancestors, exact uncertain-response retries, independent earlier-state
forks, real scored and exhibition matches, and restoration both before and after
points were applied. A pending unsaved change or missing live match must block
extension without committing it.

The final-week cases play actual terminal Editions, review the outgoing closing
ranking and explicitly approve and Save the closure. They retain rollback and
retry checks. Extending the Completed Run leaves completed/target-reached tasks
terminal, preserves their original commands and prevents implicit simulation.
A separate new task and explicit Season Transition approval/Save continue into
S2W1, publishing points exactly once and preserving the completed-season archive.
The two-Edition case separately checks outgoing Best One counting.

Existing deliberate fault injection and corrupt-state setup are negative
regression coverage. Positive sporting completion must remain actual production
execution without manual database repair.

This row is bounded. Complete calendar conversion, birthday/year-based growth,
W-based expiry versus fixed weekly terms, absent versus malformed legacy
metadata and incompatible import coverage remain in `calendar_semantics`.
Neither extension nor W80 automatically closes that row.

## Composition with a fresh Windows baseline

The workflow also executes the unchanged `tools.run_w30_acceptance` once on
Windows at the same candidate SHA, using the existing Windows x64/Python 3.12
wheel lock and Node 22. This recreates all ten earlier passing rows and the
validated manual-pair browser blocker. An old candidate's PASS is never copied
into the new matrix.

API jobs upload `calendar-COMPONENT-SHA`; the browser uploads
`calendar-w80-browser-SHA`; the Windows composition uploads
`calendar-baseline-SHA`. The aggregate downloads these artifacts from the same
workflow run into separate directories and revalidates their raw evidence.

~~~bash
python -m tools.combine_calendar_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --inputs /tmp/calendar-downloaded-artifacts --output /tmp/calendar-combined-001 --environment-note "Source workflow and actual tested hosts"
~~~

Input directory names preserve the downloaded artifact names. Each component
directory contains its `result.json` directly; the baseline contains its
`matrix.json` directly. The aggregate writes a new `matrix.json`,
`summary.md` and collection `result.json` with per-row provenance.

| Outcome | Meaning |
| --- | --- |
| `w80: passed` | Both the exact worker/probe and 1,000-player browser contracts validated. |
| `calendar_extension: passed` | All twelve extension cases and the W80 cold-process probe validated. |
| Successful complete composition, including the three history components | 13 passed / 13 pending / 5 blocked at the new SHA; runtime completion is required. |
| Known manual-pair browser blocker | Still blocked until that production user flow is repaired and reaccepted. |
| Layer and whole gate | Layer remains blocked; `gate.evidence_status=incomplete`; `release_approved=false`. |

A failed or missing W80 component cannot erase an independently passing
extension row, and passing extension cannot hide W80 failure. Collection
failure remains visible in the command result and final matrix. An exit code
indicates whether the defined collection/validation completed, not whether the
whole product can be released.

## Evidence, bounds and platform limits

Component artifacts retain `input.json`, copied source inputs, `result.json`,
actual command logs, exact JUnit, disposable SQLite and raw cold-process
evidence. The browser also retains its original evidence/progress/failure JSON,
screenshots and logs. Uploads run after success or failure; an absent artifact
is missing proof. Retention is 30 days.

The API command bound is 4,500 seconds, with a separate 600-second probe bound
where applicable, inside the existing 90-minute native job budget. Existing
HTTP, worker and negative-test boundaries are unchanged.

The browser wrapper retains the original **18-minute** TERM deadline and
ten-second kill grace. The workflow's 25-minute outer budget includes dependency
installation and artifact collection. The unchanged script's 90-second
1,000-player Save guard and existing request bounds still apply.

The Linux browser script uses POSIX process control; Linux execution is recorded
as such. The separate Windows baseline does not turn the Linux W80 measurements
into Windows evidence. Timings for pytest/component stages include their
verification work and must not be relabelled as pure Save or Inspect latency.

Actual hosts and dependency versions are recorded. The Windows reference still
requires four physical CPU cores, 8 GB RAM and SSD, with comparable early/later
sporting load, peak process RAM and storage growth. No new numeric release
threshold is invented by these correctness scenarios.

## Remaining scope and continuation

Full backend/frontend regression, long two-season W52/W61/W80 archive suites,
calendar semantics, 1,000-player Shell, reference FAX W61 and 25 complete seasons,
package-backed ATP/eight Slams, three export scopes, independent recovery and
Windows reference comparison remain separate matrix rows.

#1942 remains a diagnostic. Merged #2053 audits already played Signed Editions.
#2055 owns archive work and #2064 retains its ATP continuation evidence.
Production fixes stay with their owners and need exact reproductions. Preserve
the existing partial tools, their budgets and normal Fast CI.

This tooling uses existing sources and dependency locks; it introduces no
external dataset or distribution change. Internal technical evidence remains
separate from Work's product-wide release clearance and Radim's explicit
release/merge decision. Do not present a PR as ready while a required final-head
check is failed, pending, skipped in place of execution, or timed out.

At handoff, record the exact final SHA, component and matrix/input hashes, actual
test counts, workflow/artifact links, tested hosts and remaining blockers in the
PR. Report a partial pass honestly if a production component fails; do not
weaken the validator or modify production to manufacture acceptance.

## Validator and advisory diagnostics

JUnit evidence is bounded to 8,000,000 bytes and decoded strictly as UTF-8 before
checking declarations and parsing. NUL-bearing UTF-16/32 layouts cannot bypass
the declaration rejection by using a different parser-detected encoding.
Focused guard cases cover rehashed alternate-encoding inputs and an actual
pytest-produced UTF-8 report.

The guards artifact also retains a read-only snapshot of GitHub analysis checks
and available annotations for this candidate and its immediate predecessor.
These are dated diagnostic observations. Previous-head checks and Sonar's latest
PR advisory response cannot satisfy the current candidate's CI requirements;
final-head check completion is still reviewed separately. The snapshot itself
never changes any acceptance row or grants release approval.

The process-origin validator parses the recorded URL and requires the canonical
HTTP origin at exactly 127.0.0.1 with a port from 1 through 65535. Userinfo,
paths, queries, fragments, external hosts and noncanonical spellings are rejected.
This describes the unchanged isolated local HTTP server; it grants no permission
for remote cleartext connections.
