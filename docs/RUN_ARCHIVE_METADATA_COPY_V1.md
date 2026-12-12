# Metadata-only Run archive copy: verified candidate v1

This document describes the internal, read-only candidate preparation and its
durable source proof. The user-facing explicit copy preview/confirm operation
is documented in [RUN_ARCHIVE_COPY_CONFIRMATION_V1.md](RUN_ARCHIVE_COPY_CONFIRMATION_V1.md).
The existing cold-restore endpoint can also install the prepared archive under
its original explicit confirmation and atomic receipt contract.

This metadata-only v1 contract remains unchanged. The separate
[standalone-match adapter](RUN_ARCHIVE_STANDALONE_COPY_V1.md) adds one closed
sporting profile without reinterpreting already-created metadata copies.

Integration base: b23afeb8f98c57fa02907094b2f16fa046cfddc5.
This extends the identity planning work in PR #2055. The combined copy branch
also incorporates the collision comparison from PR #2051.

## Supported source and identity boundaries

The first adapter accepts a full Saved Run archive containing initial metadata
and Viewer-selection Saved revisions, their actual audits and shared Branch
ancestry. Logical Saved v1 and materialized Saved v2 exports use the same
portable archive contract.

Production Viewer Saves also retain five explicit empty projections:
run_entry_decision_slots, application_validation_slots,
tournament_application_submissions, definitive_wild_card_assignments and
player_tour_entry_triggers. Only their exact empty-list envelopes with the
original canonical fingerprint are accepted. Presence versus absence is
preserved; nonempty records and extra fields remain unsupported. The copy
boundary carries the actual Viewer HEAD's content, not the content of another
Branch that happened to activate the Run metadata.

All source Run, Branch, revision, audit and historical Draft references use the
existing deterministic identity plan. The requested normalized target name must
be free in the target database. Preparation reports conflicts; it does not
reserve a name or silently rename an existing Run.

Historical payload names, text, timestamps, sequence values and audit fields
remain historical. The new current Run name is introduced by an explicit
archive_copy_created Saved revision on the current Viewer Branch. Its parent
is that Branch's actual mapped HEAD, including shared ancestry. A matching audit
records the copy event. The current Viewer may differ from the selected export
Branch and from the Branch that owns the source Run activation witness.

The source audit's previous global Viewer is preserved independently of the
Saved change summary's previous Viewer from its own parent. They are not always
the same, and the adapter does not invent an event sequence to equate them.

## Durable proof and trust boundary

Every derived historical revision, as well as the new boundary, uses
run_archive_copy_saved_revision.v1 and carries a hash-covered origin reference.
The boundary's hash-covered summary contains:

- the complete canonical source snapshot, including original Saved hashes,
  payload and summary strings, audit data and timestamps;
- its canonical archive digest;
- the deterministic identity map and identity-plan fingerprint;
- the declared input upload digest/size and command identifier;
- the target name, new boundary identities and explicit copy creation time.

The canonical source is reconstructed and validated through the original
archive contract. An exact typed transform must reproduce every mapped Saved
row and audit, plus the new boundary pair. Canonical JSON comparison distinguishes
integer, float and boolean values. Source snapshots cannot recursively contain
another copy schema or origin marker.

The canonical source digest is independently reproducible from the retained
snapshot. The input upload digest and size are recorded claims about the bytes
that the preparation service actually received; the proof does not pretend to
recreate an arbitrary original whitespace encoding. This is self-contained
integrity and faithful derivation, not an external digital signature of the
original operator or installation.

Archive parsing and production Saved reads enforce the same complete group.
Live reads fetch actual sibling revisions and audit rows before existing
per-row validation shortcuts, so changes outside the requested Branch cannot be
hidden by a warm requested row. Only the existence of a copy marker is reused
through the existing physical SQLite snapshot proof scope; the complete copy
proof is never cached. Ordinary history adds one discovery query per unchanged
snapshot, rather than one query per revision.

Ordinary Saves after the copy are allowed. They do not rewrite the immutable
copy group or claim to be source history. The proof does not freeze future Run
metadata or Branch HEADs.

## Preparation service

RunArchiveMetadataCopyService.prepare(raw, command_id=..., target_display_name=...,
created_at=...) returns an immutable plan, candidate archive and target conflicts.
It validates the original archive and the candidate with the production isolated
SQLite installer before reading the real target namespace.

The review fingerprint binds the actual candidate digest/size, origin manifest,
new boundary identities, identity plan and conflict list. A changed creation
time changes this review even when the identity plan is unchanged. The service
does not generate a fresh time on a retry.

The descriptor says metadata_copy_prepared and confirmation_available=false.
Raw archive/source bytes remain internal and are excluded from the descriptor.
Preparation never creates a target Run, receipt, reservation or backup.

RunArchiveCopyCommandService adds a separate user-facing preview and explicit
confirmation bound to the exact candidate, name and creation time. It rechecks
target state under the writer transaction and records an operation-specific
idempotency receipt. The preparation descriptor itself remains non-confirming.
The earlier cold-restore tests continue to prove independent candidate
installability; the new HTTP and browser tests cover the end-user copy flow.

## Explicit unsupported cases

Sporting/native components, materialized fork roots, nonempty unknown Branch
metadata, unknown reference-bearing summaries/audits, restore checkpoints and
copy-of-copy are rejected. No supported source history is silently dropped.

A partial/custom archive that omits any required member or witness of a copy
group fails closed. A compact snapshot with a copied HEAD is rejected because
the format omits the required history and audits. Use a full Run archive for
this adapter. Existing non-copy exports and imports retain their format.

Existing Branch Saved-revision Restore still treats the new copied schema as
unsupported. Confirmed replacement of an existing Run, independently recoverable
target backups and native/sporting identity adapters remain separate work.

Older archive readers reject the new Saved schema. No general claim is made
that every older engine rejects opening a database containing these rows; its
live reader did not have a general Saved-schema allowlist.

## Targeted verification

The changed pr_critical modules cover the identity plan, source proof and its
malformed inputs, canonical type differences, historical timestamps and audits,
real target read-only preparation, both new boundary namespace collisions,
v1/v2 real exports, source-file removal, existing Run preservation, repeated
explicit cold-restore confirmation, rollback after physical activation,
fresh-process reopening, normal Save after copy, full re-export/re-import, and
warm unrelated-Branch reads after physical sibling mutations.

The existing Saved history test module also verifies a bounded discovery query
count and invalidation after direct SQL write and ROLLBACK TO while retaining
its original history/restore/recovery tests. The two existing confirmed-restore
and scoped recovery-activity scenarios are explicitly included in pr_critical
because the new repository/audit hooks affect them. The existing browser archive
acceptance retains the non-copy compatibility gate and now includes a separate
real metadata-copy phase; its custom-archive path remains unchanged.

Run these against the exact PR head:
~~~bash
python -m pytest -q tests/domain/test_run_archive_copy_identity.py tests/domain/test_run_archive_copy_metadata.py tests/application/test_run_archive_copy_planning_service.py tests/application/test_run_archive_metadata_copy_service.py tests/api/test_saved_revision_history_api.py
~~~

Execution evidence belongs to the PR checks and the handoff for that exact SHA.
This document lists the test contracts, not an assertion that CI has passed.
