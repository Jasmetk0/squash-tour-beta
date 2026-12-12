# Internal pre-alpha acceptance evidence

This executable register follows Master v90 §§31.3, 31.28, 31.37 and 31.41.
Its first tooling slice starts from `b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
It changes no sporting policy, production service, package source, existing
desktop/measurement tool or normal Fast CI.

## Run the first layer

Use a clean checkout at the exact candidate commit. Install the existing
reviewed Windows dependencies as in `.github/workflows/windows-preview.yml`.
The same Windows wheel lock, Node 22 and Chromium apply. The wrapper installs
frontend dependencies, builds the UI and portable EXE, runs the unchanged
desktop acceptance, then runs the separate production HTTP/SQLite match chain.

~~~powershell
python -m tools.run_internal_acceptance --expected-sha FULL_40_CHARACTER_CHECKOUT_SHA --layer bootstrap --output C:\SquashAcceptance\attempt-001 --environment-note "Exact machine, SSD and power configuration"
~~~

The output directory must be new and outside the checkout. Repeat into a new
directory. Each attempt uses disposable SQLite data and records generated
Run/Branch/Saved identities. Exact synthetic input bytes have their own SHA-256;
generated IDs are not mistaken for stable fixture IDs.

`.github/workflows/internal-acceptance-bootstrap.yml` performs two complete
attempts on one checked-out head and one hosted Windows machine. It supports
manual dispatch. Its narrow PR trigger validates changes to these tooling files,
including Draft PRs. It does not schedule full regression or endurance on ordinary
PRs. The checkout uses the exact PR head, not GitHub's synthetic merge SHA.

~~~text
python -m tools.run_internal_acceptance --expected-sha SHA --layer inventory --output NEW_DIRECTORY
python -m tools.run_internal_acceptance --expected-sha SHA --layer http --output NEW_DIRECTORY
~~~

Inventory mode executes no product test. HTTP mode can run on a supported
development host and proves only the six production HTTP/SQLite stages.
It does not satisfy the Windows build or Chromium rows.

## What bootstrap proves

| Matrix row | Execution and retained evidence |
| --- | --- |
| `build_frontend` | Existing TypeScript/Vite build; frontend file manifest and package-lock hash. |
| `build_windows` | Existing PyInstaller builder; exact source SHA, reviewed dependency lock, dependency manifest and complete portable file manifest. |
| `desktop_restart` | Unchanged frozen EXE and Chromium: empty Run, initial Save, graceful launcher shutdown/restart, unchanged Saved detail, offline backup and launcher safety checks. |
| `empty_run` | New production source API process; Working Run with one parentless initial Saved revision and empty content. |
| `manual_players` | HTTP adds exact existing P-A/P-B fixtures with reviewed workspace fingerprints; no implicit Save. |
| `standalone_match` | Actual MatchEngine, seed 777, stored authoritative rallies, unchanged initial history and zero Calendar/Tournament authority. |
| `explicit_save` | Real Save preview/command, new authoritative Saved HEAD and correct Viewer context. |
| `process_restart` | First source backend terminates; a second fresh process reopens the same isolated database. |
| `historical_integrity` | Exact history, both Saved details, match, replay and Viewer equality after restart; non-mutating reads and SQLite integrity check. |

The manual match runs against the production **source HTTP process**, separately
from the frozen desktop check. This layer does not claim that Chromium authored
the pair or that the frozen EXE played its match. `manual_pair_browser` remains
a required open row. Positive persistence equality does not replace the separate
fail-closed history/corruption suite.

Inputs use the established original `2000/2001` Week-1 standalone bootstrap.
They are not ATP/W52, native population generation or reference FAX season
evidence. The adapter sends ordinary HTTP commands; its direct SQLite checks
are read-only and do not repair or alter product data.

## Files and status semantics

`tools/release_acceptance_matrix.json` is the requirement/command catalog.
`matrix.json` is one attempt's machine-readable result; `summary.md` is its view.
Each row retains candidate/tested SHA, configuration/digest, input requirements
and actual identity when materialized, command IDs, result and evidence hashes.
Each command records argv, working directory, controlled environment, timeout,
return code, timestamps, elapsed time and captured stdout/stderr.

The whole catalog stays visible, including unselected requirements. A planned
candidate SHA is not a claim that an unexecuted row was tested. Old PR evidence
is separate and never imported as a current candidate pass.

- **passed**: execution succeeded and the defined fresh evidence validated.
- **failed**: execution, source integrity or evidence validation failed.
- **blocked**: a prerequisite, input, platform or adapter is unavailable.
- **pending**: the requirement has not executed in this attempt.
- **running**: intermediate state; unfinished work cannot become a pass.
- **skipped** is a non-pass; no skipped test is imported as acceptance.

Exit 0 means the **selected layer** succeeded. The separate `gate.evidence_status`
stays incomplete while any required row is nonpassing. `release_approved` is
always false, even if a future complete evidence set exists. Owner approval and
external-release clearance remain separate. There is no publishing or merge action.

Each attempt rejects reused output directories, foreign/dirty SHAs and escaped
or linked evidence paths. Child exit status is authoritative. Missing reports,
missing stages or changed input/artifact bytes fail validation. Source identity
is checked again after execution. Child processes use
`GITHUB_EVENT_NAME=internal_release_acceptance`, preserving the existing explicit
acceptance convention without changing Fast CI's PR selector.

## Remaining release layers

Command templates outside bootstrap are plans in this first version. There is
no generic arbitrary-command or prior-result promotion path. The catalog records
an explicit gap where no truthful complete adapter currently exists.

| Layer | Required follow-through |
| --- | --- |
| W30 | Actual 30 weeks with sporting work, Save/restart and S2W1; existing W6/W7 short fixtures do not satisfy W30. |
| ATP W52 | Import reviewed compatible packages through Admin; two actual seasons; all eight exact Slam entry/Q/main/match/points/history proofs; Save, shutdown and reopen after S1; S3W1. |
| FAX W61 | Editable versioned reference copy, actual full season and transition. Sparse fixture results remain scoped. |
| W80/calendar | Existing W80 worker/browser commands, Run-wide horizon extension and exact §31.37 boundary/age/expiry/legacy/import contracts. Remaining calendar mapping is explicitly blocked. |
| Full regression | Backend `not long_season` **plus** three W52/W61/W80 long-season jobs; full frontend tests/build and applicable production browser gates. |
| History/exports | Scope/hash/lineage rejection, full/custom/compact export selection and dependencies, independent full-archive recovery. |
| FAX endurance | Supplied functional reference input; 25 × 61 weeks through S25 closure (2000/01–2024/25), actual reference World Tour Editions, ≥1,000 initial non-retired players, lifecycle/generations, Save/load, time, process peak memory and storage growth. |
| Windows reference | Four physical cores, 8 GB RAM, SSD; exact hardware/dependency identity; repeated comparable early/later workloads; week/Save/cold-open time, process peak RAM and DB/WAL growth. |

A test that correctly detects a FAX readiness blocker is not a ready FAX input.
The Signed season audit reads already played history and never simulates it.
At the audited base its 80-Edition threshold cannot establish the exact reference
World Tour identities. #2053 adds reviewed Edition-plan support separately;
classification and cohort evidence still remain independent.

The profiler's `tracemalloc` heap is not process peak RAM. Hosted Windows metadata
does not establish the reference hardware. Bootstrap records observed environment,
leaves physical-core/storage uncertainty explicit and leaves reference measurement
pending. Performance thresholds are not invented by this tooling.

## Existing work that is not a release pass

| Work | Recorded meaning |
| --- | --- |
| #1942 | Separate cross-platform giant diagnostic with its own pins, workload and memory scopes. |
| #2053 | Scoped exact played-Edition validator on its own unmerged head; no simulation or cohort/category certificate. |
| #2055 | Active archive owner; old and final-head evidence stay separate. This PR changes no archive implementation. |
| #2064 | Synthetic ATP continuation stopped at cold Inspect after W01 1991 Save/hash checks. The 120-second failure remains; no completed second season or eight-Slam result is claimed. |

## Continuing

Record the last candidate SHA, selected-layer result, complete matrix state and
nearest missing proof. Recheck current buuk and active owners before choosing
the next isolated slice. After bootstrap, the nearest missing user-flow proof
is the manual-pair Chromium path; W30 is the next small temporal integration.
Production failures go to their owners with exact SHA, fixture, command and
logs. This track owns tooling and its tests.

The full Master still defines product completeness. This initial catalog is an
engineering map, not a declaration that all product requirements are implemented.
The independent external gate is
[PRODUCT_RELEASE_COMPLIANCE_GATE.md](PRODUCT_RELEASE_COMPLIANCE_GATE.md).
