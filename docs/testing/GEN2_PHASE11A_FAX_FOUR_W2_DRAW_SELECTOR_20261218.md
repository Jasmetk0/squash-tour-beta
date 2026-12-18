# Internal four-Edition FOLLOWING W2 Draw preflight

This is an unexposed helper for the exact stock reviewed FOLLOWING release-test
fixture, not the existing paired W2 lane. It cannot create a transition,
authorize W2 play, publish Entry, add another source, or change defaults.

After the independent four-mode runtime has replayed and authenticated the
actual W1-to-W2 transition and its immediately published W2 head, install
the usual runtime-owned `AuthenticatedFaxW1Draw` and also a private
`AuthenticatedFaxFourW2Draw(owner, wt003_w1_source,
w1_checkpoint_fingerprint, publication_head)` referring to the exact same
current owner object. Its W1 source is the actual prior cursor-zero Saved
head/root to which WT-003 was adopted; its W1 checkpoint fingerprint comes
from the authenticated source. It must not be a tuple reconstructed from a
late decision or a raw persisted readiness flag. The owner's reviewed head
allowlist includes the earlier W1 source and the actual W2 publication/current
head. In replay, supply private `_four_w2_replay_chain` from authenticated
physical current-tip lineage; only ancestors of the exact reviewed runtime
head are eligible.

`four_w2_required_draws`, `four_w2_plan`, `four_w2_adoption_inputs` and
`FourW2SavedDrawService` are otherwise shared-shape read/preflight helpers.
The selector requires actual Saved S1 W2 with cursor zero, the original
W1→W2 transition and corresponding Official ranking, and no W2 slot or
pending unsigned commands. It reopens the exact earlier WT-003 physical
W1 source through the unchanged stock Saved Draw reader, checks its
retained owned binding and Draw, and expects this Edition to play W2.
WT-003 can **never** receive a fresh Draw in W2. The only fresh W2 review
is WT-004 at the exact W2 publication head, and its reviewed planned
play week is W3. Any later consumed WT-004 binding is checked against
that same actual earlier W2 head. If the stock readiness check sees
a genuinely pending live Entry step, the selector refuses to proceed.

No new receipt is synthesized. The fixture timing, stock feeder and Draw
builders, ordinary adoption reducer and existing paired modes are unchanged.
These focused controls do not certify a complete real W2 transition or slot.
