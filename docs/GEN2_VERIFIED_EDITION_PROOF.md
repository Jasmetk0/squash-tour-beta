# Verified closed Edition evidence for the internal Admin

## Scope and trust boundary

This is an optional Linux development experiment for a single operator and
one exact, clean L5 Saved head. Its only effect is to assemble the closed
part of the Calendar Tour inspection after a restart. The ordinary Admin,
Save format, migration, independent replay, published rankings, scoring and
player development are unchanged. The proof never opens a write gate.
Playback, simulation and replay cannot consume the display cache.

A local operator who controls the separate private key can forge display
evidence. The pilot assumes a trusted local machine, executable, interpreter,
dependencies and private directory. Never use a key, path or configuration
supplied with a Run. Do not copy the proof or key into an export, repository,
cloud sync folder, browser, test artifact or upload. The proof is authenticated
but unencrypted and contains display data. POSIX ownership checks do not protect
against another process with the same identity, a privileged writer or a
compromised host.

## Run locally

Use an editable local checkout and the existing Python 3.11 Linux setup.
Stop other processes using the Run and let SQLite complete its checkpoint.
Keep a dedicated, local, private directory outside the Run and project.
Generate a fresh 32-byte random key once, with owner-only permissions.
Use an absolute path for each argument. The following commands assume
`DB`, `RUN` and `BRANCH` are already set and the parent of the Run
database does not include the private directory.

~~~sh
umask 077
PRIVATE="$(mktemp -d "$HOME/.gen2-private.XXXXXXXX")"
python -c 'import secrets, sys; open(sys.argv[1], "xb").write(secrets.token_bytes(32))' "$PRIVATE/key"

python -m beta_engine.experiment_gen2.verified_admin issue "$DB" \
  --run "$RUN" --branch "$BRANCH" --key "$PRIVATE/key" --proof "$PRIVATE/first"

python -m beta_engine.experiment_gen2.verified_admin serve "$DB" \
  --run "$RUN" --branch "$BRANCH" --key "$PRIVATE/key" --proof "$PRIVATE/first"
~~~

The issuer creates a new file exclusively. Use a fresh proof filename for a
different head. A changed or unavailable proof blocks the opt-in serving path.
To use the complete read path again, stop the pilot and run the standard
[internal Admin](GEN2_INTERNAL.md) without a proof. Investigate any actual
source damage before continuing. Nothing is repaired or signed automatically.

## What is verified

1. Issuance opens the real semantic runtime and checks SQLite integrity. A
   separate replay starts at migration with no audit anchor. It must reach the
   selected Saved revision. The checkpoint is recomputed over its complete
   event sequence. Every stored body is inflated and rehashed during issuance.
   The closed view and contributions are computed with the full #2171 domain
   logic, including the current Best N decisions and expiry.
2. A detached HMAC-SHA256 covers the closed projection, replay evidence, code
   and dependency manifest, schema, Run, Branch, pointer, exact revision and
   root, sporting fingerprints, ledger location and physical file generation.
   The logical source digest includes metadata, revisions, pointers, indexes,
   and every compressed blob body, streamed in bounded chunks.
3. At restart, authenticate the exact bytes before parsing the proof. Recompute
   the source digest through SQLite. A read transaction covers runtime opening
   and all comparisons. File and WAL identities, SQLite data version and write
   counters are checked on both sides. A mismatch or a nonempty WAL blocks use.
   Keep the private key separate even when archiving the Run.
4. Each read checks the runtime, head, directory, sporting state, file
   generations and proof identities again. Returned objects are fresh copies.
   On the first draft, Save or Restore the imported view is permanently retired.
   The standard strict reader then rebuilds the prefix, recomputes ranking
   status per inspection and reads new closures incrementally. External writes,
   replacement, validation failures or missing proof files cannot authorize a
   cached read.

## Limits

Issuance costs a full replay plus source verification and a full projection.
A restart still scans the ledger's compressed bytes. The reuse case is frequent
cold reads of the same offline-audited database. The warm read still returns
every closed match summary and result. The detached payload is limited to 64 MiB.
Large histories can always use the standard read path. This prototype does not
change the source retention policy, make authorization decisions or establish
release clearance. Internal synthetic acceptance only.
