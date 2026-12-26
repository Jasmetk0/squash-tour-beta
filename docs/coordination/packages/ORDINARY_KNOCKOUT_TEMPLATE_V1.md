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

48 focused pytest cases (14 geometry vectors, cross-edition reuse/fingerprint
checks, seven compatibility blockers, seven invalid inputs, corruption guard,
five actual ranking/Entry/Draw/W52 schedule-plan checks, plus 13 seed-plan checks). Test inputs
cover Main28/32/48/56/96/128, Q up to 192 across 24 sections, no Q, single-round Q, padded Q, and equal vs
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

## Full-field seed-policy preparation (23 Dec; staged follow-up)

The #2258 catalogue reports 114/123 modern ordinary KO nominal Q seed counts
differing from Master (all double the nominal canonical count). Radim's
newer decision permits a versioned ATP template rule with separately reviewed
exceptions, not automatic doubling of every Q draw or changing FAX. The
candidate `#2360@fb734d9d9186ad0b1545d212836a460d93d78c12` still checks the
Master count in both Draw Input and Draw. Its existing global layer-assignment
loop is text-identical to the current buuk loop. Reuse that loop, retaining
named subseeds, shuffle order and the actual idealized seed slot function.
The existing Draw now invokes the extracted allocator without changing its
count validation, algorithm/version, schema, RNG keys or output representation.

`project_full_field_qualification_seed_plan` accepts an exact edition binding,
a fully supplied already-ranked Q field and draw seed. It previews both
Master and explicit template counts using the existing canonical layer and
physical slot rules (named `canonical-layered-idealized.v1` in the plan).
An explicit count is supported by this preview ONLY with equal binary Q
sections, full field and complete layers; no alternate short-field, BYE,
repair, ranking or placement behavior is assumed. The preview is not a
Saved Draw Input or approval to apply this placement to historical ATP.
Retain `Q_SEED_POLICY_RUNTIME_REQUIRED` until a new historically versioned
native input/Draw/replacement/replay path is reviewed and verified. Neither
this component nor the 114 count comparisons establish source placement
equivalence.

The prior total-Q<=128 validation was too restrictive: Master limits each
individual Q bracket to 128, and #2292 already evidenced a 128/192/24
Main/Q/qualifiers geometry on the integrated candidate. Remove the artificial
total cap but retain per-section bounds, Main seat conservation and seed/WC
conservation. Add a synthetic 192-Q witness and real domain draw-plan parity
case (295 planned played nodes, 24 qualifiers). This is not a full native
career test. #2294 and integrated #2360 already carry initial Q WC authority,
Draw Input v13 and reviewed native portfolio gating; **do not reimplement
that functionality**. The first template projector still exposes its Q WC
blocker until wired to the reviewed candidate adapter, not because the
candidate lacks Q WC entirely.

The seed-plan tests compare placements against existing canonical Draw on
full ordinary, padded, large, three-round and no-Q shapes; inspect synthetic
explicit-count plans and guard unresolved/malformed inputs. No historical
data collection or approval. Staged on a temporary follow-up branch to avoid
cancelling the exact-head Fast CI of #2398; no second PR is necessary. Python
tests for this follow-up are pending. Once the first candidate has a result,
review failures and fast-forward only the owned Draft branch if safe; never
merge or modify buuk.

## Next work

Connect a rights-safe modern pilot to exact format/effective ranking, entry,
seeding, award and phase-calendar artifacts. The template's fingerprint binds
this component only; it is not the full versioned #2397 approval packet. The
existing 23 profile records and 127 modern references are evidence, not
approved template bindings. The 27-season commitment requires additional
format families, historical rules and source review. No historical source
acquisition or clearance. No merge.

## Code-health review follow-up

CodeScene flagged oversized/complex projection and seed preview methods on
`02b55272f410c5356a7877ec51065bdb65f2d108`. Separate immutable binding,
nominal geometry, Main/Q compatibility, schema hint, ranked-field and seed
placement validation. Existing draw allocator, RNG, schemas, template fields,
blocker ordering and test nodes unchanged. No suppression or threshold change.
The 48 prepared test cases retain all previous assertions, split into smaller
fixture/check helpers. The preceding head's [205 existing draw/infrastructure
regressions and 80-edition historical geometry workflow](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51415237759)
passed, but did not select the new template test file; the old 80-edition
fixture is not the new 76-edition full-season reference. Prior 33/33 and
5,224/5,229 Fast CI evidence belongs to the earlier head. Current Python and
CodeScene outcomes pending exact-head execution. Connector-side independent
reference comparison of 832,050 nominal seed count/rule combinations agrees;
not execution of the Python functions. No production integration or merge.
