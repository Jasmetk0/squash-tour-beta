# SQLite safety snapshot before existing-Run replacement

Implementation base: `buuk 8d86164a658bda191a5a1391fe7c390316a2f3cc`.
This extends the verified archive-copy candidate
`f98e9c45781bf457785cf0e25ac5a074089f0031` in unmerged PR #2055.
Product authority: Master §24.2.

## Scope of this slice

The internal API creates and independently restores a complete physical SQLite
snapshot. Its explicit scope is `whole_sqlite_database`. It includes every Run
and global database record at the captured SQLite read boundary.

This is a prerequisite for backup-protected replacement. It does not expose a
Run-replacement command, perform a migration, restore a single Run selectively
or authorize overwriting an existing database. Existing archive previews,
confirmation, copies, exports and ordinary cold import are unchanged.

The snapshot is one standalone SQLite file. The returned descriptor records
its exact bytes and physical verification facts for later durable command
binding. It can be serialized and reconstructed after process restart. The
database itself needs neither the original source, its WAL nor the descriptor
to be opened as SQLite. The restore API requires the descriptor to verify that
the supplied bytes are the reviewed snapshot.

No external config directory, program installation or running process is
contained in this database snapshot.

## Why the existing full Run archive is insufficient for rollback

The current full archive preserves supported Saved authority. Its exporter
requires clean Drafts, rejects unsupported Task history and validates live
content against Saved. Its installer creates new clean Drafts with version
zero. This is different from preserving the exact current database state.

The implementation audit identified these ownership families:

| Family | Actual stored relationships |
| --- | --- |
| Run and Branches | `runs`, `run_branches`; Viewer, Saved HEAD, fork parent, checkpoint and legacy simulation references |
| Physical Saved v1/v2 | `branch_saved_revisions`, `run_saved_storage_formats`, `saved_revision_nodes`; v2 nodes use `(run_id, digest)` and the physical payload may be a storage envelope |
| Draft and recovery | Working Draft ID/version/changes, audit events, Saved checkpoints, Branch states and checkpoints |
| Live sporting and authoring | Run/Branch component rows, simulation slots/groups, standalone workspace, live match and other working state |
| Command receipts and allocation | Simulation/package/calendar/fork records and local allocators; `run_branch_archive_receipts` has global `command_id` and stores Run identity inside `result_json` |
| Tasks and execution ownership | Durable `full_simulation_tasks` are distinct from global execution leases |
| User preferences | Run follows and Branch notification attention state live outside Saved content |
| Historical identity aliases | `legacy_simulation_run_mappings`, `simulation_run_id`, `product_run_id` and product `run_id` are different namespaces |

Consequently, filtering every table by a column named `run_id` cannot define a
complete selective Run backup. That closure and its restoration still need an
explicit contract before Run replacement can be exposed.

## API and descriptor

The implementation is in
`beta_engine.infrastructure.db.sqlite_safety_backup`:

~~~python
descriptor = create_sqlite_safety_backup(
    source_database, new_backup_directory, control=control,
)
restored = restore_sqlite_safety_backup(
    portable_snapshot, new_restore_directory,
    expected_descriptor=descriptor, control=control,
)
~~~

Both destinations must be new private directories. The fixed output filename
is `engine.db`. Existing directories, including empty ones, are refused.
There is no overwrite flag or restore-in-place mode.

`SqliteSnapshotDescriptor` is immutable and has strict `to_dict()/from_dict()`
serialization. It identifies format
`squash_engine_sqlite_safety_snapshot.v1`, scope
`whole_sqlite_database`, the file size and SHA-256, SQLite schema/page/version
facts, table row counts and the completed file/directory synchronization.
A copied or renamed input image is bound by its content, not by its path.

The verification label is `physical_verified`. It means the staged image
passed SQLite integrity and foreign-key checks and its physical facts were
recorded. It is not a Saved-lineage, sporting-readiness or whole-application
health verdict. Runtime SQLite version, wall-clock task status and current
operational advice do not become immutable snapshot identity.

The existing experimental `tools/resilience/verified_backup.py` retains its
separate Saved-lineage/operational verification contract. The desktop offline
backup remains unchanged. Production infrastructure does not import either
tool; this module provides the bounded physical operation needed by later
application recovery.

## Capture and publication

Creation opens the existing source read-only without `immutable=1`, so
committed WAL data participates. One explicit read snapshot binds the captured
state. Changes committed after that boundary belong to a later state.

Copying uses SQLite's online backup API with progress checks. The control object
has a finite deadline and optional cancellation callback; checks also cover
chunked file operations and SQLite verification work. This is cooperative
cancellation, not a promise to interrupt a stalled filesystem/kernel call.

Verification is performed on the private staging image before publication.
The staged database is made standalone and all SQLite handles are closed
before final hashing and synchronization. The source's application rows are
unchanged; SQLite reader lock/shared-memory bookkeeping is not represented as
a byte-for-byte unchanged-source-files guarantee.

The complete image is published without replacing an existing file.
Before publication, exceptions/cancellation remove only operation-owned
staging files; a process kill can leave an incomplete private directory.
No successful descriptor is returned for that incomplete operation.

An error after the final file was published has `published=True` and an
uncertain durability result. The image is retained for explicit inspection.
The API does not claim that a completed publication was rolled back.
Successful file fsync and supported directory fsync are reported separately.
Windows directory synchronization limitations are not a tested power-loss
guarantee.

## Independent restore and verification order

Restore accepts a standalone image and the exact expected descriptor. Unlike
the live source of capture, a sealed snapshot must not have adjacent
`-wal`, `-shm` or `-journal` files. Their presence is refused instead of
silently ignoring a second apparent state.

The API stages into a new private destination, checks the expected byte count
and SHA-256, runs raw SQLite integrity/foreign-key/schema checks, and compares
the expected physical facts. Only then can it publish the restored image.

No repository bootstrap, migration or application startup runs during this
verification. `bootstrap_schema()` creates missing structures and applies
compatibility/backfill logic; running it first could conceal an incomplete
copy. Real application reopen therefore uses a separate restored copy, never
the sealed snapshot.

## Targeted evidence

The low-level tests use real SQLite files, WAL and physical filesystem paths.
They cover capture boundaries, exclusive destinations, descriptor validation,
tampered/sidecar-bearing snapshots, cancellation/deadlines and failures before
and after publication.

The application cases use Saved v1 and materialized Saved v2. They retain
multiple Runs, an actual stored match and replay, a dirty Draft, preferences,
an ordinary import receipt and durable Task data. Physical schema and rows
are compared before bootstrap; the source is removed, the portable snapshot
is restored independently and the restored application is opened in a fresh
process.

These are test contracts. Completed execution evidence is recorded for the
exact final head in the PR and handoff. No new-head CI result is asserted by
this document.

## Remaining recovery work

The [recovery preparation layer](RUN_ARCHIVE_RESTORE_PREPARATION_V1.md) now
persists the reviewed source archive, typed target inventory and this descriptor
outside Run rows. It derives inventory from an independently verified restore
of the captured image and explicitly reports unsupported ownership coverage.
The live replacement/return adapter, archive/target/backup-bound consent,
writer-transaction target recheck, interruption handling and selective return
from backup on isolated databases are still separate implementation work.
A whole-database restore also restores other Runs and global state, so it
cannot be used as selective Run rollback while retaining their later changes.
