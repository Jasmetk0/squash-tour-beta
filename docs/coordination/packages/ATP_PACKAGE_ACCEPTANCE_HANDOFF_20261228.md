# ATP Earth complete package work — checkpoint 1 (2026-12-28) — HOLD

Product owner Radim; current shared Gen II integration baseline
`0320f71255990451645d081be006a4d7ee0c7156`; actual `buuk`
`c0adda32e6f395b9d2a374657316fba438ca16db`. This is independent metadata
work based on the private-review tooling revision
`d795ee5be58706c90031a3f2764b566725394e33` from #2422, not a new joint
engine candidate. Do not merge this whole historical branch onto the latest
shared candidate. Review only the new slice against its parent.

## Authority and inventory

Master v90 §§4.12, 31.41 and the newer owner decisions (22 Dec) require
ATP Earth (squash matches), ATP Tour plus all four Slams, full 2000–2026
coverage; two actual adjacent W52 seasons with eight Slams, restart after
first transition and S3 W1 are the first acceptance milestone, not the
whole 27-season scope. Scope includes Finals and Next Gen where applicable;
excludes Challenger, ITF lower tour, doubles, Olympics and team events.
Approval is an exact immutable template version + exact edition membership,
with individually reviewed exceptions and changes. No approval inferred
from prior geometry tests. Source rights and external release are separate.

Read-only connector audit of checked-in dates, season membership and sporting
profiles at the shared SHA (not Python execution):

| Measure | Count |
|---|---:|
| Years 2000–2026 | 27 |
| Dated ATP Tour incl. Finals and Next Gen | 1636 |
| Known not-held ATP memberships | 24 |
| Date rows in 2026, provisional | 56 |
| Canonical ATP sporting profiles (2024/2025 only) | 23 |
| ATP dated rows lacking these source profiles | 1613 |
| Knockout/group profiles | 19 / 4 |

By category: International 394; International Gold 83; Masters Series 81;
ATP250 670; ATP500 218; Masters1000 154; Finals 27; Next Gen 9.
The canonical config at this SHA has no separate Grand Slam reference
package. The pinned **research** roster in #2422 is separate:
1,743 candidate keys (1,636 ATP and 107 Slams), 25 exclusions including
2020 Wimbledon; 1,742 reported research profiles. These counts do not
establish an exhaustive corrected historical roster (31 additional
cancellation observations on separate research branches remain unreconciled),
approval, rights or playability. The 2026 source is provisional. No new
historical source extraction or generated per-edition output is included.

Existing synthetic seed-geometry evidence matches 202/1,743 research keys
(11.59%); **zero historical-runtime or owner-approval credit from that
comparison**. Do not add overlapping diagnostic subsets or transfer a
synthetic template solely because its nominal M/Q size matches.

## Unresolved boundaries

The private research chronology has rule shards for 19 years, partial
evidence for 2026 and seven gaps (2013, 2014, 2021–2025); it has 25 open
rule observations and 18 open admission-boundary questions. Review 2000
ranking/Race changes, mid-2001 Slam seeding, 2007 round-robin/hybrid,
2009 category/points reforms, 2015–2019 entry/LL/Finals changes, 2020/21
exceptional ranking/calendar treatment, and modern special-entry/Finals
variants. No effective dates or missing values inferred. The calendar
source audit finds three 3-ISO-week events, one W53 case and source windows
outside their source-year label; explicit W52 slot mappings are separate.

Coordinator requests (no implementation of shared mechanisms here):
- A supported historical-package compiler/intake contract; the native
  ordinary compiler is intentionally synthetic-only, not a shortcut for
  importing historical data. Keep validated package snapshots immutable.
- Resolve ranked/unranked/Main-only and mixed Finals paths and unsupported
  entry timing from exact approved examples. Avoid generic exemptions.
- Allow a source civil-year transition within one Run season (existing
  contract); a real Q/Main split across Run seasons is still a blocker
  requiring explicit sporting ownership, continuity and replay contract.
- Ranking extensions must model verified counting/mandatory/bonus/freeze/
  Race semantics as historical versions, not silently equate them to Best N.
- Preserve ATP v14 and separate q_wc_repair.v1; no duplicate changes to
  replacement, shared Admin, ranking, Saved or replay code.

## Previously implemented and reusable

GitHub compare verified #2474 (132d7935), #2467 (5b7fb4d8), #2458
(64f58bd3) are reachable ancestors of the shared candidate. No cherry-pick
or separate integration. #2422 (b5b94071) and the later d795 metadata-only
candidate are NOT ancestors; keep this independent planner tooling.
Prior results only: #2458 1,986 synthetic matches through S3 W1; #2467
611 synthetic matches through S3 W1; Phase VII hosted diagnostic reached W47
with 2,706 matches and 150,343 rallies in 38 editions (Replay only W15);
no W53/W58 or retained SQLite. Refer to #2476 and Phase VII/VI docs;
none of those is final-head or historical season acceptance. Shared
candidate remains HOLD with no final-head CI or executor verification.

## This slice — evidence integrity

See `SPORT_TEMPLATE_REVIEW_PACKETS_V1.md`. A concrete defect in the
opening-season planner was reproduced: replacement of the evidence hash,
replacement/removal of the reason code on a *still-blocked* row passed due
to validation of only roster and not-held count. It now fails closed;
reason ordering remains immaterial, and explicit full reviewed candidate
bindings remain possible.

The new offline `verify-artifacts` CLI authenticates no decisions. It checks
actual SHA-256 bytes of all declared template/component/binding/evidence/
exception references from a caller-owned local content-addressed store,
deduplicates physical reads and fails closed on missing/mismatched bytes.
No production files or data packages edited. Private sources are not published.

Validation: 189/189 portable checks on parent; 199/199 after modification;
three SHA-256 standard vectors validated in V8. Node CLI filesystem behavior,
pytest, browser, simulation, quality checks and benchmarks not executed due
to executor provisioning failure. No new CI request.

## Next work in order

1. Reconcile the first 69 keys for 2000 using the exact pinned local inputs
   and existing `--profiles-2000` output. 64 ordinary, 4 Slams, 1 Finals;
   60 size comparisons in nine groups, 42 follow-ups, 8 unclear plus Finals.
   First 14 M32/Q32 paired-count descriptions are the first review route,
   not template assignments. Keep nominal places, actual attendance, seeds,
   Q sections, direct/WC/LL quotas and exceptions separately.
2. Materialize seven immutable component artifacts (format, entry, ranking,
   award, calendar, compiler, seeding), independent evidence, exact W52
   binding and reviewed exceptions for each candidate using only permitted
   inputs; verify bytes and exact packet membership; owner review required.
   No historical source collection from restricted/unknown sources.
3. Review all four Slams and Finals separately. 2001 early/late Slam seeding
   comparison is evidence for two distinct review routes, not a default.
4. Only after package and coordinator contract gaps are resolved: select
   compatible ATP+Slam package versions via actual Admin, explicit Save,
   W52 full play, transition into S2, close/reopen, continue to S3 W1;
   verify each declared edition and especially all eight Slams, every
   actual squash match, rally evidence, ranking and history, Restore/Fork/
   Replay and source immutability. Extend to 2002–2026 in bounded cohorts.
5. Keep separate rights, sporting approval, import, runtime and release
   gates. External release of uncleared historical content remains blocked.

Reproduce shorter checks on a disposable checkout, no installed career:

```sh
# On this metadata branch:
node docs/coordination/packages/sport_template_review.mjs --self-test
node docs/coordination/packages/sport_template_review.mjs verify-artifacts INPUT.json PRIVATE_CONTENT_STORE
# On the separately pinned shared candidate:
PYTHONPATH=src python -m scripts.audit_atp_calendar_full_roster --check
PYTHONPATH=src python -m scripts.audit_atp_earth_week_mapping_v1 --check
PYTHONPATH=src python -m scripts.audit_atp_sporting_coverage --year 2000 --year 2001
PYTHONPATH=.:src python -m pytest -q tests/api/test_gen2_dense_w52.py tests/domain/test_opening_template_ownership.py
```

For longer synthetic W52 tests follow the Phase VII staged driver only after
resource approval. Compile/preflight is not game play. The staged 384-player
synthetic diagnostic's first-season 43 editions/3,174 matches and one S2
edition/59 matches (3,233 total) are not a two-complete-season acceptance.
Full release acceptance remains Master v90 and newer owner requirements.


## Checkpoint 2 — opening-year common geometry (28 December 2026)

This is the next metadata-only slice on `review/atp-earth-evidence-20261228`,
parent `fa094f357d296244fffea3101a85250856243302`. The joint candidate
has advanced independently from `0320f712` to
`21c902b27ac6a370290ae9a699485558298fff4d` (three commits in the shared
entry/fork/Portable areas); no shared mechanism changes are made here.

### Actual pinned-input audit

Read the 64 ordinary profiles from `f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3`;
every fetched blob identity matched its directory entry. Reproduced the exact
normalized 64-file pin through the existing planner and re-ran the original
four-input roster/seed diagnostic with the exact source revisions described in
`ATP_COVERAGE_PHASE_IV.md`. This is connector-side V8 over already recorded
inputs, not new external source collection or new production history.

From the 69 opening-year candidates, 23 ordinary profiles report full Q32.
Their structural count wording routes partition into 14 paired-count
descriptions, four seed-position-only cases, and five manual reviews.
The 14 are in the same source category, but do not inherit an identical rule
merely from category or geometry. All 14 source records remain in progress.

| Original gate markers of the 14 | Plain check | Qualified | Unresolved |
|---|---:|---:|---:|
| I (identity) | 14 | 0 | 0 |
| D (draw structure) | 14 | 0 | 0 |
| T, H, E, R, B, P (each) | 0 | 0 | 14 |
| Z (source/evidence marker) | 2 | 12 | 0 |

An independent review joined all 14 described Main date ranges to the pinned
calendar records, with 14 matches. That verifies a source join, not the
planned Q/Main slot mapping; six profiles have interval-like Q wording and
eight need follow-up under that conservative scan. H and T remain unresolved.

An independent conservative wording review found numeric Main WC markers of
three in ten profiles, two in one, absent/unclear in three; 13 mention four Q
players, three mention one LL, and one mentions one PR. These are reported
field observations, not the nominal allocation, entry rule, cutoff, or final
approved capacity. No shared direct/WC/LL/PR/SE rule follows.

Ten of 14 award sections contain slash-delimited six-value vectors. At least
three distinct candidate Race sequences appear in eight profiles with a
Race-only vector line. Seven have Entry/Race same-line candidate sequences;
these subsets overlap. Ten mention a Q bonus number. No profile establishes
all three Q-round awards in the strict scan; all fourteen B marks stay
unresolved. Do not copy one point vector to every edition or infer historical
Entry scaling. Keep Race and Entry accounting, qualification awards and
bonus/result eligibility separate. Existing source references do not establish
permissions or exact complete source bytes; Z is not a rights clearance.

### Two shared research components, zero complete templates

New `component_review` in the existing private `--profiles-2000` output
contains a canonical `research-scope` packet tied to the exact full research
index, size batch, 14 source hashes and gate markers. It emits two distinct
`research-component` packets, format and seeding, and a seven-component
review queue. Both are **partial research**, not complete production
components. Neither is accepted by `compareReviewReferences` as a template
or exception reference.

The common reported geometry is M32/Q32, no BYEs, four Q sections of eight
and eight reported seeds in each phase. A four-independent-section, full
single-elimination synthetic model would play 31 Main + 28 Q = 59 matches;
that is a conditional model comparator, not observed historical match counts
or a claim about historical advancement/seed placement. Entry fields and
rules remain unresolved. Existing classic and explicit count rules can
mechanically represent eight seeds, but historical rule identity/version,
layers and placement still need evidence. The complete production
`OrdinaryKnockoutTemplate` requires direct entrants, WC, other reservations,
Q WC and Q seeding rule; use no synthetic default to fill them.

Prior synthetic evidence: the comparator from job
[51983799402/160726119254](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51983799402/job/160726119254)
reached W18 with 255 distinct matches and 13,918 rallies on its own pinned
test tree. Other independent live joint-entry and underfilled-Q tests are
not historical acceptance. Native v2/ATP v14 count-rule support must retain
its versioning; a historical seed-rule choice still requires review.

Verified private output (hashes of metadata, not copies of historical
records or third-party source files):

- Scope: `d8b82c9d62beb512feb25bbde17139251c406d1ca609914cd3ac9a378ae8d6ff`
- Format research: `50db727ecf21c65823de14f8a9ed01822b3b42a2b8ad09f12dd3e44f213fd929`
- Seeding research: `8a52bedbe91057cddaca666c20da15a4068d8517a4f7a2a7cb03220851a86dd1`
- Complete v1 study digest: `9c2040fe3dd9f387c44026762d2c7376f41c64a8ba44791ef90daf587703f5e5`

Pin the entire v1 study output, not merely counts. Do not commit generated
per-edition output or source contents. A later source or policy change
requires a new version/review; no partial study may be used as a reviewed
production template or a complete compiler artefact. The exact existing
69-edition roster still has **69 blocked, 0 template packets, 0 exceptions**.

### Remaining work for the 14

1. Entry: independently reconcile nominal capacity, direct entry and reserved
   places, eligible participants, deadlines, WC/Q/LL/PR/SE and releases for
   each edition. No automatic assumption from appearance in a draw.
2. Calendar: keep source season/ISO observations distinct from explicit
   approved W52 Main and Q positions, stage slots and cross-season handling.
3. Award and ranking: reconcile historical Race versus Entry calculations,
   Q rounds/bonuses, mandatory counting, expiry, 1999→2000 opening carry,
   tiebreak and Finals eligibility. Existing 2000 research open items
   00-O01–O06 (#2028) route these questions; unclear data stays blocked.
4. Format and seeding: convert the research geometry to a complete
   immutable version only after corroboration of actual planned admission,
   advancement, initial BYEs and seed-policy identity/placement. Squash
   adaptation must be explicit, not imported tennis scoring.
5. Compile and acceptance: only after the seven complete, exact component
   artifacts and reviewable edition bindings exist. The production compiler
   intake contract must be coordinated; historical import and Save/reopen/
   Replay are independent tests. Source rights and owner review remain
   separate gates.

### Verification

Parent: 199/199 portable assertions. This slice: 215/215, 16 new covering
exact membership, wrong/substituted/duplicate/omitted member or source,
changed source/geometry/seed role or comparator, gate meaning, stable
ordering, hash invalidation, refusal of research packets as approval
references and unchanged blocked roster. Existing private planner output
outside the new `component_review` object was byte-identical after JSON
serialization on the actual pinned corpus. Both new artifacts and the full
v1 scope are fingerprinted. No Node CLI/filesystem, Python, actual runtime
or hosted CI was executed because the executor remains unavailable.

## Checkpoint 3 — exact source-evidence routing for M32/Q32 (2000)

**Research-only, no acceptance or rights credit.** On the same frozen 14-member
scope and 64 pre-existing profiles, the new `opening_source_evidence.mjs`
module joins the explicit main-schedule range to the pinned calendar occurrence
using its exact identity. Each candidate source is tied to its source SHA-256
and a one-based LF-normalized physical-line anchor with SHA-256, not a copied
source quotation. Private output only; do not commit generated rows or raw
source. The planner also pins the full report fingerprint:
`25841e408686aed1ab754c86997739cca7b576ad211ffa173cbc979f48228d69`.
Calendar SHA, scope digest, source digests and evidence classification remain
separate. No new historical source was collected.

| Evidence type | Result in 14-member study |
|---|---:|
| Explicit Main range matches pinned calendar occurrence | 14/14 |
| Conflicting or unresolved Main range | 0 |
| Members with Q-specific date range fragments | 4 (all hypothetical) |
| Members with Q-leading wording pointing to Main start | 2 |
| Verified independently planned Q interval | 0 |
| Main Q lexical markers: count / reconstruction / not captured | 12 / 2 / 0 |
| Main WC lexical markers: count / reconstruction / not captured | 11 / 1 / 2 |
| Main LL lexical markers: count / reconstruction / not captured | 4 / 0 / 10 |
| Main PR lexical markers: count / reconstruction / not captured | 1 / 0 / 13 |
| Main DA or SE lexical markers | 0 / 14 not captured for each |
| Q WC wording | 2 |
| Absence-of-LL-marker wording (not zero LL) | 5 |
| Six-stage award vector wording | 10 |
| Dual-system award-table wording | 1 |
| Derived Entry multiplier wording | 5 |
| Q bonus / broad Q award-or-loser evidence routing | 12 / 14 |
| Ranking rulebook wording | 14 |

Marker counts are edition-level, can overlap and describe text grammar only.
The Q award-or-loser route also includes generic incomplete Q tables/scales;
it does not mean every profile explicitly names Q losers. These are not verified nominal
slots, observed participant totals or approved rules. Main agreement is a
cross-check between existing research artifacts, not independent licensing or
calendar approval. In particular neither an absent marker, a hypothetical Q
range, nor a derived Entry multiplier may become a historical rule. Zero
planned qualification, nominal admission, complete award-table, complete ranking
policy and historical edition credits. The existing 69-edition roster still
has 69 blocked, 0 template packets, 0 exception packets. Prior private opening
and plan output is byte-identical after removing the new evidence object.

### Shared engine coordination — independent Entry and Race awards

At common baseline `0320f71255990451645d081be006a4d7ee0c7156`,
`src/beta_engine/application/canonical_tournament_points.py:205,310–311`,
`build_knockout_player_point_awards` emits both `ranking_points_awarded=points`
and `race_points_awarded=points` from the same scalar. This is insufficient for
an edition proven to have distinct historical Entry and Race award schedules.
Do not silently substitute either schedule, multiply points by an inferred
factor or use an unapproved historical approximation. Request to the central
coordinator: establish a versioned immutable per-channel award authority (or
explicitly PO-approved alternative) with separate round, Q bonus and Q-loser
semantics, canonical publication/restore/replay tests, stable historical
references, and unchanged behavior for existing single-distribution packages.
Use a synthetic divergent-channel case first, separate historical approval
later. This branch does not implement any shared runtime mechanism. Research
open questions 00-O01–O06, including ranking qualification/bonus treatment,
expiry and applicable mandatory-count rules, remain unresolved.

### Verification and next gate

215 existing + 24 new portable assertions = **239/239** passed in isolated V8
using the independent SHA-256 adapter (three standard vectors); actual pinned
calendar/profile corpus run matched the report fingerprint above and preserved
the previous private opening and plan objects byte-for-byte after exclusion of
the new field. New checks include exact scope/source references, lexical vs
reconstruction and hypothetical distinctions, calendar identity/state/date
validation, and stable line anchors. Executor provisioning failed: no actual
Node CLI/filesystem, Python, runtime W52 or hosted CI was executed. Reproduce
with the existing pinned-data recipe above and `--self-test` once an executor
is available. Next: resolve the Q/admission/award/ranking evidence gaps using
only rights-cleared policy inputs, separating per-edition exceptions from
common formal rules; extend the same research routing to other frozen geometry
groups only with explicit source scope. Do not generate full packets from
these partial research objects.

## Checkpoint 4 — seven additional ordinary geometry cohorts (2000)

**Research-only; no historical approval.** The new standalone
`opening_geometry_evidence.mjs` routes evidence for the 20 members not in the
M32/Q32 or Slam size cohorts. It operates only on the already-pinned 69-edition
opening index (SHA-256 `1551efbe9883d9b511ddb6b5d6868db662425e1d0d8394fa9d270efd1493840d`)
and existing 64 normalized ordinary profiles. Exact source SHA-256, stable
edition ID, original batch digest, category membership, recomputed pair,
source gates, unique adjacent Main/Q physical lines and line anchors are
checked separately. The complete private report fingerprint is
`b569071e297c6cda15b94b52489986863eae85683ab9f0bcf8fc860374fcdc66`.
No additional source collection. Do not commit generated rows or raw profiles.

| Paired size route | Members | Existing source categories |
|---|---:|---|
| M32/Q16 | 3 | International Gold 3 |
| M48/Q24 | 4 | International Gold 2, Masters Series 2 |
| M48/Q48 | 1 | International 1 |
| M56/Q28 | 4 | International Gold 4 |
| M56/Q56 | 1 | International 1 |
| M64/Q32 | 6 | Masters Series 6 |
| M96/Q48 | 1 | Masters Series 1 |
| Total | 20 | International 2, International Gold 9, Masters Series 9 |

These are pair projections from the frozen source grammar, not approved field
sizes. One profile has explicit 64-grid / 56-player wording. This is presented
as a distinct projection relation rather than silently treating either number
as nominal field or verified attendance. The 48/24 cohort spans two categories;
identical size must not become identical ranking, award or entry authority.
Physical grid wording, attendance wording, BYEs and seed language remain
separate evidence routes. Extra D lines have individual hashes and do not
become Main/Q role evidence.

| Edition-level wording present | Main | Q |
|---|---:|---:|
| Attendance | 18 | 18 |
| Grid | 14 | 19 |
| BYE | 20 | 19 |
| Explicit zero-BYE wording | 9 | 15 |
| Seed wording | 20 | 20 |
| Seed-position wording | 12 | 15 |
| Section wording | 0 | 20 |
| Substitution wording | 6 | 3 |
| Uncertainty wording | 3 | 3 |

Markers can overlap; absence is not zero, presence is not approval, position
is not actual seeded participant, and no inferred capacity, attendance, seed
count, BYE distribution, Q advancement or historical policy is produced.
All 20 I/D source markers are plain-check; T is 3 plain-check / 17 unresolved;
H/E/R/B/P are 20/20 unresolved each; Z is 4 plain-check / 16 qualified-check.
15 members have additional nonempty D-line anchors. All seven component gates,
nominal slots, seed policy, complete template and historical edition credit
remain unresolved/zero. Combined with checkpoint 3, 34 distinct ordinary
profiles now have specialized evidence routing; **not 34 verified editions**.
The 69-edition opening input remains 69 blocked, with zero template/exception
packets. Global 1,743 candidate keys preserved. No production changes.

Validation: parent 239/239 portable checks + 21 new = **260/260** passing.
Independent agent checked the complete 69-file source directory by its Git
blob identities and independently reproduced the seven groups and wording
counts. In isolated V8 we executed the actual CLI dispatch with in-memory
file/hash/process adapters (not actual Node FS); all four pinned inputs plus
64 normalized profiles passed the existing pins, new report pin, and exact
byte-for-byte regression of the prior opening report when the new field was
removed. The SHA adapter was checked against three standard vectors. No
Python, runtime simulation, W52, actual Node process/FS or hosted CI ran:
executor remains unavailable. Reproduce using the existing `coverage-atp ...
--profiles-2000 DIRECTORY` and `--self-test` on a disposable checkout.

### Next multi-season review queue (read-only audit, not a new tool yet)

A parallel read-only audit independently joined the pinned ATP calendar to
its parent `config/reference_packages/atp_tour_1990_2026/seasons_1990_2026.json`
at `fa4cd02dc5227768f75b3d12d3501a40ded30a68` (parent normalized SHA-256
`0f7c524c8f0f4a6b9e4cf731d318b53422d0b14b9a2ddb8373db24c2bd7c4639`).
It found 1,660 active historical memberships (1,636 dated + 24 explicitly
not held), zero observed parent/calendar category or membership discrepancies;
109 series, 58 with category changes over the observed dated series history.
Of 1,551 adjacent observed parent membership pairs, 34 have year gaps;
1,517 are consecutive years, including 37 with at least one explicitly not-held
member and 1,480 dated-to-dated. The latter contain 72 observed category changes
(57 across 2008–2009; 15 within an era), 1,408 unchanged. These observations
are not claims of complete source history or approval of sporting rules.
Priority next slice: optional pinned parent-roster and category-transition
metadata diagnostic, preserve categories even on explicit exclusions, no gap
bridging or inferred cancellation, separate cross-era/within-era and provisional
2026; no category inheritance by series. Retain the existing upstream canonical
calendar check as separate. Existing historical award/ranking and shared
Entry/Race blocker remains open as of current #2476 review; coordinator has
not approved a resolution. No runtime changes in this branch.

## Checkpoint 5 — exact 2000–2026 ATP parent roster, classification and chronology

**Research-only, no historical approval or Run calendar.** Added optional
`--parent-roster PARENT.json` to the existing private `coverage-atp` command.
The standalone module `atp_parent_roster_evidence.mjs` authenticates both
normalized source texts against independently trusted exact SHA-256 values
before parsing. Parent file:
`config/reference_packages/atp_tour_1990_2026/seasons_1990_2026.json` at
`fa4cd02dc5227768f75b3d12d3501a40ded30a68`; normalized SHA-256
`0f7c524c8f0f4a6b9e4cf731d318b53422d0b14b9a2ddb8373db24c2bd7c4639`.
Calendar is the already-pinned same-revision calendar file. The report itself
is pinned to
`0f10541f8b74ce3a59937aaff35c7b06bae8b4a9efb88791ac797b5ec535377b`.
New generated evidence, per-edition transition/exclusion rows and all input
artifacts stay private; only tooling, aggregate results and digests committed.
No external collection or production/runtime change.

The module checks parent year/era/category membership and cancellation set,
coverage header identity/counts/polarity, exact disjoint dated/cancelled
partition, stable occurrence ID, category/Series reference identity, explicit
source-only flags, linked occurrence and coverage source status, and parent
archive tier counts versus dated memberships (not independent proof of
results). The 2026 parent result-count field is null/unavailable, not zero.
No undocumented undated members, missing-category fallback or inference from
series names. Parent coverage is explicitly partial for all in-scope years;
verified source dates are not a complete historical census. Module does not
load the separate Series or Category reference packages; a parallel read-only
review independently checked the exact 1,660 parent memberships against those
packages' year periods, with zero missing/overlap/category mismatches, and the
Series known-not-held declarations against the 24 explicit cancellations.
That independent companion audit is not a new module assertion or approval.

| Category | Memberships | Dated | Explicit not held |
|---|---:|---:|---:|
| International | 395 | 394 | 1 |
| International Gold | 83 | 83 | 0 |
| Masters Series | 81 | 81 | 0 |
| ATP 250 | 677 | 670 | 7 |
| ATP 500 | 225 | 218 | 7 |
| Masters 1000 | 162 | 154 | 8 |
| ATP Finals | 27 | 27 | 0 |
| Next Gen Finals | 10 | 9 | 1 |
| **Total ATP (no Slams)** | **1,660** | **1,636** | **24** |

Across 27 seasons (2000–26) no discrepancies in source partition, category or
recomputed source interval/duration/ISO-week metadata. The 24 explicit
exclusions occur in 2008 (1), 2020 (12), 2021 (7), 2022 (4). All 56 dated 2026
members are provisional; 2003 retains its separate Finals-window source label,
not a generic verified status. All 1,636 dates are source-only, not match/Run
slots. Recomputed UTC calendar intervals: 1,321 touch one ISO week, 312 two,
3 three; 22 extend outside their source season-label civil year; one touches
ISO W53. A season-label year is not the start calendar year. Do not silently
fold W53, multiweek or civil-year transitions into the 52-week game season.

### Two separate chronology denominators

1,682 pairs across the union of memberships in each pair of consecutive
source-label years:

| From / to | Dated | Explicit not held | Absent/unverified |
|---|---:|---:|---:|
| Dated | 1,480 | 14 | 86 |
| Explicit not held | 15 | 8 | 1 |
| Absent/unverified | 76 | 2 | not counted |

The separate series-observed adjacency denominator is 1,551 pairs over 109
stable series IDs. Partition: 34 nonconsecutive gaps first (including two with
an explicit not-held endpoint), 37 consecutive pairs with an explicit not-held
endpoint, and 1,480 consecutive dated-to-dated. Only the last group can route
category differences: 1,408 unchanged and 72 changes across 58 distinct
series. 58 dated pairs cross 2008→2009 (57 changed, one unchanged), and 1,422
stay within their labelled era (15 changed). 55 dated pairs include 2026 and
remain provisional. The two denominators are not additive. No gap or
not-held pair bridges a historical rule; no absent/absent pairs or inferred
cancellations/discontinuations/renames. Each category-change endpoint includes
an exact occurrence identity, source state, category, year and projection
hash. Each explicit exclusion keeps its own year's category despite absent
occurrence dates. Gap/cancellation states remain review-only. Neither an
unchanged category nor a cross-era category rename proves point conversion,
draw, admission or ranking-policy continuity.

### Integrating into the private planning diagnostic

The existing opening/crosswalk/admission/report and review paths are unchanged
without the option. Optional `parent_roster_evidence` plus
`parent_roster_overlay` are returned separately. Overlay guard recomputes the
exact ATP dated candidate ID+category membership per year, checks duplicate
candidate/exclusion identifiers and their disjointness, and requires exactly the union
of explicit ATP exclusions and the independent cancellation IDs from the
pinned Slam inventory. Grand Slam candidate partition remains owned by the
earlier pinned Slam audit. No
state or binding is modified. This catches accidental ATP→Slam category
fallback or missing ATP cancellation without affecting the older planner.
Global 1,743 candidates + 25 exclusions (24 ATP + one Slam) and all 69 opening
bindings blocked remain unchanged. Historical edition, component and Run slot
credit all zero.

### Verification and next gate

260 prior + 4 CLI-argument + 41 new module assertions = **305/305** passed.
Three standard SHA-256 vectors checked. In isolated V8, actual CLI dispatch
with in-memory file/hash/process adapters, five pinned inputs and original
64-profile opening corpus produced the complete report fingerprint above and
ATP overlay state `ATP-partition-match` with 24 ATP + one independent exclusion; removing only the two new fields
produced byte-identical entire prior coverage report (including opening and
both prior evidence routes). Independent agents reproduced membership and
category transition aggregates, date projection counts, matrix, and explicit
category/cancellation checks; actual Node process/FS, Python, W52 and CI not
executed because executor remains unavailable. No package writes or runtime
approvals. Reproduce in a disposable checkout with earlier four inputs and
`git show fa4cd02dc5227768f75b3d12d3501a40ded30a68:config/reference_packages/atp_tour_1990_2026/seasons_1990_2026.json > "$d/parent"`
then append `--parent-roster "$d/parent"` to the prior private invocation.
Run `--self-test` separately. Generated report remains private.

Next gate: route concrete W52 calendar exceptions (source-only prior-year
start, three-ISO-week events, W53, special Finals window and provisional
schedule) to independently reviewed explicit slot plans or unresolved
records, never mechanical ISO→Run mapping. Keep 2000–01 first two-season
acceptance plan and historical category/award/entry/qualification component
review separate. Coordinator has not approved any Entry/Race resolution or
new historical category rule in #2476; shared scalar award blocker persists.

## Checkpoint 6 — W52 source exception routes and first acceptance reference

**REVIEW_ONLY / BLOCKED.** The selected first historic milestone is 2000–01,
not the 27-year acceptance target. No new sporting clock, shared compiler,
round scheduler, calendar mutation or slot plan was implemented. Existing
reference contracts already provide source-only ATP projection and explicit
Run preview: `docs/ATP_EARTH_WEEK_MAPPING_V1.md`,
`src/beta_engine/application/atp_earth_week_mapping.py`,
`atp_earth_run_calendar_preview.py`, and the separate
`atp_qualification_week_projection.py` at common baseline 0320f712… (also
reviewed at current coordinator ddfd9ecb). V1 accepts reviewed 5–8 day unique
majority week, 9–14 day two touched weeks, three touched weeks review-only;
source ISO W53 is a single explicit source-only exception, never a Run week.
Source finish is separate from projected occupancy, not sporting result/point
closure. The native preview requires explicit W52 clock/horizon/offset, refuses
W61 and noncontiguous/out-of-horizon unless reporting conflict. Server-current
source preview is not an immutable Saved Package; the distinct saved-source
preview verifies the immutable applied snapshot. Neither grants sporting
execution readiness. Do not duplicate those mechanisms. The separate Q
projection requires actual Q date evidence, retains conflict without partial
phase execution, and must not infer Q from ATP event dates or Main.

New optional `--w52-reference 2000-2001` requires the existing checked
`--parent-roster PARENT.json` option and pinned coverage sources. The new
standalone `w52_reference_review.mjs` routes exact ATP/GS candidate IDs and
exclusion union, verifies source intervals and ISO labels, retains original
source states and separate Slam alternate-window/Q evidence and source offset
labels. No source-to-Run conversion or sporting approval is performed. The
complete private report digest is
`a945cedbaf43a2b582a9def3addcdb780b50772ef84e15db90a43ca0ab36ae51`.
Generated per-edition rows must remain private. All 1,743 candidates and 25
source exclusions remain unchanged. No new collection, source data or runtime
files committed.

| Selected specific source review route | Members (overlaps possible) |
|---|---:|
| ATP source interval outside civil season-label year | 22 |
| ATP source ISO W53 | 1 |
| ATP three touched ISO weeks | 3 |
| ATP Finals separate-window source label | 1 |
| ATP 2026 provisional | 56 |
| **Distinct ATP priority members** | **82** |
| Slam three touched Main ISO weeks | 19 |
| Slam unreviewed Main | 4 |
| Slam Main-window source offset 37 split | 5 |
| Slam alternate actual-final evidence | 7 |
| Slam separate original published Q interval | 2 |
| Slam Q/Main shared source ISO week | 5 |
| **Distinct Slam priority members** | **32** |
| **Distinct combined priority routes** | **114** |

Additional non-priority flagged rows (26) are retained separately; flags are
not additive. All 1,743 candidates require independently approved explicit
sporting plans, not just 114. ATP calendar is published event-window evidence,
not a Main/Q split; 1,636 dated ATP rows touch 1/2/3 source ISO weeks in
1,321/312/3 cases. Cross-ISO-year source intervals (10) differ from outside
civil-label-year cases (22); do not infer Run season split from either.
Among Slams, 103 played Main-window source rows (84 touch two, 19 three ISO
weeks), four 2026 unreviewed (not the ATP provisional status), and one
cancelled. Stored source projection at offset 37 contains five Main-window
splits; offset 1 none. These are stored source labels, not actual Run slots.
Seven alternate actual-final records are distinct from the archive Main
window; all seven change touched week span, five change offset-37 split
flag. Neither source can silently replace the other as planned Main slots.
Eight detailed Slam Q records 2024/25 are four observed-endpoints and four
schedule-and-closure, all not imported/not previewed; Q precedes Main in
civil dates but five share an ISO week. Two separate original published Q
windows differ from the other Q source endpoints. Zero planned slot credit.
The report's eight Q-source rows refer **only to these pinned two calendar
inputs**, not all prior research or profiles. Parallel read-only audit found
19 modern ordinary ATP canonical sporting profiles with separate verified Q
source dates (2024/25) in `squash_sporting_profiles_v1.json` at 0320; that
source is not loaded by this option. Do not infer missing Q or no Q from
absence of date evidence, particularly for 2000–01.

### Exact first reference scenario (no execution or approval)

`scenario.roster_sha256 = 45fd7e85d5fe8124eeb19d9c65fa8a3fa615b2833682582e4b701fe2dd74595d`.
138 exact candidates = 130 ATP Tour inc. two Finals + eight Grand Slams;
69 per source year; 127 ATP one-source-ISO-week/3 two-source-ISO-week windows,
8 Slam two-week Main windows. The particular priority flags above are absent
in this cohort; this **does not** resolve calendar, qualification, rankings or
entry gates. No explicit Q interval supplied by these two calendar inputs
for these 138; other pre-existing evidence may require review. The private
manifest gives exact membership, source hash routes, all nine mandatory gate
categories and blocked status of every sporting schedule. The proposed test
clock is W52, offset 1, start year 2000, horizon three seasons: complete 104
weekly transitions, land on absolute week 105 / S3 W1. This is a proposed test
configuration, not a historically approved calendar. Required actual stages:
immutable approved source/template+edition package, actual Admin import +
explicit Save at S1 W1, S1 W52 closure / Save S2 W1 / shutdown / cold reopen,
second full season and S3 W1, every exact edition and all eight Slams actually
played plus unique results/rally histories, Q→Main slot transfer, entry and
withdrawal/bye evidence, approved awards and Official/Race publication,
immutable same saved lineage and original-root Replay with result/ranking/
history integrity. No synthetic match count assumed. Actual execution SHA
and receipts remain pending coordinator selection; no claim that prior jobs
validate today's head. Existing required release matrix gate
`atp_w52_eight_slams` is a gap / blocked; no release-adapter promotion or
modification.

Reference-only reproduction on a disposable checkout of the shared candidate
(with actual project environment and no installed career):

```sh
PYTHONPATH=src python -m scripts.audit_atp_calendar_full_roster --check
PYTHONPATH=src python -m scripts.audit_atp_earth_week_mapping_v1 --check
python scripts/preview_atp_earth_run_calendar_v1.py --year 2000 --year 2001 --run-start-year 2000 --run-seasons 3 --run-offset 1 --json
PYTHONPATH=.:src python -m pytest -q tests/domain/test_atp_earth_week_mapping_v1.py tests/application/test_atp_earth_run_calendar_preview.py tests/api/test_atp_saved_run_week_preview_api.py tests/api/test_atp_reference_calendar_run_packages.py tests/api/test_atp_reference_run_packages.py
```
The CLI preview is illustrative and covers 130 ATP source events, not eight
Slams or actual play. Existing prior synthetic evidence is not historic:
#2458 comment 8092888082, job 51937880260/160581517279 at 64f58bd3…, 1,986
matches/10 synthetic events with S3W1 and original-root Replay; #2467 comment
8106071975/job 52016901478/160831951790 at 5b7fb4d8…, 611 matches, 104
transitions, root Replay, not actual historical 138 editions. #2474 extended
phase had last W47 checkpoint, later gate stages skipped. These are retained
as reproduction leads, not current-head acceptance. Historical source rights,
exact template+list approval, individual exceptions and shared Entry/Race
award contract remain unresolved.

Validation this slice: 305 prior + 4 CLI argument + 26 new module checks =
**335/335** passed. Independent read-only agents reproduced source counts,
priority union, alternate/Q/offset distinctions and shared report/acceptance
contracts. Actual CLI dispatch with in-memory V8 hash/files/process adapters
on the five pinned inputs and original 64-profile corpus produced exact
W52 report fingerprint; previous entire coverage report byte-identical after
removing the one new field. Three standard SHA-256 vectors checked. No actual
Node process/FS, Python, W52, CI: executor provisioning failed again. Reproduce
with checkpoint 5 private invocation plus `--w52-reference 2000-2001`, then
`--self-test` separately. Next: review the actual unresolved 2000 ordinary
profile admission/qualification/award and 2000–01 Slam format/entry evidence
into fully materialized seven components (where permitted); do not fabricate
slot maps or approve whole seasons just from source calendars.

## Checkpoint 7 — exact eight Slam profile pairs and materializable partial components

**REVIEW_ONLY, rights and historical approvals HOLD.** The current owner
workflow in `GEN2_COORDINATION_CHECKPOINT_2026_12_22.md` authorizes exact
version + exact edition list and individual exceptions, not any specific
historical source/edition list; #2028 original rulebooks/provisional unknowns
remain open, #2396 source rights inventory is not a permission grant. #1998
2000 research remains work in progress. Existing canonical ATP sporting
profiles cover only 2024/25, not 2000. All shared runtime mechanisms, engine,
release gate and existing approval inputs are untouched.

New optional `--slam-profiles DIRECTORY` requires the existing checked
`--w52-reference 2000-2001` (and hence verified parent roster). Use the exact
prior eight 2000–01 profiles and their corresponding eight open JSON records
from `f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3` (2000) and
`a3451f35f7435c7a8166ef2416a33bd9d57bf327` (2001). Each expected normalized
SHA-256 and exact source path/commit is pinned. Independent read-only audit
verified original Git blob identities and physical source spans, quality
annotations, nominal geometry and count differences against earlier
`slam_tier_study`; no new source extraction or raw source content committed.
The module validates the exact trusted W52/study membership and two tier
partitions, normalized profile/open-file bytes, historical work-in-progress
header/gate values, exact open T/H/E/R/B blocks and P where applicable, and
anchors within intended sections. Full physical-line hashes (LF-normalized
original lines, no raw strings in output) plus separate blocker-file hashes
allow exact evidence review. Source quality and exception labels are manually
reviewed annotations of the exact pinned spans, not general-purpose semantic
extraction or independent re-verification of original PDFs/rights. Changing
a profile requires explicit review and a revised pin, not silent inference.

| Source evidence measure | Count |
|---|---:|
| Exact Slam profile/open-file pairs | 8 |
| Main seed count 16 / 32 (distinct cohorts) | 6 / 2 |
| Main original complete-draw wording | 4 |
| Q original complete-draw wording | 5 |
| Q secondary/reconstruction wording | 3 |
| Source tennis Q all rounds BO3 | 6 |
| Source tennis Q final BO5 (Wimbledon) | 2 |
| Unresolved T/H/E/R/B | 8 |
| Unresolved P | 6 |
| Profile B section absent / P section absent | 3 / 3 |

Common source nominal geometry is M128 nominal KO 7 rounds/127 match nodes,
Q16 sections of eight (128 positions by arithmetic), three qualifying rounds
and 112 nominal nodes. These values are combinatorial structure, not actual
start counts, matches completed, full source or sporting approval; three Q
profiles use reconstructed/secondary wording and one has specific withdrawal
uncertainty. Main source tennis best-of-five and Q3 Wimbledon variant do not
define squash match/scoring rules. Keep the two 2001 tiers distinct: six
reduced-seed and two standard-seed profiles, not an all-year rule. Historical
ranking publication, grass selection formula, exact placement/reallocation and
replacement remain separate. Earlier research of historical Wimbledon LL
priority and other replacement wording is scoped to its exact profile/anchors,
not general GS or a numerical LL quota; preliminary admission wording likewise
does not become nominal allocation. 16 geometric Q transfers are not LL or
DA/WC/PR/SE reservation values. Source Q date routes differ (result-only,
conflicting planned vs actual, inferred round endpoints, rain delays and
Main finish deviation); no planned Q/Main slots. All eight B/ranking gates
remain open, including profiles where the detailed B section is absent.
No historical points, bonus, expiry or ranking policy inferred, including any
single-year Race/Entry multiplication.

### Five private content-addressed partial research artifacts

The new `slam_source_components.mjs` generates these exact partial payloads:

| Artifact | Component area | Members | SHA-256 |
|---|---|---:|---|
| slam-2000-2001-format-source | format | 8 | `05d186293d09d861e0730b3f6caf04c29287f3d242769d1e3efa938b93932724` |
| slam-source-seeding-16 | seeding | 6 | `6882e3d3e11965a9c7cc0465a92def4a84baa32cdaf18342bb8d455bdc3663cd` |
| slam-source-seeding-32 | seeding | 2 | `3f0cdde51d85af7011f518f246987199386873cf462d4907764cd52f57bb2d03` |
| slam-2000-2001-entry-source | entry | 8 | `adc8ca2c8985fb2a4ca466fb994a75f4a4163b43dc5ef3f72ee9249fed683e52` |
| slam-2000-2001-calendar-source | calendar | 8 | `d5881efd37e467be358e2a4916bad2a854dc92f5db6859b51e87e1ce2592f69b` |

Scope hash `e6edb813b002dee2b0e91a7ca9f80c918cc21f7f90c4a16ec0a27238022d1719`;
complete private report digest
`a428be78b13c11e8a5100e695068c10052585d982c5b6bb977cdc22ea803ae2d`.
Artifacts embed the exact canonical-JSON UTF-8 bytes as `canonical_json`
(no terminal newline), and content SHA-256. These can be materialized *only
in the private research workspace* by writing exactly that string as bytes
and verifying its hash. Do not copy the report, per-edition output or source
files into GitHub/release; this checkpoint commits tooling, aggregate results
and digests only. Schema/kind `slam-partial-research-component.v1` /
`partial-research-component`, status RESEARCH_ONLY; intentionally not one of
the seven full approved components, template, exception or compiler inputs.
The existing byte-integrity tool alone cannot establish semantic completeness
or owner approval. Do not substitute these digest values into a purported
complete binding. All seven component gates remain blocked, even where we now
have partial materializable content, with explicit missing review obligations.
Zero source rights, historical edition, complete template component or Run
slot credit; first W52 scenario remains BLOCKED.

Reproduce privately by placing the exact 2000/2001 source snapshots in an
existing local directory with layout `2000/profiles/grand_slam_*.md`,
`2000/open/grand_slam_*.json`, same for 2001. Extract only from the two pinned
repo commits; use LF normalization as in existing source recipe. Append
`--slam-profiles "$private_root"` to checkpoint 6 private command. Run
`--self-test` separately. No automatic download, output-file write, or
runtime import. Whole private artifact output in new field
`slam_source_components`.

Verification: 335 prior + 4 CLI-argument + 24 module assertions = **363/363**
passed. Actual CLI dispatch with in-memory V8 hash/files/process adapters on
five pinned inputs + 64 original ordinary files + eight exact Slam profiles
and eight open JSON files reproduced all five canonical byte digests and
complete report fingerprint, with the entire previous report byte-identical
after removing only the new field. Three standard SHA-256 vectors checked.
Independent agents verified frozen spans, source-quality differences and
materialization/approval boundaries. Actual Node process/FS/Python/W52/CI
not executed because executor unavailable. Compilation and approval pending.
Next: 13 short/irregular/occupancy-open M32/Q32 members have separate evidence
roles; 7 short include five report count wordings/one transcription/one
reconstruction and no authorized initial attendance. Preserve 2 irregular
(including one observed count) and 4 open. Build scoped partial entry/geometry
routes without assigning full occupancy or nominal Q reserves; continue
rights-cleared award/ranking evidence and exact owner approvals rather than
promoting lexical or research records into production.
