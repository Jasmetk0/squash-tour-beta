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

## Actual generated 1,000-player setup proof

On a disposable copy of the exact four-Edition Stage-5 sealed primary
(`f1a4bb22ae6cf6eab156e362bee5ed230deb3e7dd18dc20f8dab84378c8cd5e5`),
the stock proposal produced **5 decision and validation slots** and
**1,838 authorized application submissions**, not accepted Draw positions:

| Edition | Native validated submissions |
| --- | ---: |
| WT-001 | 562 |
| WT-002 | 196 |
| WT-003 | 521 |
| WT-004 | 559 |

The exact Preview was confirmed; a wrong Preview fingerprint changed
nothing. All five earlier signed headers were byte-equivalent, SQLite
integrity/FK checks passed, and no Working Draft remained. The shared
Draw-prerequisite reader independently authenticated all four Editions'
submissions from the original decisions/validation rows and Calendar
audit. That reader did not produce or adopt a Draw.

A fresh read-only process, with stock ORM imports forbidden, replayed
the five setup commands and compared the exact terminal head without an
anchor. The original Stage-5 input digest stayed unchanged.

- Stage-6 head `saved-revision-bd3e529a556e2b09ab7218cd8924eba0`.
- Root `94563e8948aedbf79e7455763657997d19bd732b3de9eced9cd3c124d241f46e`.
- 3,690,496 bytes, SHA-256
  `10f674c2aa3a6adae36c53b802f595194d7f98a12694a3541b4bc372a54fae2c`.
- 82.61 s for Preview, negative control, Confirm, checks and cold replay.
  Twenty-three focused boundary/review controls also passed; no
  performance comparison or sporting success is asserted.
