# Existing-Run recovery preparation and target inventory

Implementation base: `buuk 674e17efc7ad745eba161169dca327fdcbaa6633`.
This extends the verified SQLite safety-backup candidate
`81b49e3a688d69fecf9b0f3b5b466517257650ac` in unmerged Draft PR #2055.
Product authority: Master §24.2.

## Scope

This slice prepares a durable, independently verifiable recovery review. It
binds the exact original full-Run archive, the target Run's captured physical
state and a verified whole-SQLite backup. It does not replace a Run, enable a
restore button or provide selective Run rollback. Both Runs and existing
archive/copy commands retain their current behavior.

The earlier [SQLite snapshot contract](RUN_ARCHIVE_SQLITE_SAFETY_BACKUP_V1.md)
still applies. A whole-database image includes other Runs and global records.
Restoring that entire image is a separate recovery operation into a new
directory; it cannot preserve another Run's changes made after capture.

## Explicit ownership instead of matching identifier strings

The inventory reads the actual SQLite rows without ORM conversion, bootstrap,
migration or writes. It requires the caller's explicit transaction and records
a versioned fingerprint over the target-owned physical state and coverage.

The ownership registry distinguishes product Run identity, Branch identity,
legacy simulation identity and JSON receipt ownership. Unknown schemas or
unresolved relationships remain explicit blockers; a physically intact backup
does not make their selective restoration supported.

| Family | Treatment |
| --- | --- |
| Run, Branch, physical Saved v1/v2, Draft and audit/checkpoint rows | Capture actual persisted target rows and their storage types |
| Live components, durable Task history and user preferences | Include owned rows outside the Saved export |
| Archive import/copy receipts | Validate the supported result schema; the result's `run_id` is the owner |
| Copy receipt `source_run_id` | Preserve as provenance inside the copy's receipt, never assign that receipt to its source Run |
| Package allocator | Record the target's observed allocation floor; no rewind operation is supplied |
| Global command reservations and execution leases | Record separately; they are not historical Run-owned state that can be blindly restored |
| Legacy simulation namespaces and incoming historical links | Expose unsupported dependencies rather than silently including, omitting or rewriting another Run |

The compact manifest records table columns, row counts and deterministic hashes
of typed rows. Global reservation namespaces likewise use key counts/hashes;
exact keys and historical payloads remain in the sealed SQLite image. The
manifest does not duplicate every Saved payload or binary value.

SQLite values retain their types when hashed. Integer, real, text, binary and
NULL values cannot collapse into one JSON/string representation. JSON stored
as text stays exact stored text; this inventory does not normalize or
reinterpret historical payloads.

Target Draft or preference changes invalidate the target fingerprint. Creating
an independent copy or changing an unrelated Run's preference does not. Global
reservation evidence is separate from target identity, while the preparation
manifest binds the whole captured backup and inventory together.

Coverage describes this version of the physical ownership inventory. It is
not semantic Saved verification, sporting readiness, a permission to replay old
Task controls or proof that a selective installer already exists.

## Preparation and portable reopen

The application service provides:

~~~python
request = PrepareRunRestoreRequest(
    source_archive=original_bytes,
    target_run_id=existing_run_id,
)
prepared = prepare_run_restore(request, target_database, new_operation_directory)

reopened = load_run_restore_preparation(
    portable_operation_directory,
    expected_fingerprint=prepared.fingerprint,
)
~~~

The source must be a supported full-Run archive with the same Run identifier.
Production archive parsing and isolated import validation run before capture;
a checksum alone is not archive validation. The source bytes are copied into
the new private preparation directory, leaving the original untouched.

The bundle uses fixed paths:

- `source.sqbranch`: the exact validated original archive bytes;
- `backup/engine.db`: the standalone whole-database image;
- `manifest.json`: the final preparation record, published last.

The backup is independently restored into disposable scratch using the existing
physical restore API. The target inventory is read from that verified restored
image. No earlier live read is substituted for the captured state. Raw
verification precedes application bootstrap.

The manifest records source digest/size/identity, target inventory and
fingerprint, the immutable SQLite descriptor and completed independent physical
verification. Complete inventory yields `preparation_status=prepared`;
unsupported coverage yields `blocked`. Both retain `can_replace=false` and
`selective_run_rollback=false`.

Reopening requires the caller's original external preparation fingerprint.
The loader revalidates the original archive, the backup and the inventory;
an editable manifest's own checksum cannot establish the user's reviewed
operation. A relocated bundle remains usable after the source database and
original preparation location have been removed.

This is internal consistency and physical recovery evidence, not an external
signature or an approval token. The separate confirmed writer must still revalidate
source/target support and compare the current target under its write
transaction.

## Publication, interruption and retry

Preparation reserves a new private directory and never overwrites an existing
one. The manifest is the final publication boundary. Interruption before that
boundary must not be reported as a successful preparation. Cleanup may remove
only files and directories owned by this attempt; foreign entries survive.
An uncertain failure after publication retains the bundle and reports
`published=True` instead of claiming rollback. A remaining fixed manifest
staging file may be accepted during read-only recovery only when it is a safe
regular file with bytes identical to the externally pinned final manifest.
Unknown extra files or different staging bytes are rejected; the loader does
not delete them.

A repeated prepare into the same directory is refused. Reopening the exact
published bundle with its original fingerprint is the explicit retry/restart
path. It writes neither the bundle nor the target Run database; independent
verification uses separate temporary storage.

A shared cooperative budget covers backup, restore, inventory and publication.
Archive parsing/isolated validation check that budget at their boundaries;
blocking filesystem calls and a running validator are not forcibly interrupted.
Source reads obey the existing archive byte limit. Compact manifest reads and
publication have a 16 MiB format limit and reject excess input without
truncation; this does not limit the SQLite backup's size.
File synchronization and supported directory synchronization retain their
platform-specific meaning; no simulated power-loss guarantee is implied.

## Targeted evidence and remaining work

The new low-level contracts exercise real SQLite and the production schema,
typed receipt ownership, target-versus-unrelated changes, explicit unsupported
coverage, manifest/source/snapshot tampering, retry and publication faults.

The HTTP/SQLite integration uses actual full export, confirmed independent
copy, dirty Viewer Draft and preferences in both Saved storage formats. It
removes the source, transports the bundle, reopens it in a fresh Python process,
restores into another database and opens the actual application there. Raw
rows are compared before bootstrap; Saved/Draft/preference views and the
unrelated copy's exact command retry survive.

These describe test contracts. Completed execution evidence is attached to the
exact final-head PR checks; this document does not assert an unexecuted pass.

The separate [confirmed metadata replacement and return contract](RUN_ARCHIVE_METADATA_RESTORE_V1.md)
now supplies the first bounded internal writer. It preserves spent identities
and allocator floors, binds explicit consent to this preparation, rechecks the
live target under its writer lock and exercises interrupted replacement and
return on isolated databases. The preparation itself still grants no write
authority and retains its original false capability flags. The Admin action
and broader sporting/native/legacy adapters remain subsequent work.
