# Calendar semantics: partial evidence and incompatible-import diagnostic

This layer extends the existing internal acceptance composition. It keeps the
31-row release catalog, prior same-candidate Windows/W30, W80, extension and
Saved-history components, and the normal Fast CI policy. It changes no production
engine code or existing production tests.

The preceding verified history candidate was
`c7568a19dcfb52cab3d3615b17aca047d2ab1570` (#2104):
13 passed / 13 pending / 5 blocked. Its results are historical context only.
A new candidate must execute and retain its own evidence at its exact full SHA.
The final integration base for this layer is
`e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9` (merged #2104).

## Executable selection

`tools/release_calendar_semantics.py` declares twelve components, 94 exact
testcases and their fixture contracts. These are selected existing tests; declaring
them here does not claim that they passed. Actual collection, execution, command
records, source copies, JUnit and artifacts decide their component results.

| Component | Cases | Actual layer and input | Primary SQLite files |
| --- | ---: | --- | ---: |
| semantic-math | 33 | RunCalendar roundtrips W52 offsets 1/35, W61/37 and W7/3; boundaries and legacy semantics | 0 |
| semantic-age | 18 | Age/birthday identity, W1/W7/W52/W61/W80, exact fifteenth birthday | 0 |
| semantic-development | 3 | Annual exposure and fixed weekly recovery; two cases explicitly control RNG rolls | 0 |
| semantic-ranking | 5 | W52/W61/W80 result expiry, fixed two-week penalty and next-week entry | 0 |
| semantic-creation | 5 | Real HTTP creation, Preview, Save, fork and application reopen | 5 |
| semantic-target-preview | 5 | Real HTTP planning plus explicitly rewritten/rehashed disposable legacy fixtures | 5 |
| semantic-authority | 8 | Production services and SQLite, Saved hash/clock/identity authority; no HTTP | 8 |
| semantic-weekly | 2 | Real HTTP/MatchEngine exhibition weeks, rollback, Save/replay/restore | 2 |
| semantic-expiry | 2 | Real Signed knockout points, as-of expiry and historical restore | 2 |
| semantic-birth | 4 | Real native admission of an explicitly seeded prospect, atomic rollback and restore | 4 |
| semantic-projection | 8 | Existing ATP qualification source-window projections and explicit rejections | 0 |
| semantic-import-preview | 1 | Actual HTTP rejection of wrong year, Branch or Saved clock | 1 |
| **Total** | **94** | **67 without SQLite; 27 with retained SQLite** | **27** |

These test counts describe pytest cases, not the number of assertions, HTTP calls,
players or Editions. The exact basename multiset for each SQLite component is
versioned in its configuration. WAL/SHM sidecars are retained if present but do not
count as additional primary databases. A malformed/corrupt fixture intentionally
left by a negative case is retained as evidence and must not be repaired.

## Repeating one component

Start from a clean checkout of the full candidate SHA and the existing locked
Python dependencies. Keep evidence outside the checkout; the output path must not
already exist. For example:

```bash
GITHUB_EVENT_NAME=internal_calendar_acceptance python -m tools.run_calendar_acceptance \
  --expected-sha FULL_CANDIDATE_SHA \
  --component semantic-creation \
  --output /tmp/semantic-creation-001 \
  --environment-note "Actual host description; Windows reference remains pending"
```

The runner first copies and hashes its exact input/test/helper sources. It then
executes an independent `pytest -o addopts= -q --collect-only` command for the
declared nodes, followed by the actual selected pytest run with active assertions
and JUnit. The addopts override prevents the repository's existing `-q` from
turning collection into a file-count-only listing. The collection contract applies
only to the new semantic components; the old commands remain unchanged.

Both collection and actual execution must contain the same exact case set, once
each. A changed selector, rehashed but incomplete log, skipped testcase, missing
database, foreign SHA or changed source copy cannot earn component PASS.
Collection is bounded to 120 seconds; the existing 4,500-second component execution
budget remains. The workflow retains raw logs and every actual command separately.

Explicit `retained_sqlite_counts={}` is the only permission for a component to
retain no SQLite. It also rejects an unexpected database. Existing components
without that field still require SQLite; history components retain their stricter
exact inventories. A result artifact cannot change the pinned configuration.

## What these proofs do and do not establish

- Math's complete roundtrip fixture includes W7 as the nonstandard calendar;
  it does not contain a W80 complete roundtrip. Other listed tests explicitly
  cover W80 age, expiry, creation-independent execution and Saved boundaries.
- The development domain cases expose their controlled `_roll` values. They are
  not an acceptance measurement of the unmodified stochastic career runtime.
- The target-preview W52/legacy fixtures deliberately rewrite and rehash disposable
  Signed bytes. The separate creation component proves real HTTP creation.
- The authority component excludes its unrelated stubbed Full Simulation case.
  Whitespace modification is revalidated by the real hash function; other chosen
  payload/summary/identity/clock corruption is rejected.
- Weekly execution has `sporting_only_exhibition_timeline` scope. Signed expiry
  reports `not_official_no_week_transition`; it does not publish an Official
  ranking. Native birthday cases seed one precise prospect and do not prove
  ordinary cohort generation.
- Application/repository/thread reopen is not an OS-process restart. Existing W80
  and browser components keep their separate actual process proofs.
- ATP source projections cannot replace the package-backed two-season ATP/eight
  Slam acceptance or the general incompatible Calendar import workflow.

## Remaining calendar scope

The chosen cases do not yet explicitly prove three further obligations referenced
by Master §31.37. They remain pinned in `ROW_INCOMPLETE_SCOPE` alongside the
incompatible-import workflow:

- §3.2: editing an existing calendar before the first week with dependency review,
  and rejecting W/offset/start-basis changes after that week starts. Creation and
  horizon extension do not prove this edit/lock boundary.
- §6.9: unchanged fixed Tournament application windows across different W.
  Two-week disciplinary zeros and next-week Tour admission do not substitute for
  actual application-deadline evidence.
- §6.12: annual world/country inputs chosen using the mapped calendar Year.
  Correct player ages and an explicitly seeded prospect do not prove the
  historical country-data lookup.

These are unmapped or unexecuted proof obligations; this document does not infer a
production defect from their absence. Future layers must map and execute them or
retain their explicit limitation. The current 94-case selection stays unchanged.

## Actual incompatible-import diagnostic

Master §§6.11 and 31.37 require a reviewed source-to-target date/dependency diff,
explicit correction or exclusion and revalidation before confirmation. The
existing read-only ATP projections do not prove that whole flow.

```bash
python -m tools.probe_calendar_import_gap \
  --expected-sha FULL_CANDIDATE_SHA \
  --output /tmp/calendar-import-gap-001
```

The tool authors two isolated synthetic W61 inputs (offset 1, start 2000), each with
independent Unranked two-player events in weeks 10 and 58. Each fresh target Run is
W52/offset1/start2000/horizon2. One case attempts the unchanged complete import;
the other explicitly selects metadata and week 10 while excluding week 58.
It uses actual HTTP preview/confirm, explicit Save where accepted, retained
SQLite/Saved rows and an application reopen. It does not modify reference FAX
data, perform any sporting simulation or repair the observed database.

Raw requests/responses, source identities and pre/post snapshots determine the
diagnostic outcome. Successful collection is separate from acceptable behavior.
An actually accepted and Saved unresolved week58 is a reproduced product defect;
it must be handed to the production owner with the exact input and commands.
A rejection must be examined for its real cause; an unrelated guard is not proof
of the intended calendar conflict flow. Existing generic partial selection alone
does not establish date correction or dependent entry/qualification revalidation.

The aggregate retains this diagnostic separately from pytest component results.
A confirmed canonical violation makes `calendar_semantics` failed. Without that
observed failure it remains blocked while the pinned remaining scope is nonempty.
No supplied result may override the versioned missing requirements.

## Matrix and release meaning

A component PASS means its exact assertions and retained artifacts validated.
`component_status`, `scope_complete`, `remaining_scope` and the separate import
diagnostic preserve the distinction from the complete `calendar_semantics` row.
A missing or failed selected component cannot be hidden behind the scope blocker.

The command's exit code reports whether the required evidence collection completed.
It does not approve the behavior of a diagnostic input or accept the release.
The matrix/layer still records failures and missing scope; `release_approved`
always remains false. Final same-head relevant CI is required before handing a
ready PR to Radim. Radim owns merge and the later explicit release decision.

Windows evidence uses the actual hosted machine configuration. The physical
four-core, 8GB RAM, SSD reference and comparable early/late long-run measurements
remain pending. This layer does not close full regression, three export scopes,
independent recovery, reference FAX seasons, the 25-season endurance run or the
manual-player browser blocker.

## Input and release risk boundary

The layer adds test orchestration, synthetic disposable input and existing pinned
internal ATP source projections. It adds no external source extraction, package
content change, production dependency or distribution permission. The independent
project-wide release compliance gate remains applicable. Evidence is not clearance
for external distribution.
