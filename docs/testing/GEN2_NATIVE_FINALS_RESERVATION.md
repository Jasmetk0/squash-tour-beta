# Native package-owned Finals reservation (candidate)

## Scope

A new optional `native_finals_reservation.v1` entity in the existing native Entry
Portfolio Category Package freezes one same-week hybrid groups + knockout Edition,
its announcement, exact Run-clock Race cutoff, eligible categories and direct
event IDs, capacity, seed placements, group/KO slot geometry, formats and ranking
points. It carries **no** ranking snapshot, selected field, Draw or result. The
existing ordinary-only package and its source/portfolio fingerprints are unchanged.
The new composition uses explicit `native_entry_portfolio_source.v2` evidence.

The FAX v0.3 adapter `build_fax_v03_portfolio_document` compiles all 76 owned
entities (75 unchanged ordinary sources + one Finals reservation) from the reviewed
reference plan, using dense global slot numbers, not physical day numbers. Existing
provisional seed placement and seeds are explicit inputs, not new universal rules.
The existing ordinary-only benchmark path remains unchanged; do not mistake it for
this 76-entity candidate.

The existing signed Schedule command appends the reserved group Edition under
real Run/Branch owners. Its receipt pins the reservation fingerprint. The existing
Week Transition announces it along with the other Editions. The runtime verifies
the immutable package, exact schedule receipt, ancestry, week, complete inert
authority and its presence on reopen; the reserved Finals does not enter ordinary
Q/Main application windows. Manual roster/Draw/other edition mutations are
rejected. Advancement at the cutoff stops explicitly until authenticated Race
admission is implemented; no Finals match, Race points or ranking publication is
fabricated. The Admin returns the same blocker. No migration of old saves.

One v1 hybrid reservation per portfolio is supported. A later slice must authenticate
the cutoff Ranking and actual confirmed awards, freeze Race and participant
selection in Saved authority, integrate group Draw/slot ownership and ranking
publication, and add real L5 MatchEngine + Save/restart/Restore/replay evidence.
Multi-season/per-format generalization and official seed calibration remain open.

## Integration bases

This branch is based on #2312 exact head `1f007fcceb11889bf264fa338c4f35c8b0a0eada`,
which includes #2311. The integration commit
`88c29000f431eb146a5681dda1d336dc1b7d55ae` copies disjoint exact blobs from #2313
(`914eec07f2218a94af17920f22f91a784f38d475`) and #2314
(`1c1e87b8fb1198b694779c1ffe46cf47b4b1e586`). Source PRs must not be merged
independently into the same integration candidate. #2305 remains its stacked
implementation base. No merges or changes to buuk.

Prior isolated evidence: #2311 439 passed; #2312 34 passed (including Restore);
#2313 3 passed; #2314 46 domain + 2 actual 15-match + 2 mixed-format restart
cases passed. None of those runs certifies this new combined head. Focused
verification on this head must include the actual generated L5 Schedule,
announcement, restart, cutoff rejection and replay, alongside unchanged
ordinary portfolio and reference package contracts. No private career is uploaded.
