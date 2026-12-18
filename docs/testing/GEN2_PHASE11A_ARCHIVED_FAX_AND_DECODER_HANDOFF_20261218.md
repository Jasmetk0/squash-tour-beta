# Phase 11A: runtime cleanup on authenticated archived FAX

Base at execution: Draft #2262 `7615b038377cdc8179fe3ecef95b3f4b41b65df7`.
The actual runtime composition is
[`dbb8b6a8`](https://github.com/Jasmetk0/squash-tour-beta/commit/dbb8b6a893c88386bc07ee05f870f8a660352673),
tree `ddceeacfd2c4f4ad56be3b87c546cfbb3d09115a`. It includes the three
independently reviewable decoder commits:
[`2ca24df9`](https://github.com/Jasmetk0/squash-tour-beta/commit/2ca24df9b7950f99f475a8e265091b9a0a4c2aaa)
(shared package reader),
[`ff610697`](https://github.com/Jasmetk0/squash-tour-beta/commit/ff6106973f588e0f2d02e3c1732db0da9c5d2779)
(native FAX reader callers), and
[`66a6c9cf`](https://github.com/Jasmetk0/squash-tour-beta/commit/66a6c9cf15be3b013fd0b5cc1877672a9b66b8ca)
(native L5/K27 Health/lifecycle parser). All fingerprint and existing
schema checks remain. No production base, workflow, default RNG, historical
package data or licence changed.

## What was proved

- **Authenticated earlier archived real FAX W5, 1,000 players.** Local ZIP
  matched GitHub Actions artifact 16667847278's SHA-256; exactly its SQLite
  member was verified and then duplicated into a disposable local workspace.
  No career, ZIP, identifiers or match/roster data were uploaded. Source
  origin is a migrated L5 career, **not** parentless FAX genesis.
- **Real Admin HTTP on W5:** exact old Saved state cold-opened; Preview,
  Execute and Save completed eight actual matches in slot 1, then cold-opened
  at slot 2. Restore to the original W5 checkpoint preserved the earlier
  Saved future in history, returned the identical sporting state, and
  allowed slot 1 again with the same eight match IDs. Save/restart reached
  slot 2 again. SQLite integrity and foreign keys clean, no drafts; original
  archive/database bytes unchanged. The full witness took 96.05 s including
  three live server instances. First cold boot/read were 12.47/10.72 s;
  the first warm review including verification reads / Execute / Save
  including reads were 1.48/1.95/1.18 s on that isolated copy. These are
  point observations, not a paired speedup claim.
- **Archived W7** came from the exact digest already pinned in
  [tools/gen2_fax_w7.py](../../tools/gen2_fax_w7.py) and procedure
  [GEN2_FAX_W7.md](../GEN2_FAX_W7.md). It opens with verified completed
  Editions through 008 and correctly refuses to advance without Saved Draws
  for 009/010. The historical v4 path cannot invent their v5 Main history.
  The newer Phase 9 artifact is visible as metadata but its authenticated
  download failed; the two older successfully verified copies are not
  that archive. The latest candidate is not yet a full FAX season proof.
- **Combined generated W61 proof:** identical full GET and verified 68
  genesis replay steps from the earlier generated saved point on the
  composed tree. Added one actual final, confirmed it, then signed a season
  transition and cold reopened S2 W1. Exact anchor-free replay: 71 commands.
  Source bytes stayed unchanged. Not the real FAX W5 proof.
- Independent coverage: six distinct native package decoder cases,
  138 focused FAX reader/authority cases, 50 focused Health/lifecycle/L5
  cases. Test scopes are independent; do not sum them into a full-suite pass.

## Do not promote bounded hydration for this W7 input

One sequential A/B/B/A block of independent cold ordinary Admin GETs,
on the identical W7 archived checkpoint. A is the composed tree above; B
adds only the prior independently evaluated
[`58b19968`](https://github.com/Jasmetk0/squash-tour-beta/commit/58b19968f50dd8712f03d4e56ea22abb2c0a4632)
runtime streaming patch (candidate tree
`e429cfbdd82e94c2e480911acd2533ee82f9d473`). All four matched the
complete response hash, exact Saved HEAD and checkpoint; original and
opened-copy file bytes were unchanged. No writes or tournament turns occurred.

| Leg | End-to-end wall s | Child CPU user+system s | Peak single-child RSS KiB |
| --- | ---: | ---: | ---: |
| A1 | 28.928 | 48.194 | 657204 |
| B1 | 29.861 | 50.285 | 658316 |
| B2 | 29.931 | 51.529 | 658056 |
| A2 | 31.181 | 53.855 | 658464 |

Median wall 30.055→29.896 s overlaps baseline spread; CPU
51.025→50.907 s, RSS 657834→658186 KiB. No useful improvement demonstrated.
Do not enable it from this witness. The distinct earlier W52 memory gain
may still matter on a denser event window; do not infer it from position
or database size alone. Profile the next verified late-v5/Phase-9 source.

## Archived W5 post-Restore continuation through cold W6

On the exact `dbb8b6a8` composed code, continued the authenticated
post-Restore W5 Save, not the untouched archive. Six remaining actual slots
(2, 4, 5, 6, 7, 8) contained 4 + 8 + 8 + 4 + 2 + 1 = **27 additional
matches**, on top of the eight verified in slot 1. Edition 007 was
confirmed and a real Week Transition published the next week. Saved and
cold-reopened at W6, with the original W5 checkpoint and resumed history
still readable. No draft; SQLite/foreign-key checks were clean. Wall
105.40 s for this witness including both server processes. An independent
interpreter then re-executed **45/45 steps across 26 successor revisions**
from the migrated L5 origin, without an anchor, and matched the exact
signed W6 head. The replay input and the original archive remained
byte-identical. Private verified snapshot retained without uploading it.

This closes one full, actually played week on an archived v4 lineage and
its recovery path on the current composition. It does not repair v4's
known W7 009/010 authority boundary or establish native parentless FAX
creation. The independent
[reviewed opening projection](https://github.com/Jasmetk0/squash-tour-beta/commit/cda6aa39b9b9c8dd118c99f1455d78e2fa6c2dbf)
proved the 1,000-player materializer's saved InitialWorld/lifecycle parity
with isolated projection (one test/102.48s, reviewed test awards only).
It is a population seam, not a bypass for pre-Run Entry, Draw, or Health.

The separate [pure InitialWorld Saved reader](https://github.com/Jasmetk0/squash-tour-beta/commit/3f0a842c1317636d62e139e7fadf3ef4d1fe0931)
now serves native L5 decoding without importing legacy ORM persistence.
The old entry point preserves the same one-operation parse scope and
legacy behavior. **8 focused tests passed** in 195.47 s, including
the import isolation and old/new parser cache controls, byte-identical
legacy/v87 Week and Season Transition from the real Admin, and real native
Save/Restore/replay. Do not copy the whole old and new implementations:
select this decoder delta once. It is independent of the W7 experiment.

## Resolved reader composition

[829f46d0](https://github.com/Jasmetk0/squash-tour-beta/commit/829f46d056bb549fdb96a08b04156e500fcb8468)
adds the reviewed opening builder, InitialWorld reader and
[Run prospect decoder](https://github.com/Jasmetk0/squash-tour-beta/commit/291aa4d24bb0b56aff8fd996595477e4b2b35b65)
to the earlier product composition. One adjacent-import conflict in
`runtime_l5.py` was resolved by retaining both independently tested pure
readers; persistence/mirror writes remain in their current owner. The
prospect decoder's 22 focused tests include v1/v2/v3 and initial absence,
real Restore/replay and future prospect admission after restart.

On two separate private copies of the *same* authenticated 1,000-player
W6 source, before and after the composition cold Admin returned identical
full GET, exact Saved revision details and identical real next-slot
Preview. Canonical combined response SHA-256:
`545217ae0eba2b6c9fb6ebe03c484dc58b9e180757f2c965aabb5e249c41a85a`.
No Execute/Save, history rewrite, change in root or file bytes. The
**45-step replay above is evidence on the earlier dbb8b6a8 engine**,
not a new replay on this later composition.

The optional final read-stack composition
[`bab7ef8b`](https://github.com/Jasmetk0/squash-tour-beta/commit/bab7ef8b05117875c51d8f8cd29c84a5256501fc)
adds [independent Saved match evidence and scored knockout decoding](https://github.com/Jasmetk0/squash-tour-beta/commit/1f9d625101ba72d1c6aa4c794c6932d6e592f4e2).
The latter passed 70 targeted cases on its own (including existing proof
instrumentation and actual Save/Restore/replay). The composition passed
38 focused proof/component tests and reproduced the same foregoing W6
read-only digest and next-slot Preview. The only overlap resolved was the
adjacent L5 import block; retain the pure imports for all three readers.
Do not infer that registration, legacy migration or the production
Run-scoped in-memory mirror no longer use ORM. No owner branch or workflow
file was modified.
