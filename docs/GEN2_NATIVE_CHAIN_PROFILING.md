# Typed native-fork history retention and cold profiling (candidate)

The typed native continuation previously retained each reconstructed complete
runtime/source envelope in the in-memory history map even on requests that
only needed the current state. Complete ordered reconstruction and proof are
still mandatory. This isolated candidate adds a private limited-retention mode:
after reading the exact bound reachable headers, retain only the earlier
runtime states named by Restore nodes. Each target must still have actually
been reached and independently verified before it can be used. Ordinary
inspection, projection, command preparation/confirmation and Save callers
discard the returned historical map and use this mode; explicit Restore
review/intent/commit keeps complete history. No persistence, cached
authentication, skipped replay, new sporting rule, anchor or schema change.

This is an object-lifetime optimization, not a measured wall-time or RSS
claim. Retention is bounded by the number of distinct required Restore
targets rather than the number of all reachable revisions in these callers;
the current state and header/proof inputs also occupy memory.

## Reproducible read-only diagnostic

On a disposable native fork with exact externally retained pins, run a fresh
interpreter per observation:

```sh
PYTHONPATH=src python tools/profile_gen2_native_chain.py DB \
  --run RUN --branch BRANCH --saved-head MIGRATION_HEAD \
  --source-content-hash SOURCE_HASH --root MIGRATION_ROOT \
  --current-saved-head SAVED_HEAD --current-saved-root SAVED_ROOT \
  --expected-tail DRAFT_TAIL --retain full
```

Repeat with `--retain targets` on identical DB bytes and the same runtime
configuration. Never obtain a pin solely from the mutable DB being measured;
use an isolated fixture and independently recorded evidence. The script uses
the existing internal runtime configuration and physical read-only reader,
verifies the entire chain and pending tail, and reports only counters, a
result digest, wall/process CPU time, process peak RSS (Linux/macOS), database
and sidecar bytes, and inclusive stage timings. Nested timings must not be
added together. RSS is a high-water mark including imports, not a direct
measure of retained runtime object size. No source path, player information,
or DB contents are emitted.

The existing generated eight-player week contract has a full-retention
control and limited-retention comparison in two independently authenticated
transactions, preserving the previous one-staged-read regression and exact
stock sporting payload. Set `SQUASH_NATIVE_CHAIN_PROFILE=1` for the extra
fresh-process diagnostic at one and four verified revisions, with balanced
full/targets/targets/full order at the latter point; all output digests must
match and DB bytes remain immutable. The existing nested staging/Save/
Restore/continued-play contract checks a real five-revision chain with two
distinct earlier Restore targets (including a later Saved successor), so
limited history must retain both actual states and preserve exact stock
proof and tamper rejection. This is not a large FAX scaling run. Expand to
representative 8/16+ successors only with genuine sporting fixtures and
budgeted execution; do not extrapolate a percentage from these small cases.

No private career data or external-release permission is implied. Exact
focused and standard CI/independent review are required before integration.
