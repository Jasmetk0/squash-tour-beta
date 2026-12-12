# Confirmed metadata Run replacement and selective return

Integration base: `buuk e3bddaf57ad44ecbe6836d25d87809dd7f4e63f9`.
The later calendar/history acceptance tooling from #2099/#2104 is preserved unchanged.
The implementation was verified on archive head
`a0a20534ad274cb213b19eb31d0910f9631de1e7` over `buuk 0c9ef125`.
Integrated head `e7e0560f8954f83bca9d9eb235f84a2fd0e2a49f` also passed
Fast CI (80 preflight, 360 critical backend and 327 frontend cases), archive and
cross-Run Chromium acceptance, CodeQL and CodeScene. API head
`b17c4087b535f9454799883bd2b1a1c0c5cd4a6a` subsequently passed 449 critical
backend, 80 preflight and 327 frontend cases and the same browser/code gates.
The CS/EN UI head `80fc3e637384719baa6bd603a5dbb9729cd235ce` then passed
449 critical backend, 80 preflight and 443 frontend cases, both archive Chromium
jobs, Cross-Run Chromium, CodeQL and CodeScene. Sonar reported advisory
Reliability D. New candidate evidence belongs to its own exact head.
Product authority: Master §24.2. The manual-pair diagnostic from #2087 and
W30 tooling from #2093 are integrated unchanged; this feature does not
implement their player or sporting flows.

## Implemented boundary

The internal `RunRestoreCommandService` adds a confirmed writer and a separate
confirmed selective return for ordinary metadata-only Runs. It consumes the
[existing portable preparation](RUN_ARCHIVE_RESTORE_PREPARATION_V1.md).
The preparation remains read-only and its own `can_replace=false` and
`selective_run_rollback=false` flags never become authorization.

The [server-owned Admin HTTP API](RUN_ARCHIVE_RESTORE_ADMIN_API_V1.md) now
exposes explicit preparation, pinned review, confirmation, return-preview and
return. The [CS/EN Admin controls](RUN_ARCHIVE_RESTORE_ADMIN_UI_V1.md) retain
pending requests across reload and consume these endpoints. Existing archive
comparison, independent copy and non-colliding import remain available. Sporting, native, Task, legacy,
checkpoint and unrecognized state are outside this replacement profile.
The production profile is `metadata_existing_run_restore.v1`. Its validator,
writer and review bytes remain unchanged. The separate
[same-original-match adapter](RUN_ARCHIVE_STANDALONE_RESTORE_V1.md) adds a closed
scope for identical original standalone runtime; it does not broaden this
metadata profile.

Both incoming archive and current target must pass the closed metadata adapter:
an ordinary custom-local Run, empty initial Saved content, ordinary Branches
sharing an empty ancestor, and supported Viewer-selection Saved history.
Saved/audit lineage is validated by the existing production readers. An intact
SQLite file or a matching Run name is insufficient. Run IDs must match.

| State | Replacement | Selective return |
| --- | --- | --- |
| Run identity and recorded Saved storage format | Preserve the existing identity and format | Preserve the same identity and format |
| Run name, Branches, Saved history and audits | Install the exact supported archive state | Restore the reviewed physical target projection |
| Working Draft | Create clean Drafts at restored Branch HEADs | Restore the original raw Drafts, including dirty state |
| Follows and notification preferences | Preserve local target preferences, subject to valid Branch references | Restore the reviewed original preferences |
| Saved v2 immutable nodes | Retain existing nodes and add any required nodes | Retain the immutable union; never delete or disable guards |
| Run-local allocator | Keep at least the highest observed floor | Never reduce the floor |
| Historical import/copy commands | Preserve consumed commands and require their retained target references | Preserve those same commands |
| Other Runs | Preserve current state | Preserve changes made after backup and review |

A copy receipt naming A as `source_run_id` remains the copy's own provenance;
it does not make B a part of A's restore projection. Unsupported incoming
references remain blockers. This is selective recovery of A, not replacement of
the entire live database with an old whole-database image.

## Review and explicit consent

The service reopens the preparation using its externally held fingerprint,
rechecks exact source bytes and independently restores the sealed SQLite image
into private scratch storage. It performs the actual replacement and return
there before offering a live review. No target rows or target schema are written.

The closed review binds the profile, Run ID, preparation fingerprint, archive
digest, backup hash, original target fingerprint, expected replacement and
return fingerprints, and a frozen UTC `reviewed_at`. That timestamp determines
the restored clean Draft's timestamp; repeat derivation cannot depend on the
current clock. A current target read also checks scope, identity/name conflicts
and active invocation leases. The caller must retain the original review pin.

~~~python
service = RunRestoreCommandService(repository)
review = service.preview(
    operation_directory,
    preparation_fingerprint=prepared.fingerprint,
)

restored = service.confirm(
    operation_directory,
    preparation_fingerprint=prepared.fingerprint,
    expected_preview_fingerprint=review["preview_fingerprint"],
    reviewed_at=review["reviewed_at"],
    command_id="a-new-replacement-command",
    explicit_confirmation=True,
    operator_label="Admin operator",
    audit_reason="Restore this explicitly reviewed archive",
)

returned = service.return_to_backup(
    operation_directory,
    preparation_fingerprint=prepared.fingerprint,
    expected_preview_fingerprint=review["preview_fingerprint"],
    replacement_command_id=restored["command_id"],
    expected_current_fingerprint=restored["after_fingerprint"],
    command_id="a-new-return-command",
    explicit_confirmation=True,
    operator_label="Admin operator",
    audit_reason="Return the reviewed target to its verified backup",
)
~~~

The explicit confirmation, nonempty audit identity/reason and all pins form the
immutable command request. A changed request cannot reuse a consumed command ID.
First confirmation rederives the exact review from the original backup. First
return verifies the parent replacement receipt and rederives that same review.

Under `BEGIN IMMEDIATE`, the live writer repeats ownership, supported-profile,
name/identity and target-fingerprint checks and checks current execution leases.
A lease acquired after preflight is therefore still a blocker. An old lease in
the backup is not interpreted as today's live lock.

A new return requires A to equal the confirmed replacement state. A later Save,
Draft or preference change requires a new preparation; it is not silently
discarded. Changes to B do not invalidate A's target fingerprint. The writer
still checks actual global dependencies, reservations and leases.

## Atomicity, durable receipts and spent identities

Replacement and return each have one target transaction. Scoped deletes,
explicit identity release, installation, post-install validation and the final
durable receipt all commit together. The live result must have the exact
fingerprint reproduced in the private verification database. Receipt insertion
is the last write and a pre-commit cancellation still rolls back the transaction.

The original Run row stays in place. The extension adds
`run_restore_identity_reservations` with six metadata namespaces and 24 SQLite
guards. The table, primary-key index and complete guard group are optional on
old databases, but partial or altered groups are rejected. Creation uses
individual transactional DDL statements, without an implicit commit.
An old preparation with no extension must still reopen to its original exact
inventory and fingerprint.

Before removal, existing identities are reserved. Only explicitly reviewed
same-owner incoming keys are temporarily released inside the transaction, after
DELETE guards have recorded them. The writer then seals the union of old and
new identities, including historical Draft references. Ordinary Run creation,
Save, cold import and copy cannot recycle those retired identifiers. Cold/copy
preview also reports applicable reservations without writes. Other Runs'
reservations and data remain separate from A's target evidence.

For an incoming Saved or audit ID already live in A, all immutable logical
fields, including timestamps, must agree. A Branch must keep its fork provenance.
A same-owner reservation alone does not authenticate historical data: an external
archive cannot reintroduce a retired immutable ID with no live witness. Only the
explicit return of the original pinned backup projection may restore it.

Successful replacement/return receipts use a closed versioned schema. Their
historical journal belongs to the database's global operation evidence, avoiding
a self-referential target fingerprint. Each receipt still validates its actual
Run owner, complete review, request/header binding and original external review
pin. Rehashing an edited stored receipt does not create new consent.

An exact retry reads and verifies the committed receipt before reopening files
or checking current target state. It returns the original result after a lost
response, restart, later target change or completed return. A different request,
a new duplicate return command or a forged receipt is rejected. An uncertain
storage/commit error is not described as proof that no commit occurred; retry
the same command to resolve its durable outcome.

The source archive and preparation directory remain unchanged. The full physical
backup is independently recoverable into a new directory; selective return uses
its verified projection and never overwrites unrelated live database rows.

## Evidence and continuation

The focused contracts use actual production Run creation, ordinary fork, Viewer
Save, HTTP export/copy and SQLite. They cover Saved v1/v2, local preferences,
dirty Draft return, unrelated post-review changes, allocator floors, stale target
races, real live leases, final-receipt rollback, optional-schema rollback, exact
retry and reopening through fresh processes after deleting the source database.

The crash case calls `os._exit(73)` in a separate process after the actual scoped
DELETE operations, while the SQLite writer transaction is still open. Its parent
compares original raw rows/schema and untouched bundle bytes, then retries the
same command. Normal production Run creation and Save also exercise the retired
Saved/audit guards. These contracts are not simulated power-loss guarantees.

~~~sh
python -m pytest tests/infrastructure/test_run_restore_replacement.py tests/api/test_run_restore_replacement_api.py tests/domain/test_run_restore_command_receipt.py --maxfail=1 --durations=20
~~~

Execution evidence belongs to the exact final-head Actions logs. The full
archive Chromium case now also exercises the CS/EN metadata replacement and
return controls, including reload and real server process restart; existing
custom, shared-history and cross-Run scenarios remain regression evidence.
The [UI contract](RUN_ARCHIVE_RESTORE_ADMIN_UI_V1.md) distinguishes those real
flows from mocked client/component tests.

Broader sporting/native histories still require their own faithful adapter
and recovery evidence before this profile may accept them.
