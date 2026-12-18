# Phase 11A: finish and confirm both W1 Editions in a native FAX test Run

This proof advances only the **reviewed generated release-test** career from
the [first W1 slot](GEN2_PHASE11A_FAX_W1_FIRST_PLAY_20261218.md).
It does not advance an archival/private FAX, certify a production package or
turn on this experimental route by default.

## Route and invariants

`FaxW1CompletionRuntime.open` requires the exact clean Saved head and a
complete independently replayed starting authority. The earlier opt-in
`FaxW1PilotRuntime` still stops after one slot. The completion mode admits
only the next real global match slot from the two reviewed W1 Draw plans.
Each applies ordinary sporting rules, requires all scheduled matches to
be accepted, and gets its own authenticated Save. Both tournament results
can be confirmed only after the actual W1 slots are exhausted. The result
proof compares actual ordinary edition points contributions and the full
match checkpoint; it cannot change the active week, publish a new Official
ranking, Restore or Fork.

## Expected-input contract and actual saves

- Independently sealed input: revision 12
  `gen2-saved-phase11a-actual-slot-1`, root
  `261f476a1d6417c9f6f028b4c24dd7b29e0bc9a699c3403bd630f0ad37043ac9`,
  SHA-256 `9f87a499c3c0498e39af97db1f0e8c711f73e5ed9bd2486e6f7893c22f93578e`.
- Actual match counts: W1 slots 1–8 = **16, 12, 4, 24, 16, 8, 4, 2**.
  The two separate confirmations produced **36 and 52** result contribution
  records, respectively. These are not new Official ranking rows; W1's
  published ranking stayed identical.
- The disposable copy retained all 12 original full signed headers; the
  terminal Saved revision 21 was `saved-completion-confirm-2`, root
  `b17f202fb43793c59a43827d405bc343dd4fad38f9dec8111188829a08a2143f`.
  No Draft remained. SQLite integrity and foreign key checks passed.
- Ten focused policy/authority tests passed on the exact code, including
  recovery refusals, empty/foreign/partial slot, premature result and
  changed contribution/publication controls. These are smaller controls in
  addition to the actual generated 1,000-player SQLite execution.

## Cold independent proof

A new process in SQLite read-only/query-only mode replayed all nine setup
revisions and **12 exact commands**, without an anchor, through the final
Saved root. The eight slots had **86 distinct played matches and 4,577
rallies**. The sealed input's SHA-256 stayed unchanged. Final primary
14,307,328 bytes, SHA-256
`d2f229f66bb9e54908567126f908a97b94a9f31e5ef29a0a58e718e5cd0ec537`.
Admission, seven new match slots, two result confirmations, store checks
and the fresh-process replay together took **256.18 s**. No A/B speedup is
inferred. The source and test are Linux only.

The next independent milestone is one ordinary W1→W2 Week Transition.
It is not covered here. The proof does not authorize later W2 Edition
sources, a full season or a change to the default RNG policy.
