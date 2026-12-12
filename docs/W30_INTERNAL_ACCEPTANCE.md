# W30 internal acceptance evidence

This slice continues the last verified acceptance head
e599a29b6eefae7521d845b8a8607fd99f2e4746 (#2087), which includes
buuk 8d86164a658bda191a5a1391fe7c390316a2f3cc.
The candidate also integrates buuk cdf0f832e8b98accaf49d9bae0df9054045fac52, the merge
of #2053's exact played-Edition auditor. The FAX audit command now requires the
reviewed Edition plan; its execution remains pending.
The previous artifact proves 9 passed / 16 pending / 6 blocked at that head.
It does not prove execution of this new layer.

Master v90 §§31.3, 31.37 and 31.41 require a small valid thirty-week run,
actual sporting work, Save/restart and continuation into Season 2.
This adapter addresses that bounded requirement. It changes no production code,
sporting policy, shared source package, existing partial runtime tool, ordinary
Fast CI, archive implementation or external release approval.

## Run

Use the exact clean candidate checkout and the existing reviewed Windows
dependencies from windows-preview.yml; Python 3.12 x64 and Node 22 are the
workflow configuration. Every output directory must be new and outside the
checkout.

~~~powershell
python -m tools.run_w30_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --output C:\SquashAcceptance\w30-attempt-001 --environment-note "Actual CPU, RAM, SSD and power configuration"
~~~

Repeat with a new output directory. The dedicated
.github/workflows/w30-internal-acceptance.yml performs two sequential independent
compositions at one exact head. It also supports manual dispatch. The narrow PR
trigger runs for Draft changes to this tooling; it does not add W30 to Fast CI.

For focused diagnosis, execute only the HTTP/SQLite driver:

~~~powershell
python -m tools.release_w30 --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --output C:\SquashAcceptance\w30-http-only-001
~~~

That command produces W30 evidence only. It cannot certify a frontend build,
portable desktop, browser journey, another calendar or a complete release gate.

## Fixture and actual runtime sequence

The fixture uses four generated adult players aged 30–35 and an independently
copied read-only FAX World source, with deterministic seeds and explicit W30
calendar metadata. Population adoption sends the same explicit Turn Pro v87
policy as the current Admin UI; the legacy first-application default is not used.
Lifecycle and membership outcomes remain actual engine evidence without reseeding.
Its versioned input bytes, copied source snapshot, effective configuration and
generated Run/Branch/Saved identities are recorded. The label is synthetic W30;
it is not a reference FAX cohort or an ATP package.

All sporting and clock changes use the real production HTTP/application/SQLite
path. No direct database edits, mocked MatchEngine, fabricated week list or
calendar jumps satisfy the adapter.

| Phase | Required observed work |
| --- | --- |
| First OS process | Create a W30 Run, copy and save the World, explicitly adopt the Run calendar, prepare four players, play the opening knockout in W1 and advance through the real sporting transition to W2. Initialize the Tour, traverse every subsequent week and play the late-season ranked Edition. Explicitly save W30 and stop the process. |
| Second OS process | Open the same absolute SQLite database, cold Inspect the saved W30 state, compare its materialized history and replay, perform the real Season Transition to S2W1, explicitly Save and stop the process. |
| Third OS process | Cold Inspect the stored S2W1 state, compare the closed-season archive, immutable historical Saved data and original match replay, then stop the process. |

The trace retains the actual HTTP request, response, process phase, scope and
elapsed time. Week positions come from observed state. The validator requires
all thirty boundaries, including the final explicit Season Transition; a
precomputed range does not establish traversal.

The runtime records actual match results, authoritative replay with rally events,
the ranked Edition and its published points. It retains the full authenticated reachable Saved history index and materialized
initial, opening-match, W30 and final S2W1 revisions. This is bounded historical
checkpoint comparison; the separate history/export rows remain open.
Mutable presentation flags
such as whether a revision is now the Branch head are not immutable payload.
Recorded process identities and successful stops bind both cold restarts to the
same database. Recreating an app or thread inside one OS process is insufficient.

The HTTP transport limit stays 120 seconds. The composition bounds the complete
W30 child at 2,400 seconds. A timeout is a failed attempt with retained evidence;
it is not an expected prerequisite rejection.

## Validation and matrix meaning

tools.release_w30_evidence.validate_w30_report validates the completed report
independently before the matrix may mark w30 passed. It checks the exact source
identity, input/configuration, artifact paths and hashes, scoped raw HTTP facts,
ordered week progression, real sporting work, explicit Saves, process boundaries
and historical integrity. Focused mutation tests exercise forged or incomplete
evidence. Those synthetic tests are authority tests, not runtime acceptance.

The composition first runs and validates W30. On success it executes the existing
Windows/frontend/bootstrap and browser diagnostic again at the same candidate
SHA. On W30 failure it stops before those expensive checks and preserves the
failed result. It never imports a prior candidate's PASS into the current matrix.

| Field or row | Meaning |
| --- | --- |
| w30: passed | Only the validated small W30 production HTTP/SQLite scenario completed. |
| manual_pair_browser: blocked | The existing diagnostic actually reproduced its bounded prerequisite blocker at this candidate. |
| diagnostic_status: completed | W30 passed, all nine original bootstrap checks passed and the independent browser observation was validated. |
| layer_status: blocked | The selected composition still contains the validated browser blocker. |
| process exit 0 | This defined collection completed; it does not certify every selected product flow. |
| gate.evidence_status: incomplete | Required release rows remain unproved. |
| gate.release_approved: false | Evidence never grants release approval; Radim retains the decision. |

With this executable adapter the unexecuted W30 catalog row becomes pending.
The standalone browser composition therefore reports 9 passed / 17 pending /
5 blocked when its existing checks pass at a new head. The complete successful
W30 composition reports 10 passed / 16 pending / 5 blocked.
These counts are consequences of actual new executions, not retrospective edits
to the previous artifact.

Every row retains the candidate and tested SHA, configuration/hash, input identity,
executed command IDs and hashed evidence. matrix.json, summary.md, child reports,
raw HTTP captures, process logs, disposable SQLite and focused-test JUnit are
uploaded even on failure. Two attempts use separate directories, databases
and generated identities. The workflow retains artifacts for 30 days.

## Scope still open

This layer does not close imported ATP W52 with eight actual Slams, a reference
FAX W61 season, 25 complete FAX seasons, W80, horizon extension, full regressions,
all calendar semantics, three export scopes or independent archive recovery.
It does not certify the Full Simulation task/worker or a manual-player browser
match.

The production owners remain separate: #1942 diagnostics; #2053 exact played
Edition audit; #2055 archives/recovery; #2064 ATP continuation stopped at cold
Inspect; #2081 Player Package authoring/application; #2084 FAX Finals fixture;
#2085 historical Entry evidence. Their branch-specific evidence is never copied
into this candidate's matrix.

Windows evidence records the tested machine. Hosted Windows is not the reference
machine merely because it exposes four logical processors. The separate reference
requirement remains four CPU cores, 8 GB RAM and SSD, with comparable
early/later workload, process peak RAM and storage growth. This small correctness
run does not supply that performance proof or invent release thresholds.

There are no new dependencies or external datasets in this tooling slice.
Internal acceptance remains independent of the product release compliance gate,
Work's clearance register and Radim's explicit release/merge decision.

## Continuation

Record the final workflow head, both matrix/input hashes, real commands and
artifacts in the PR evidence section after CI has finished. A failed runtime
attempt remains evidence of failure. Production failures must be handed to the
appropriate owner with the exact request, response, input, SHA and environment;
do not repair production code in this track or weaken validation to obtain PASS.
