# Standalone-match Run archive copy v1

Implementation base: `buuk b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
This extends the unmerged PR #2055 after verified head
`5d857bd29ee9e0290b32d7c874f4372194784298`.
Product authority: Master §24.2. The public operation remains the explicit
[copy preview and confirmation](RUN_ARCHIVE_COPY_CONFIRMATION_V1.md).

## Deliberately closed source contract

The new adapter is `standalone_match_archive_copy.v1`. Its source must be a
full Saved Run archive with one ordinary, unforked active Branch, the initial
Saved revision and one `authoritative_simulation` Save from the production
`manual_match()` path. Its single Saved audit must identify that history.
The match is a completed `match_engine_v11` result between two manually supplied
players in the original `2000/2001` Week-1 bootstrap.

The archive contains its InitialWorld, lifecycle, Health, sporting state, one
complete simulation slot, one event group and the original command receipt.
Exactly empty supported Entry/auxiliary projections may be retained.
Unknown fields, scalar coercions, missing dependencies, additional player
weeks, nonempty auxiliary authorities, other matches or engine versions,
checkpoints, materialized forks, partial sources and copies of copies fail
closed. They are never trimmed to fit this contract.

The metadata adapter remains `metadata_only_archive_copy.v1`; its deterministic
candidate bytes and old origin reconstruction are unchanged. Adapter dispatch
is explicit. The new source validator is not a fallback for a failed metadata
conversion, nor does the metadata converter accept sporting content.

## Actual ownership and remapping

| Recorded object | Copy treatment |
| --- | --- |
| Run / Branch | New identities allocated by the existing identity plan |
| Saved revisions, audits, historical Draft references | New identities; original order, timestamps, narrative and declared parent links retained |
| Current Run name | Unique reviewed name recorded in one new copy-boundary Saved revision |
| Player / event / match / slot / group / command local IDs | Retained within the newly allocated Run/Branch scope |
| InitialWorld / lifecycle / Health / sporting | Owners and owner-dependent world/state fingerprints remapped |
| InitialWorld generation, bootstrap and adoption claims | Preserved as historical source evidence; no new authoring workspace is invented |
| Slot plan / opening checkpoint / projections | Declared owners and dependent authority hashes recomputed |
| Inner MatchInputSnapshot and snapshot hash | Preserved exactly in canonical representation |
| MatchResult and rally, timeline, stamina logs | Preserved exactly; the MatchEngine is not rerun |
| Outer authoritative input/result, group command, effects and terminal checkpoint | Only declared owner/hash dependencies change; sporting values and policies remain exact |
| Original simulation command receipt | Retained inside a derived historical, non-retryable receipt |
| Simulation component and Saved hashes | Recomputed from the actual mapped contents |

The source contains two Saved revisions. The derived full archive contains
those two mapped revisions plus the explicit copy-boundary revision on the
Viewer Branch. The boundary carries the mapped actual match content; it does
not substitute an empty historical root.

Typed domain readers verify the complete original record shape before mapping.
Two known text fields containing the InitialWorld fingerprint are checked
against their production formats and rebuilt explicitly. There is no global
string replacement and no dependence on the source database.

## Historical simulation receipt

The wrapper schema is
`authoritative_simulation_archive_copy_receipt.v1`, with status
`historical_archive_copy`, the new adapter version and `retryable=false`.
It preserves the exact original `source_result_json`, source Run/Branch and
source request fingerprint, and carries the checked mapped target result.

The target command row's `request_fingerprint` is a digest of this
domain-separated evidence wrapper. It is not a fabricated live authoring
request hash. The original workspace is no longer available, so the copied
historical command cannot be replayed as a new simulation request.
Standalone and authoritative simulation retry paths reject that command.

The complete canonical source snapshot is sealed in the copy origin manifest.
Reconstructing the declared adapter must reproduce every copied record,
including its audit and historical receipt. A self-consistent receipt with a
rehashed but altered source-request claim does not pass the full origin proof.
This demonstrates self-contained integrity and faithful derivation, not an
external signature of the original author or an independently recoverable
authoring workspace.

## Preview, installation and live reads

The server derives `copy_adapter` from the validated source and includes it in
the copy-preview fingerprint. CS/EN Admin review displays its exact scope.
The existing preview schema and receipt fields remain compatible; a missing
adapter is accepted by the client only as legacy metadata. Unknown adapter
values are rejected. Standalone confirmation uses its own operation identity,
`standalone_archive_copy.v1`, while metadata retains its previous identity.

Both original and candidate still pass the production isolated SQLite
installer before target writes. Confirmation repeats the namespace check under
the writer transaction. All player and match rows, Saved history, activation,
audits and operation receipt commit together. Exact retries read the durable
receipt, including after a fresh server process.

Actual standalone inspection and replay list/detail/context readers validate
the sealed copied Saved group and compare the physical slot, group and command
rows with their mapped immutable baseline in the same SQLite read snapshot.
No successful proof is cached. Removing the entire baseline triple is also a
conflict. Later mutable player state and new local simulation identities are
outside this comparison; the guard does not freeze all future Run activity.

The existing Saved origin verifier remains in place for history reads.
Discovery requires a surviving Saved copy marker; this is not a promise to
detect an adversarial rewrite which erases every provenance marker, audit and
receipt. Original archives and already-created metadata copies retain their
existing validation paths.

## Verification contracts

The positive API scenario uses actual HTTP, SQLite and MatchEngine records in
both Saved v1 and materialized Saved v2. It deletes the source DB before copying,
keeps the original Run in the target to prove collision handling, checks preview
read-only behavior and explicit consent, and compares the engine input/result
and replay logs. It retries confirmation, restarts in a new process, exports the
copy, cold-imports it into a third database and restarts again.

Negative tests cover rehashed source/content/owner/effect corruption, unknown
nested references, coercion, forged historical receipt claims, changed copied
timestamps/audits, warm reads after live corruption or complete evidence
deletion, and refusal to retry the original simulation. A failure injected
after actual slot/group/command installation must leave the entire target dump
unchanged; the same confirmation must subsequently succeed once.

The existing Chromium full-Run acceptance adds a standalone-copy phase using
its already-created real match. It retains the full/custom cold-import and
metadata-copy scenarios. It verifies both languages, actual copy HTTP,
unchanged source/current original Run, backend restart and opening the copy.

Focused commands from the repository root:

~~~bash
PYTHONPATH=src GITHUB_EVENT_NAME=archive_copy_acceptance python -m pytest -q tests/application/test_run_archive_standalone_copy_proof.py tests/api/test_run_archive_standalone_copy_api.py tests/api/test_run_archive_standalone_copy_integrity.py tests/domain/test_run_archive_copy_receipt.py
npm --prefix web test -- src/api/runArchiveCopyImport.test.ts src/pages/SavedRunArchiveCopyImport.test.tsx
PYTHONPATH=src BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 python web/acceptance/saved_branch_archive_import_browser.py --root work/standalone-copy-acceptance
~~~

These are test contracts, not claimed executions. Passed evidence belongs to
the checks and handoff for the exact final commit.

A separate [v2 history adapter](RUN_ARCHIVE_STANDALONE_COPY_V2.md) supports
ordinary shared empty ancestry and Viewer Saves without changing this v1
contract or its reconstructed candidate bytes. Broader sporting histories,
native calendars, copied-source archives and existing Branch Restore of copied
Saved schemas remain separate work.
Replacing an existing Run still requires its own independently recoverable
complete target backup and archive/target-state-bound confirmation.
