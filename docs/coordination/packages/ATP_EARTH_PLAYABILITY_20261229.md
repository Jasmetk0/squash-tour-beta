# ATP Earth playability · 29 December 2026

Review branch `review/atp-earth-playability-20261229` starts at
`a67574fa6f28b89820ff3126b68d9f07d05cae7f`. Results here are local. Radim owns
the sporting decisions and merge. The [22 December decision](../GEN2_COORDINATION_CHECKPOINT_2026_12_22.md)
requires approval of versioned templates with exact edition sets and explicit
exceptions. Two historical seasons are a milestone towards 27.

## Frozen Main replacements and Finals

* **Reproduced on the merge.** Two Lucky Losers filled the saved physical
  places of one direct player and one qualifier. The event produced 11
  awards. Finals compared those awards with the 12 original applicants
  and rejected admission with HTTP 409. Player history also listed a
  zero-match result for the withdrawn direct player.
* **Change.** For a frozen template repair, Finals validates the successor
  against the original draw and counts unique concrete players in Q and
  the repaired Main. Player history uses those same saved places. Cases
  without this repair retain their existing field and award checks.
* **Evidence.** The synthetic W52 case completed 6 Q and 5 Main matches
  (538 rallies), published 11 results, admitted 8 finalists and completed
  12 group and 3 knockout matches. Both replacements retained Q points.
  The withdrawn qualifier retained Q only. The withdrawn direct player
  received no result. On a stopped copy of the affected save, player
  history changed from 1 row to 0 for that player and remained at 1 for
  the other three. This exercises the existing equal-points Race.

Run from the repository root with the pinned Python dependencies.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_saved_template_seats.py::test_finals_after_a_direct_and_a_qualified_main_withdrawal \
  tests/api/test_gen2_ordinary_template_finals.py
```

### Main vacancies on a Draw that contains Qualification WCs

The [overnight findings](https://github.com/Jasmetk0/squash-tour-beta/issues/2476#issuecomment-8180406211)
included three failures on ordinary Main WC fallback. Counting every
fixed BYE twice rejected a complete Main and could admit one place too
few. The isolated occupancy proposal is `c76106c72`. The two close
lookup tests now reach the actual database changes with an owned
selection (`18c9f1e13`).

A separate check exposed a gap on a v13 Draw. A completed Q with two
Qualification WCs was ineligible for replacement preview. Removing
that gate alone lost a vacated qualifier link. Assigning a Main reserve
also lacked the original Qualification WC authority. The proposal on
this branch validates the Saved approved field, authenticates the
original Q nominations and carries each released Q link explicitly.
No new schema or point rule is involved.

The local selection passed **34 tests**. Four new Saved cases cover
Q WCs alone, Q plus Main WCs, two Main reserves, and a reserve who has
played Q. The last case stays blocked. The checks include Q1 and Q2
in both withdrawal orders, withdrawal of seed 1 or a Main WC, two LL
placements after two skips, first or second reserve, exhausted reserves,
unchanged Q brackets, fixed BYEs and unseeded physical replacements.
The six Q matches in each case are Saved and replayed from birth.
The five Main matches on a projected successor run in memory only.
This preview does not grant permission to persist a v13 repair.

```sh
PYTHONPATH=.:src SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m pytest -q tests/domain/test_atp_fallback_occupancy.py \
  tests/experiment_gen2/test_entry_draw_snapshot.py \
  tests/api/test_gen2_ordinary_lucky_losers.py
```

## Parallel Main and Finals

The second HTTP 409 occurred during Finals Draw, after a successful
admission. In W11 the only shared player had withdrawn from the second
event's Main. Finals still checked the original field. The new check
authenticates the saved template repair before excluding the released
players from future conflicts. A qualifying winner can retain Q credit
without keeping their future Main commitment. The LL remains committed.

The synthetic control fork without the withdrawal still returns 409 and
leaves the Saved view unchanged. The repaired branch played 11 matches in
each ordinary event and 15 in Finals, including simultaneous rounds in
W12. All 37 match histories passed cold inspection and root Replay.
An incoming LL in the competing field still triggers the overlap guard.
The tests also reject a substituted predecessor fingerprint.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_template_finals_overlap.py \
  tests/api/test_gen2_saved_template_seats.py::test_finals_after_a_direct_and_a_qualified_main_withdrawal \
  tests/experiment_gen2/test_native_finals_{draw,reservation}.py
```

The selection passed 26 tests. The strengthened fork control then passed
in a separate run. A separate 30-test selection covered Finals admission,
managed history, one and two Finals, small frozen replacements and
post-draw repairs. Counts overlap.

## Week 1 opening and Finals on one schedule

The earlier importer rejected an opening notice and a later Finals
reservation even when each compiled separately. The combination now
requires chronological Finals and ordinary schedule templates. The
signed Schedule lists only actual planned rows and authenticates the
opening facts and every Finals reservation. A live Draw or adoption of
an existing pre-start Draw inserts the opening exactly once in the
declared order, leaving other Saved authorities in place.

The opening can be absent while its Draw is pending. A missing row
afterwards needs a verified cancellation or a confirmed archived result.
A pre-start Draw cannot be cancelled by a live insufficient-field
receipt. Controls cover wrong owners, order, missing reservations,
substituted notices, an integer in place of confirmation and non-integer
positions. Existing FAX order and ordinary scheduling remain separate.

Two real local HTTP and SQLite cases each played 12 Q and 27 Main
matches, confirmed 40 results, admitted eight players and played 12
group and three knockout matches. Both audited 29 commands from the
original root, restored a fork to the signed Schedule, reproduced the
Draw and audited the fork. A cold read inspected all 54 matches, three
announcement cuts and the original Best 7 ranking. A different policy
and a later ranking were rejected.

| Synthetic opening | Ranking ordinal | Ordinary rallies |
|---|---:|---:|
| Live Draw at W1 | −3 | 2,040 |
| Adopt the pre-start Draw at W1 | −4 | 2,053 |

All 93 selected tests passed across the local runs. The first run
passed 91. A cold Finals startup and a staggered opening Replay
exceeded their time limits under concurrent load. The Finals test
passed on retry. The staggered case passed separately with the
original 120-second limit for each Replay. That case checked 24 Q and
58 Main matches, 4,444 rallies, publication at W3, two restores and
Replay from creation on both the original and the fork.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_template_opening_finals.py \
  tests/api/test_gen2_ordinary_template_{archive_order,l5_bulletin,w1_draw,w1_play,finals}.py \
  tests/api/test_gen2_underfilled_finals_resilience_e2e.py \
  tests/experiment_gen2/test_native_finals_{reservation,admission}.py
```

## Proposals for the coordinator of #2476

1. Retain the immutable entry list for audit. Review the wider shared
   portfolio separately, especially `_require_available_draw` and the
   FAX overlap filter in `native_entry_portfolio.py`. A later decision
   about remaining matches and travel needs a versioned policy for past
   Q participants, including eliminated players. Changing the shared
   participant set would also change saved commitment warnings and
   potentially Replay. This branch only releases verified withdrawals
   when checking a Finals Draw against a repaired ATP template.
2. Introduce a versioned award authority for independent Official and
   Race points. `canonical_tournament_points.py` currently writes the same
   amount twice. `point_award_authority.py` and `native_finals_admission.py`
   enforce equality. Preserve legacy receipts. For a new policy bind
   the applicable Main, Q and bonus components to each channel and
   authenticate each against the original result. Retain distinct
   publication, eligibility, Best N, mandatory slot and expiry decisions.
   Verify unequal totals and a rollover on synthetic data before seeking
   authorization for any historical mapping. No historical multiplier is
   established here.
3. Conditional GS champion qualification for Finals needs a separate
   version with eligibility, priority for multiple winners, fallback,
   alternate order and cutoff. Unconditional direct-entry IDs would
   guarantee a different field. Keep the existing rules for old saves.
4. Review the shared Compact eligibility rule before enabling other
   unscheduled Entry portfolios. An independent reproduction on the
   small `synthetic-w52-entry-portfolio-v1` profile also lost the creation
   revision. `runtime_l5` requires the original competition root and
   `edition_drafts` validates that revision as native creation. A Compact
   base has its own revision ID. Determine whether each format should
   preserve the original ancestry or reject export, and check eligibility
   before journaling. No change to L5, the Draft journal, the archive format,
   the sporting identity or the Replay trust model is proposed for this slice.
5. Add a versioned counted-results contract only after Radim decides
   which results are mandatory for which players. Preserve the existing
   free Best N ranking and disciplinary zero. Specify the additional
   Finals place, missing or exempt results, expiry and tie order for
   both Official and Race. Include a distinct feeder classification in
   the sporting contract if Race needs it. A category on an award
   period selects a points table and supplies no Race classification.
6. If the squash adaptation needs separate semifinal and final formats,
   bind each complete match format to its knockout round. The existing
   reservation has one knockout setting. Keep its semantics for Saved
   records. Route any shared runtime extension through the coordinator.
7. Master §18 requires the Qualification winner's Q component to exceed
   the LL's Q component. The shared fixed-stage template allows equal
   descending values. Review the general adoption gate separately from
   historical decoding. This branch checks new ATP reference packages
   and reports existing exceptions without changing the universal decoder.
8. The general automatic runner has no policy for adopting an opening
   Draw or for choosing an action on a Finals reservation. The explicit
   Admin path for the four synthetic profiles is covered separately.
   Coordinate any general runner extension with the owner of the
   performance work. This branch leaves that runner unchanged.
9. Keep complete Q terminal evidence but filter LL eligibility by played
   completion before assigning priorities (Master §15.8). On the same
   synthetic Draw with three Q sections, two played finals and one
   automatic BYE, the ordinary ATP template and the shared post-Draw
   helper agreed on both completed losses. With a retirement in either
   final, `ordinary_template_lucky_losers._played_order` correctly
   returned only the other loser. In both trials the shared
   `native_post_draw_repair._lucky_loser_order` put the retired player
   first. Both retained the same three terminal fingerprints and
   excluded the BYE. This is a helper-level discrepancy. It does not
   establish that an Admin repair actually seated that player. Review
   the shared policy and Saved compatibility with the coordinator.
   The mixed-terminal ATP tests exercise real Draw and squash match
   results, both receipt orders and the missing-terminal rejection.
   All six tests passed. No shared rule was changed.
10. Check simultaneous pre-start Draws at the shared slot boundary
    (Master §6.6). With just one of two W1 Draws adopted, the previous
    Managed endpoint accepted Preview, Execute and Save for eight Q
    matches. It then offered four matches in slot 2. Adopting the other
    Draw returned the same week to slot 1 with 16 more matches. A complete
    first slot has 24. The exact [synthetic ATP transfer](ATP_EARTH_DENSE_TWO_SEASONS_20261229.md#two-w1-draws-in-managed-admin)
    now checks both Saved adoptions before either play action. For
    a general solution, compare installed Draws with **all** authenticated
    opening commitments due at the same slot, including pending adoption.
    Keep unrelated slots playable and review existing partial Saves
    and Replay compatibility before changing the shared service.
11. Review the [Q WC proposal](#main-vacancies-on-a-draw-that-contains-qualification-wcs)
    independently from older repairs. On the legacy path a v6 Q
    vacancy lives in the physical Draw. A subsequent v8 or v9 fallback
    needs explicit links. Starting with Q1 released, the control failed
    on either a direct or a WC second withdrawal with zero or one fixed
    BYE. A general conversion needs the predecessor Draw at the builder,
    persistence verification and fork remapping boundaries. Keep those
    changes with the shared owner. Do not infer the missing section
    from the count. The v14 template path has its own seat contract.
12. A request to skip a pending Main round in the three-week control
    is correctly blocked. The shared label
    `cross_week_qualification_incomplete` also covers this case
    (`calendar_tour_service.py` and `native_cross_week.py`). Q itself
    has already finished. Review the user-facing reason code separately
    with the owner of the shared contract. Keep both rejection checks.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_qualification_eligibility.py \
  tests/experiment_gen2/test_atp_lucky_loser_eligibility.py
```

### Executable limits of the current contracts

These are synthetic controls, independent of the historical calendars.
The [source questions](ATP_EARTH_W52_2000_2001.md#decisions-for-radim)
identify the corresponding decisions.

| Input | Observed result |
|---|---|
| Three scores of 1, 80 and 100 compete for two places | Free Best 2 gives 180 in Official and Race. A disciplinary zero in Official gives 100. Requiring the first score plus the best other score would give 101. |
| A single configured champion ranks 13 or 21 out of 22 | Both direct entries take seed 8 from rank 8. The first outcome alone cannot verify a rank ceiling. |
| Two feeders with separately dated award categories | Both publish the same configured Q/Main event category. Restricting Finals to one of the award category IDs fails compilation. |

Six additional synthetic Finals cases exercise the reservation and
the native group award policy. With seven points per group win and
increments of 11 and 13 for semifinal and final wins, the champion
stage must already contain 24. Two and three group wins then give 38
and 45. A semifinal loss adds zero. The ten boundary cases, related
domain tests and three ATP table checks passed together (57).

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/experiment_gen2/test_atp_template_contract_boundaries.py \
  tests/application/test_atp_knockout_award_preview.py \
  tests/domain/test_calendar_official_ranking.py \
  tests/domain/test_world_tour_finals_{race,participant_selection,race_replacement}.py
```

## Saved ATP group profiles

The four installed profiles for ATP Finals and Next Gen (2024 and 2025)
each completed 12 round-robin matches in two groups of four plus two
semifinals and a final. The real Calendar Tour HTTP and SQLite test
checks 60 distinct matches within their events, five BO5 slots per
event, rally records and confirmation. It closes the week and checks
every player's published total against 200 per group win, 400 per
semifinal win and 500 for the final in the ranked profiles. Next Gen
produces zero points and no counted result. Match evidence and the
published ranking agree after closing and reopening each server.

Each short Run uses its own W52 offset to put the event in S1 W4.
Admin selects eight generated players. This covers the Saved source
path with manual entries. Automatic age eligibility, Race selection,
Generation II and the historical 2000–01 seasons need separate evidence.
The original two 2025 cases remain the critical selection.

The following local run passed all 12 tests, including the Saved
catalogue and existing schedule and feeder checks.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_atp_next_gen_edition.py tests/api/test_atp_sourced_edition_catalog.py \
  tests/api/test_atp_knockout_schedule_preview.py tests/api/test_saved_atp_scheduled_feeders.py
```

## Saved ATP knockout tables

The ATP adapter reproduced a missing Master §18 guard. A synthetic
eight-place Q section paying 7, 7, 2 and 2 in descending order was
accepted even though a final-round loser entering as LL retained the
same Q amount as a qualifier. New ATP reference builds now reject that
case. A complete 8, 7, 2, 2 table passes. Matching lower stages remain
legal. Missing Q values still block validation. The Saved decoder is
unchanged.

The comparison uses the universal `KnockoutAwardTemplate` and the
existing scheduled-result mapping. The 19 available 2024–25 knockout
profiles have 19 distinct projections and two fixed tables, used by
13 and six events. All match stage by stage. The format reference is
only the authenticated ATP geometry for this comparison. It carries
no schedule, Entry, timing, publication or approval authority. Distinct
early Q values that would collapse into one result stage stay visible
with `Q_STAGE_COLLISION` and no canonical distribution.

The three new checks and the profile and universal template tests
passed together (67).

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/application/test_atp_knockout_award_preview.py \
  tests/domain/test_atp_knockout_profile.py tests/domain/test_knockout_award_template.py
```

### Play the dated knockout components

The initial Draw can now be checked against the shared
`OrdinaryKnockoutTemplate`. The comparison revalidates the full
scheduled plan, then projects the exact edition reference, seed
counts, seating capacity, Q sections, BYEs and played node count.
The universal full-field qualification seed plan must reproduce each
seeded player, section and physical slot. The Q policy comes from
the initial v3 or v12 Draw Input. A reference profile alone cannot
establish that historical policy.

The 19 existing v2 knockout profiles produced three distinct initial
shapes in the component exercise.

| Profiles | Main players | Direct | Main WC | Q places | Main BYEs | Matches each |
|---:|---:|---:|---:|---:|---:|---:|
| 12 | 32 | 25 | 3 | 4 | 0 | 43 |
| 1 | 32 | 24 | 4 | 4 | 0 | 43 |
| 6 | 28 | 21 | 3 | 4 | 4 | 39 |

Each test field has 16 Q players, four Q seeds and eight Main seeds.
It uses the verified calendar windows, synthetic people, a fixture
ranking, Draw seed 555 and explicit round slots. Each of the 19 plans
was played independently. The checks compared every ordered opponent
pair with the correct earlier winner, every slot with the proposed
schedule, and every Q and Main component with the original points
table. They also checked publication at W+1, the last included week
at W+52 and expiry at W+53 in an isolated 52-week policy.

The run completed 793 squash matches, 48,548 rallies and 812 player
results. The initial skill distribution gave 24 first-match losses
following 24 byes. A separate control kept the Draw and changed
only the skills of the four fixture seeds receiving byes. Two lost
their first match and two advanced. That extra control completed 39
matches, 2,170 rallies and 40 results. The engine and RNG are unchanged.

These are component runs with serialized match recovery between Q and
Main. They grant no historical entry, native career or season credit.
All 55 tests below passed together. Two additional comparison controls
among them cover the initial v3 and a padded v12 Draw,
including rejection of reversed seed lists, missing qualifiers, a
foreign event and a changed Draw seed.

```sh
PYTHONPATH=.:src python -m pytest -q -s tests/application/test_atp_scheduled_profile_play.py \
  tests/domain/test_ordinary_knockout_template.py
```

### Check a schedule in Admin

On the ATP Calendar page, save the Setup in a test Run starting in
2024 with two W52 years and offset 1. Load the Saved knockout profiles.
Choose an event and enter two Q slots and five Main slots. Each input
starts empty. The page checks the original Run, Branch, revision,
calendar, evidence dates, bracket and point projection before sending
the selection to the existing read-only `schedule-preview` endpoint.
It checks the returned slot sequence and fingerprints. Changing target
or editing an input invalidates the response. A background refresh of
the same revision preserves the typed slots. Verification requires
Web Crypto on localhost or HTTPS.

The browser exercised all 19 dated v2 profiles after a server restart.
The test entered Q slots 2 and 4 and Main slots 1, 3, 5, 7 and 9 solely
as probes. Thirteen proposals expected 43 matches, six expected 39.
All 19 used their own occurrence ID. The Run package state and Working
Draft matched their previous values and the UI issued zero write requests.
The catalogue still reports `native_w52_ranked_knockout_not_connected`.
No proposal approves slots, schedules an event, imports players or
produces an award. The four group profiles retain their own controls.

The web contract and component selection passed 140 tests. It includes
rejections of stale revisions, changed dates and geometry, a rehashed
empty distribution and responses for another choice. Those tests use
an API boundary. The five browser phases use real local HTTP and SQLite.

```sh
PYTHONPATH=.:src python -m pytest -q tests/api/test_atp_sourced_edition_catalog.py
npm --prefix web test -- --maxWorkers=1 --testTimeout=25000 \
  atpKnockoutSchedule.test.ts ATPKnockoutScheduleReview.test.tsx \
  ATPSourcedEditionSelector.test.tsx ATPCalendarReferenceApplyPage.test.tsx \
  ATPReferenceApplyPage.test.tsx ATPSavedRunWeekDetails.test.tsx \
  atpReferenceReceipts.test.ts ATPEarthW52Reference.test.tsx atpEarthW52Reference.test.ts
```

The browser command is in the next section. Use a disposable Run for
the Setup and Save steps. The extra 2024–25 check creates its own Run.

### Inspect an existing Saved draw

After checking a schedule, the operator can ask for its opening
Qualification pairs, round counts, BYEs and seed geometry. The optional
`schedule_preview` fingerprint binds the second read to the same proposal
and Saved revision. The server reopens the two canonical draws and checks
the initial universal template. The browser checks the response against
the proposal, including physical round and section IDs. A stale parent
clears the selection. A missing draw leaves the separate schedule proposal
available. Slot inputs still start empty. Neither action writes to the Run.

The five-phase Chromium check now includes three such reads across the 19
proposals. Two manually staged synthetic fields gave eight opening pairs
each, four or zero BYEs, eight Main seeds and four Q seeds. The third
request correctly reported a missing draw. The package and draft stayed
unchanged. A separate HTTP/SQLite test reopened both plans after restart,
rejected a changed schedule fingerprint and a different event, and played
the two reviewed plans outside the Run. They produced 82 matches, 5,145
rallies and 84 results. Another restart read the same Saved plans. Seven
existing schedule and feeder tests passed, including compatibility of the
original preview without the new query. The 17-file web selection passed
346 tests. Automatic historical entry and cross-week execution in a Run
remain open.

```sh
PYTHONPATH=.:src python -m pytest -q tests/api/test_atp_saved_draw_review.py \
  tests/api/test_atp_knockout_schedule_preview.py tests/api/test_saved_atp_scheduled_feeders.py
npm --prefix web test -- --maxWorkers=1 --testTimeout=25000 \
  atpSavedDraw.test.ts atpKnockoutSchedule.test.ts ATPKnockoutScheduleReview.test.tsx
```

## Admin reference Calendar

The stock Admin web client rejected its own ATP Calendar Setup. The
server at the merge emits v7 with sporting Category v6. The earlier web
guard accepted Setup v1–3 only. The client now recognizes the documented
pairings through v7, checks all four child identities in order and keeps
v1's original three-child contract. A profile count is displayed from
the current catalogue. It changed from eight to 23 within sporting v6.
The SHA-256 reference still has to match the reviewed Setup.

A separate failure allowed a focus refresh to carry an approval and
`use_source` decision from Draft 0 to a different preview of Draft 1.
The same React Query focus probe with a mocked API boundary now clears
both and posts nothing. The review binds the target, head, Draft, package
state, source, full preview and conflict list. An explicit refresh resets
the review. Confirmation checks the command, state owner, version step,
Setup, all child fingerprints and the frozen child order. Recovery binds
that same package. Save must return the new revision and the matching
clean Draft.

The local Chromium 151 test used an isolated same-origin production build,
the real stock HTTP API and a private SQLite database. At the pinned
source, Setup v7 had 11 category, 164 series, 2,444 calendar and 23
sporting records. The test read 65 dated ATP events in each of 2000 and
2001. Four independent browser and server sessions performed the following
operations.

| Session | Observed writes | Check |
|---|---|---|
| Stage | One Confirm | Draft +1, still at the original Saved head, five package identities matched |
| Restart | One manual Save | Recovered the same dirty Draft, new clean revision |
| Restart again | Zero | Both W52 Saved projections contained 65 rows each, packages and Draft unchanged |
| Another restart with a pending Viewer change | Zero | Both Confirm and ATP Save were unavailable, Viewer selection and ATP state unchanged |

The read-only Preview endpoint uses POST. The write counts exclude it.
The companion Vitest selection passed 62 tests including stale reviews,
wrong owners, malformed lists, changed receipts and no-op confirmation.
An independent control found that the generic package path could apply
one entity from each child while retaining all four source fingerprints.
Recovery now requires the exact union of the selected child identities,
the reviewed counts and corresponding Run entities. The Save response
must identify the reviewed parent, the package component, its fingerprint
and the next clean Draft version. Six controls failed before this change.
All 67 tests in the extended selection passed afterwards.

The server previously accepted a new ATP Confirm (HTTP 200) into a pending
Viewer change. It now refuses that combination with 409. ATP recovery
checks the actual command receipt for the complete selection, the transition
to this Draft version, the Saved parent and its resulting state. A no-op
after an unrelated change cannot establish a pending ATP installation.
The new tests also cover an actual partial package completed through the
atomic ATP action, retries after Save and stale requests. All 14 HTTP
and adapter tests passed with 299 existing SQLAlchemy warnings. The
corresponding 74 web tests passed after six new negative cases had failed.

The manual Save now compares the complete pending package state to its
immutable parent. It shows added, updated and removed entity counts per
package and lists affected versions. Back leaves the Draft intact.
The operator must confirm the complete change after inspecting it.
Stale, malformed, empty and conflicting reviews cannot enable Save.
The extended checks passed 82 web tests and five API controls. One
real HTTP case staged a different package, then a partial ATP Setup,
then the full ATP action. The review counted 176 additions across all
four packages. The live Calendar browser test also checked the five-row
review and zero writes before the final confirmation.

As with the Managed scenarios below, the local test used Playwright to
launch the isolated browser while keeping the same scenario and assertions.
This tests the stock reference package path. The current Managed creation
profiles cannot compose separately approved historical ATP and GS packages.
There is no historical match credit for this test.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_atp_reference_{draft_recovery,run_packages,calendar_run_packages}.py \
  tests/api/test_run_package_api.py tests/api/test_run_working_draft_api.py
npm --prefix web test -- src/pages/admin/ATPCalendarReferenceApplyPage.test.tsx \
  src/pages/admin/ATPReferenceApplyPage.test.tsx src/pages/admin/ATPSavedRunWeekDetails.test.tsx \
  src/api/atpReferenceReceipts.test.ts
SQUASH_ATP_REFERENCE_BROWSER=1 CHROME_BIN=/usr/bin/chromium PYTHONPATH=.:src python -m pytest -q -s \
  tests/api/test_atp_reference_calendar_browser.py
```

## Admin and Portable Careers

The local test installations use the pinned, **synthetic** ATP W52 profile.

| Transfer or operation | Observed behavior |
|---|---|
| Full, including three Branches | Import, Schedule, Save, S1 W2, restart and original-root Replay succeeded. |
| Custom with a selected fork | The dependency was restored. The fork continued independently of the primary Branch. |
| Renamed Custom and Independent Copy | The catalogue stays `imported-native-v1`. Admin checks the original package, clock, generation and graph against the reviewed recipe before offering automatic Entry. |
| Compact at S1 W1 on the merge | Export and import succeeded, then Schedule returned 409 and left an unusable Draft. A zero-step audit on the compact base did not prove continuation. |
| Compact on this branch | Refused before export of the exact ATP package, even at birth or on a fork. Imports rooted in that Compact are refused before replacement. Already installed clean legacy bases remain readable. The tests confirmed one Saved revision and zero Draft rows after rejected writes and restart. |
| Copy and source at identical Saved heads | The copy's preview previously executed on the original via HTTP 201. Managed Tour freshness now includes the local Run identity. Swapped Execute and Save requests returned 409 in both directions. The copy's own lost-reply retry remained idempotent. |
| Restore on Independent Copy | Restored the creation revision after Schedule. A cross-Run request, a stale Draft counter and a repeated stale restore were refused. Fresh preflight, Restore, a new Schedule, W2, another Full transfer and original-root Replay succeeded. The source stayed unchanged. |
| Same package, different population seed | An unrenamed Full labelled ATP admitted seed 803 as the 802 recipe on the earlier branch. The checked opening now controls profile retention. Seed 803 stays a generic native import and old mislabelled installations remain readable and exportable without the ATP controls. Seed 802 retained the reviewed profile with its recorded weekly RNG v3. |
| Re-export from an old Compact | Older code produced Full and Custom archives the same installation could not import. Export now checks the authenticated base for every format. A later wrapper cannot recover the missing ancestry. |

Use Full or Custom from the original installation. If an earlier failed
Schedule already left an invalid Working Draft, the existing recovery
check still applies. These changes do not discard or repair that journal.

The independent transfer matrix used real Managed HTTP on this branch
before the guard. The combined selection passed 28 tests at `8d3cc387b`
with 198 legacy SQLAlchemy warnings. It covers nine W52 tests including
three using installations generated by the unmodified merge and 19
Admin, fork, archive and deferred Draft checks. Switching the active Run
cold-opened the copy and reset the in-memory Draft counter. The Restore
test asserts the 409 and refreshes the preflight. The audit consumed
three commands and four revisions including Restore. The browser test
was excluded from this Python selection and exercised separately.
In the example below, `BASELINE` is a clean separate checkout of
`a67574fa6f28b89820ff3126b68d9f07d05cae7f`.

```sh
SQUASH_W52_LEGACY_SOURCE="$BASELINE" PYTHONPATH=.:src python -m pytest -q -k 'not browser' \
  tests/api/test_gen2_managed_{w52_portable,portable_9step_e2e_api,portable_archive_api,custom_compact_api}.py \
  tests/experiment_gen2/test_gen2_portable_custom_and_compact.py \
  tests/api/test_gen2_managed_{fork,admin,deferred_draft}.py
npm --prefix web run build
SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/usr/bin/chromium PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_managed_w52.py::test_managed_atp_review_save_and_restart \
  tests/api/test_gen2_managed_w52_portable.py::test_w52_browser_can_schedule_an_independent_copy
```

In this Cloud image the stock Chrome pipe launcher exited during Chromium
sandbox setup. The two browser scenarios passed in Chromium 151 using a
local Playwright transport for the same browser script and assertions
against the built Admin and actual loopback server. Both careers scheduled
all ten Editions, advanced and reopened at S1 W2 with zero POSTs on reopen.
The Independent Copy sent all six writes to its own route, kept a Viewer
link to its local ID and left the original untouched. The separate web
contract selection passed 187 tests, including malformed preview and
receipt cases. The client now checks the target name, primary Branch and
revision count. A prior 76-test import selection is included in that count.

The copy receipt must also identify the archive that was reviewed, its
source local Run, sporting owner, primary Branch, every included head,
format, preserved history and RNG identity policy. A second-generation
copy keeps the sporting owner and names the previous local copy as its
source. Before this check 12 of 15 copy contract tests failed. All 15
passed in a 189-test web selection. Against an actual three-Branch copy
receipt the client accepted the original and rejected all seven altered
variants. These are client consistency checks. The server already verified
the copy policies.

### Cancellable validation and reopened matches

On servers advertising archive jobs, Admin now submits validation
to the existing `import_preview` worker. It keeps the job ID even if
the user leaves before the server acknowledges the upload. A pending
cancel targets that exact job. Discarding a preview prevents confirmation
even if validation finishes first. A failed cancellation can be retried.
A lost validation poll triggers cleanup using the original ID. The
legacy synchronous path explains that discarding the review may leave
server work in progress. Both paths check the archive size against
the selected file as well as the reviewed identity and target.

Import confirmation remains separate. It retains its command ID if
the result is unknown. A completed installation still shows the receipt
when cancellation arrives too late. Cancelling a retry cannot establish
what happened on a previous attempt. Check the career list before
starting a new import. The portable owner should review cancellation
during receipt lookup in `portable/managed.py` and `portable/jobs.py`.
An existing receipt can return without entering a new commit. The job
manager can then report cancellation of that lookup. A committed
installation is unaffected. No changes were made to the worker or
transaction protocol for this review.

Admin displays the played match count and total rallies from the same
rows as the detailed table for both a selected tournament and an opened
closed season. Rows with duplicate match IDs, invalid opponents or
winner, or unsafe counts cannot contribute to a displayed total.

The local eight-file browser-client selection passed 236 tests, including
the two cancellation retry cases and two polling failures reproduced
before the fix. With a built Admin and Chromium the small pre-start
transfer passed all six stages including validation and confirmation
jobs, 39 ordinary matches, 15 Finals matches, cold reopen and 29-step
Replay from creation. This used the same local Playwright transport
as the other browser checks.

## Reviewed templates and Wild Cards

The [private artifact checks](ATP_EARTH_TEMPLATE_ARTIFACTS_20261229.md)
make the files behind each proposed template, component, binding and
exception available to the independent planner. The scope remains
synthetic.

The ordinary compiler now accepts explicitly versioned bounded positional
reserves in the existing reviewed Q-WC edition v7. Each nominee and each
actual WC place must still be filled. Candidate reserves beyond the frozen
pool do not turn into players. The v1 default, Main-only v6, opening,
phase and template-count seed authorities keep their existing limits.

The W52 M28/Q16 case used three Main and two Q Wild Cards. Each lane
declared two reserve candidates and materialized one. Preview and Execute
agreed on both shortfalls. After Save and restart, 39 matches produced
40 results and an original-root audit. The WC selection below passed 46
tests, including v1 compatibility and legacy rejection paths.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_ordinary_template_wc_reserves.py \
  tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_boundaries.py \
  tests/api/test_gen2_ordinary_template_wild_cards.py
```

Independent roster checks now cover a complete mixed package through
`native_mixed_template_review_input`. An ordinary-only review cannot
certify Finals. Mixed proposals bind by identity, including when Finals
sort before the ordinary events. The review distinguishes initial Q BYEs,
joint choices, decline methods, reserve caps and award lifetime. Names of
nominees, participant choices and dates stay in their individual bindings.
Compatibility fingerprints pin an explicit chronological order. The
Official policy digest remains usable for Saved Draw and LL verification.

Finals checks an explicit Official timeline at its own cutoff and pins
eligible feeder award periods and Entry evidence. The Race has a separate
Best N. Without an explicit timeline the review records a proposed policy.
It cannot establish that the policy ran. The mixed two-season proposal
passed the existing Node planner at `178ea2b41` with two definitions, four
review candidates and one exception. Its status was `REVIEW_METADATA_ONLY`.

The policy selection passed 80 tests. These and the WC tests are distinct
local selections, with no merge or release result implied.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_template_finals_policy.py \
  tests/api/test_gen2_ordinary_template_{policy_review,finals_review,review,periods,seed_review,ranking_periods}.py
```

### Large W1 opening with both WC lists

The test uses one synthetic prior publication and 240 named applications.
The best eight applicants to Q rank above every direct Main entrant.
They take the eight Main nominations, including a reserve in place 1.
The last eight applicants to Main enter Q through the other eight
nominations. All eight Main WCs are seeded. None of the Q WCs is seeded.
The check compares each selected ID, its physical position and both
seed lists against the prior table, then adopts the same Draw in W1.

| Main seeds | Q seeds | Q played | Main played | Published results | Rallies | Replay from birth |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 32 | 112 | 127 | 240 | 12,575 | 15 |
| 32 | 32 | 112 | 127 | 240 | 12,789 | 15 |

Both runs reopened after Q and again after publication at W3. Replay
reached the same head without an anchor. Four tests passed locally,
including the two compiler boundaries below.

```sh
PYTHONPATH=.:src SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m pytest -q -s tests/api/test_gen2_atp_large_openings.py
```

In the separate four-publication control, moving the same relative
chain of dates to Q in W1–W7 fails the timing contract. W8 still needs
a W1 announcement before the schedule exists. W9 compiles. This
boundary applies to these exact relative dates. It is not a minimum
Q week for the sport. If the approved opening requires distinct
pre-start editions of the ranking, propose a versioned opening notice
and an authenticated schedule position to the coordinator. Keep the
separate references and the exact deadlines in that proposal.

## W52 continuation

The [synthetic Managed Admin driver](ATP_EARTH_SYNTHETIC_W52_20261229.md)
exercises a separate test installation, cold continuation and root Replay.
It records expected checkpoints separately from observed results.

The [opening and Finals driver](ATP_EARTH_OPENINGS_FINALS_W52_20261229.md)
combines eight large fields with two Finals, different Main seed counts,
prior and live publications, and separate Race cutoffs.
The [three-week variation](ATP_EARTH_OPENINGS_FINALS_W52_20261229.md#additional-control-with-two-weeks-of-main-per-event)
checks exact opponents after a cold restart partway through Main and
the W52 draw for the next season's W1 qualification.

The [138-event synthetic exercise](ATP_EARTH_DENSE_TWO_SEASONS_20261229.md)
adds overlapping sites, joint Entry, frozen replacements, Best 15 and
two live S2 opening Draws prepared in S1. It uses no source dates.
Its [Managed Admin offer exercise](ATP_EARTH_DENSE_TWO_SEASONS_20261229.md#review-a-frozen-lucky-loser-replacement-in-managed-admin)
lets the operator select withdrawals, collect replies, inspect exact
replacements, recover the Draft and save the repaired Draw.

## Historical boundary

See the [2000–01 acceptance record](ATP_EARTH_W52_2000_2001.md) for the
reproducible preflight, exact digests, open decisions and required live proof.

The [source and review handoff](https://github.com/Jasmetk0/squash-tour-beta/blob/178ea2b410c5fdf4beeca47bdd0f081ba36c1035/docs/coordination/packages/ATP_PACKAGE_ACCEPTANCE_HANDOFF_20261228.md#L649-L825)
identifies 130 ATP events and eight separate Slams in 2000–01. The
calendar preview found 130 dated ATP events in 72 occupied week positions,
with up to three in parallel. None of the 130 has a canonical sporting
profile on the merge. The handoff supplies no approved exact bindings
for the 138. Source rights, approval, compilation and successful play
are separate checks. No historical data was embedded here.
