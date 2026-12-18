# Experimental FAX Setup: reviewed Draw Package for four Editions

Use `preview_reviewed_four_edition_prestart_draw(store, *, run_id, branch_id,
expected_head)` and `confirm_reviewed_four_edition_prestart_draw(...,
expected_review_fingerprint)` only on the exact owned four-Edition
Stage-6 Entry Saved HEAD and root. The separate Stage-7 receipt uses
the existing `propose_fax_prestart_draw` and stock `build_draws`, retaining
the exact original owned Package, timing, allocation and evidence checks.

The output has two prestart canonical Draw records (WT-001/002) and exactly
two **unassigned** following fields (WT-003/004). The latter contain
the approved due time, frozen field, existing WC evidence and seed only:
there is no assigned bracket, Draw Input or result. The Stage-7 review
binds the exact FOLLOWING digest and both ID sets as well as the original
source payload, Entry receipt, allocator position and output fingerprint.
The exact Edition ownership, dates, field and WC evidence membership are
checked independently. The receipt is rederived on replay from the first
six unchanged Saved revisions.

No Draw is adopted or executed and no W1 or later sporting results are
created. This branch ends at Stage 7: it does not initialize Health,
activate the Tour, start a season, or authorize gameplay. The paired setup
continues using its original APIs, receipts and defaults.

## Actual generated 1,000-player setup proof

On a disposable copy of the exact Stage-6 primary
`10f674c2aa3a6adae36c53b802f595194d7f98a12694a3541b4bc372a54fae2c`,
the stock builder appended **12 original package records** (2,831 →
2,843 total). The persisted WT-001/002 rows are the exact materialized
opening Draw sources. WT-003/004 are the exact signed unassigned fields
and Wild Card evidence only: neither row contains `draw` or `draw_input`.
No runtime adoption occurs at this stage. All six earlier headers and the
existing portion of the Package matched exactly.

Independent query-only replay in a fresh process with stock ORM imports
forbidden reconstructed the six setup commands without an anchor.
The closed Stage-6 input SHA stayed unchanged; SQLite integrity/FK checks
passed and no Working Draft remained. Preview, Confirm and cold verification
together took **104.65 s**, no performance comparison.

- Stage-7 head `saved-revision-f7b80d4d6687cead48f994fcd9fa0d79`.
- Root `bb8a8230a8322c49bd543f460c33ab5793c5febaeafccfbfe51f0192d7af9e9b`.
- 4,972,544 bytes, SHA-256
  `3f57156cff4d31ec2512ad460604252b1f7d28dff326ab7bfd95f968e83f8686`.
- Thirty-two focused controls also passed. Future Health/activation and
  competition are outside this signed Stage-7 proof.
