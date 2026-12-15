# Viewer Phase 1A route review

The immutable baseline is `642e209574408af660c8c44713e6e6133812aad9`. Its App.viewerPhase1A test module still has the Git blob last changed by `a03e3beebfd7dee23b7e49c311f53ddf5bc8f3d5` on 2026-11-06. Between that revision and this baseline the Viewer gained public Saved readers, joined-source checks and explicit user-controlled publication selection. The history table in `matrix.json` pins 33 relevant changes. Each failed case links to baseline production files, real focused assertions, and the obligations to keep in an App-level port.

The initial related-test run had 58 passes, 24 concrete assertion errors and two timeout-only errors in this one module. Its CPU contention invalidates speed conclusions. The JSON reporter used an internal stack trace placeholder on timeouts. The console log and source locations confirm 5 s on the six-route deferred prediction loop and 20 s on the 70-route App sweep. Both budgets, mount loops and checks were preserved in the isolated runs below.

The machine-readable matrix uses 1-based test ordinal within this module, full nested title and the Vitest source location. The 57 focused references discriminate 42 observed passes from 15 collected-only neighbors in that report. A focused component test may support the intended behavior but cannot replace navigation through App, active-context storage, scope-safe links or read-only guards. Production paths and historical changes are pinned to this revision. Public Saved routes alone give no evidence of a particular storage format. Match Predictor still reads a legacy SimulationRun and the two deferred Countries routes still consume legacy samples.

The port boundary retains every applicable negative. Where disclosure is no longer permitted, assert withholding of the unsafe value. Where a selected week would be ambiguous across seasons, verify the displayed season/week, event identity, both current destinations and absence of an ambiguous URL. Where the source changed, exercise a valid matching Saved Branch and the rejected malformed or foreign source separately. Keep every legacy sample check on routes that still implement it. A newly activated reader cannot satisfy old placeholder copy, fake aggregates or disclosure of Admin-only fields. No recommendation to remove a route, disable a check, widen a timeout or add a skip follows from this audit.

## Candidate and evidence

The final local source is `6034281d4f96abd309cdf533faabf92d23313bed` against `642e209574408af660c8c44713e6e6133812aad9`. Only `web/src/App.viewerPhase1A.test.tsx` changed. This App-level component suite mounts React Router and uses mocked HTTP responses. The measurements do not establish service behavior, a storage generation, real season parity or hosted acceptance on another commit.

| Single local process | Active results | Wall s | Child CPU s | Max child RSS KiB |
| --- | --- | ---: | ---: | ---: |
| Baseline module | 60 pass, 24 fail | 47.507 | 27.610 | 667532 |
| Candidate module | 88 pass | 50.348 | 37.870 | 563888 |
| Candidate production build | exit 0 | 109.486 | 85.253 | 1126756 |

The 24 specific baseline failures recurred on an additional checkout at `a10433ba08ac39c54a64a492e28c50a74549fb78` with an identical `web/src` tree. Only the exact baseline pin supplies the first row. Both prior timeouts passed in isolation on that pin, taking 1.144 s within 5 s and 3.962 s within 20 s. On the final candidate they took 1.420 s and 4.750 s. The suite retains both full loops and original timeout arguments. The time comparison includes changing waits for missing controls and more interactions on the candidate. No runner-minute savings follow from these samples.

- `matrix.json` records the original loaded run, code history, relevant production readers and independent nearby tests. For cases 18 and 19 the cited form starts at line 212 just after the blank line 211.
- `contracts.json` audits the 24 changed declarations and two original timeouts by ordinal. TypeScript parsing found 60 identical declarations. Eight inaccurate titles changed. Four new identity and error cases follow the original 84. Each maps back to its helpers and source locations. The route review pins the unchanged product sources and their scope.
- `validation.json` records both complete ordered timing vectors, test and source hashes, package versions, lock hashes and process metrics. The final complete run has no pending or skipped cases. The focused run selected 26 cases.
- `attempts.json` retains intermediate runs. The first draft `c38ef3a6883576ec901db64e64dd4e2493ddd565` had four failures. The tests stored distinct IDs while the default official context returned the Product ID in both roles. The App correctly synchronized the legacy ID to that response. The second draft `22785482a70958adf64709bb8c8575b12f3869be` aligned the fixture and passed 84 cases. Independent review then found ambiguous link checks and multi-defect negative fixtures. The final pin supersedes both drafts.
- `faults.json` records isolated positive and negative controls, deliberately modified source hashes and three exploratory UI observations. No altered product file or failing exploratory test enters the candidate.

The Saved readers retain malformed, foreign, unavailable, withheld-field and read-only checks. Exact profile href checks use paired Product and Simulation IDs. The new cases with distinct IDs verify the actual legacy reads and follow a player link all the way to the selected Product, its Saved roster, country destination and local selection. Direct Product links and valid fallback both satisfy that destination check. The explicit legacy URL case separately requires a matching 404 redirect with suffix, query and fragment intact. An unrelated 404 and a matching 409 must remain error pages. An older status summary cannot supply the three direct listing counts.

The original 18 default fixture fields match after substituting the default paired ID. The split-ID and custom Home fixtures include a Saved head and revision-based resolution. On Home the legacy RankingWeek example uses season index 30, week 40 and ordinal 1869. The public context year is 2030, and the current event fields are null. The 61-week conversion applies only to this projection.

## Fault checks

The latest experiment uses a disposable, detached, sparse Git checkout with the complete tracked `web/` tree and ignore rules, verified lockfile and a separate installation. The same 16 selected cases passed on the healthy candidate. Each group below injected simultaneous changes. All other selected controls passed. These groups measure sensitivity to their combined changes, without assigning a separate mutation score to every edit.

| Group | Cases that failed | Evidence |
| --- | --- | --- |
| First group | 36, 37, 77, 79 | Missing roster join, inconsistent tournament count, early No. 1 GET and mixed player cohorts |
| Independent review | 56, 79, 83, 85, 86, 87, 88 | Two orphan-name guards, acceptance of a single private field, two wrong GET namespaces, dropped redirect fragment and an incorrect redirect on conflict |

The earlier 84-case draft passed all five selected controls both with and without the review mutations. Cases 56, 79 and 83 missed the defects because the old payloads had multiple reasons for rejection. The draft also lacked cases 85–88. For the first group the prior experiment found the same eight original failures on `642e2095` with and without the faults, comparing the original full run to a filtered mutation run. The two corrected revisions detected all four target changes in the first group. All injected files were restored and clean state was checked. The filtered processes provide no results for their unselected cases.

## Follow-up for the Viewer owner

Three extra test-only probes used the unchanged product in a disposable clone. They deliberately asked for desirable outcomes. They remain outside the 88 included cases and outside the release gate.

1. With an explicitly simulated collision, the selected SimulationRun ID also resolved to another valid Product. Following the Predictor player link opened that other Product and changed both selected IDs. Verify whether such a pair can exist in a real Saved career. Ordinary compatibility containers reuse IDs, archive import checks conflicts, and a Product must have a valid Saved head to resolve successfully. No real colliding career was created. Review whether profile links should always use the selected Product while legacy detail GETs continue using the SimulationRun.
2. The historical two-letter country sample emits `/countries/EG`. Following that link produced the invalid-code alert. The canonical profile expects a three-letter code such as `EGY`. The two-letter href checks establish historical emission only. Confirm the valid source mapping or withhold ambiguous links without guessing an alias.
3. For identical mock public sources, Home queried the three public readers with a mapped SimulationRun. With a null legacy binding it displayed no active Viewer run and made none of those three reads, despite a selected Product and a synchronized context. A canonical Saved Branch can lack a legacy mapping. Verify whether Home should require the Product alone. Also review the client type for the required Saved head and nullable checkpoint fields in `ViewerOfficialRunContextResponse`.

## Local reproduction

Use Node 20.20.2 and npm 10.8.2 with the recorded lockfile. The offline installation needs a prepopulated cache. Run the module independently at each clean pin with the same single-CPU affinity, a fresh JSON destination and one worker. A nonzero status is expected from the historical test module. The clean build was run on both corrected Viewer test pins. All six output files match byte for byte between them. TypeScript and Vite completed with warnings about mixed static and dynamic imports in six API modules and large minified chunks.

```sh
cd web
npm ci --ignore-scripts --offline --no-audit --no-fund
npm run test -- src/App.viewerPhase1A.test.tsx --maxWorkers=1 --reporter=json --outputFile=viewer-result.json
npm run build
```

Wall time uses a monotonic timer. CPU, RSS and block counts use the Python child-process resource counters. Concurrent work on other logical CPUs was allowed. GitHub capacity, queue and billing were outside this environment.
