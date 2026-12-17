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

## Managed Admin

The experimental Managed Admin now surfaces the same read-only review on the
selected supported Portfolio Edition. The authenticated Saved Tour inspection
advertises its Saved root, Draw fingerprint and physical Main positions. The UI
uses those selectors and verifies the returned Run, Branch, snapshot, revision,
root, Edition, Draw, slot and Main cutoff. Switching Edition or slot and reloading
or mutating the Tour discards the old display, including late replies. This view
does not determine eligibility, availability, Freeze, or any replacement; it has
no write or Apply control and is not exposed in Viewer.

The opt-in local Chromium test
`test_managed_browser_read_only_candidates_from_saved_qualification` first
plays and saves Qualification on a new generated Portfolio through the managed
runtime. It then verifies the qualification order in the built Managed Admin,
checks that changing Editions removes the pinned result, observes zero browser
writes, and confirms identical Saved inspection/snapshot afterward. Run after
`npm run build` with `SQUASH_MANAGED_BROWSER=1` and an available Chromium.

## Experimental detached successor authority

For the first Direct Main vacancy after a fully played ranked Qualification
and before any Main play, the review may now include a
`repair_anchor_fingerprint`. This is a digest of the exact signed Saved
revision/root, original Edition and Draw, physical slot and player, actual
Qualification receipt set, ordering, cutoffs, and global slot cursor. It is
not proof that Draw Freeze occurred or that anyone accepted. Inheritances,
qualifier placeholders, seed-cascade, wildcard vacancy and the multiple
vacancy case are outside this first successor authority.

`native_post_draw_successor.prepare` uses that anchor and requires separately
authenticated, persisted Freeze activation and an explicit prefix of player
decisions. An earlier unknown candidate cannot be skipped; a decline or
unavailability is not a sanction. The implementation uses the existing
canonical Draw builders to construct two detached, chained revisions:
the exact physical slot becomes LL1, then the first accepted and available LL
takes it without a seed. All other slots, Main topology, Q and prior Save
remain intact. Tests use actual saved match receipts and simulated operator
witnesses with explicit fingerprints; the runtime does not sign, publish, or
accept these witnesses yet.

A write still requires a genuine source for a signed global-slot Freeze
activation, a signed decision/availability stream, and a versioned active
Main projection plus split replay context. Canonical existing Qualification
receipts and seeds remain bound to the initial Draw, not to the revised Main
projection. The result is neither a command nor an authorization to play or
publish a revised Draw. There are no changes to simulator scheduling, saved
schema, default policies or ranking publication.

The separate detached Main projection retains the existing MatchEngine seed
derivation and original Q source. It runs the canonical feeder reducer with
the filled Main topology only after verifying the exact original Qualification
receipts and unchanged executable nodes. The first Main match containing the
withdrawn player instead contains the accepted LL; comparisons preserve every
Q winner, all match IDs, and the original seeds. It neither writes a new
feeder binding nor exposes a product action. An accepted future Main record's
new version/Save binding remains part of the production transaction design.

## Optional signed process-window source

An explicitly configured generated same-week Portfolio Edition can now
include `synthetic_post_draw_windows.v1`, with distinct increasing physical
slot positions for Qualification and Main. Existing packages omit the field
and keep their exact encoding and hashes. The narrow recognition lane requires
the final configured Main window to coincide with this Edition's actual
Qualification slot before Main; it never equates the slot cursor with an
unrecorded boundary and never defaults process windows for other editions.

The internal repair review can reconstruct an activation from the sealed
Edition config and the exact completed, same-scope Saved GlobalSlot under
the original Draw. It validates the package fingerprint, position and slot
authority. Before Save, when a boundary was not recorded, or for ordinary
packages, there is no activation in scope. This is read-only and intentionally
not a frontend or scheduler capability. No signed LL willingness or travel
decision is invented; the acceptance prefix remains unavailable on ordinary
runs. Any caller proposing a live revision must obtain that independent
evidence and implement append/replay activation before exposing a command.

## Candidate facts: detached proof, not an operator command

Master §15.8 gives player AI the willingness decision and requires actual
availability. Manual entry and Reserve Wild Card authority do not license an
Admin to make a post-loss LL response. Consequently there is no product
issuer, submit route or Ledger write for this iteration.

The internal verifier builds an availability prefix from independently pinned
statements of the Player AI source and the actual scheduling source. Both must
name the exact Q loss, candidate priority, Saved repair anchor, Freeze
activation, observation slot and intended first Main slot. A positive row
needs two separately sourced receipts: explicit acceptance of this exact offer
**and** actual availability. Willingness to stay as a reserve is not acceptance. Being
ranked, not being seen in another draw, or proving only one statement is not
enough. Earlier candidates must have factual decline/unavailability; never
skip an unknown candidate. Evidence that is unpinned, reused, from a different
slot/position, or asserting Admin as the issuer fails closed. A refusal here
is not a confirmed commitment, absence, sanction or ranking event.

The test uses actual signed Q and Freeze data in a generated career, with
synthetic stand-ins for the independently authenticated factual receipts.
Production still needs real issuers and a trust/persistence boundary; the
offline verifier cannot authenticate a digest supplied by an outside payload.
