# Admin Diagnostics launcher fixture

The five failures came from the component test mount. The application already supplies the missing React Query client. The only code changed is `web/src/pages/AdminDiagnosticsPage.test.tsx`.

| Checkpoint | Git commit |
| --- | --- |
| Integration baseline | `642e209574408af660c8c44713e6e6133812aad9` |
| Local combined frontend run exposing the failures | `447e47646e4e479c71e36cedf6ec430a8d599cd9` |
| Provider, storage and launcher checks | `0e1c6b226ae27eb16ead702dfe7a03ff8150e39d` |
| Separate Product Run and legacy Viewer keys | `e092d8051fe3bac7eb9a781d2dd676526ee4f0f9` |
| Restoration on setup interruption | `8b38947257316a903c9aee90e24b9cbe2289720b` |

## Diagnosis

The [launcher contract](../../../ADMIN_DIAGNOSTICS_CSEN.md) requires Czech and English labels, linked versus planned tools, an unchanged filter after a language switch and safe last-Run links. The original five tests used the real header from `1e1a93da6ebb20ea7dbdff2f485bdd24ebfb39f8`. Later, `8f3a3a1ae6ef92debc10a9a7bf2d2cb7e16b5fd5` added the opt-in simulation monitor to the Admin header outside the Task Center. The monitor calls `useQuery` even with monitoring off. It needs the provider before checking whether to fetch.

The local combined run and an independent baseline run both reported five failures at `AdminSimulationMonitor.tsx:29` before the launcher checks. The test file and lockfile had identical SHA-256 values in both checkouts. The production path is `web/src/main.tsx` → `App.tsx` route `admin/diagnostics` → `Layout.tsx` → `AppShellHeader.tsx` and `AdminDiagnosticsPage.tsx`. The entry point already wraps the router in `QueryClientProvider`.

An isolated jsdom probe loaded the unmodified production entry point at `/admin/diagnostics`, with both Viewer IDs and a separate remembered Run. It confirmed the real provider, route, disabled monitor, encoded shortcut, preserved planned filter across the locale change and zero fetches. The probe was separate from the committed component test.

## What the fixture protects

- Each mount uses a new QueryClient, the actual header on the diagnostics route and the actual language provider. The monitor must remain visibly off. A fetch spy rejects unexpected requests and verifies zero calls, including after a language change. The client cache is cleared after the test.
- The remembered ID now goes through the real `readLastRunId` and jsdom storage. Tests distinguish it from both Viewer IDs, keep them unchanged, and deny just the remembered-key read in one case. The fixture limits its changes to six keys and restores their prior values.
- A single accessible-heading query per Czech filter state checks the complete multiset. Every accessible name must equal the corresponding trimmed text. This catches duplicates, missing tools and extra tools even when the display still reports 6, 3, 3 and 6. Counts and the original full filter sequence are still checked independently. Calendar Validation must link to the correct route and disappear under Planned.
- Both original shortcuts still use a single encoded segment. The overview link displays the trimmed ID in both locales. The added collision case includes Czech characters, a literal `%2F` and a fragment marker. Filtering removes the linked-tool shortcut while preserving the overview link. The absence checks reject both known shortcut labels and any link matching `/admin/runs/…/diagnostics` for a missing, blank or unreadable ID.

[contracts.json](contracts.json) maps all 38 prior assertions by test title, interaction state and source line. Nineteen expressions remain in the same cases, two move into the shared absence helper, and exact heading sets cover 13 positive and four negative Czech checks. A TypeScript syntax-tree comparison also checked the action sequence and local filter/path bindings. A separate read-only review confirmed the mapping and both Viewer key boundaries.

The same five full test names remain. Their declaration order changed from Czech, English, missing ID, encoded ID and blank ID to missing ID, Czech, English, encoded ID and blank ID. The small missing-ID case now runs first to separate the initial render cost from the four-state Czech check under contention. Three new cases cover Viewer-only storage, distinct remembered and Viewer values, and blocked reads. The ordinal change matters to any consumer that keys by position.

## Local verification

Node 20.20.2 and Vitest 4.1.12 used the shared locked installation on Linux, one worker per process and separate temporary directories. The first allocation was CPU 2 at nice 12. Later serial checks moved to CPU 3 at nice 9. The five-second timeout and existing Vite configuration were unchanged. From `web/` with the locked dependencies available, run the focused checks with these commands.

```sh
CI=true node node_modules/vitest/vitest.mjs run src/pages/AdminDiagnosticsPage.test.tsx --maxWorkers=1 --no-cache --configLoader runner
CI=true node node_modules/vitest/vitest.mjs run src/pages/AdminDiagnosticsPage.test.tsx --maxWorkers=1 --no-cache --configLoader runner --sequence.shuffle.tests=true --sequence.seed=442
CI=true node node_modules/vitest/vitest.mjs run src/pages/AdminDiagnosticsPage.test.tsx src/components/AppShellHeader.test.tsx src/components/AdminSimulationMonitor.test.tsx src/viewer/activeRun.test.ts src/viewer/activeProductRun.test.ts --maxWorkers=1 --no-cache --configLoader runner
```

Recorded runs also emitted JSON and used the default reporter where noted. For filtered probes, only the named cases are counted. Each report row identifies both the checkout and test source. Early uncommitted experiments have their own source digest and receive no candidate credit. [verification.json](verification.json) contains the exact revisions, source hashes, toolchain, case names and measurement units. [runs.json](runs.json) retains all local attempts including development failures and deliberately filtered probes.

| Run | Passed / selected | Process wall s | Child CPU s | Peak RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 0/5 | 52.599 | 4.042 | 159,716 |
| Provider-only control, early replay | 4/5 | 59.874 | 5.013 | 161,260 |
| Provider-only control, later replay | 5/5 | 39.395 | 4.830 | 154,964 |
| Provider-only control, seed 442 | 5/5 | 31.966 | 4.211 | 153,288 |
| Before the cleanup fix, CPU 2 | 8/8 | 65.027 | 5.073 | 166,520 |
| Before the cleanup fix, CPU 3 | 8/8 | 47.608 | 5.598 | 166,484 |
| Candidate | 8/8 | 41.232 | 5.020 | 171,452 |
| Candidate, seed 442 | 8/8 | 39.165 | 4.587 | 166,920 |
| Candidate with nearby suites | 28/28 | 88.804 | 10.429 | 147,964 |
| Actual main entry point, jsdom | 1/1 | 125.553 | 14.285 | 397,492 |
| Paired heading probe and missing-ID case | 18/18 | 59.800 | 7.259 | 168,444 |

An initial provider-only control kept the original storage mock and all original assertions. Four tests passed and the first exceeded five seconds under shared CPU load. A default-reporter replay confirmed the timeout. Three early JSON-only runs showed a stack marker above five seconds and are marked separately. The provider-only control later passed on CPU 3 before the matched fault comparison. The focused candidate runs passed all eight cases. The strict TypeScript check used the project configuration with the test and declaration roots, including 70 local sources through imports. It reported zero diagnostics.

An interrupted setup revealed a cleanup defect in the intermediate test fixture at `e092d8051`. If setup stopped after clearing the six keys, the returned cleanup never reached Vitest. An observer outside the launcher suite found a missing prior language value. The final fixture registers each restoration with `onTestFinished` before removing its key. Repeating the interruption kept the intended setup failure and restored all prior values. No query client had been created at that point.

On the intermediate pin, independent Vitest processes overlapped on the first CPU allocation. In two pairs (41.220 s and 49.929 s of process overlap), one exercised teardown while the other checked an altered Czech heading. The denied-storage case in each heading run still passed. These were separate jsdom environments. The tests do not share one mutable browser context concurrently.

On the final pin the observer checked restoration after a passing case, a deliberate interruption inside the denied-read case, and an unexpected request caught in teardown. It saw the prior six keys and an unrelated key intact, the original fetch and Storage methods, no residual DOM and one query-client clear in each probe. The two intentionally failing probes retain their nonzero exits.

For the 17 replaced Czech assertions a separate probe mounted the real fixture at each original filter state. It ran the exact baseline expression and the new heading check against the same DOM. Both first passed, then rejected one deliberate perturbation, then passed after restoration. The 13 positive cases hid the named heading from the accessibility tree. The four negative cases inserted the forbidden heading.

All eight candidate cases also passed separately, each in a fresh Vitest process with a filter matching just its title.

## Fault checks and limits

On the final test commit, 22/22 single-source faults were detected on the first attempt by the expected assertions or accessible-role errors. No timeout, collection error or repeat counted as a first-pass detection. Removing the monitor, starting its query while the button said off, and inverting its accessible state each failed all eight cases. Earlier development trials are separate. In particular, the earlier planned-tools leak triggered its expected heading assertion alongside an unrelated timeout. That run received no credit.

The minimal control added only the provider around the original router. The same 7 faulty source versions ran under both test fixtures, using the same CPU settings and default sequence. The control detected 3 (`heading-aria`, `trim-absent`, `raw-segment`) and missed 3 (`monitor-absent`, `viewer-first`, `invent-link`). The control timed out for `linked-leak`, leaving that comparison inconclusive. A separate seed-442 comparison used the same altered source. Both clean suites passed. With Audit incorrectly included under linked tools, the original checks still passed and the candidate rejected the extra heading. The first comparison remains inconclusive.

Only disposable source copies received faults. Each fault run used a fresh Vitest process, the same lockfile and one anchored production edit. Source hashes were checked before changing the file and after restoration. [faults.json](faults.json) records file, line, description, source digests, expected cases, observed assertion failures and matching run IDs. The two disposable trees and the local checkout each matched all 884 candidate source files again after the probes.

To reproduce the control, use a disposable copy of the candidate frontend. Extract the original test at the `control.base` commit recorded in [verification.json](verification.json), prepend `control.prefix`, then apply each pair from `control.substitutions` exactly once. Check its UTF-8 SHA-256 against `control.sha256` before running the first focused command. Each fault comparison lists the original test commit and the executed test digest. Verify the production input and altered hashes separately, and restore pristine sources before the next comparison.

The evidence covers jsdom component behavior through normal completion, setup failure and test failure. A killed process, dynamic test skip or storage refusing restoration is outside that scope. It does not establish later timer behavior, persisted monitor opt-in, network transport, a real browser, engine persistence or a release gate. The tests belong to the shared UI layer and do not demonstrate a Gen II migration. Process wall times include local contention. No runner-minute reduction or CI speedup is claimed. No production files, dependencies, selectors or test policy changed.
