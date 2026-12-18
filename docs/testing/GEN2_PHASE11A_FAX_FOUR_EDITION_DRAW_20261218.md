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
