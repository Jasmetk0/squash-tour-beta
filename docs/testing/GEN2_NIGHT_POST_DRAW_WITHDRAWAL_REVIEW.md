# Native post-draw Main withdrawal review (read only)

For parentless, same-week **ranked native Entry Portfolio** Q/Main, the managed
and dedicated Gen II Admin APIs can review a concrete immutable first-round
Main Draw position. No withdrawal or replacement is applied. This uses the
exact current Saved Branch HEAD, exact Draw fingerprint and the one physical
Main slot index. A Working Draft, foreign Edition, wrong Draw, stale revision,
duplicate selector, fork pointer or expired Edition cannot substitute facts.

`GET /calendar-tour/post-draw-withdrawal-review` on the existing branch route:
`expected_revision_id`, `edition_id`, `physical_slot_index`,
`expected_draw_fingerprint`. See schema `gen2_post_draw_withdrawal_review.v1`.

- Inherited qualification evidence and unsupported historical/nondrawn profiles
  are deliberately out of scope. No Viewer read projection is added.
- A direct occupant or the actual canonical Qualification winner is derived
  from the frozen bracket and Saved real matches, never a caller-selected
  player. The existing Main-scoped cutoff authority separates an open cutoff,
  a prospective W/O after the player actually played and won in Main, and an
  already eliminated player. Playing Qualification alone does not close the
  Main cutoff. Empty/incomplete Q slots do not acquire a player.
- An optional Lucky Loser **order**, not an offer, is built only when the exact
  full Qualification completed with actual ordinary finishes and all loser
  ranks exist in the exact Draw ranking authority. It uses stored match
  evidence and existing ordering rules (Master 15.8–15.10). Retirements,
  structural BYEs, unranked candidate ordering and other unsupported evidence
  block the order; no rank, played match, current availability or acceptance
  is fabricated. Only the exact preview evidence is fingerprinted.
- There is **no** executable command, no inferred Draw Freeze/Redraw Cutoff
  calendar, availability checking, field or slot mutation, sanction or awards
  calculation. Existing canonical native binding verifies its original Draw,
  exact source plan and played result topology. Versioned successor binding
  and replay are prerequisites to actual replacement; the next vertical slice
  must bind an explicit repair-policy/availability/acceptance ledger before
  any mutation. This is not a PR, WC/RWC allowance, or W/O executor.

Local evidence uses real loopback HTTP, actual MatchEngine Qualification/Main,
disposable SQLite, clean-revision reread across restart, and independent
unchanged-history replay. Scoped tests in
`tests/api/test_gen2_post_draw_withdrawal_review.py`.

Verified two actual local HTTP/SQLite tests on Linux, including managed
read-only wire access, ordinary Qualification and Main play, cold restart and
exact 22-command anchor-free replay. No hosted Actions or protected data.
