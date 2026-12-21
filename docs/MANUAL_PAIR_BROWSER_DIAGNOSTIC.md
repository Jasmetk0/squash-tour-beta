# Manual-pair browser diagnostic

This is the next evidence slice after the pinned Windows bootstrap in #2078.
It owns tooling and its tests. It changes no production service, player policy,
shared input, existing partial acceptance tool or ordinary Fast CI.

The starting integration base is `buuk 3757ea4f20561f2f09daec4d4172f3167d7e3bae`;
the verified parent tooling is `286f2aa9e353f84a1fa541a8447f08a3966c625d`.
The candidate also integrates `buuk 8d86164a658bda191a5a1391fe7c390316a2f3cc`
(#2068's fork-player inventory); this does not change the inspected manual authoring route.
The original nine passes belong to that parent. Every new attempt executes them
again at its own exact candidate SHA before attaching a browser observation.

## Requirement and boundary

Master v90 PAQ-003 / §§31.3 and 31.41 require an actual Admin journey:
empty Run, two manually supplied players, one real standalone match without a
competition calendar, explicit Save and faithful recovery/history. A particular
legacy endpoint is not required by the product decision.

The diagnostic investigates the current global manual-player editor followed by
Run Players/Simulation and its Exhibition panel. The inspected parent connects
manual authoring to the global initial pool, while the native Exhibition service
requires a fully Saved v2 population. A static missing connection is not a
runtime failure. This tool records the real UI actions and actual response.

The Run Players page must visibly report
`Create and Import: not yet connected to canonical Working Draft` for the same
Run after the manual pair was authored. Its screenshot and DOM are direct
connection evidence. The following Exhibition observation is:
`calendar_match_state_conflict`, HTTP 409, with
`Calendar match requires a fully Saved v2 initial population` visibly displayed
after the exact manual pair was created. It must retain the unchanged empty Run's
initial Saved revision and history. A network failure, wrong identity, different
error, missing capture or unexpected supported route fails the diagnostic.

The empty Run shell also performs automatic reads before sporting state exists.
Their rejected responses remain explicit evidence, including the complete bodies:

| Read | Recorded prerequisite |
| --- | --- |
| Native standalone/opening knockout | Fully Saved v2 initial population is absent (HTTP 409). |
| Position, week schedule/preflight, tournament lock and FAX entry-policy gate | Authoritative sporting week is absent (HTTP 409, exact route-specific body). |
| Viewer current ranking | The Viewer Saved Revision has no ranking component (HTTP 409). |
| Initial world | No InitialWorld data exists for the selected Run/Branch (HTTP 404). |

The shared classifier binds each reviewed rejection to its exact Run/Branch path,
GET method, status and complete response body. The console entry must match an
actual captured response. Unknown paths, another identity, different bodies,
failed writes and server errors still fail collection. The report retains the
observed prerequisite reads; these responses are neither repaired by the tool nor
counted as successful product operations. The decisive manual-pair blocker and
unchanged Saved evidence are required separately.

The stock frontend also probes the opt-in managed Gen II Admin on its own Vite
origin. It is not the stock API: the existing managed client explicitly treats
HTTP 404 as unavailable. The exact browser GET of
`http://127.0.0.1:5173/admin/gen2/capabilities`, HTTP 404 with an empty body,
is retained separately as `observed_stock_gen2_capability_reads`. The associated
console message is recognized only when this raw response was captured. Other
origins, routes, methods, nonempty bodies and unexpected status codes still fail
validation. A navigation-cancelled exact GET (`net::ERR_ABORTED`) may be recorded,
but cannot substitute for a separately captured completed exact 404 response. This is diagnostic evidence, not Gen II or manual-pair
acceptance; the product blocker remains unchanged.

This observation describes the inspected route on its exact SHA. It does not
prove that every future or unmerged alternative is unavailable. The Player
Package implementation in #2081 is the adjacent production owner for authored
players applied independently to Runs. Its new path needs its own complete
composed UI evidence after integration; no old result is promoted.

## Run

Use a clean checkout at the exact candidate SHA and the existing reviewed Windows
dependencies from `.github/workflows/windows-preview.yml`. Node 22 and the existing
Chromium dependency are retained.

~~~powershell
python -m tools.run_manual_pair_diagnostic --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --output C:\SquashAcceptance\manual-pair-001 --environment-note "Actual machine, disk and power configuration"
~~~

The output directory must be new and outside the checkout. The command first
calls the unchanged frontend, Windows build, frozen desktop and source HTTP
bootstrap methods. It then invokes:

~~~text
python -m tools.release_manual_pair_browser --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --output NEW_OUTSIDE_CHECKOUT_DIRECTORY
~~~

The standalone browser command expects the existing web dependencies and
Playwright Chromium to be installed. It owns disposable production API and Vite
processes, using the existing isolated smoke-app factory. Mutable global-player
configuration, registries and SQLite stay inside its runtime directory.
Shared tracked inputs must remain clean; restoring them after mutation is not
an acceptable substitute for isolation.

`.github/workflows/manual-pair-browser-diagnostic.yml` runs the composition twice
on one checked-out candidate and hosted Windows machine, with separate roots.
It supports manual dispatch and a narrow trigger for its own tooling changes.
The parent bootstrap workflow remains unchanged.

## Three distinct results

| Result | Meaning |
| --- | --- |
| `diagnostic_status: completed` and exit 0 | All nine fresh bootstrap checks passed and the exact bounded browser observation was captured and validated. |
| `manual_pair_browser.status: blocked` / `layer_status: blocked` | This attempt has not completed the required manual-pair browser journey. |
| `gate.evidence_status: incomplete` / `release_approved: false` | The whole required release matrix is incomplete and no release decision is granted. |

The browser report has its own `probe_status` and `acceptance_status`.
A valid v1 report is specifically `completed + blocked`. V1 cannot emit an
acceptance PASS. It leaves match, explicit Save, process restart and subsequent
historical integrity **pending within this browser journey**. The separate
bootstrap's source HTTP and frozen-desktop passes retain their original scope.

Unexpected execution, evidence or source errors return a nonzero diagnostic exit.
A catalog default blocker without an observed and validated report is insufficient.
A dirty or changed source invalidates both prior passes and the captured blocker.

With all expected observations validated, the full matrix remains
**9 passed / 16 pending / 6 blocked**. This count is not a pre-alpha completion
percentage. The progress is the new reproducible evidence attached to an
otherwise open row.

## Evidence

Each complete attempt retains:

- Exact SHA and source checks before and after execution.
- Stable synthetic input bytes and SHA-256, actual Run/Branch/initial Saved/player
  identities, configuration and configuration digest.
- Parent bootstrap evidence, including real Save/process restart/history checks.
- Real browser request/response capture, exact UI mutation payloads and statuses.
- DOM and screenshots of the empty Run, manual player form, Run Players connection
  message and attempted Exhibition path.
- Actual global-player registry, SQLite and required persistence sidecars.
- Initial Saved detail and history before/after the attempt, plus the native
  inspection response that explains the displayed blocker.
- Process commands, environment overrides, startup/shutdown records and logs.
- The complete `matrix.json`, readable `summary.md` and raw browser `result.json`,
  with artifact hashes and direct command references.

The evidence validator binds the raw browser responses, persisted players,
visible blocker and unchanged Saved history to the reported identities.
It rejects missing, stale, escaping, linked, altered or contradictory evidence.
It never uses a hidden API mutation to replace an intended UI action.

The hosted machine is recorded as observed. Four physical cores, 8 GB RAM and SSD
must be demonstrated separately for reference acceptance. The bootstrap and
diagnostic do not provide process peak-RAM or early/late long-history measurements.

## Owner handoff and continuation

After a real observation exists, hand the production owner the exact candidate,
input, command, Run/player identities, screenshot/HTTP evidence and unchanged
Saved proof. Identify the inspected route and distinguish it from #2081's
unmerged alternatives. Do not prescribe sporting policy or patch production
code in this track.

For the next positive adapter, the same browser must author/select the intended
pair, complete an actual match, explicitly Save, stop the application process,
start a fresh process against the saved database, and verify exact historical
identities and replay. A page reload or new app instance in the same process does
not close the process-restart step.

The nearest independent temporal slice remains W30. Actual package-backed ATP,
reference FAX/25-season closure, full regression, three export scopes, independent
recovery and reference-PC measurements remain separate requirements. #2075/#2080's
prepared FAX copy and reviewed pre-start schedule do not yet establish a playable
reference input or a completed season.

Results belong in the PR and exact workflow artifacts after the candidate runs.
This document does not assert an unexecuted pass, merge or release approval.
