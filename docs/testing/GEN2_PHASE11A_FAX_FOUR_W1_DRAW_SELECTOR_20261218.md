# Internal four-Edition FAX W1 Draw selector

A pilot can explicitly import `four_w1_adoption_inputs`,
`four_w1_required_draws`, `four_w1_plan`, and `FourW1SavedDrawService`
from `experiment_gen2.fax_four_w1_draw`. No default route or ordinary
paired selector uses them. There is no write path or sporting activation
in the selector. The service only supplies the frozen stock plan to the
otherwise unchanged production adoption reducer.

The caller supplies the existing `AuthenticatedFaxW1Draw` attestation
after full runtime validation/replay. The selector pins exact original
owner, head, competition root, Draw and Run Package, and the stock
FOLLOWING digest. The ordered due set is WT-001, WT-002, WT-003;
the W1 playing set is only WT-001/002. WT-003 must have a reviewed
W2 play date and is preflighted from the unassigned source through the
stock Saved Draw reader and Canonical Knockout Feeder freezer.
WT-004 is outside this W1 boundary.

Review is allowed only at an actual Saved zero cursor with no sporting
events or unsaved commands. A consumed binding is checked by re-reading
its actual earlier allow-listed same-owner Saved header, its physical
Tour/checkpoint manifests and Package, reconstructing the same stock
plan, and comparing the typed binding and Draw. The helper does not
replace the current cursor with zero or derive a consumed source against
the latest head. No post-slot review is supported.

For independent replay, the runtime supplies private
`_four_w1_replay_chain` as a tuple from the authenticated actual physical
tip, with `_replay=True`. The selector validates its immutable headers
and link digests, accepts only the unique exact historic runtime head
and its ancestor suffix, and neither moves nor pretends to move the
physical Branch. In live preflight the selector instead checks the
current physical head directly. Neither path trusts persisted readiness
flags, substitutes a future replay head, or claims game acceptance.
