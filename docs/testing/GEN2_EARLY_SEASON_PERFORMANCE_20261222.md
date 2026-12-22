# Gen II early-season performance, 22 December 2026

Scope: simulation cost of S0–S2 outside MatchEngine (Entry, Draws,
confirmation, Week Transition, Finals admission). Draft PR #2379, based on
`57b9f9bcd4c2da2e3659fdfd99989cad0f2f6876`. Reopen, audit, Restore and the
native model encoder belong to #2381.

## Switches

Every reuse is off by default. `verify` also performs the original complete
computation and rejects any difference.

| Switch | Values | Effect |
| --- | --- | --- |
| `SQUASH_GEN2_TERMINAL_DIGEST_REUSE` | `1`, `verify` | A finished Edition with equal, freshly hashed content is not encoded again by confirmation and publication. Needs the model encoder of #2381: `1` is inert without it, `verify` refuses to run. |
| `SQUASH_GEN2_PREPARED_APPLICATION_REUSE` | `1`, `verify` | Execute applies the exact private result its own Preview computed. |
| `SQUASH_GEN2_WEEK_TEXT_REUSE` | `1` | A transition stages the week text it has just encoded for the checkpoint fingerprint. |
| `SQUASH_GEN2_ENTRY_EVIDENCE_REUSE` | `1`, `verify` | Draws and the first Entry slot of a week keep small facts of earlier decision receipts. Every use reads and authenticates the receipt rows again. |

Without a switch: archived Finals matches are decoded in memory scopes that
end with each archived event, `canonical_hash` uses the step's configured
canonical writer, and the live path uses the model encoder when present.

## Method

FAX v0.3, 1,040 players, seed 2030001, `planned_seasons=2`, one slot worker,
native canonical writer, #2367 and #2368 enabled on both sides. Both sides
start from copies of the same SQLite file and run at the same time on the same
4-CPU Linux container. A is the unchanged base. B is #2379 with all switches
**merged locally with #2381** (`a99d4705`), so B includes the gain of the
encoder. Every pair compares all command identities, Saved revision roots,
result hashes, the final state digest and the integrity report.

## Results

CPU seconds of the commands, two pairs each in opposite start order. Wall time
of the second pairs was disturbed by test runs on the same machine.

| S1 W7–W8, 24 commands | A | B | Change |
| --- | ---: | ---: | ---: |
| Confirmation | 17.4 / 17.9 | 3.2 / 2.9 | −82 / −84 % |
| Slots including matches | 52.8 / 58.1 | 34.5 / 38.6 | −35 / −34 % |
| Entry decisions | 9.0 / 9.3 | 4.1 / 4.5 | −54 / −52 % |
| Draws | 17.2 / 18.3 | 3.4 / 3.4 | −80 / −81 % |
| Week Transition | 13.0 / 14.2 | 5.3 / 5.4 | −59 / −62 % |
| All commands | 109.5 / 117.7 | 50.5 / 54.9 | −54 / −53 % |

| S2 W1–W2, 8 commands | A | B | Change |
| --- | ---: | ---: | ---: |
| Entry decisions | 20.3 / 16.4 | 11.6 / 9.8 | −43 / −40 % |
| Draws | 31.8 / 30.5 | 6.3 / 5.0 | −80 / −84 % |
| Week Transition | 4.6 / 4.7 | 3.4 / 3.9 | −27 / −16 % |
| All commands | 56.7 / 51.6 | 21.2 / 18.7 | −63 / −64 % |

All identities were equal in all four pairs. Peak RSS was equal within 4 %.

**Finals admission, S1 W55** (18 commands from W54): peak RSS 8,096 → 2,765 MiB
with equal identities, one run each. The step's memos kept every decoded
archive slot alive. The admission still takes about 85 s, nearly all of it the
strict decode of about 83 archived slots.

**Recovery of the resulting career** (S1 W9, 145 revisions): the unchanged base
engine reopens, audits and Restores the career produced by B. Base and B give
the same HEAD root and the same restored root `2fc3176a6d80aeeb…`.

## Checks

- 1,684 tests of the affected domain, application and Gen II modules pass.
- Real careers in the complete `verify` mode: FAX benchmark runner 2/2, native
  Entry Portfolio 7/7.
- An independent review found three defects, all fixed: an L2 runtime could
  reload itself in the middle of an application, one older test needed a
  sibling method, and `verify` was silent without the encoder.

## Limits

- No complete season was measured, and nothing was measured on Windows.
- The figures of B depend on #2381. #2379 alone keeps the prepared
  application, week text and Entry evidence gains.
- Skipping the strict decode of archived slots that do not contain a wanted
  Finals match would save most of the remaining admission time. It also removes
  a validation that happens today, so it is not implemented and needs an owner
  decision.
