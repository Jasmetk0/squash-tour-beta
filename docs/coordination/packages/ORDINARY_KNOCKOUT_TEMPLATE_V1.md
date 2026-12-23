# Ordinary knockout template projection V1 (23 Dec 2026)

**Draft; native integration and rights gates remain HOLD.** Implements a first
shared Python domain component following #2258 and review packets #2397, against
`buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68`. No changes to existing draw schemas, historical Saved data,
source packages, current default policy, API or integration candidate. No copied
historical player, match or entry records: all test vectors are synthetic,
based on the #2258 prior probe and geometry-only longitudinal witnesses.

## Contract

`OrdinaryKnockoutTemplate` is a frozen exact revision, with explicit Main real
entrants, direct seats, Main WC, other reserved seats and BYEs, independently
specified Q section real capacities, Q WC, Main seeds and a versioned Q seed
count policy. Unknown values do not become zero. An Edition pins ID, revision
and fingerprint; changed content even at the same revision rejects the old
binding. The projection preserves content and separate Edition identity.

Uses existing `TournamentEntryFieldCapacity`, `bracket_capacity` and canonical
draw input functions, not a new Draw algorithm. Equal padded Q sections are
supported by the existing v12 schema (physical slots do not expand admission).
No-Q uses the ordinary existing initial input. Unequal sections, other Main
reservations, Q WC authority, noncanonical Main seeds, and template-specific Q
seed policy explicitly return blocker codes and **no native input candidate**.
A versioned fixed Q count remains blocked even when its nominal count equals
Master: short-field allocation and historical replay have not been implemented.
For a canonical Master Q policy, an inconsistent supplied count remains a
visible conflict. This records the newer owner decision without silently using
a FAX count for ATP or weakening historical schema checks.

`initial_entry_capacity` / `initial_draw_input_schema` are compatibility hints
for the exact nominal full field, never an approved or persisted authority.
Actual Entry, WC, ranking snapshot, seed policy, Draw, award policy,
schedule, source/evidence and approval must pass their own boundaries.
`sporting_execution_ready` is always false.

## Tests

`PYTHONPATH=src python -m pytest tests/domain/test_ordinary_knockout_template.py`

33 focused pytest cases (13 geometry vectors, cross-edition reuse/fingerprint
checks, seven compatibility blockers, seven invalid inputs, corruption guard
and four actual ranking/Entry/Draw/W52 schedule-plan checks). Test inputs
cover Main28/32/48/56/96/128, no Q, single-round Q, padded Q, and equal vs
unequal sections. No match engine, Save, Replay, publication or native Gen II
career execution in these domain tests. Prior #2258 probe not claimed executed.
The local executor failed; first actual Python execution is expected from
existing Fast CI on this Draft PR. Record exact-head job outcome before review.
Do not treat pending or skipped jobs as passes.

## Longitudinal geometry witnesses (2000–2026)

Read one repository profile per season (27/27) from the pinned season PR
crosswalk in #2258 (head `53814bb3d563da2810004f0cb7cf44eaca27f28e`).
Selection: first dated regular ATP calendar occurrence in each season,
ties by stable edition ID. This is a deliberately narrow chronological
sample, heavily concentrated in one series; not an estimate of the
distribution of all ATP formats. Existing profile evidence, not new
external source verification, not edition approval or rights clearance.

25 profile D gates are checked and two are open; of the 25, one is a
hybrid, leaving 24 ordinary knockout geometry witnesses in five shapes:

| Main real | Q real | Q sections | Sample witnesses |
| ---: | ---: | ---: | ---: |
| 32 | 32 | 4 | 10 |
| 28 | 32 | 4 | 3 |
| 28 | 16 | 4 | 6 |
| 32 | 16 | 4 | 1 |
| 32 | 24 | 6 | 4 |

These are geometry groups only, not whole ruleset versions. 13/27 entry
(E) gates are open; the remaining 14 are marked checked with qualifications.
Do not infer nominal entry or seeding policy from a final draw. In 2004
Q structure remains unverified; in 2008 nominal Q seeding remains
unresolved despite a candidate geometry. The 2007 checked D profile is
a hybrid with a Main draw elimination phase before groups and final KO,
requiring a separate phase-graph template, rather than ordinary KO.
The 32-Q32 and 28-Q32 shapes add two synthetic tests with equal eight-slot
sections, 59 and 55 played planned nodes respectively, and an additional
three-round Q through the existing draw and schedule functions. The
synthetic Master-compatible cases do not assert equivalent historic ATP
entry or seed policies and create no historical edition binding.

## Next work

Connect a rights-safe modern pilot to exact format/effective ranking, entry,
seeding, award and phase-calendar artifacts. The template's fingerprint binds
this component only; it is not the full versioned #2397 approval packet. The
existing 23 profile records and 127 modern references are evidence, not
approved template bindings. The 27-season commitment requires additional
format families, historical rules and source review. No historical source
acquisition or clearance. No merge.
