# Gen II managed Run catalogue — Phase 10D

This opt-in single-operator catalogue assigns a private storage location to an
existing native L5 immutable revision graph. It does not own player, match,
ranking, package snapshot, draft, branch lineage, or Viewer history. The SQLite
catalogue records only an exact command receipt, name, optional versioned
package key, the reviewed origin fingerprint, private storage identity, state,
and the initial L5 Run/Branch IDs. It has no import, deletion, rename, or production directory fallback.

## Ownership and normal operation

- Configure a dedicated local root owned by the operator. POSIX requires a
  private directory (no group/other access); Windows use a private NTFS
  location/ACL. Linked/reparse paths, externally assigned filenames, database
  hard links, unexpected file types, and unknown catalogue schemas are not
  accepted. This is not a boundary against arbitrary writers with the same OS
  account; do not share the data directory as a writable location.
- Creation uses a high-entropy private storage directory that is not derived
  from the name, package key, or any provided Run ID. Client commands never
  carry a filesystem path. A server-only `ManagedOpen` path must not appear in
  API response bodies; expose only its public Run descriptor.
- Names follow the canonical existing product normalizer: trim surrounding
  whitespace and preserve case, as Master §3.4 does not add a casefold rule.
  The uniqueness guarantee covers this one experimental catalogue; the stock
  catalogue remains separate and unchanged. General cross-mode uniqueness and
  archive/name lifecycle need one production migration policy before wider use.
- Creation receives a reviewed immutable package **key**, or `None` for an
  empty career. The trusted adapter validates that exact origin independently
  from storage before publication and again when resolving a Run. Managed
  Admin pins the exact review SHA-256 in the reservation; startup compares the
  file's checked origin digest to that same durable pin before publishing a
  Ready entry. The isolated catalogue schema is version 2; v1 is refused
  without conversion or loss. A runtime upgrade must retain loaders/inspectors
  for still-referenced versioned
  origins; replacing the recipe silently under an existing key is invalid.
- Career list exposes only ready descriptors. A separate local operator pending
  list shows the exact reviewed command ID, name, versioned package key and
  review fingerprint, without any path or storage identity. It neither opens a
  career nor initializes anything. This lets a fresh tab retry or cancel after
  browser-local state is lost. Opening requires exact registered Run
  and Branch ownership and verifies the native file anew without writing
  sporting history. The current surface exposes only the initial branch;
  historical branch navigation and promotion are outside this first catalogue.
  An empty opening's identity and history are written by the ordinary native
  empty initializer, not synthesized by the catalogue.

## Crash, retry and cancellation

1. A SQLite transaction commits a `creating` receipt and reserves the canonical
   name. Nothing is listable until `ready`.
2. With the catalogue writer lock held, the application initializes a temporary
   database inside the private reservation. A second trusted read verifies
   exact native origin before the database (no open SQLite sidecars) is synced
   and atomically renamed into its reserved final path. The path is never reused
   for a new career.
3. The final file is independently opened and checked again. The operator's
   directory is synced on POSIX, and then the registry commits `ready` with the
   exact L5 identity. The runtime can now open the ready path. Windows does not
   assert directory-fsync/power-loss equivalence; the staged rename and SQLite
   receipt are designed for process restart.

On an interruption **before publication**, startup does not simulate or create
anything; the same reviewed command can retry. A `cancel` can release the name
of an unpublished reservation, but keeps its command tombstone and does not
remove any operator files. On interruption **after publication**, startup
`recover` or an identical retry verifies the complete reserved file and only
finishes the metadata publication. A legacy or inconsistent file is not
adopted; pending remains invisible, preserving its evidence. Hard process loss
can leave private `.creating-*` scratch directories; they are not adopted or
swept automatically. A completed publication cannot be cancelled online. The
writer lock serializes publication, concurrent retries and cancellation;
`cancel` is not a request to kill an in-flight initializer.

## Local verification

Run `PYTHONPATH=src:. python -m pytest -o addopts='' -q tests/experiment_gen2/test_managed_registry.py`.
Tests cover real native L5 creation and independent audit, process exit after
rename and before catalogue commit, same-file rejection of a wrong review
fingerprint without any native write, another real process exit before
publication showing read-only pinned discovery and exact retry/cancel from a
new client, identical concurrent retries, case-exact
name reservation, package-version conflict, retry/cancel before publication,
path ownership, isolation of inconsistent origins and schema verification. No
private career is needed, and no stock route or default is switched on by this
slice. Browser, general multi-user protection, older-recipe adoption, and
hosted CI are not proven by these tests.
