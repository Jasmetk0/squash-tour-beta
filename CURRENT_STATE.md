# Squash Engine · integration state

**16 December 2026** · [audited buuk](https://github.com/Jasmetk0/squash-tour-beta/commit/fa4cd02dc5227768f75b3d12d3501a40ded30a68) · latest merge [#2248](https://github.com/Jasmetk0/squash-tour-beta/pull/2248). This is a dated observation. Refresh branch tips and PR events before acting. [Full retained evidence](CURRENT_STATE_EVIDENCE.md) · [Active obligations](docs/coordination/CONTINUITY.md).

[Next decisions](ROADMAP.md) · [Phase 9 audit](docs/coordination/PHASE9.md) · [PR and issue inventory](docs/coordination/INVENTORY.md) · [Working agreement](docs/AI_REVIEW_HANDOFF.md) · [Release register](docs/RELEASE_RISK_REGISTER.md)

## What a player can rely on

The supported development target is Generation II. On this baseline, the [internal runner](docs/GEN2_INTERNAL.md) migrates a clean native Saved head to a **separate** SQLite file. The ordinary Admin still prepares Runs and packages. The standard application and scoped loopback server have different responsibilities. Opening the original database resumes its own history. It cannot bring back progress made in the new file.

- The optional [C++17 writer](docs/GEN2_HYBRID.md) handles selected canonical serialization work. Keep Python as reference and fallback. An accelerated step says nothing by itself about whole-season or screen latency.
- Confirmed in baseline ancestry: Suite 2.2 slices [#2219](https://github.com/Jasmetk0/squash-tour-beta/pull/2219), [#2235](https://github.com/Jasmetk0/squash-tour-beta/pull/2235), [#2237](https://github.com/Jasmetk0/squash-tour-beta/pull/2237), [#2238](https://github.com/Jasmetk0/squash-tour-beta/pull/2238), coordination [#2244](https://github.com/Jasmetk0/squash-tour-beta/pull/2244), diagnostic hardening [#2245](https://github.com/Jasmetk0/squash-tour-beta/pull/2245), dependency updates [#2249](https://github.com/Jasmetk0/squash-tour-beta/pull/2249) and [#2248](https://github.com/Jasmetk0/squash-tour-beta/pull/2248).
- Completed-season display after the next Save/restart is a real risk on this baseline ([#2246](https://github.com/Jasmetk0/squash-tour-beta/issues/2246)). The paired evidence distinguishes missing projection from lost persisted history. Native Restore without a standalone match still uses the narrow trigger in [the repository implementation](https://github.com/Jasmetk0/squash-tour-beta/blob/fa4cd02dc5227768f75b3d12d3501a40ded30a68/src/beta_engine/infrastructure/db/repositories.py).

## Candidate chain outside the baseline

| Order | Evidence | Integration decision |
| --- | --- | --- |
| 1 · [#2247](https://github.com/Jasmetk0/squash-tour-beta/pull/2247) · 461c2c38 | Consolidated Gen II / FAX including the [#2251](https://github.com/Jasmetk0/squash-tour-beta/pull/2251) projection work. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49628335312) passed. [Reference preparation](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49632520661) failed at W4 and W6. | Hold. Preserve both deadlines and actual HTTP/SQLite evidence. |
| 2 · [#2253](https://github.com/Jasmetk0/squash-tour-beta/pull/2253) · 5331956b | Expands Restore dispatch for coupled native Tour data, plus a regression test. A W6 → W4 diagnostic verified component parity before later termination. | Draft on 1. Verify recovery and continuation after restart. |
| 3 · [#2254](https://github.com/Jasmetk0/squash-tour-beta/pull/2254) · 63739693 | Scoped fork lineage, Saved reads, command chains and recovery. [Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49874816329) verified 5,660 passes, five skips and zero overlaps across 13 shards. | Draft on 2. Eight workflows skipped. Ordinary product cutover and protected W6 continuation remain open. |
| Isolated follow-ups | [Browser and retention handoff](https://github.com/Jasmetk0/squash-tour-beta/issues/2243#issuecomment-7782704530) | Keep separate. No measured memory or elapsed-time gain. |

## Urgent preservation — 22 December 2026

The reference history-seven artifact is still listed, 1,166,435,563 bytes, expiry 23:36 CET on 22 December. [Retention and independent verification](docs/coordination/FAX_RETENTION.md) is P0 now. The owner reports downloading the original ZIP to his computer on 16 December. No retained-byte identity, independent backup or database restoration has been verified in this chat. Preserve the original ZIP privately, verify its digest and use a disposable copy before attempting compression, migration or performance work.

## Next integration checkpoint

One coordinator owns the final tree and the W4/W6 decision. Obtain a disposable private run of the real history-seven case, prove Save, restart, Restore, continued play and independent replay. Preserve history-four as a read boundary. In parallel, prepare the CI selector union and review public output scope. No broad repeat of the Phase 8 season is justified by a documentation change.

**No internal release or external distribution accepted.** Every checkpoint updates this summary and the active obligations register. Do not retire a requirement by omission. Keep the full retained evidence accessible in the current tree until an explicit disposition. Put long logs and experimental results in pinned evidence. When reconciling [#2247](https://github.com/Jasmetk0/squash-tour-beta/pull/2247), retain [its Phase 6 and prestart notes](https://github.com/Jasmetk0/squash-tour-beta/blob/461c2c38df8b62b27456179db0244cef8f453fd0/CURRENT_STATE.md) as historical evidence and update the status table only after checking the resulting tree.
