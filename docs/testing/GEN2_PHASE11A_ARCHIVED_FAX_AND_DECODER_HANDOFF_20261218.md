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
