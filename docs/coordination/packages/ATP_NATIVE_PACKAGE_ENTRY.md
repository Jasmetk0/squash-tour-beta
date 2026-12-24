# ATP Earth · Entry packages and qualification candidates

24 December 2026 · Phase II follow-up · HOLD

This is an isolated extension of [the Phase II work](ATP_NATIVE_PHASE_II.md)
at `33914846645561314f564afea3b1f8f248ab5ddc`. The two earlier heads,
the draft integration and buuk are unchanged by this work. All exercises
use disposable synthetic squash data. No historic assignment, approval,
license, playable season or release follows from a passing check.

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

The [unchanged initial scope](ATP_Q16_REVIEW_SCOPE.json) fixes 170
keys. The [supplement](ATP_SEED_REVIEW_EXTENSION.json) fixes 32 further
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
