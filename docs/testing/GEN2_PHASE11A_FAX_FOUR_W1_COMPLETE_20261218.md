# Phase 11A: complete W1 without consuming the future WT-003 Draw

On the reviewed four-Edition, generated 1,000-player Run (not the older
two-Edition W2/Restore witness), completed slots 2–8 using the stock
scheduler and confirmed WT-001 and WT-002 individually. The exact
prior WT-003 Draw, already adopted at its approved W1 position for W2,
remained byte-identical and not played or confirmed. Its canonical
adoption identity is recorded in the historical field named
`played_saved_head`; this is not evidence that a match took place.
Actual matches and completed tournament proof are checked separately.

- Total W1: **8 slots, 86 distinct actual matches, 4,577 rallies**.
- WT-001 and WT-002 confirmations produced **36 and 52** exact stock
  ranking contributions respectively. No new Official ranking was published
  in this suffix. WT-004 had no active/adopted Edition in W1.
- Input sealed first-slot Saved root
  `829fd5cc9109bb6e84ad8dd3dbc163dee2c041d3c3e1d1f7f48b41849c5a5a0d`;
  exact input SHA-256
  `64082a6343a07006aaeb36c2acbbf547afd561f15d344cd81f5d9b04d509330b`.
- Final W1 Save `saved-four-completion-confirm-2` at sequence 22,
  root `377eab0bd6b15fa2a6a82f357cb447218522e82fd4fe6f489be8d146bcfcfafa`;
  output 15,876,096 bytes, SHA-256
  `0b3932e6d967b484d558c6de65f3057f08d6debfebb17ae68d181488e3593a19`.
- All 13 earlier headers were exact. SQLite integrity/FK checks passed;
  no Draft. A fresh query-only process replayed nine setup revisions
  and **13 exact commands**, with no anchor and unchanged input bytes.
  Full isolated exercise: **252.46 s**. Focused policy controls also
  cover early confirm, forged future Edition bytes, and prohibited
  changes to ranking, scheduler or time.

This experiment completes only W1. A separate exact stock W1→W2 transition
is needed before WT-003 competition. Nothing here opens the ordinary
product workflow, covers WT-004 play, or establishes a season benchmark.
