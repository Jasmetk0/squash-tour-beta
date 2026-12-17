# Phase 10J · opt-in semantic development RNG with signed automatic Entry

This is an isolated experiment, not a change to the default development RNG,
migration of any stored Run, or acceptance of the broader Entry portfolio.
The exact signed staged-auto runtime base is `366a0a0270ef800d004f6e5b80247ec7428e858e`;
the Phase 10H/10I opt-in source lineage is
`677216f3a91a4ed0599d38fda9d19e51e1cac950` /
`c7f910fb014e18c439497d6e04b32ed1cd2d44d0`. The adaptation uses the current
pure Tour bootstrap, still defaulting to the recorded original policy.

## Proof

A fresh reviewed W52 package and the same 72 generated players are signed
into two disposable SQLite stores by the real CLI for each format. The only
test-injected variation is the stream supplying the UUIDs of new Saves at the
Admin service boundary. The harness does not choose entrants or mock Entry,
Draw, matches, or persistence. It uses the real HTTP Preview/Execute/Save
flow: W1 schedule, W2 publication, W4 Main close, W5 Qualification close,
W6 Draw, W7 play and W8 rankings.

For each pair the comparison includes the **full AI decision/self-perception
batch digest**, all applications, source decision hashes, timing and priority
tokens, the complete approved field, actual final qualifiers in the Main
opening, weekly development and Health/lifecycle/ranking values, and full
match inputs, scores, rallies, timeline, stamina and physical effect values.
The named projection exclusions are only links to signed evidence objects
(e.g. receipt-specific IDs and signed fingerprints, not scores or decision
digests). Those identities remain untouched in each database. Both arms are
reopened and independently replayed without an anchor in a separate process;
the exact SQLite digest is unchanged by audit. Save IDs, final checkpoint
and ranking hashes, and signed match anchors differ as expected.

| Native staged format | Signed Main / Q applications | Played matches / rallies | Actual qualifiers | Ranked awardees |
| --- | ---: | ---: | ---: | ---: |
| 4 Main + 4 Q | 27 / 17 | 6 / 349 | 1 | 7 |
| 8 Main + 4 Q | 29 / 16 | 9 / 408 | 2 | 10 |

Each arm through W8 verified 16 independently regenerated signed commands and
16 successors to the shared signed genesis. The exact W4 Official ranking
and full Draw field evidence were still identical, while after playing the
W8 signed evidence was distinct. Sporting projection SHA-256:
`6ce97c6e88eff2ad1cae7470740e576db936d97561317964b8706af6c1f0dbb1`
(4 Main), `e7e13dc5e35fbdfeae41eef4d2f20ee53b378ad3c618733db3d24e0aa6738ec9`
(8 Main).

The third 8 Main arm used a separate ID stream and replaced three batched
slots with real individual `next-match` commands in reverse order. It
returned the same complete sporting projection, with 21 rather than 16
independently replayed commands and the same 16 signed successors.

## Recurring two-Edition Portfolio

This separate composition also carries the generated same-site Portfolio from
`7488fead20365b72284de208d8f8c6ea01617ad6` and the conflict-safe Draw guard from
`7efd82a5fdc235be8c82e5e1c8ba320d34858ac5`. The two independent opted-in cohorts
each execute all eight time-ordered decision slots in W3–W6. Both real
fields play qualification and Main in W9 and are ranked at W10. The full
choice batches, originating application evidence, field assignments,
qualified Main entrants and complete sporting projections are compared.
An entirely separate cold OS process asserts the W10 published evidence;
another independent process replays exact signed history without an anchor.
Neither operating-system reopen nor audit writes a new signed Save.

On exact composed code `2198299084f4470e329d79432878c2eeb0561f02` (Linux
Python 3.11.18, SQLite 3.55.0), both arms had the same signed genesis,
`saved-revision-77af31f5c0d88623e830ecfe1a37e7dd`, with 12 matches and 542
rallies per arm, and replayed all 30 commands/30 signed successors each.
The complete common sport digest is
`df3862389dd7c36344d26be2bdeba1a9cd115e9cf98c3bc73633b1a4fffeb4b5`.
Each closed SQLite file is 2,646,016 bytes and the hashes differ as intended:
`d0cf2663384c4ea07ffa9b700b6a2ed935200da459959b602e12958ecbd2b946` and
`622ad6562e4af85624ab31e8f74fafdfad6377c8a4efe15e66f4ecaea4fcb60f`.
This targeted pair took 102.861 seconds including both reopens and audits;
this is reproducibility evidence, not a performance A/B. The earlier
Portfolio control, without the explicit common-site field in the source,
used a different signed genesis and had 633 rallies per arm. Those are two
distinct inputs, not evidence that the two Save streams diverged.


## Reproduce

The staged suite plus the unchanged v1 controls and kernel checks passed 13 tests; the exact conflict-safe Portfolio pair passed one additional test.

```sh
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q -s \
  tests/api/test_gen2_semantic_rng_auto_entry.py \
  tests/api/test_gen2_native_auto_entry.py \
  tests/domain/test_calendar_sporting_week_kernel_equivalence.py
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q -s \
  tests/api/test_gen2_semantic_rng_portfolio.py
```

This does not establish parity across arbitrary branch identities, general
travel and multi-Edition conflict arbitration or a full season using automatic Entry,
Windows, or reference ATP/FAX. It must not be used to select a new default.
