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
| `SQUASH_GEN2_TERMINAL_DIGEST_REUSE` | `1`, `verify` | A finished Edition with equal, freshly hashed content is not encoded again by confirmation and publication. `verify` needs the model encoder of #2381 and refuses to run without it. `1` was inert without it until 30 Dec 2026, now it compares a strict text of each match instead. A Replay uses it without the switch, `0` turns it off. The point awards of such an Edition are kept with it. |
| `SQUASH_GEN2_PREPARED_APPLICATION_REUSE` | `1`, `verify` | Execute applies the exact private result its own Preview computed. |
| `SQUASH_GEN2_WEEK_TEXT_REUSE` | `1` | A transition stages the week text it has just encoded for the checkpoint fingerprint. |
| `SQUASH_GEN2_SHARED_FIELD_SETS` | `1`, `verify` | Models of decoded and accepted events share equal `__pydantic_fields_set__` objects. Memory only. Needs the rebuilt native extension. |
| `SQUASH_GEN2_ENTRY_EVIDENCE_REUSE` | `1`, `verify` | Draws and the first Entry slot of a week keep small facts of earlier decision receipts. Every use reads and authenticates the receipt rows again. |

Without a switch: archived Finals matches are decoded in memory scopes that
end with each archived event, `canonical_hash` uses the step's configured
canonical writer, and the live path uses the model encoder when present.

## Method

FAX v0.3, 1,040 players, seed 2030001, `planned_seasons=2`, one slot worker,
native canonical writer, #2367 and #2368 enabled on both sides. Both sides
start from copies of the same SQLite file and run at the same time on the same
4-CPU Linux container. A is the unchanged base. B is #2379 with the switches
1–4 **merged locally with #2381** (`a99d4705`), so B includes the gain of the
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

S1 W35, 13 commands, one pair: 63.0 → 33.7 CPU s (−46 %), Draws −74 %, Entry
decisions −60 %, confirmation −80 %.

All identities were equal in all five pairs. Peak RSS was equal within 5 %.

**Season identity.** The base engine replayed S1 W1–W14 (155 commands) and S1
W54–W61 with Finals (29 commands) from the Saved states of the accelerated
career. Every revision root, result hash and digest was equal. S1 W15–W53 was
not replayed, apart from the W35 pair.

**Finals admission, S1 W55** (18 commands from W54): peak RSS 8,096 → 2,765 MiB
with equal identities, one run each. The step's memos kept every decoded
archive slot alive. The admission still takes about 85 s, nearly all of it the
strict decode of about 83 archived slots.

**Recovery of the resulting career** (S1 W9, 145 revisions): the unchanged base
engine reopens, audits and Restores the career produced by B. Base and B give
the same HEAD root and the same restored root `2fc3176a6d80aeeb…`.

**Memory of an open checkpoint** (`SQUASH_GEN2_SHARED_FIELD_SETS`, S1 W15):
on the composition with #2381 (`e798d75a`), 26 commands of W15–W16, two pairs
in opposite start order, equal identities.

| | off | on |
| --- | ---: | ---: |
| Peak RSS of the process | 6,333 / 6,346 MiB | 3,685 / 3,684 MiB (−42 %) |
| CPU of the commands | 64.4 / 66.7 s | 76.0 / 69.2 s (+18 / +4 %) |

The #2381 author measured the open alone on `e6ca2883`: W14 peak 5,248 → 2,990
MiB and 35.6 → 46.6 s, S2 W6 2,341 → 1,905 MiB and 79.7 → 94.8 s, one run each.
Sharing itself takes about 2.3 s of that. The rest is unexplained; scattered
free memory with worse locality is a guess. Treat the switch as a trade of time
for memory, not as a speed-up.

The checkpoint window of W15 holds 4.45 million models. Their field name sets
take 2.1 of 4.3 GB and have 77 distinct contents. Continuous runs over W15–W34
and W35–W53 without the switch peaked at 6.7 and 6.4 GB. They were not repeated
with it.

## Checks

- 1,684 tests of the affected domain, application and Gen II modules pass.
- Real careers in the complete `verify` mode: FAX benchmark runner 2/2, native
  Entry Portfolio 7/7.
- An independent review of the first package found three defects, all fixed: an
  L2 runtime could reload itself in the middle of an application, one older
  test needed a sibling method, and `verify` was silent without the encoder.
- A second review covered the memory package and found three more, all fixed:
  the switch was resolved only after the journal write, a reload kept the old
  shared sets, and decoded events were not shared.

## Limits

- No complete season was measured, and nothing was measured on Windows.
- The figures of B depend on #2381. #2379 alone keeps the prepared
  application, week text and Entry evidence gains.
- Skipping the strict decode of archived slots that do not contain a wanted
  Finals match would save most of the remaining admission time. It also removes
  a validation that happens today, so it is not implemented and needs an owner
  decision.

## What is left

- The remaining cost outside MatchEngine is spread over items of at most a few
  percent each: Draw plan rebuilds 3–4 %, the end-of-step collection 6 %, blob
  compression at Save 7 %, the first decode of a decision receipt. MatchEngine
  is 55 % of the slot commands in S2 W1–W4, so #2375 is now the larger lever.
- An open checkpoint still keeps full rally and stamina detail of all matches
  in its window. After sharing the sets, the model dictionaries and floats are
  the largest part. A compact in-memory form of finished matches would be the
  next real step for memory, and it is a design change.
