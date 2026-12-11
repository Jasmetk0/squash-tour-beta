# Confirmed supported Run archive copies v1

Implementation base: `buuk b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
Product authority: Master §24.2. The combined PR retains the read-only collision
comparison from PR #2051 and the independently verifiable metadata candidate
from PR #2055. Exact runtime evidence is recorded against the final PR head.

## User-visible operation

After validating an uploaded archive, Admin offers **Import as copy** /
**Importovat jako kopii** independently of whether original-identity restore
is blocked. Preview is a separate explicit action. Choosing a file, changing
language or editing the proposed name never writes to the target database.

The server proposes the first available exact name `Name (copy)`,
`Name (copy 2)`, and so on. It reserves room for the suffix within the existing
256-character Run name limit. The user can edit the name and review again.
Case sensitivity follows the existing stored-name contract. Confirmation never
silently changes the reviewed name if a concurrent operation has occupied it.

The preview shows the new Run identity, chosen name, supported history scope,
new copy boundary and target conflicts. Explicit consent, operator name and
reason are required. Edits invalidate the reviewed authority and consent.
The original-identity restore and copy forms cannot submit concurrently.

An uncertain confirmation result freezes its exact file, command, review and
audit inputs. Retrying asks for that same operation's durable receipt. It does
not choose another command, time, name or copy identity. The success link opens
the new Run.

The metadata adapter supports full archives of initial Run metadata, ordinary
shared Branch ancestry and Viewer-selection Saved history, including the five
exact empty Entry projections emitted by real Saves. A separately versioned
standalone adapter supports one saved manual match between two players on one
unforked Branch, with its initial and match Save. Its exact source/engine limits
and ownership map are documented in
[RUN_ARCHIVE_STANDALONE_COPY_V1.md](RUN_ARCHIVE_STANDALONE_COPY_V1.md).
The v2 standalone adapter additionally preserves ordinary shared empty ancestry
and subsequent Viewer-selection Saves around that one match; see
[RUN_ARCHIVE_STANDALONE_COPY_V2.md](RUN_ARCHIVE_STANDALONE_COPY_V2.md).
Other sporting/native records, restore checkpoints, unknown reference-bearing
data, materialized fork roots, partial source archives and copy-of-copy remain
explicit errors. No data is discarded to make a copy appear successful. The
ordinary supported cold-import path is preserved.

## HTTP contract

Both endpoints receive the **original uploaded bytes** as the request body and
use the existing bounded archive reader and background thread-pool execution.

`POST /admin/run-archives/import/copy/preview` accepts:

| Query field | Meaning |
| --- | --- |
| `command_id` | Required stable identifier chosen before preview |
| `target_display_name` | Optional normalized user name; omission requests the first free proposal |
| `created_at` | Optional stable creation timestamp; the first preview supplies a UTC value when omitted |

The response schema is `run_archive_metadata_copy_preview.v1`. Its top-level
command, target name and creation time accompany source digest/size/identity,
the identity plan, candidate digest/size/identities and counts, target conflicts,
`can_copy` and `preview_fingerprint`. The server-derived `copy_adapter` names the
validated versioned transform and participates in the preview fingerprint.
The client accepts an omitted adapter only as legacy metadata.

`POST /admin/run-archives/import/copy/confirm` returns HTTP 201 only after the
copy and receipt have committed. It requires the reviewed command, name, time,
`expected_source_archive_digest`, `expected_candidate_archive_digest`,
`expected_plan_fingerprint`, `expected_preview_fingerprint`, explicit consent,
operator label and audit reason.

The response schema is `run_archive_metadata_copy_receipt.v1`. It identifies
the original archive/Run, plan, exact candidate, canonical source witness and
origin manifest, chosen name, new Run/Branch/HEAD/Viewer identities, boundary
revision/audit and all copied Branch/revision IDs. The client verifies these
bindings before presenting success.

## Validation, race and retry boundaries

The upload is parsed and its closed adapter eligibility checked before a
target-name query. The original source and derived candidate both pass the
production isolated SQLite installer. Neither preview nor candidate generation
uses the current original Run as the source of copied history.

The copy request fingerprint has its own versioned operation identity and
binds the source, plan, candidate, creation time, target name, reviewed state
and audit inputs. It cannot be confused with the older cold-import request.
The shared receipt table enforces global command-ID uniqueness across modes;
no schema migration or extra receipt table is needed.

An existing exact receipt is verified before the newly installed copy can be
mistaken for an identity collision. Every expected receipt field and stored
audit binding is checked. A changed request under the same command or a corrupt
stored receipt fails closed. Later ordinary Saves on a successful copy do not
rewrite that receipt or cause a retry to make another copy.

Before installation, `BEGIN IMMEDIATE` obtains the target writer transaction.
The service checks the receipt again and repeats the complete copy namespace
review there. The scan includes all mapped historical Draft references, the
new boundary revision/audit and the installer's clean Draft identities.
A new name/identity reservation invalidates the old preview. A newer Saved
history in the original Run is independent of that namespace and remains intact.

Installation, Run/Branch activation, Saved rows, drafts, allocator state,
audits and receipt are one transaction. Failure after activation or during the
final receipt insertion rolls everything back. The source file and original
Run are never modified. The existing per-operation storage checks still apply.

The proof format and supported transform are documented in
[RUN_ARCHIVE_METADATA_COPY_V1.md](RUN_ARCHIVE_METADATA_COPY_V1.md). The internal
identity-planning/preparation descriptors remain explicitly non-confirming;
only this new command boundary grants a copy operation.

## Verification scope

The real HTTP/SQLite tests cover:

- v1 and materialized Saved v2 sources with three Branches and shared ancestry;
- source DB removal, no target writes during preview, editable unique names
  and the maximum stored name length;
- missing consent and changed archive/name/time/plan/candidate/review inputs;
- original Run advancement after preview, followed by preservation of its newer
  history when an older uploaded archive is copied;
- exact retry after ordinary Save and a fresh backend-process restart;
- name-only collisions without foreign Run/Branch history disclosure;
- four real concurrent namespace reservations between preflight and writer lock;
- interruption after actual activation and during final receipt insertion;
- corrupt receipts and command reuse across cold/copy modes;
- valid unsupported source rejection while preserving ordinary cold import.

Frontend contract/component tests cover the strict response bindings, CS/EN
controls, stale asynchronous replies, edits, mutual operation locks, explicit
consent and the exact uncertain-command retry. Those mocks are UI contract
evidence; they do not substitute for the real browser scenario.

The existing archive acceptance retains its full/custom cold-restore and
collision checks. Its full-Run case also drives the new copy form in Chromium,
changes the unique proposed name, confirms in Czech, loses a successful server
reply, retries unchanged, restarts the backend and opens the copied Run.
Original history, source bytes and all copied histories are checked against
actual persisted data.

Focused commands, from the repository root:

~~~bash
PYTHONPATH=src GITHUB_EVENT_NAME=archive_copy_acceptance python -m pytest -q tests/api/test_run_archive_copy_api.py tests/api/test_run_archive_copy_atomicity.py
npm --prefix web test -- src/api/runBranchArchiveImportPreview.test.ts src/api/runArchiveCopyImport.test.ts src/pages/SavedBranchArchiveImportPage.test.tsx src/pages/SavedRunArchiveCopyImport.test.tsx
PYTHONPATH=src BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 python web/acceptance/saved_branch_archive_import_browser.py --root work/archive-copy-acceptance
~~~

Test names and workflow definitions describe intended checks. Only recorded
completed final-head executions constitute passed evidence. This remains a
Draft implementation until all applicable acceptance gates are satisfied.

## Next implementation boundaries

The standalone v1 and v2 adapters cover their explicit one-match source and
shared-history contracts above. Broader sporting/native histories and their complete reference maps
remain to be implemented before additional Run copies are enabled.
Confirmed replacement of an existing Run still requires its own independently
recoverable complete backup, archive/target-state-bound review, crash recovery
and restore-from-backup tests on isolated databases. No overwrite endpoint is
enabled by the copy operation.
