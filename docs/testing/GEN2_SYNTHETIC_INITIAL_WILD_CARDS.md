# Generation II: explicitly reviewed synthetic initial WC/RWC

This is an experimental **initial Draw** lane for one reserved WC slot on
the existing same-week generated four-player Main Q/Main Portfolio. It does
not add approvals to Managed Admin or Viewer, automatic WC selection weights,
a default availability policy, a post-Draw replacement, or a sanction.

A generated Edition can supply `synthetic_initial_wild_cards.v1` explicitly
with one nominee, ordered reserve identities, a complete reviewed
available/unavailable partition for those identities, and recorded operator
label and audit reason. Legacy editions omit the field and still reserve
zero WC slots. The live Draw checks that the nominated identities belong to
this Run and that everyone explicitly marked available is still an eligible
professional in the owned roster. It cannot infer an availability outcome
for an unidentified player or claim this package is a source of general live
availability in non-synthetic seasons.

The single shared `TournamentWildCardAuthorityBuilder` resolves the initial
allocation from the sealed Entry Field at Draw. A nominee already accepted
directly takes their direct place, and the first reviewed available reserve
is allocated the reserved slot, without a separate acceptance command.
A reserved candidate not selected is not consumed. Reserves known unavailable
are skipped for this Draw and excluded from ordinary admissions for the
same Edition; unresolved WC or incomplete Qualification fails
closed in this lane, without inventing a fallback. The canonical authority,
ordered reviewed availability remaining at this instant, adjusted Q entrants
and Draw are in the same authenticated receipt. The loader independently
reconstructs that receipt and Draw Input binding. Overlap checks use the
effective Main and Qualification participants, not the pre-WC applicant field.

This test uses generated profiles only. It does not show continuing
availability after new sporting/travel activity, released-slot reshaping
after Draw Freeze, or any special tournament's real-life WC policy.
