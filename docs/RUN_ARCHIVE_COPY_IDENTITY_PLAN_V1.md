# Archive copy identity planning v1

Implementation candidate based on `buuk b23afeb8f98c57fa02907094b2f16fa046cfddc5`.
Product authority: Master §24.2. This is the first internal preparation slice for
an independently confirmed copy. It does not expose a new Admin action or import.

## Implemented boundary

`plan_archive_copy_identities(raw, command_id=..., target_display_name=...)`
authenticates the closed full-Saved-Run archive graph and produces an immutable,
canonical identity plan from the exact source bytes. It allocates separate
identities for Run, Branch, revision, audit, checkpoint and explicit historical
Draft references. Shared ancestors receive one mapping. Identity kinds remain
separate even when source strings are equal.

The namespace depends on the plan version, exact archive digest and command ID.
Every allocation also binds its kind and original ID. The fingerprint includes
the complete map and proposed normalized name. Repeating the same inputs produces
the same plan; changing the archive bytes or command changes the namespace.
Changing the proposed name changes the plan fingerprint without rewriting any
historical name or source bytes.

Unknown audit reference schemas or fields fail closed. The supported reference
adapters currently cover Viewer Saves, branch restore audits and ordinary
materialized fork audits. Embedded sporting/native component payloads and
historical command IDs are retained in the source; this slice does not remap them.

`RunArchiveCopyPlanningService.preview` additionally validates installation of
the **original source archive** in an isolated database, using the existing
component, audit and Viewer validators. It then reads the target namespace in one
explicit transaction. The existing conflict scanner checks planned Run/name,
Branch, revision, audit, checkpoint and importer-derived clean-Draft identities,
including orphaned Run-owned rows. Mapped historical Draft identities are checked
against existing draft primary keys as well.

The returned descriptor is explicitly `identity_planning_only` with
`confirmation_available: false`. Target conflicts are included in its preview
fingerprint. This snapshot does not reserve names or IDs and is not authority for
a later write. No target add, flush or commit is performed.

## Origin and history

The immutable plan retains the exact original bytes in memory and their digest.
Public descriptor serialization includes identity maps and source digest, not
the source bytes. Caller-owned copies of maps/descriptors cannot mutate the plan.
Original Saved payloads, hashes, timestamps, names and audit records remain
unchanged.

This identity plan alone is not durable, exportable copy provenance. Nor is
its original-source installation check evidence that a remapped candidate is
restorable. The metadata candidate and confirmation follow-ups below supply
those separate boundaries for their explicitly supported source subset.

A new copy name cannot be written only to the Run row: activation requires a
matching Saved witness. Rewriting all historical names would alter recorded
history. The metadata adapter therefore adds a clearly identified copy-creation Saved
boundary that records the new current name while retaining original history
and its verified source-to-derived identity/hash relationship.

## Verification

The domain tests cover complete canonical inventories, shared ancestors,
checkpoint and historical Draft references, source/command/name binding,
immutability, missing mappings, unknown reference schemas and identity collision
guards.

The application integration tests create real HTTP/SQLite full archives in
Saved v1 and Saved v2 with three branches, shared ancestry and Viewer Saves.
They remove the source DB, cold-restore the original Run to a separate target,
and verify stable identity planning before and after a target restart. SQL
listeners and database dumps check that planning does not write to the target.
Further cases exercise a duplicate proposed name, orphan Run-owned rows,
historical Draft collisions, and a source audit that passes structural identity
planning but fails production validation before target access.

Execution evidence must come from the exact final-head CI runs. This document
and the added tests do not themselves claim an executed pass or merge readiness.

Focused local command from the repository root:

```bash
PYTHONPATH=src GITHUB_EVENT_NAME=copy_identity_acceptance python -m pytest tests/domain/test_run_archive_copy_identity.py tests/application/test_run_archive_copy_planning_service.py --maxfail=1
```

## Independent-copy boundaries supplied by follow-ups

1. Produce a complete derived archive through explicit component adapters and
   the copy-creation boundary, preserving every included historical record.
2. Persist and re-export the source-to-copy provenance; validate the derived
   archive independently after reopening an isolated database.
3. Add a reviewed CS/EN Admin copy action and explicit confirmation bound to
   the exact archive, plan and target namespace state.
4. Commit atomically with a durable idempotency receipt; verify retry, rollback,
   target changes between review/confirmation and opening the copy after restart.

Confirmed replacement with a separately recoverable complete target backup is a
later independent operation.

## Prepared metadata candidate follow-up

The identity-only descriptor and its API remain unchanged. The internal preparation
service, explicit copy boundary and independently verifiable source witness are
documented in [RUN_ARCHIVE_METADATA_COPY_V1.md](RUN_ARCHIVE_METADATA_COPY_V1.md).
That internal service itself grants no write authority. The explicit CS/EN
Admin action and durable command transaction are documented separately in
[RUN_ARCHIVE_COPY_CONFIRMATION_V1.md](RUN_ARCHIVE_COPY_CONFIRMATION_V1.md).
They do not widen the supported sporting or native component set.
