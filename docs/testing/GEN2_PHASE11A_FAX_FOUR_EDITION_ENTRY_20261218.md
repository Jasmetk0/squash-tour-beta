# Experimental FAX Setup: separately reviewed four-Edition prestart Entry

This is Stage 6 of the separately versioned WT-001–004 release-test setup.
It does not modify the paired setup or the existing W2 witness. It requires
the exact current Stage-5 four-Edition Saved revision and root.

Use `preview_reviewed_four_edition_prestart_entry(store, *, run_id, branch_id,
expected_head)` and `confirm_reviewed_four_edition_prestart_entry(...,
expected_review_fingerprint)`. The preview replays the prior setup,
requires the exact stock FOLLOWING plan digest from the owned History, and
uses the shared detached historical Entry proposal. The caller cannot supply
decisions, dates, validation or application rows, a changed roster, policy, or
tuning overrides. The separately versioned receipt binds the History step,
exact Lifecycle, complete stock decision/validation/submission and Calendar
audit components, slot/verdict counts, and the exact stock FOLLOWING digest.
Confirm writes those four changes atomically and replay independently
rederives them. The original Stage 5 and all earlier Saved envelopes remain
untouched.

This setup ends at Stage 6. The paired Entry APIs cannot consume the new
History and the original Draw writer refuses this new Entry kind. It does
not adopt or create Draws, execute Wild Cards, activate the Tour, start
sporting state, or manufacture late authority for an existing W2. There is
no default or policy change.
