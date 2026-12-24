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
draft seed components. With this extension, the two original Q16 families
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

The highest-value follow-up is the opening bridge. On this base an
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
