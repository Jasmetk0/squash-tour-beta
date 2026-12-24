# ATP Earth · Entry packages and qualification candidates

24 December 2026 · Phase II follow-up · HOLD

This is an isolated extension of [the Phase II work](ATP_NATIVE_PHASE_II.md)
at `33914846645561314f564afea3b1f8f248ab5ddc`. The two earlier heads,
the draft integration and buuk are unchanged by this work. All exercises
use disposable synthetic squash data. No historic assignment, approval,
license, playable season or release follows from a passing check.

[Concurrent W1 qualification](#concurrent-w1-qualification-from-two-pre-run-draws) ·
[W1 play from a pre-Run Draw](#w1-play-from-a-pre-run-draw) ·
[Single-Edition L5 evidence](#mixed-historical-and-live-main-in-one-native-l5-career) ·
[Two opening Editions](#shared-pre-run-main-slots-across-editions) ·
[Explicit W1 reference](#explicit-opening-publication-at-the-w1-main-cutoff)

## Historical application intake

Use `compile_prestart_participation` with an independently reviewed
`PrestartParticipationSource`, the current Calendar package state and
the authenticated lifecycle. A prestart selection names an exact template,
Calendar edition version, confirmed binding fingerprint and ranking policy
fingerprint. The compiler checks the historical records at the decision
week using the existing `HistoricalEntryReview`. The same Calendar and
participant APIs own preview, confirm, Save and subsequent reads.

One package owns the reviewed actions for each selected event. Import all
such actions together. A professional record may be reused across events.
When it comes from a different package, its fingerprint is in the new
document's provenance. A second package cannot add an earlier Main action
to redirect a reviewed Q-only applicant without failing the independent
package check. The native participation API on its own does not enforce
this additional roster check. Run `verify_saved_prestart_participation`
against the authenticated Saved package state and the original selection
before relying on that scope. Only the local entity allocator can differ.

* [24 passed in 103.52 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51574541493/job/159401176041)
  on `3b5fd4df5315654508016c595fb05ff93f514536`. Confirmed Calendar import,
  SQLite Save and cold HTTP eligibility for Main, Q and definitive WC.
  Main at ordinal −7 cannot cite a ranking published at −6.
* [3 passed in 37.57 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51574975760/job/159402610399)
  on `bea3edfbb6d36ed652dcf22cd5fa4480de4a3ca6`. The W61 case uses
  40 generated players, synthetic decisions and a separate professional
  record. A cold reader reconstructs the saved source and checks native
  Draw adoption through the replay path with persistence disabled. The
  fixture supplies the frozen draw input. This proves neither live Entry
  generation nor match play before W1.

## Versioned Entry ranking expectations

`EntryRankingTemplate` is optional and omitted from legacy payloads.
Its basis is `entry-publication.v1`. Every interval is inclusive and
uses one Run calendar. Gaps remain unknown. Crossing a gap is never a
reason to select the closest period. Conflicting definitions under the
same policy ID, overlaps, reversed ranges and foreign calendars fail.
A prestart decision is still limited to facts visible on its own date.

For an ordinary edition, compile uses the publication in the timing
projection. The review binds the period, evidence and full template digest
to the edition and independently checks the proposed ranking policy.
The cold reader checks the actual signed publication and the effective Tour
policy. The award period still uses its own scheduled Main end basis.
The template neither publishes a ranking nor sets result validity.
The opted-in configured path blocks any referenced policy other than the
currently supported native initial Best 15. It cannot activate a different
Best N. A period outside the selected references has no runtime effect.

[60 passed in 50.06 s, one deselected](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51575359355/job/159403916623)
on `e707ee690f9de49abead97cea57bf1046bb77e6a`. The W52 test used a
one-week W5 reference, actual live Entry, Draw, 11 MatchEngine matches
and 583 rallies, Save before Main, restart, publication, two lineage
audits, two restores, one fork and 22 saved log checks. The unmodified
scenario using the same helper was excluded from this job. A separate
compiler case selects S1W10 for an S2W3 edition. The historical Calendar
and live W52 cases remain separate. Test selections overlap across runs.

## Large-field career checks

[14 passed, five deselected in 404.46 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51575662746/job/159404947930)
on `36adf61fb63a483c41f69bee42a79a9100e4c569`. The control M28/Q16
used eight Q seeds and two Q WC, 39 matches and 2,084 rallies.
M96/Q48 used 12 sections, 24 Q seeds, eight Main WC and four Q WC,
131 matches and 7,058 rallies. Both checked direct acceptance, replacement
nominees, seed positions, BYEs, actual Q and Main winners, per-player
points and published totals. Each saved before Main, reopened, audited
both lineages, restored twice and forked once.

[13 passed in 1.93 s and one career passed in 191.38 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51576889695/job/159409001637)
on `040d897e782330b0cda05d378d979a3ee5d4e237`. The W52 M96/Q48
case changed to five Main WC and five Q WC, with the same 24 Q seeds.
It played 36 Q matches and 95 Main matches with 6,762 rallies. Both WC
lists used reserves. All 132 result rows were checked, followed by two
cold inspections of the 131 match logs, two lineage audits, two restores
and one fork. The admission counts test a synthetic arrangement suggested
by the screen. They do not establish the other historical entry rules.

The same job confirmed 202 distinct repository keys from four pinned
trees and compiled seven direct-only synthetic fixtures matching the
draft seed components. As of `040d897e`, the two original Q16 families
and the M96/Q48 family have played examples of the proposed seed layers.
Their combined review population is 188 keys. The other four families
account for 14 keys with compilation checks only for these seed variants.
No row has a complete historical acceptance from this exercise. Fast CI
and CodeScene on a combined integration head remain outstanding.

## Seven qualification components under review

The [unchanged initial scope](../../../scripts/atp_review_inputs/ATP_Q16_REVIEW_SCOPE.json) fixes 170
keys. The [supplement](../../../scripts/atp_review_inputs/ATP_SEED_REVIEW_EXTENSION.json) fixes 32 further
keys against the same immutable trees. The unit is a proposed seeding
component at revision 1. Its revision is independent of the synthetic
format revision exercised by the compiler. This scope does not bind
historical admission, timing, ranking, results or rights.

| Main | Q | Sections | Q seeds | Earlier scope | Additional keys |
|---:|---:|---:|---:|---:|---:|
| 28 | 16 | 4 | 8 | 103 | 0 |
| 32 | 16 | 4 | 8 | 67 | 0 |
| 32 | 24 | 6 | 12 | 0 | 3 |
| 48 | 16 | 4 | 8 | 0 | 1 |
| 48 | 24 | 6 | 12 | 0 | 2 |
| 56 | 28 | 7 | 14 | 0 | 8 |
| 96 | 48 | 12 | 24 | 0 | 18 |

| Years | Candidates | Initial keys | Additional keys | Outside both scopes |
|---|---:|---:|---:|---:|
| 2000 | 69 | 0 | 0 | 69 |
| 2001 | 69 | 0 | 0 | 69 |
| 2002 | 66 | 0 | 0 | 66 |
| 2003 | 67 | 0 | 0 | 67 |
| 2004 | 67 | 0 | 0 | 67 |
| 2005 | 67 | 0 | 0 | 67 |
| 2006 | 67 | 0 | 0 | 67 |
| 2007 | 66 | 0 | 0 | 66 |
| 2008 | 65 | 0 | 0 | 65 |
| 2009 | 65 | 0 | 0 | 65 |
| 2010 | 65 | 0 | 0 | 65 |
| 2011 | 65 | 0 | 0 | 65 |
| 2012 | 65 | 0 | 0 | 65 |
| 2013 | 65 | 0 | 0 | 65 |
| 2014 | 64 | 0 | 0 | 64 |
| 2015 | 66 | 0 | 0 | 66 |
| 2016 | 66 | 12 | 0 | 54 |
| 2017 | 68 | 0 | 0 | 68 |
| 2018 | 68 | 0 | 0 | 68 |
| 2019 | 67 | 0 | 0 | 67 |
| 2020 | 32 | 9 | 0 | 23 |
| 2021 | 62 | 0 | 0 | 62 |
| 2022 | 69 | 37 | 7 | 25 |
| 2023 | 66 | 27 | 6 | 33 |
| 2024 | 66 | 4 | 0 | 62 |
| 2025 | 61 | 41 | 9 | 11 |
| 2026 | 60 | 40 | 10 | 10 |
| Total | 1743 | 170 | 32 | 1541 |

The [annual evidence table](ATP_NATIVE_EVIDENCE_SCREEN.md) gives the
individual years, source commits and overlapping evidence gaps. A zero
means no strict match. The 1,541 outside these two draft scopes include
one missing profile. Neither unsupported formats nor individual exceptions
can be counted from this difference. The 202 selected keys match the
earlier changed-seed counts year by year. Across the same seven years a broader table-only pass found 215
numeric shapes versus the earlier section-aware 214. The difference is
in 2022 (47 versus 46), where three 128/128 tables show classic counts.
One stores its table under an entry/rules heading and repeats the
advancement number in both columns. Leave the classification difference
open. Neither pass changes the 202 changed-seed rows or their 192
positive numeric Q WC observations. All classic rows remain outside
both scopes.

With the four Git objects available, run
`python scripts/atp_q16_review_scope.py --all-seed-scopes --summary`.
For private review only, omit `--summary` to expand the exact keys.
The default invocation still selects the original 170. The new reader
checks the seven component definitions, annual pins shared across both
files, key ranges and disjointness. Pin both files by commit for review.
Counts alone cannot authenticate a same-size substitution. The screen
only reuses repository inventory. No outside acquisition was performed.

The exact reviewed Git blobs on `040d897e` are
`df47ddd245cd9c78618983ab9e0b4cce65caf833` for the original scope and
`1aa63ddfa32caebd4900f03ae5b8770fe84f0a19` for the supplement.

### Handoff to the integration coordinator

The incremental changes after `33914846` affect package code, review inputs,
tests and the isolated diagnostic workflow. They leave the execution core,
Draw builder, persistence and hash optimizations alone. On the sampled
#2412 draft `d79771fb97096fb9205e0754e0b388f643718dac` the 16 paths
through `040d897e` have no direct overlap with its 201-path delta against
#2399. Across the complete 64-path ATP delta, the same five paths overlap.
The ten commits after `75ef098a` did not touch those five files.
This is a path comparison only. The five paths are still
covered by the [content transfer instructions](ATP_NATIVE_PHASE_II.md).
Omit the branch-only workflow. Recheck once a common base is approved.

At this checkpoint the highest-value follow-up was the opening bridge. On this base an
ordinary early event with its first play in W1 has a negative Main open
and ranking reference. The configured compiler blocks that selection.
The reviewed Calendar actions here require actual owner and player
generation identities. They cannot simply be pre-populated with guessed
identities in a portable Category input. Reuse the initial-world owner
after generation to resolve the selection and record the complete signed
history with a source fingerprint before any live decision or Draw.
The authority must reject missing, late, mismatched and supplemental
actions, retain the original visibility cut and survive cold root Replay,
Restore and Fork. Keep prestart notice with later live Entry and Main
before W1 with the first real publication in W1 as distinct cases.
Do not enable race rules, alternate expiry or historical defaults here.

## Opening notices with a live ranking reference

24 December 2026 · Phase II · HOLD. The following updates supersede
the coverage snapshot through `040d897e` above. They do not change
the two proposed seed rosters or assign an actual ATP edition.

`OpeningEntrySource` separates an archived notice from a ranking
published in the Run. Use `compile_opening_entry` with the exact
Calendar state and v87 lifecycle. The shared timing projection delegates
to `OpeningMainTiming` and `AnnouncedOpeningMain` for standard windows
and a single Main-close publication. A negative Main open requires
explicit historical participation and eligibility. A missing list never
means zero participants. Notice-only selections with later Main need
neither fabricated player actions nor an invented ranking. Competing
timing, unrelated actions, duplicate editions, mixed template definitions
and foreign ownership fail before adoption. The Calendar document carries
the independently selected rule timeline, never a future snapshot.

Use `saved_opening_publication` to recheck the complete selection on
one Branch-owned Saved revision. It resolves the exact Official week,
checks the effective Tour policy and the reviewed ranking period, and
returns no value while the cut is in the future. Missing past weeks fail.
The underlying Tour owns ranking lineage and calendar validation.

The [first run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51578691506/job/159415026566)
passed 24 checks and failed one. The moved test event still carried a
W20 alias. Calendar preview rejected it with HTTP 409. Rebuilding the
fixture via CalendarEvent fixed both week fields without relaxing import.
[The isolated retest](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51579017552/job/159416108466)
passed in 37.00 s at `4241a8c8`.

The test uses 12 generated players, synthetic dated participation, actual
Calendar package preview and confirmation, SQLite Save, HTTP server
restarts and the existing Calendar Tour which initializes in W2.

| First play | Required publication | Observation |
|---|---|---|
| W5 | W1 | Historical Main checked. No W1 snapshot. W2 substitution rejected. |
| W6 | W2 | Best 15 retained after a later policy became effective. |
| W7 | W3 | No result before publication or in Working alone. After Save and restart, Best 7 links back to W2. |

These are policy and visibility checks on real publications. No new
match or position movement is claimed for this Calendar exercise.
The separate L5 careers below exercise actual Entry and scoring.

### Opening requirements across independent starts

An announcement in the very first Run week has no negative date.
The Portfolio still requires a preceding scheduling transition.
The compiler now reports this per edition and checks the remaining
items. It still refuses to compile a partial portfolio. An announcement
in W1 of a later season can use the preceding season. With
`include_opening=True`, annual review coverage counts a single priority
per visible timing gap, preserving all raw negative positions. It reports
only blockers reached by preflight. Earlier geometry or nomination
failures can hide later timing needs. The selection fingerprint also
includes the exact applicable award period and evidence, even when
the point values stay constant. Unrelated award categories are excluded.

The following is a sensitivity test on the existing Calendar reference
blob `50f7b850ecf65ab2747eccb187f0533d570f6ebf`. It covers 1,636
source-only occurrences, separate from the 1,743 candidate inventory.
No edition matching or subtraction between these inventories is valid.
For each season independently, use January W1 as a hypothetical start
and ISO start week as a proxy for first play. The actual qualifying week,
historical timing and season mapping remain unresolved. The neutral
fixture uses notice at −7, Main at −5 and publication at −4 weeks.
In a continuous career only the initial Run boundary lacks a prior season.

| Season | Prior publication W1–4 | Prior Main W5 | Prior notice W6–7 | Prior schedule W8 | Later W9+ | Outside ISO year |
|---|---:|---:|---:|---:|---:|---:|
| 2000 | 5 | 0 | 5 | 2 | 53 | 0 |
| 2001 | 6 | 1 | 3 | 3 | 52 | 0 |
| 2002 | 5 | 1 | 3 | 3 | 50 | 0 |
| 2003 | 5 | 1 | 3 | 3 | 51 | 0 |
| 2004 | 5 | 0 | 3 | 3 | 52 | 0 |
| 2005 | 5 | 3 | 6 | 3 | 46 | 0 |
| 2006 | 5 | 3 | 3 | 3 | 49 | 0 |
| 2007 | 6 | 2 | 3 | 3 | 48 | 0 |
| 2008 | 5 | 1 | 3 | 3 | 49 | 0 |
| 2009 | 5 | 0 | 6 | 3 | 47 | 0 |
| 2010 | 4 | 3 | 6 | 3 | 44 | 1 |
| 2011 | 4 | 3 | 6 | 3 | 44 | 1 |
| 2012 | 4 | 3 | 3 | 3 | 47 | 1 |
| 2013 | 4 | 0 | 6 | 3 | 47 | 1 |
| 2014 | 4 | 0 | 6 | 3 | 46 | 1 |
| 2015 | 5 | 0 | 6 | 3 | 48 | 0 |
| 2016 | 5 | 3 | 6 | 3 | 45 | 0 |
| 2017 | 4 | 0 | 6 | 3 | 50 | 1 |
| 2018 | 4 | 0 | 6 | 3 | 50 | 1 |
| 2019 | 5 | 0 | 6 | 3 | 49 | 0 |
| 2020 | 3 | 0 | 6 | 3 | 17 | 0 |
| 2021 | 2 | 2 | 0 | 3 | 51 | 0 |
| 2022 | 4 | 3 | 7 | 3 | 48 | 0 |
| 2023 | 3 | 0 | 6 | 3 | 49 | 1 |
| 2024 | 3 | 1 | 6 | 3 | 48 | 1 |
| 2025 | 3 | 1 | 5 | 2 | 45 | 1 |
| 2026 | 4 | 0 | 4 | 3 | 45 | 0 |
| Total | 117 | 31 | 129 | 79 | 1270 | 10 |

The column weeks refer to first play. Later means this synthetic timing
check passed. It says nothing about historical readiness. No prior-year
ISO week was rounded into W1.

[The combined package check](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51580610555/job/159421448281)
on `7bb57b21` passed 89 tests with 446 warnings in 72.64 s. One earlier
full-career test was deliberately deselected. This includes the corrected
opening case and overlaps the first runs. The same job verified the Git
blob and ISO dates and reproduced every annual row above by running the
ordinary preflight for each distinct in-year week.

## W52 career evidence for the remaining four seed geometries

[Four passed in 482.41 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51579247261/job/159416882710)
at `0ea45f86a5a5d097e8676d5690211dc0275e2de3`. Both direct-only
controls accept a missing optional WC field in the assertion helper.
No production Draw behavior changed for this exercise.

| Main / Q | Q seeds | Main WC | Q WC | Main BYE | Q matches | Main matches | Rallies |
|---|---:|---:|---:|---:|---:|---:|---:|
| 32 / 24 | 12 | 0 | 0 | 0 | 18 | 31 | 2528 |
| 48 / 16 | 8 | 4 | 2 | 16 | 12 | 47 | 3021 |
| 48 / 24 | 12 | 0 | 0 | 16 | 18 | 47 | 3461 |
| 56 / 28 | 14 | 4 | 4 | 8 | 21 | 55 | 4193 |
| Total | | | | | 69 | 180 | 13203 |

All four exercised live Entry, exact two-layer Q seed positions in each
section, rejected altered seed inputs, BYEs, real MatchEngine play,
Save before Main, reopen, per-player Q and Main awards and Official
publication. Both WC cases used reserve lists. Each Fork went back to
the saved Draw and then restored the published edition. Both lineages
passed root Replay and separate cold evidence checks. SQLite integrity
also passed. No saved career or historical participant data is included.

With the previous three cases, all seven candidate seeding geometries
have a played synthetic example. This extends the geometry evidence from
188 to 202 candidate keys. The exact roster remains the same 170 + 32.
None of the 1,743 historical candidates receives an approval, rights
clearance or historical end-to-end status from this test.

## Integration decision pending

At `7bb57b218a09d46492e4c2fd9bd2caabb8b32902` the 12 paths changed
since `554a5909` share no path with the 201 changed in #2412 at
`d79771fb` against #2399 `9abf0938`. The complete 68-path ATP delta
still shares the five previously identified paths. Keep the existing
transfer plan. Omit the diagnostic workflow. On an accepted base take
only missing content, preserve the integration's fingerprint helpers
and rerun legacy and versioned Draw, package, recovery and replay checks.
Combined Fast CI and CodeScene remain open.

For the coordinator, the smallest next L5 case is first play W8 with
a W1 public notice and no past player actions. In native_entry_portfolio,
`schedule_week` subtracts one from the earliest notice. A W1 notice
would schedule at ordinal −1. In edition_promotion, `_announced` checks
an actual transition. Relaxing a validator alone would lose the proof.
Use an explicit versioned initial publication owned by the sporting root,
verified both on live reads and from archived state. Do not invent a
transition. Accept exactly one notice per edition, reject foreign or
late evidence, retain the previous command stream for older packages
and verify replay across Save, Restore and Fork. Then cover W6–7 with
earlier public visibility and no historical player actions.

For W5 and earlier, native_creation derives Run identities from the
package before generating players. Bind dated eligibility to the
resulting identities before the first live action. The existing dated
initial-world simulation with a history branch is limited to the FAX
test copy in calendar_initial_world. No bypass was added. A W52 version
needs coordinated support for that evidence, exact publication dates,
and a refusal when a required past ranking did not exist.

## Cross-season notices and prior-year Entry

Master §13.9 makes the transition opening a week the source of the
public announcement. The initial publication suggested above is a
coordination proposal only. Saving a plan during W1 does not meet that
requirement. Keep the existing first-Run blocker. Do not shift the
edition, silently start a year earlier, insert a synthetic transition,
or change the clock of a Saved career.

`saved_template_announcements` is a read-only audit for an independently
selected ordinary template package. Run it on a clean, authenticated
L5 Saved head. It returns only public IDs at the requested Run position.
It verifies package ownership and version, reads retained and archived
World Events, and delegates to CalendarAnnouncementBatch with the
corresponding Official publications. A duplicate, partial, missing or
misdated batch fails. A future query fails. A later notice cannot leak
into the earlier list after reopening. This is separate from the live
Entry authority and does not create announcements or alter the Viewer.

The synthetic W52 exercise uses two M28/Q16 editions, four Main BYEs,
eight Q seeds and direct admission. Each has two Main weeks, a Q week
and two decision slots per week. Both ranking evidence intervals cover
exactly one publication. The Run itself starts at S1W1.

| Edition | Public notice | Main | Official cut | Q Entry | Draw | Q play | Main play | Points published |
|---|---|---|---|---|---|---|---|---|
| Early | S1W46 | S1W48–49 | S1W49 | S1W50 | S1W52 | S2W1 | S2W2 | S2W3 |
| Later | S2W1 | S2W3–4 | S2W4 | S2W5 | S2W7 | S2W8 | S2W9 | S2W10 |

The S1W52 Draw is saved before the live season transition. The second
notice must stay private in Working. Save makes the S2W1 event public.
The fork returns to the Draw and then restores the final publication.
The two completed lineages are inspected from fresh processes.

[The first career and six rejection cases](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51581841669/job/159425554506)
passed at `847d4e10c30066ae20b577d32c610d3b8b627b30` in 188.35 s on
Python 3.12.16. The career played 78 matches with 4,381 rallies, reached
the S2W10 Official publication and verified two root Replays, two Restores,
one Fork and three cold visibility reads. Both completed lineages had all
78 match logs inspected. These are the same played matches on two pointers.

### Evidence for each Entry decision

The original cold proof began at Main close and checked the selected
ranking digest through Q close. It could not detect a missing earlier
slot or an edition-bound ranking in a pre-cut decision. The new
`_require_entry_publication` spans Main open to Q close. It consumes one
authenticated native receipt iterator per selected edition, checks the
confirmed command, stage, week, slot and portfolio fingerprint, rejects
a premature edition reference and requires the exact published digest
after the cut. Unrelated editions may use their own earlier cut. An
explicit earlier publication changes the selected snapshot, while
the configured Portfolio still binds it at Main close. This checks the
recorded reference, not the private reasoning of player AI.

The [attempt on ubuntu-latest](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51582462168/job/159427646013)
at `ada3cf4d` failed in setup. No tests ran. Ubuntu 26.04 did not offer
the exact 3.12.10 interpreter used for integration comparisons. Keep the
Python version alongside results. The [updated #2412 note](https://github.com/Jasmetk0/squash-tour-beta/pull/2412#issuecomment-8031461280)
restricts the previously observed Python divergence to checkpoint.v1.
Its logical-week.v2 comparison was 3.12.3 versus 3.12.10. The ATP checks
here are not a paired portability study. Equal aggregate counts could
not establish full identity of the sporting history.

[The final focused run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51583123472/job/159429838101)
at `56f38f4d98a97a0360d697002888fc9c91aa7678` used Ubuntu 24.04 and
Python 3.12.10. All 19 roster checks passed in 0.07 s and 40 selected
package and career tests passed in 306.49 s. Twelve older qualification
career variants were deliberately deselected. The seven first-run tests
overlap this selection. The two-season example again reached S2W10
with 78 matches, 4,381 rallies and both authenticated lineages. The
separate W5 publication control played 11 matches with 583 rallies.
Each scenario passed two anchor-free Replays, two Restores and a Fork.

### Safeguards for the seven draft components

The scope CLI now checks the two recorded Git blobs before resolving
either input. A same-year swap between two groups can preserve every
annual count and every component count. The regression changes exactly
two group fingerprints while keeping all counts identical. Only a
deliberate new review pin should replace either draft.

Run `python scripts/atp_q16_review_scope.py --all-seed-scopes --summary`
with the pinned profile trees available. The aggregate output includes
a SHA-256 per component over its definition and sorted pairs of exact
candidate key and source commit. The tree reader uses filenames only.
Omit the summary flag for the private expanded assignment list. These
are draft membership checks. Never use these digests as full #2397
template approvals or distribution permissions.

To reproduce the separate planner check, make the Git object for
[#2397 at be2fce5a](https://github.com/Jasmetk0/squash-tour-beta/commit/be2fce5afc7d140a05b4e40b8ffb30d1e2f8c2a9)
available in the checkout. Run `python -m tests.support.ordinary_template_review_cli`
with Node, the test dependencies and `PYTHONPATH=src:.`. It verifies
the exact planner blob before invoking Node. It uses synthetic Python
compiler metadata only. The private expanded historical roster does
not enter this test. No automated approval is created.

On that same job the planner passed its 68 self-checks, then accepted
54 synthetic bindings across 27 years in one template packet, with one
standalone exception. Reordering the inputs kept both references valid.
A schedule edit invalidated both references and an incomplete list was
rejected. This exercise used no historical assignment. The real tree
read below is a separate, component-only inventory of 202 distinct keys.

| Candidate component | Revision | Keys | SHA-256 of definition and membership |
|---|---:|---:|---|
| q16-main28-seed-layers | 1 | 103 | `ae47fcf9e8116b288417b26e60691a3bef79945669265fe650be0782c60c4c81` |
| q16-main32-seed-layers | 1 | 67 | `98ace3b7d186eff1477d01d09ccf7a365cfbb9a7e93b530672ac7130ecbd5ea5` |
| q16-main48-seed-layers | 1 | 1 | `9e372a34b35297761d7883c7f6e07b20d47cf14980242dbda49c5d54b4801018` |
| q24-main32-seed-layers | 1 | 3 | `0922aa7d9bdb7c384a3d203a831a9444b73d70db4845ccf2ec5fab450678ae0d` |
| q24-main48-seed-layers | 1 | 2 | `ec45884e5e81b0ac75cd8969b326d906f66c7b653441d2d4d7857cd21456b057` |
| q28-main56-seed-layers | 1 | 8 | `327990e1e952748fce0f822d523cda21094fdfb010171c20f79bd099e2f43556` |
| q48-main96-seed-layers | 1 | 18 | `34829193e2eabd6c960c680fd105fbac9870ac702c966479d7c5a1b738186976` |

### Coordinator handoff

The last tested scope compares against the draft integration at
`60202385624730d7abe2b69f81850bb1ab13e167`. Relative to #2399
`9abf0938d191407b29f6f61490daf74b55157316` the ATP changes cover
72 paths and share the same five paths with that 204-path candidate.
The 11 files in this increment since `6e4a00fb` have no path overlap.
The comparison is structural only. Transfer missing content on the
accepted base, preserve the integration optimizations and exclude the
diagnostic workflow. Repeat the boundary proof and unchanged reference
Draw on the pinned interpreter. Full combined CI and CodeScene remain open.

The next opening case that does not require inventing a W1 transition is
a real historical announcement with Main opening after the Run begins,
for example first play W7 and notice at ordinal −1. Calendar already
owns PublicAnnouncement and AnnouncedOpeningMain. At creation, bind the
reviewed input to the generated Run and sporting Branch without a
circular dependency on their IDs. Native scheduled shells currently
require an in-Run week. CalendarTourEdition permits an earlier notice
only for the authenticated canonical Draw. A coordinated change must
carry that notice through the planned shell, public list, Entry and
canonical Draw, including the closed archive. Reuse the existing
announcement verification and reject a missing or foreign notice at
each consumer. Do not equate this with the separately blocked W5 case
or with a W1 publication at the very first instant of the Run.

## L5 opening notice with live Main, Qualification and Draw

A reviewed synthetic bulletin can now accompany a specific ordinary
selection. It must include its own record ID, provenance, source digest,
event ID, exact timing and the fingerprint of the selection without the
bulletin. Reusing an event ID after changing its profile or schedule
does not transfer the bulletin. The package pins the resulting entity.
Preview recompiles its embedded selection as a consistency check. This
does not authenticate the provenance claim or grant approval. Keep the
external selection comparison before accepting any package.

Only the announcement may have a negative ordinal. The compiler calls
the existing opening timing projection and resolves live dates against
the same calendar. With no source the original timing blocker remains.
The opt-in v10 edition requires direct admission, ordinary section
seeding, a live Main window and a later live ranking. It rejects a
pre-Run Main application, forecast, special transfers, Finals and
chronological closure. An announcement due exactly on the first Run
week remains a separate unresolved case.

The public list can show this event at the initial Saved head. W1
Schedule attests the already public notice for the generated Run and
sporting Branch. It cannot move the effective date or publish again.
The signed portfolio carries the pre-Draw dates. There is deliberately
no v2 planned calendar shell with an illegal negative date. Consumers
that read only active calendar authorities will see the edition at
Draw, so wider calendar display and conflict handling still need a
mixed-portfolio check through play. Entry and Draw require the exact schedule
receipt. The ordinary canonical Draw validates the notice against the
frozen source and adopts the v4 edition. The Saved audit checks both
the selection and the actual live publication and rejects a repeated
World Event. No historical ranking or result is synthesized.

### Synthetic L5 evidence

The first Draw preview failed because the configured topology did not
recognize the new source field. It now validates the exact event, date,
live window, geometry and supported combinations before accepting that
field. The original Calendar opening test file was restored byte for
byte after a filename collision. L5 tests live in a separate module.
[Run 51587350409](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51587350409)
on `933f256b` passed 58 checks with two deselected, including Calendar
opening regressions and W7. After tightening Preview and checking the
schedule once per inspection rather than per listed edition,
[run 51587766403](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51587766403)
on `a7d9b69e` passed 49 checks in 135.93 seconds.

| First play | Notice | Main opens | Official reference | Draw | Real matches | Rallies |
|---|---|---|---|---|---:|---:|
| W6 | ordinal −2 | W1 | W2 | W5 | 11 | 579 |
| W7 | ordinal −1 | W2 | W3 | W6 | 11 | 590 |
| W9 control | W2 | W4 | W5 | W8 | 11 | 521 |

Each career used 12 participants in a synthetic M6/Q8 event. Checks
included live submissions, two Q sections, two Main BYEs, real match
logs, per-player points and the next Official standings, cold restart,
two Replay audits, two restores and one Fork. Both pointers rejected a
later ranking and a different Best N. Additional isolated negative tests
cover wrong owner, record, source, confirmation and missing receipt.
These runs overlap and must not be added as distinct test inventories.
They provide no new historical assignments or distribution rights.

[Run 51588516063](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51588516063)
on `06b2e3b9` passed the additional mixed-package test in 32.12 seconds
with 16 deselected. Only the test module and diagnostic selection changed
after `a7d9b69e`. The first test attempt queried the parentless head too
late. The corrected test inspects it before any writes and checks the
post-Entry head separately. A W1 Fork and its source showed only the
imported event until the W2 transition was saved. Only the second event
appeared in that announcement. Both lineages had identical public Entry
lists and ranking references after the two W2 decisions. Cold reads
checked the earlier cut again. This mixed test ends at W2 before Draw.

### Transfer to the integration candidate

Compared with #2399 `9abf0938d191407b29f6f61490daf74b55157316`,
the ATP branch changes 75 paths. Draft #2412 at
`60202385624730d7abe2b69f81850bb1ab13e167` changes 204 paths.
The overall intersection remains five paths, including both Draw
authorities. Three paths overlap in this increment since `3b2d1f72`.

- In `native_creation.py` retain the integration origin validation.
  Add v10 dispatch and the opening selection check at Preview.
- In `native_entry_portfolio.py` preserve the optional subset of shown
  editions, batched Draw outcomes and paged past lists. Adapt both
  `inspect_saved_entries` and the candidate's separate `is_public`
  predicate. A receipt-only or transition-only filter would hide a
  legitimately imported notice until Draw. Test initial visibility
  and the paged listing against the same Saved head.
- In `native_qmain.py` keep the candidate's `dumped_hash` implementation
  and reduced ranking projection. Transfer only the opening scope and
  signed bulletin checks here. Recheck old fingerprints and the new
  v10 source bytes across Save and Fork.

Transfer the net changes only once on an accepted integration base.
Exclude the diagnostic workflow. These are source comparisons only.
Combined execution and CodeScene are still pending.

## Seeded opening editions with reviewed reserves

The next opt-in edition schema, `native_entry_portfolio_edition.v11`,
composes the v10 bulletin with the v9 seed and nomination rules. No
season, world or category implies a seed count. A v11 frozen event
carries the notice, the digest of the complete qualification rule and
the number of Main WC. The rule already binds the Q WC count, template
revision, format digest and edition. The approved field is still built
by the native Entry and WC services before ranking the seed prefix.
The bulletin contains no ranking. The actual live publication must be
available at Main close and agree with the Saved decision receipts.

This first opt-in path uses the existing concrete availability policy
for nominations. Legacy v10 stays direct only. A plain v10 notice cannot
replace the sealed v11 event, and changing a rule, reserved places or
the selected template cannot silently carry over an earlier notice.
The same limits on pre-Run applications, first-week notices, forecasts,
reviewed transfers, Finals and chronological closure still apply.

### Actual careers

[Run 51589702608](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51589702608)
on `00534628b7829211a9c34380dca1726697bad632` used Python 3.12.10.
42 focused checks passed in 1.71 s. M28 and M32 each passed two further
career tests, in 132.89 s and 143.62 s respectively on the same runner.
The four synthetic careers each generated 96 players, used a 52-week
clock and played all 12 Qualification matches in four sections of four
players. Two seeds per section were checked individually against the
frozen ranked field. The first WC in each list in both reserved cases
was filled by a reserve. No post-Draw substitution is implied.

| Main | BYEs | Main WC | Q WC | Main opens | Official reference | First Q play | Matches | Rallies |
|---:|---:|---:|---:|---|---|---|---:|---:|
| 28 | 4 | 0 | 0 | W2 | W3 | W7 | 39 | 1,990 |
| 28 | 4 | 3 | 2 | W1 | W2 | W6 | 39 | 2,113 |
| 32 | 0 | 0 | 0 | W1 | W2 | W6 | 43 | 2,177 |
| 32 | 0 | 3 | 2 | W2 | W3 | W7 | 43 | 2,410 |

The 164 matches and 8,690 rallies exclude Replay. Every case verified
real Draw slots, results, point awards and the next Official publication,
a cold continuation before Main, two Replay audits, two restores and
one Fork. Each pointer had its match logs and three visibility cuts
checked after reopening. The two W6 careers had a notice at ordinal −2,
the two W7 careers at −1. Main play followed Qualification by one week.
Best 14 and a later snapshot were rejected in all eight cold inspections.

### Version review and regressions

[Run 51590243097](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51590243097)
on `e1c5d3b8cb2b263b72f958c73f686056de638138` passed 71 Python checks
in 2.47 s with five deselected. Only tests and diagnostic tooling changed
since the four careers. The pinned #2397 planner passed its 68 self-tests
and the existing 27-year synthetic exercise. In four additional independent
synthetic scopes (M28 and M32, each direct or with reserves) a single
version covered two exact W6 and W7 selections per scope. The publication
periods were selected separately. Removing the notices left both editions
blocked. Changing only the second bulletin's evidence kept the shared
template and the first binding intact but invalidated the old packet
in each scope. This checks review metadata only. The paired selections
were not played together.

A separate comparison on the same runner loaded the four changed
production modules from `f04255959cb107bac9040b7d4b35aa67aae9daba`
and compared them with the updated implementation. All 13 prior scenarios
had identical serialized package and event hashes and portfolio digests.
These included v5, both v10 openings, v7 M28 and M32, and eight v9 cases
covering four or eight seeds with and without WC. This confirms unchanged
inputs. It does not replace the legacy replay on the eventual joint base.

### What changes in the 27-year inventory

The two Q16 components in the [pinned roster](../../../scripts/atp_review_inputs/ATP_Q16_REVIEW_SCOPE.json)
cover 170 candidate keys out of the 202 under seed review. This split
refines the annual table above. It assigns no bulletin, timing, nominations,
rights, approvals or playable status to any historical event.

| Season | M28/Q16 | M32/Q16 |
|---|---:|---:|
| 2016 | 0 | 12 |
| 2020 | 1 | 8 |
| 2022 | 28 | 9 |
| 2023 | 20 | 7 |
| 2024 | 0 | 4 |
| 2025 | 28 | 13 |
| 2026 | 26 | 14 |
| Remaining 20 seasons combined | 0 | 0 |
| Total | 103 | 67 |

Zero means no key in these two draft lists. The independent 1,636-row
timing sensitivity study has 129 W6–7 cases. There is no validated join
to the 1,743-edition inventory, so no count of historical events unlocked
by this combination is available. The next useful evidence is a mixed
package through overlapping Entry, the two Draws and publication, with
visibility checked on both pointers.

Against #2412 at `60202385624730d7abe2b69f81850bb1ab13e167`,
only `native_creation.py` and `native_entry_portfolio.py` overlap
in this increment. Carry the v11 dispatch and composition alongside
the v10 checks described above. Keep the candidate's paging and batched
reads. No changes were made to either Draw authority in this increment.
The joint candidate and CodeScene still need independent acceptance.

## Concurrent Entry and a seeded opening at the second venue

Master §13.6 permits multiple entries in one week. A collision of
actual match assignments must still stop play. The earlier v11 opening
validator refused even an exact inbound transfer accepted by ordinary
portfolios. This increment lets v11 defer to the existing signed
`ReviewedTransfer` contract. The source and target must be owned by one
portfolio and the certificate must match the sites, direction, last
source position and first target position. Both editions must use the
concrete availability policy. The v10 restriction is unchanged.
Adding or removing the transfer after preparing the bulletin breaks
its selection fingerprint. No country rule, route, travel load,
automatic sanction or player priority was added.

### One W52 career with two real Q16 fields

[First job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51595064939/job/159469643932)
on `5b4be65c9582ab885e64d90972480a0baae31555` was red overall.
Five focused transfer checks passed. The full career passed in 237.15 s.
The separate collision test failed in its final test reader, which
expected played evidence for an event stopped before its first match.

| Synthetic edition | Notice | Main opens | Official reference | Final commitment | Draw | W7 slots | Matches |
|---|---|---|---|---|---|---|---:|
| M28 v11 with 3 Main WC and 2 Q WC | ordinal −1 | W2 | W3 | W4 | W6 first | 8–14 | 39 |
| M32 v9 without WC | W2 | W3 | W4 | W5 | W6 second | 1–7 | 43 |

The W2 event remained hidden in Working until Save. The W4 decisions
held both distinct ranking references. On the first Draw, the native
service checked the other pending field before saving the first field.
Both Draws recorded the same transfer from site B to site A and the same
40 shared participants after WC allocation. The M28 used reserves in
both lists. Both Draws had eight Q seeds in four sections. The M32
played first despite being drawn second. A cold restart separated
the two tournaments. The 82 unique matches produced 4,322 rallies.

W8 published the two sets of results together. The test reconstructed
points from the actual winners, checked every counted result against
its edition, publication week, validity and Best 15, and checked both
lineages after two restores on a Fork. Each pointer passed Replay, a
cold inspection of the 82 logs and public visibility cuts, and the
negative Best N and later-publication checks for each Draw. These are
two synthetic events and provide no new historical assignments.

[Follow-up job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51595915817/job/159472461866)
on `f10f111e41ebdc92fd3e8004c5dc5e7cd058fca2` passed. Only test
and diagnostic files changed after the first job. No replay of the
237-second positive test was needed for this correction.

- In 23.07 s the overlapping same-site case reached two signed Draws,
  40 shared entrants and 12 actual first-slot conflicts. Slot execution
  and both individual matches of the first conflict were rejected with
  HTTP 409. A cold read found the same Saved revision and slot. The
  corrected reader verified both source Draws, the W3 and W4 ranking
  references and notice history with no match results. Replay passed.
- In 19.12 s the same separate sites without a transfer produced
  travel warnings and refused the first Draw with HTTP 409. Both
  entries remained visible, neither gained priority or an automatic
  sanction, and the same pending command survived restart and Replay.
- In 53.26 s the existing small two-venue control passed with 22 matches
  and 12 shared players. The common ranking assertion now derives field
  and match counts from the selected geometry. Both the original and
  larger full knockout cases retain exact counts.

The same job used a disposable Git index at #2412
`013ed99e011a607e20a2b8f750814b42299201ce`. With the diagnostic
workflow excluded, `git apply --cached --check` accepted all 70
non-overlapping paths and four of the five shared paths. Only
`native_entry_portfolio.py` needs manual reconciliation. Git reported
the first failed hunk at the original line 485. The index tree was
verified unchanged. No combined tree was executed. A later comparison
to `f1df5bc7aa8be74164b8af60aada66e64ae51453` found nine changed
paths since the probe target, none in this ATP delta. Repeat the check
on the accepted commit. Integration, CodeScene and merge remain open.

### Integrator handoff, single ATP delta

1. Use #2399 `9abf0938d191407b29f6f61490daf74b55157316` as the
   common comparison point. Select one ATP delta from that base.
   All 13 paths in #2401 `f51d6d4a2163f4ee0d4a398314da279ce6079f9c`
   occur in this delta. Nine files still match exactly. The later
   versions of draw_authority, entry_timing_template,
   ordinary_knockout_template and test_ordinary_edition_template
   differ. Do not separately reapply #2401 or the overnight stack.
   Exclude the diagnostic workflow.
2. Keep the #2412 implementation as the starting point on the accepted
   integration tree. Retain its ASCII hash helpers in both Draw modules
   and bring across the v14 validations and template seed placement.
   Preserve origin checks in native_creation and add the portfolio
   schema dispatch and bulletin consistency check. In native_qmain
   retain dumped_hash and the reduced ranking reader while carrying
   over opening verification, v14 inputs and source checks.
3. In native_entry_portfolio retain has_receipt after receipt and
   insert the opening helpers before _entry_schedule. Keep the shown subset,
   paged lists and batched Draw outcomes. Validate the W1 notice list
   once for the inspection. Within the shown subset keep an edition
   visible if drawn, historically announced, or announced on a live
   transition. Apply the same condition to the separate is_public
   predicate. Retain the signed schedule requirement for Entry and Draw.
4. Before integration rerun the previous package byte comparisons,
   classic Draw controls, the opening visibility test on both list
   paths, the mixed career and both refusal cases on Python 3.12.10.
   Compare exact sporting history, inputs, logs and recovery across
   the two bases. A clean patch check alone cannot show equivalence.

## Variable opening windows and historical Main submissions

24 December 2026 · Phase II · HOLD. Master §15.1 allows explicit
durations per Edition. These examples use synthetic timing, players and
points. The two proposed seeding rosters still cover 202 candidate keys
out of 1,743. Neither roster establishes historical dates or rights.

The shared opening resolver preserves the original 2+1 v1 payload.
Other lengths use `opening_main_timing.v2` and a matching v2 synthetic
notice in L5. Both durations are covered by the announcement digest.
This path requires one full week of public notice, a single Main-close
reference, commitment at Q close and Draw strictly after Q and before
play. A live one-week Main closing in W1 lacks a completed Run week.
It now fails with `ENTRY_LIVE_COMPLETED_WEEK_REQUIRED`. An archived
application still cannot be inserted into a live W1 slot.

| Track | Public and Entry dates | What ran |
|---|---|---|
| Calendar / SQLite | Notice at ordinal −3, Main −2 through W3, Q W4–5, Draw W6, first play W7 | Two archived decision dates and a real W3 publication after a policy change. No Draw or play in this test. |
| Native L5 W52 | Notice at ordinal −1, live Main W1–3, Q Entry W4–5, Draw W6 | Ten live decision slots, Q play W7, Main W8, points published W9. No archived applications in this career. |

* [22 passed in 66.00 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51597500602/job/159477780093)
  on `02baee81`. W52 and W61 timing boundaries, unchanged v1 fields,
  SQLite Calendar import, notice and policy checks. A W2-only history
  could not substitute for W1. Working W3 did not leak into Saved.
  This first fixture reused one decision digest across players. It
  established visibility only and was insufficient for automatic Entry.
* [81 passed, three deselected in 47.86 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51598182886/job/159480058068)
  on `901c6d00`. Opening and Qualification controls plus one real
  3+2 L5 career. Both Main BYE holders lost their first match. The
  11 matches had 531 rallies. The test checked each of 12 players'
  points against the publication, a restart between Q and Main,
  both lineage audits, two restores, a fork, 22 cold log checks and
  SQLite integrity. Three earlier L5 scenarios were explicitly excluded.
* [4 passed, 21 deselected in 80.21 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51598607328/job/159481469217)
  on `e4f4872e`. Replaced the shared fixture digest with distinct
  synthetic decisions and added a negative case for the original
  defect. The compiler and automatic validator now use the same
  uniqueness rule for all decisions sharing one original week and
  slot. Each of six applications kept its own date and v3 identity.
  Reversing the input order after publication yielded the same rows.
  Removing one applicant and requesting a nonexistent slot both failed.
  A v3 submission could not register the player on Tour a second time.
* [Automatic HTTP preview, commit and restart](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51599155081/job/159483311270)
  on `de53d375be761dab3b49e19c1701fad27b1a9a8d`. One new scenario
  passed in 45.04 s. All three selected original controls passed in
  12.34 s, five deselected. The two processes used separate temporary
  databases. The new test compared each HTTP preview with the native
  plan, committed three submissions for each of two historical slots
  and retried each command. No extra Tour trigger was produced.
  Save and restart retained both validation fingerprints and all six
  original submissions byte for byte after the W3 publication. The
  controls exercised normal W52, duplicate rejection and rollback on
  audit failure. All four jobs used Python 3.12.10. These are separate
  targeted runs at the stated commits, with some repeated cases.

### Integration notes for the coordinator

The automatic endpoint accepts the existing expected week, slot and
Saved revision. The server resolves the document that owns each
historical action. It reconstructs the complete source from Saved
provenance and entities, verifies the exact version, professional
records, roster and notice, then runs the existing automatic validator.
An independently supplied selection can be checked with
`saved_opening_entry_slot`. A conflicting FAX opening plan is refused.
A real committed submission in the Calendar database does not by itself
authorize an entry in an L5 career.

Earlier design note, implemented for the single-Edition case below.
Keep historical slot evidence on the same
Run and Branch as its owner. Do not copy a Calendar database into L5.
`_previous_command` and `_application_evidence` in the L5 portfolio
currently look up live decision receipts. The native calendar cutoff
accepts RunWeekPosition only. Extending Main open to a negative week
without changing those contracts would request a nonexistent receipt.
Introduce a versioned opening source at the root and resolve the exact
historical slots there. Preserve their original submission time through
the shared origin lookup. Require an authenticated original slot for any
prestart date accepted at the cut. Reject repeated live applications,
foreign origins and unavailable rankings. Compare the resulting
mixed field, Draw and replay on both sides of a W1 fork before enabling it.

The code delta from `2887be78` has no new path overlap with #2412
`f1df5bc7aa8be74164b8af60aada66e64ae51453`. Relative to #2399
`9abf0938`, there are 78 ATP paths after removing the diagnostic
workflow. The same five paths overlap. This is a path comparison only.
Repeat the patch check and native controls on the eventual accepted
integration tree. No combined Fast CI or CodeScene result is claimed.

## Mixed historical and live Main in one native L5 career

24 December 2026 · Phase II · HOLD. This supersedes the earlier
statement that the two paths had only been tested separately. The
Calendar HTTP exercise remains independent. No database or application
is moved between careers here.

### Opt-in scope and evidence

* Only an explicitly synthetic v3 opening notice supplies archived Main
  groups. Each group gives a negative Run ordinal, an original decision
  slot and an applicant count. Groups are distinct and chronologically
  ordered. The ordinary timing template retains the entire window.
  The live scheduler starts at W1 and preserves the actual Main close,
  publication, Q, commitment and Draw dates. W1 as a Main cutoff and
  multiple simultaneous Editions with this source still fail closed.
* The synthetic allocation takes distinct player IDs in sorted order
  among active opening professionals with a separately verified weekly
  v87 decision strictly before the first archived slot. This uses the
  existing preseason simulator on the actual world, clock, initial
  Branch and seed. It leaves the opening roster unchanged. The
  application counts and selection order are test inputs. They do
  not model pre-Run application AI or establish historical ATP facts.
* The ordinary historical validator checks dated participation against
  Turn Pro, notice, clock and eligibility without a ranking. The
  creation preview, authenticated root and signed W1 schedule bind
  the resulting slot fingerprints. Reopening derives the same evidence
  from that world and template. No mutable external roster is consulted.
* Original submissions enter the existing portfolio provisionally.
  An uninterrupted application keeps its ID and original position.
  A live withdrawal and re-entry use the normal fresh-origin logic.
  At the field cut a negative date requires the matching notice, original
  submission and scope. No historical position is read as a live
  command. An ordinary live-only schedule still refuses a negative date.

### Native W52 evidence

Both test slots were authored for three applicants, at (−2, 1) and
(−1, 2). The bulletin preceded both at ordinal −3. Main closed W3,
Q Entry ran W4–5, Draw W6, Q matches W7 and Main W8. W9 published
the results. The first four live decision slots had no tournament
ranking reference. All six subsequent slots retained the W3 reference.

[850a9d96 on Python 3.12.10](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51603339463/job/159497289685)
passed six new tests in 72.37 s and 16 controls in 10.75 s with
11 deselected. In the 48-player world, 43 players confirmed, six
from before W1 and 37 live. Two earlier and ten live applicants
made the field. Forking before the W1 Schedule and independently
running both paths produced identical approved fields, Main and Q
draws. Only the original continued through play. The 11 matches had
496 rallies and one BYE holder lost his first match. Verified all
12 players' points, W3 Best 15, cold restart between Q and Main, three
anchor-free audits, two restores, two forks and 22 cold log checks.

[0ac14fde on Python 3.12.10](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51603974579/job/159499377393)
extended the same path to the v11 seeded opening and the intermediate
field decisions. All three targeted pytest processes within the test step passed.

* In 98.38 s the 96-player world produced 81 confirmed applications
  including all six earlier submissions. Main selected 21 direct
  entrants at W3 and again at W5. Q had 14 direct entrants and two
  outstanding WC places at W5. Both fields used the W3 publication.
  Each WC list promoted a reserve. In Q a nominee had already qualified
  by direct acceptance. The 40 distinct competitors included one
  pre-Run applicant and 39 live applicants. Main 28 had four BYEs
  and three wild cards. Q16 had eight seeds, four sections and two
  wild cards. The 12 Q and 27 Main matches produced 2,040 rallies.
  Checks included results, points, published rankings, Save, reopening
  between Q and Main, two cold reads of all 39 logs, two Replay
  audits, two restores and one fork.
* The unchanged live-only opening control passed in 49.35 s with
  11 matches, 531 rallies, two first-match BYE losses and 22 cold
  log checks. Its applications all started during the Run.
* 15 source, seed and integrity tests passed in 8.05 s. The L5 check
  rejected a changed root fingerprint, missing proof, duplicates,
  another Branch, altered slot, date, validation fingerprint, window
  or application ID. The Saved head stayed unchanged.

These were targeted selections on two successive commits. The
first run reported 77 warnings in its controls and 11 deselections.
The second reported eight warnings in the integrity selection.
Warning details were suppressed. No broad suite was scheduled.

### Integration and limits

Relative to pinned #2399 `9abf0938`, the ATP branch at this check
has 81 changed paths excluding the diagnostic workflow. The overlap
with #2412 `f1df5bc7` is still five files. This increment touches
two of them. Preserve the earlier single-delta integration plan. In
native_creation, bind the opt-in historical digest before returning
the opening. In native_entry_portfolio, preserve #2412's batched
outcomes, receipt index, memoized live origins and paged lists.
Include the original applications only when requested, before the
first live decision and only for the shown Edition. Check historical
visibility in both inspect_saved_entries and is_public. Verify the
same origins at Main close, Final Commitment and Draw. Run the tests on
the actual combined tree before any integration decision. The file
comparison alone gives no combined CI or CodeScene evidence.

For multiple Editions, a player can have two applications in the
same slot. The single-Edition provisional priority of 1 cannot be
reused independently for both. The next extension should validate
one complete historical slot across all affected Editions and
preserve unique player priorities across the W1 boundary. Keep
reconstruction scoped to the current authenticated opening. Profile
its cost before expanding to many events. The seeding review
population remains 202 of 1,743 candidates, without new approval,
historical assignments or changes to data rights.

## Shared pre-Run Main slots across Editions

Phase II, 24 December 2026. This supersedes the earlier single-Edition
limit. The timing and allocation are synthetic. Each v3 bulletin supplies
a sequence of dates, slots and counts. Across the selected bulletins we
require one pool of opening professionals with a separately dated v87
decision strictly before the earliest submission. Selection consumes
the sorted pool without replacement *within* each Edition. A player can
apply to multiple events, including at the same time. This is a fixture
to test ownership and overlap, not pre-Run player AI.

All actions at a given original position are sorted by Edition and
player, then validated together by the existing historical validator.
Each action retains its own announcement, scope and eligibility checks.
The slot fingerprint covers the complete simultaneous set. An otherwise
valid isolated application cannot stand in for its half of a joint
decision. The opening digest for multiple archived Editions covers
both the slot resolutions and the provisional priority labels. The
single-Edition digest and record ID convention stay unchanged.

Labels start at one per player and follow original position and then
Edition ID within a tie. As in EntryPortfolio, they carry no admission
or sporting precedence. The first live decision reconsiders preferences
across open events. Original identities are preserved only while the
application is continuous. Both initial lists use the same authenticated
root, filtered by Edition. Later events without archived submissions
retain the normal publication boundary. Cutoff reads share evidence
only within one review on one authenticated Saved state.

### Two Q16 tournaments in one L5 career

[Head 100a1ee9, job 159515879865](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51608887290/job/159515879865)
passed three targeted pytest selections under Python 3.12.10.

| Selection | Actual evidence |
|---|---|
| Joint competition, 1 passed in 280.13 s | 96-player world, 11 earlier submissions from six players. Five applied to both tournaments. Three historical slots held 5, 3 and 3 actions. All 11 IDs and positions persisted through ten live decisions. No tournament ranking reference in W1–2. W3 Main cut and W5 Final Commitment retained W3. |
| Integrity and mixed visibility, 3 passed in 50.99 s | Reordering the inputs to reconstruction produced equal evidence. A foreign application ID, a partial slot, a duplicate notice and a changed package failed validation. With only M28 open before W1, M32 stayed hidden until the W2 Save. Both Draws were committed and audited. This control ended before play. |
| Prior single-Edition path, 7 passed in 97.49 s | 43 confirmed, six earlier and two earlier in the Draw, 11 matches and 496 rallies again. Both W1 paths retained equal fields and draws. |

The last two selections each reported one deselection and eight
warnings with details suppressed. The separately selected joint
competition ran once. Its M28 (3 Main WC, 2 Q WC, both reserves used)
and M32 (no WC) each had eight Q seeds in four sections. Both Draws
in W6 included four earlier applicants each. The 40-player field and
the 44-player field shared 40 competitors. These counts describe
participations and must not be added as distinct people.

M32 played first at site B in W7. After Save and restart M28 played
at site A under the existing reviewed transfer. MatchEngine produced
43 and 39 unique matches respectively, 4,101 rallies overall. W8
published both sets of results. Checks covered per-event awards,
counted ranking results, the original and a Fork, two restores, two
Replay audits, 164 cold log reads and three announcement cuts on
each lineage. Each binding retained the W3 Best 15 publication and
rejected a later snapshot and Best 14.

## Explicit opening publication at the W1 Main cutoff

Master §15.1 permits an event to reference another existing Official
snapshot. For a Run starting in W1 there is no completed Run week
immediately before W1. The default `single-main-close.v1` still
refuses this case. No W0 publication or historical ranking is inferred.

Use the existing `single-explicit-publication.v1` reference on a
reviewed template with negative Main open and both Main close and
publication at ordinal zero. The timing projection uses
`opening_main_timing.v3`. All pre-Run decisions still see no ranking.
Only the live suffix gets an explicit `EditionEntryTiming` override.
The native Portfolio must find the matching Official snapshot under the
current Saved owner. At Draw it must agree with the W1 receipt and on
cold read with the independently supplied template, ranking policy and
binding. A missing, pre-Run or later snapshot is not a substitute.
The original v1 and variable v2 timing paths keep their former rules.

This is a technical option for a separately reviewed Edition. The
existing 27-year timing sensitivity table above
uses different proxy offsets and no historical approvals. Of its
1,636 source-only occurrences, 31 fall in the W5 proxy band with
Main close at W1. This motivates an explicit-reference test. It gives
no evidence that any of those events should use this override. Another
117 would require a publication before the Run even under that proxy.
No join to the 1,743 candidates or new approval is implied.

[Head dc744174, job 159518985312](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51609798121/job/159518985312)
passed six new tests in 42.60 s and 63 controls in 69.19 s under Python
3.12.10. The controls reported 338 warnings, with details suppressed.
The new career used six applications from ordinal −1, slot 1. Its Main
closed in W1, Q Entry ran in W2, Draw in W4, Q play in W5 and Main in
W6 after a Save and restart. W7 published the results. All four live
decision slots used the fingerprint of the original W1 Official snapshot.
Both cold checks verified Entry and Draw against that actual publication
at ordinal zero, rejected Best 14 and the later snapshot, and checked
11 logs each. The 12 players produced 11 matches and 605 rallies.
The test checked points, two Replay audits, two restores and one Fork.
The single-reference default still failed at a W1 Main close as required.

### Current integration notes

Keep #2401 and the overnight branch as provenance. Bring across one
ATP delta relative to #2399 `9abf0938`, excluding the diagnostic
workflow. On `dc744174` that is 83 paths. #2412 `f1df5bc7` has 208
paths and the same five shared files. The only two touched by this
increment are native_creation and native_entry_portfolio. Keep
the integration candidate's existing optimizations. Compute the
opening proof from all archived Editions even when the user requests
a single page. Filter the display only after authentication. Test
both historical lists and the case where M32 remains hidden until
the W2 Save. Test W1 with an explicit reference and require failure
without it. The two jobs ran on separate commits. No combined CI,
CodeScene or clean patch application is claimed.

Next, prioritize authentic earlier ranking references where the
publication precedes the Run. Reuse the prestart publication owner
and independent template checks. Do not copy the initial W1 table
backwards. A source must identify its week, scope, rule version
and reviewed rows before it can feed a native Draw. Keep this
separate from historical approvals and from pre-Run player AI.

### A publication effective before the Run can govern a live Draw

The opt-in synthetic opening notice v4 carries an explicitly supplied
prior Official table and a dated ranking policy. The new path covers
Main close at ordinal −1, live Q opening at ordinal 0, and a live Draw.
Earlier Q and pre-Run Draw remain outside this path. Require a reviewed
table with the exact clock, week, policy and rows, consistent across
Editions for that publication. Check dated v87 professional status,
including ranked players who did not apply for Main. Do not copy the
W1 table backwards. Archived applications see the earlier table only
once it becomes public. The existing field resolver uses the same
historical binding at admission and Draw.

The synthetic careers supply an invented reverse-order table, completed
through −2 and effective at −1 under Best 7. The bootstrap fixture
provides player IDs only. This exercises consumption of a publication,
not recomputation of earlier results. Live W1 remains Best 15. Main
applications span both sides of publication. Q decisions run in W1,
Draw in W3, Q play in W4 and Main after restart in W5. Publication
in W6 is checked against played results. For concrete availability,
the signed W1 schedule includes the original Main cut at [−1, 2].
Reconstruct it from the archived applications on read. Resolve live
commitments separately. No prior live commands are manufactured.

[14b16158, job 159527614105](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51612386936/job/159527614105)
passed 6 new tests in 38.95 s and 46 controls in 44.29 s (68 warnings
in the controls, details suppressed). In the small career, ranks 1–4
went directly to Main, 1–2 were seeded there and 5–6 were seeded in Q.
The 11 matches had 511 rallies. Both cold checks rejected Best 14 and
a later table. The separate explicit W1 control retained 605 rallies.

[ea559765, job 159529894817](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51613067429/job/159529894817)
passed seven tests in 57.64 s, including rejection of a different
same-date binding, but the M28 preview blocked the job with
`OPENING_HISTORICAL_RANKING_ROSTER`. The test assumed that 36
professionals from a package-free fixture would qualify in the
packaged Run. The edition source contributes to Run identity, which
is an input to professional status. Keep the validation. The synthetic
test now supplies eight IDs from opposite ends of the allocation order
and independently checks their eligibility and actual membership in
the packaged Run. A change to Run identity can require a new fixture.
A production package must reconcile player identity and dated eligibility
before accepting an imported ranking.

[32c58ca4, job 159531347612](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51613495335/job/159531347612)
changed only this test and workflow selection. The M28 retest passed
in 83.16 s. All eight cases therefore passed across two jobs with
identical implementation code. There was no single final full run.

* 96-player world, 32 archived Main applicants. The first four of 21
  direct entrants were ranks 5–8. Ranks 1–4 entered through live Q
  applications only and led the provisional Q list. None displaced
  a direct Main entrant. The WC commands then resolved both lanes.
* Three Main WC, two Q WC, a reserve used in each, four Main byes,
  eight seeds in four Q sections. Twelve Q and 27 Main matches
  produced 1,997 rallies. Published results covered 40 players.
* Both careers checked points, two cold reads, two Replay audits,
  two restores and one Fork each. Each cold read checked every match,
  three notice cuts and the original publication against substitutions.

### Early calendar sensitivity across 27 seasons

Using the exact reference blob and ISO start-week proxy above, split
the 117 earlier-publication occurrences into W1 through W4. Compute ISO
year and week from the Thursday of the start week. Exclude ISO-year
mismatches from W1–4. Recombining the split matched all six previous
buckets for each of the 27 years. Only two proxy occurrences start in
W4. The next priority is archived Q decisions and a Draw at or before
the W1 boundary, driven by original publications. W1 and W2 together
account for 107 of the 117. This is a prioritization proxy only. Actual
first Q dates, timing versions and exceptions require separate evidence.

| Season | W1 | W2 | W3 | W4 |
|---|---:|---:|---:|---:|
| 2000 | 3 | 2 | 0 | 0 |
| 2001 | 3 | 2 | 0 | 1 |
| 2002 | 3 | 2 | 0 | 0 |
| 2003 | 3 | 2 | 0 | 0 |
| 2004 | 0 | 3 | 2 | 0 |
| 2005 | 3 | 2 | 0 | 0 |
| 2006 | 3 | 2 | 0 | 0 |
| 2007 | 3 | 2 | 0 | 1 |
| 2008 | 3 | 2 | 0 | 0 |
| 2009 | 1 | 2 | 2 | 0 |
| 2010 | 2 | 2 | 0 | 0 |
| 2011 | 2 | 2 | 0 | 0 |
| 2012 | 2 | 2 | 0 | 0 |
| 2013 | 2 | 2 | 0 | 0 |
| 2014 | 2 | 2 | 0 | 0 |
| 2015 | 1 | 3 | 1 | 0 |
| 2016 | 3 | 2 | 0 | 0 |
| 2017 | 3 | 1 | 0 | 0 |
| 2018 | 3 | 1 | 0 | 0 |
| 2019 | 4 | 1 | 0 | 0 |
| 2020 | 0 | 2 | 1 | 0 |
| 2021 | 2 | 0 | 0 | 0 |
| 2022 | 2 | 2 | 0 | 0 |
| 2023 | 1 | 2 | 0 | 0 |
| 2024 | 1 | 2 | 0 | 0 |
| 2025 | 1 | 2 | 0 | 0 |
| 2026 | 1 | 1 | 2 | 0 |
| Total | 57 | 50 | 8 | 2 |

The 202 keys proposed for seeding review among 1,743 candidates remain
unchanged. No join to these 1,636 source occurrences, new historical
assignment, approval, data right or playable ATP season follows.

### Integration after the prior-publication increment

Use one ATP delta from pinned #2399 `9abf0938`, excluding the isolated
workflow. Keep #2401 and the overnight branch as provenance. The delta
has 84 paths excluding that workflow. #2412 `f1df5bc7` has 208 paths
from the same base. Five paths overlap. This increment touches two
of the five. Preserve the optimized live ranking projection in
`native_qmain.py` and filter out negative ordinals before the live
lookup. Obtain the prior table independently through the verified
binding. In `native_entry_portfolio.py`, retain the receipt indexes,
public visibility and paged reads. Verify the whole signed opening,
including cutoffs, before paging the response. Other shared files
are native_creation, draw_authority and draw_input_authority.

Recheck the sparse and small prior fixtures, W1 override, shared
historical slots, and live-only four and eight seed controls after
porting. No combined CI, CodeScene or clean patch application claimed.

### Qualification Entry across the opening of a Run

The opt-in synthetic opening notice v5 carries separate ordered batches
for Main and Q. The v4 contract still requires Q to start at W1. Under
v5, Main must close before W1, Q must open before W1 and remain open
in W1, and the Draw must follow the live close. Dates come from the
versioned template. Negative weeks never become live commands.

The same dated v87 fixture allocates each eligible player at most once
per Edition, across both windows. The historical validator checks the
declared application against the actual window and the publication
visible at that time. The existing opening digest covers both sets of
actions. Its existing storage name `archived_main_fingerprint` is retained
for compatibility. The signed Main cutoff uses Main submissions only.
For Final Commitment and Draw the original submission lookup requires
the precise Edition, player, window, slot and validated submission.
An applicant outside the direct Main cut keeps the original Main
application under Master §15.1.

The test uses Main at −3 and −2, a synthetic publication effective at
−2 from completed data through −3, and Q at −1 and W1. It checks the
two original Q slots after each W1 decision. Draw is W2, Q play W3,
Main W4 and live publication W5.

[427691ed, job 159534848460](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51614542891/job/159534848460)
passed nine scope and origin checks in 2.90 s and one L5 career
in 101.64 s. The W52 M28/Q16 fixture had 24 original Main applications,
16 original Q applications and additional W1 applicants. The Main
cut at [−2, 2] selected 21. The two W1 decisions retained all 16
original Q IDs and positions (12 + 4). After WC resolution the
16 Q participants came from three original Main applications, 12
archived Q applications and one W1 Q application. Both WC lanes
used a reserve. Four Main byes and eight Q seeds were checked.
The 39 matches contained 2,146 rallies. The test checked points for
40 players, restarted between Q and Main and checked all 39 matches
in each cold audit. Two Replay audits, two restores and one Fork
passed. Both reads verified the −2 publication under synthetic Best 7
and rejected Best 14 and substitution of a later live table.

[d3db1a21, job 159536294453](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51614963796/job/159536294453)
added only a test and changed workflow selection. It passed 38 checks
in 10.22 s (eight warnings, details suppressed) and seven prior
publication checks in 58.85 s. The two-Edition creation preview
validated a simultaneous set of 29 Main and 16 Q decisions at [−1, 2].
Eight players applied to both, with different application IDs and
unchanged original positions. Reversing reconstruction order gave the
same archive. This is a preview and reconstruction test, not a second
two-event career. The v4 small live career repeated its 11 matches
and 511 rallies. The older v4 M28 career was omitted. The two jobs
used the same engine code and separate targeted selections.

### Remaining boundary and integration

W2 play with a W1 Draw is the next separate case. A completed
pre-Run Final Commitment must be evidenced before the first live
decision. In v5 the imported applications are deliberately provisional.
The current Draw path reads a first live Q decision and only admits
confirmed applications. A fully closed window has no such receipt.
Require the original validated commitments and frozen field at their
actual times, independently verify them through Schedule, Draw and
cold reopen, and test that the first W1 decisions for another Edition
cannot reopen that field. Do not mark the entire root confirmed or
create a fictitious W1 decision. A pre-Run Draw for W1 play remains
a further case.

This changes none of the 1,743 candidate statuses, the 202 proposed
seeding keys or the source-only sensitivity counts. A W3 fixture
does not validate actual historical offsets. On the isolated branch,
the single ATP delta from #2399 `9abf0938` now has 85 paths excluding
the diagnostic workflow. The overlap with #2412 `f1df5bc7` is still
five paths. Only native_entry_portfolio changes among the five in
this increment. Preserve the optimized receipt paths, validate the
whole opening first, then select only original Main rows for the
Main cutoff. Retain both origins for later fields. No combined CI,
CodeScene or merge readiness claimed.

### W1 Draw from pre-Run Final Commitment

On the isolated ATP branch, the optional synthetic notice v6 supports
a Q close and Final Commitment at ordinal −1 followed by Draw in W1.
Master §15.1 makes the end of Q Entry the default commitment deadline.
The fixture supplies an explicit decision at the last slot for every
validated application, in chronological slot order and then by player ID.
The deadline must follow all application slots. The W1 package cannot
implicitly confirm a roster or omit a decision. A Main withdrawal needs
a separately verified promotion path and is rejected by this variant.
The fixture handles withdrawal from Q before confirmation. It does not
simulate historical player decisions or assess sanctions.

The historical input uses the existing Entry Portfolio resolver with
a pre-Run week and only previously validated applicants. The opening
digest binds the historical slots, Final Commitment results and original
priorities. Other Editions keep their own provisional lists. W1 Schedule
records the original Main cut and the committed field, including the
ranking, original positions and full field fingerprint. The Draw and
Saved checks require the same field. Wild cards and their reserves
still resolve at Draw. A missing or changed applicant fails closed.
No live Q decision is manufactured for the completed window.

[338d507f, job 159546930194](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51618134043/job/159546930194)
passed 10 tests in 23.43 s and the full synthetic career in 107.08 s
on Python 3.12.10.

| W52 check | Observed result |
|---|---|
| Original submissions | 24 Main and 20 Q. The last Q applicant withdrew, leaving 43 confirmed. |
| Main closed at [−3, 2] | 21 direct entrants. Original synthetic Best 7 effective at −3, completed through −4. |
| Final Commitment at [−1, 2] | The same 21 direct entrants and 14 provisional direct Q places with two Q WC outstanding. |
| W1 | Schedule then Draw with no live Entry slot for this Edition. Main 28, four byes, Q16 with eight seeds, three Main WC and two Q WC, reserve used in each lane. |
| W2 through W4 | 12 Q matches, Save and process restart, 27 Main matches, 2,068 rallies in total. Awards checked for 40 players and results published. |
| Recovery | Two cold inspections of all 39 match logs, two Replay audits, two restores and one Fork. Both reads rejected Best 14 and a later publication. |
| Mixed W1 | Two live decisions for another Edition, server restart, delayed W1 Draw and Replay. Both decisions retained the closed list and the signed field matched at Draw. This check ends before play. |

[7ae9e120, job 159548469316](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51618592655/job/159548469316)
changed only test support, tests and workflow selection. The compact
v2 list career passed in 32.37 s. Another event opened live Entry
after the W1 Draw. After 12 Q matches, the W3 decision compacted all
44 original applications, including the withdrawal. A cold read
recovered the same 43 public applications from the opening evidence.
Replay passed. This check ends before Main.

Another 48 controls passed in 101.48 s, including the v5 crossing
case with the original 39 matches and 2,146 rallies. The two v4
career tests were excluded. These are 60 targeted passes across two
jobs with the same implementation. No full-suite result is implied.

### W1 play and integration boundary

A W1 Draw for later play is distinct from a Draw that happened before
the Run. For a reproduction of the remaining limit, move first Q play
to W1 while retaining the one-week Draw lead. The nominal Draw is then
−1. That cannot be a live RunWeekPosition. Native creation also requires
an opening with no receipts, transitions or adopted Editions
(`native_creation._check_opening`). The existing `native_qmain.bind_draw`
binds its feeder plan to a real Saved source revision.

Recommendation for the coordinator: keep that empty root invariant.
Design a separate, verified pre-Run Draw source and adopt it through
the ordinary Saved path before the first W1 match. Require the original
clock, publishing policy, applications, commitments, WC, seeds, topology
and Draw to agree independently. Reject a re-draw on W1 and a changed
source on restart, Replay, Restore or Fork. A pre-Run Draw for W1 play
has not been validated.

From #2399 `9abf0938`, take one ATP delta of 86 paths without the
diagnostic workflow. #2412 `f1df5bc7` still has five overlapping
paths of 208. This increment touches only native_entry_portfolio
among those five. Keep the optimized receipt indexes and pagination.
Treat the authenticated opening as the original list owner when no
live decision predates Draw. Verify the v4, v5, v6 and compact list
paths together on the eventual joint candidate. No combined CI or
CodeScene result is claimed.

The 27-season inventory remains at 1,743 candidates and 202 proposed
seeding keys. The W2 proxy band has 50 occurrences in the separate
source-only calendar. No actual historical offsets, assignments, rights
or approvals are inferred from the W2 test.

## W1 play from a pre-Run Draw

This resolves the W1 play case above for synthetic packages. The
opening still contains no live command, adopted Edition or transition.
The original Draw is part of the reviewed creation facts. The first
Saved Schedule authenticates its fingerprint. A new `adopt-draw`
stage must then use the original Draw before any live Entry decision
or match. Both commands use the existing native Portfolio and Saved
chain. The original Draw and its adoption have distinct command IDs.

| Position | Evidence required in this fixture |
|---|---|
| −7 | Version 7 opening notice for the exact selection |
| −5 and −4 | Main applications. Best 7 effective at −4 uses results through −5. |
| −3 and −2 | Q applications. Final Commitment at −2, slot 2 follows all applications. |
| −1 | Full Draw from confirmed professionals with dated v87 evidence. WC authority v4 retains this date where applicable. |
| W1 | Schedule, adoption, 12 Q matches |
| W2 and W3 | Main after process restart, confirmation and ranking publication |

Creation and adoption share the native input builder. The reader
validates the stored Draw through the existing canonical replay checks.
Adoption independently resolves the field, seed rule, nominees and
reserves. It checks the source against these inputs and freezes its
feeder plan using the actual Saved parent. A changed input fails the
operation. There is no live Draw fallback for missing pre-Run evidence.

Only the adjacent boundary is enabled. Version 6 retains its Draw in
W1 for later play. Version 7 requires Q close and commitment at −2,
Draw at −1 and first play in W1. The synthetic review restricts WC
candidates to confirmed applicants with original eligibility evidence.
Wider historical nominations would need their own dated evidence.

### Native career checks

[67529f23, job 159557400268](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51621260543/job/159557400268)
passed 18 controls in 108.39 s and two full W1 careers in 150.00 s
on Python 3.12.10. The control process reported 111 warnings with
details suppressed. Its selection included the earlier v87 replay
fixture and a full v6 career. The original v87 test file was restored
byte for byte after a test filename collision in the initial working
commit. W1 play now lives in a separate module. The initial seven
passes are excluded from totals.

| Notice | Main / Q | Main / Q WC | BYE | Q / Main weeks | Matches | Rallies | Award rows |
|---|---|---|---:|---|---:|---:|---:|
| v7 | 28 / 16 | 3 / 2 | 4 | W1 / W2 | 39 | 1,909 | 40 |
| v7 | 32 / 16 | 0 / 0 | 0 | W1 / W2 | 43 | 2,398 | 44 |
| v6 control | 28 / 16 | 3 / 2 | 4 | W2 / W3 | 39 | 2,068 | 40 |

Both v7 cases used 96 synthetic players, four Q sections and eight
seeds. M28 used reserves in both lanes after one Q applicant withdrew
at commitment. M32 retained all 44 applicants. The tests compared
the seed placements, award rows against played rounds and nonzero
published points against those awards. Each career checked both
lineages, including two cold reads of all match logs, two Replay
audits, Restore to Draw and back to publication, Fork and SQLite
integrity. Cold reads rejected Best 14 and later publications.
The v6 totals match the previously observed control. That comparison
alone is not a byte-level comparison of two careers.

A separate restart after Schedule compared the full adopted Draw and
inputs to the creation copy. Negative checks cover a missing or damaged
source, changed seed, foreign branch, source command substitution,
invalid cut positions, WC date substitution and WC version downgrade.

[c9001091, job 159559340505](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51621833665/job/159559340505)
added tests only. 46 checks passed in 4.68 s, including the refusal
to fill a 15-player Q16 field from the live roster. Four unrelated
career cases were deselected. A mixed career passed in 41.45 s.
The original Draw was adopted before two live W1 decisions for another
Edition. All 43 confirmed applications stayed fixed. After 12 Q matches,
the W2 decision compacted 44 records including the withdrawal. Cold
inspection and Replay preserved the original field. This check ends
before Main.

[ec1229dd, job 159560610209](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51622215565/job/159560610209)
passed five tests in 50.70 s. This revision added an existing
commitment check to creation when multiple prior Draws are present.
The incompatible venue case failed closed in preview. At a shared
site both Draws were preserved, each with a potential overlap warning
for 40 participants. Both inputs matched after cold reopening and
Replay. This test ends before any match assignment. The normal global
slot authority still decides concrete conflicts. No automatic priority,
withdrawal, sanction or replacement was introduced.

There were 69 distinct targeted tests across those three jobs.
The last job added two and repeated three after the multi-Draw guard.
The full careers ran on `67529f23` before the multi-Draw guard was added.

### Coverage and integration recommendation

The W1 and W2 proxy bands in the 1,636-row timing study contain
57 and 50 starts respectively. There is now a synthetic example
for each boundary. No join to the 1,743 historical candidates is
implied. The 27-season table, seven seeding proposals (202 keys,
including 103 M28/Q16 and 67 M32/Q16) and all approval and rights
statuses stay unchanged.

Take the complete ATP difference against #2399 `9abf0938` once,
excluding the diagnostic workflow (89 paths remain). The intersection
with #2412 `f1df5bc7` is five paths. This increment changes
`native_creation`, `native_entry_portfolio` and `native_qmain` among
them. Preserve optimized receipt reads and paging as well as both
Draw authority modules. Keep the empty creation root, source and
adoption identities, original inputs and signed Schedule checks.
Run v6 and v7 together on that joint candidate before broader acceptance.
No combined CI, new CodeScene result, historical import or merge.

Next, take two same-site fields through actual slot assignment.
Check the exact conflicting players and that a rejected slot leaves
both Saved Draws, history and points intact. Also check a compatible
staggered fixture through publication. Do not equate the shared-site
warning with proof that both tournaments can finish.

## Concurrent W1 qualification from two pre-Run Draws

Both starts use one synthetic W52 package in a single native career
with 96 players. The two fixtures share the same venue. Master §§6.6
and 13.6 require the global slot to decide actual playability. The
timing overlap of two tournaments alone does not exclude a player.

[First check on d9d4bc62](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51624066199/job/159566823789)
passed two controls in 25.12 s and the staggered career in 187.05 s.

| Order adopted | Field | Q slots W1 | Main slots W2 | Q / Main matches |
|---|---|---|---|---:|
| First | M28/Q16, 3 Main WC and 2 Q WC | 3–4 | 6–10 | 12 / 27 |
| Second | M32/Q16, direct | 1–2 | 1–5 | 12 / 31 |

The two fields shared 40 players. The M32 played first despite being
adopted second. Both Draws retained eight Q seeds and their original
inputs. The test stopped and restarted the process between Q and Main.
The 82 distinct matches produced 4,444 rallies. Round awards were
checked against played results. W3 published both Editions with the
native Best 15 policy and a 52-week validity. Both the original and the
Fork passed Replay and cold reads of all logs in batches of 64 and 18.
The Fork restored the pre-Main state and then the published revision.
Both lineages retained the dated Entry ranking at −4 and rejected
Best 14 and substitution of a later reference.

### What creation now reports

[Follow-up on df08f06e](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51624799329/job/159569313716)
passed 11 selected checks in 38.17 s and the mid-qualification collision
in 27.65 s. Both jobs used Python 3.12.10. Across the two jobs this is
13 distinct test cases. The two venue controls ran twice. The full
82-match career ran on the first commit. The second commit checked
its staggered preview again, without repeating the entire career.

The existing pairwise commitment check used to discard a non-blocking
warning at preview. Creation now includes each such warning once in
`prestart_commitment_review`, ordered by Edition IDs, before hashing
the preview. Absence of warnings preserves the old shape. No new
match authority or live re-draw is involved. Both adoption receipts
were checked against that original review. Omitting the warning from
the confirmation hash failed before a database was created.

- Two M28 fields, same round positions. Preview showed 40 common players
  and seven shared positions. The first slot contained 16 matches and
  16 player conflicts. Each player was checked against a pair of match IDs,
  one from each Edition. The slot and both individual matches of the first
  conflict were refused at command preview with HTTP 409. The full state,
  ranking, checkpoint, next slot and Saved head were unchanged on restart.
  Replay and both original Draw checks passed with zero results.
- Second M28 qualification delayed one slot. The first eight matches
  finished and were saved. All eight advancing players then had conflicts
  in the 12-match second slot. Its preview returned HTTP 409. Cold reads
  verified all eight match logs, both Draws and the unchanged Saved state.
  Replay passed. This test ends at the refusal. No priority, replacement,
  sanction or automatic rescheduling was introduced.
- Incompatible sites retained their creation refusal. Staggered slots
  produced no overlap warning. The shared player count alone triggers
  neither a refusal nor an assignment to an alternative tournament.

### Handoff for the joint candidate

A read-only source comparison against #2399 `9abf0938` and #2412
`f1df5bc7` found 89 ATP paths excluding the diagnostic workflow and
five shared files. Take the ATP delta once and retain the candidate's
optimizations. The following three functions have changes on both
sides that need specific review.

| Function | What to keep | Joint check |
|---|---|---|
| `native_entry_portfolio.inspect_saved_entries` | Keep the requested page and batched Draw outcomes. Authenticate the opening notices and show original applications before the first live decision. | First and later pages at root, after Schedule and after each adoption. |
| `native_entry_portfolio._applications_by_edition` | Recover missing closed lists only for requested Editions with original commitments. Retain the joint reader's dropped-list membership checks. | Repeat the compact W2 closure with a page that excludes the original Edition and a page that includes it. |
| `native_qmain.verify_live_sources` | Keep the joint compact week/fingerprint projection. Filter negative publication ordinals out of live ranking lookups and verify the opening independently. | A −4 publication and live references on the same pointer before and after a Fork. |

Keep both Draw fingerprint optimizations and the verified-head read
path. Preserve the ATP creation review in `native_creation._prepare`.
This is a source comparison only. No joint tests or CodeScene run are
claimed. The 27-season, 1,743-candidate inventory and 202 proposed
seeding keys are unchanged. No historical calendar assignment or
distribution clearance follows from these synthetic checks.

### Saving a single independent match during an overlap

[94634574, job 159570994984](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51625308743/job/159570994984)
passed in 49.34 s on the same production code as df08f06e. This adds
a fourteenth distinct case across the three jobs. M32 played its
first eight Q matches before M28 entered the second slot. Five
players had actual conflicts in a slot of 12 matches. The full-slot
preview was rejected. An independent match with no contested player
then completed via the native single-match command and was saved.
The pending slot retained 11 matches and the same five conflicts.
No new points were published.

After Fork and cold reopening, both pointers matched the Saved slot
including its snapshot fingerprint, accepted match and pending
assignments. Both refused an individual conflicting match with
HTTP 409 and preserved the view. Anchor-free Replay and cold checks
of the nine detailed logs and two Draw references passed on each
pointer. The test stops at that boundary. It does not resolve a
collision or establish a withdrawal rule.

Next check different orders of independent matches from the same
snapshot on two pointers. Compare sporting results and logs separately
from command and revision identities. Keep unresolved matches subject
to the existing availability and withdrawal policies.
