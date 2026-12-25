# Universal sports templates — phase calendar and W52 acceptance contract

**17 December 2026 | documentation and bounded reference verification only.** Follow-up to #2258 `b6449cf44668757fa1f267321d9cd6d6051c496f` and [16 paired edition review drafts](UNIVERSAL_PAIRED_EDITION_BINDING_REVIEW.md). AGENTS.md, Master §§4.12, 6.8, 6.11, 25.6.2, 31.41 at #2256 `a0f19c7eec16f34934017f5c7bae97e42838821e`, assignment 7 and #2243 checkpoint 7810070296 remain authority. Radim's full ATP 2000–2026 + Grand Slam W52 pre-alpha scope is not reduced. IP-02 BLOCKED; exact edition approval and source rights separate.

## 1. What already exists (do not duplicate or replace)

| Existing authority/evidence | Actual boundary |
|---|---|
| Pinned buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`, `src/beta_engine/domain/calendar/run_calendar.py` | Pure fixed W/offset/start/horizon model, zero-based ordinal and inverse, calendar→season returns None outside horizon, rejects invalid week. W52/W61 and shifted calendars independent; no civil-date ISO conversion. `tests/domain/calendar/test_run_calendar.py` has round-trip and strict horizon coverage. |
| Same base, `src/beta_engine/application/atp_earth_week_mapping.py` and `scripts/audit_atp_earth_week_mapping_v1.py` | Narrow **reference-only** ATP date-to-week mapper. 5–14 inclusive days; short majority week, two/three-week long intervals; ties/unreviewed W53 rejected; reviewed source-only W53 exception for Brisbane 2010. Source dates and finish retained. No actual slots, phase plan, Run or profile mutation; explicitly `sporting_schedule_installed=False`. |
| [#1898](https://github.com/Jasmetk0/squash-tour-beta/tree/50824dd4c47e713f24a54da14f86d91c190bfd2b/config/reference_packages/atp_tour_1990_2026/phase_calendar_evidence), six phase evidence files 2020–25 | Actual source phase observations + mapped Main weeks; no sporting schedule installed. Existing focused tests use real `RunCalendar` and canonical read-only mapping, including January start, shifted offset 37, overlap and year boundary. Prior PR body records tests at earlier head; not a new local execution here. |
| [#1903](https://github.com/Jasmetk0/squash-tour-beta/tree/4174cc9993f155c5f30178fb9b1e6f4de219004c/config/reference_packages/grand_slams_1990_2026) | GS source inventory and eight detailed 2024/25 calendar/phase records. `test_evidence.py::test_current_mapping_rejects_15_day_main` explicitly documents the current narrow ATP mapping limit. GS schedule not previewed/installed in this source. |
| [#2094](https://github.com/Jasmetk0/squash-tour-beta/pull/2094), head `5c3952ad332dbf407fc7d0e15dec9f8e835dd592` | Open candidate changes occurrence qualification by finishing/indexed season for cross-civil-year dates; existing recorded Fast CI 49 focused tests, including HTTP Preview/Confirm/Save/SQLite reopen with synthetic reference data. Distinct from native Gen II, from W52 slot acceptance, and from approval of real editions. Do not copy its fixes into this docs PR. |

Earlier #2258 acceptance and crosswalk already counted modern cases. This pass **extends** the archive comparison across the whole mandatory horizon and the detailed phase inventory back to 2020. No new historical research, external data collection, full simulations or CI changes.

## 2. Actual aggregate source comparison

Input: installed reference `config/reference_packages/atp_tour_1990_2026/calendar.json` blob `50f7b850ecf65ab2747eccb187f0533d570f6ebf` at pinned buuk. Filter exact entity kind and source years 2000–2026, do not treat coverage or cancelled records as played. Read-only date arithmetic and a deliberately narrow comparison port of the existing mapper; **not execution of Python**. Check exact identity and stored source ISO weeks.

| Main archive-window review | Count |
|---|---:|
| Canonical dated ATP occurrence references, 27-year scope | 1,636 |
| Stored source ISO-week list agrees with independent civil-day arithmetic | 1,636/1,636 |
| V1 mapper would select one / two / three weeks | 1,571 / 62 / 3 |
| Archive touches an ISO week that the majority projection omits | 250 |
| Opening / finish ISO week not selected by projection | 224 / 26 |
| Archive interval crosses ISO year / civil year | 10 / 22 |
| Explicit source-only ISO W53 case | 1 |
| References marked provisional schedule (2026) | 56 |

The 250 are neither defects in the existing **review-only** mapper nor a claim that 250 real events must move. They are evidence that an archive label alone does not locate all phases or matches. Preserve planned and observed chronology; do not silently discard outside-projection days or substitute majority week for required phase slots. The three 3-week cases are 2025 Canadian Open, 2025 Cincinnati and provisional 2026 Canadian Open (stable reference IDs already present; no claim that provisional source is confirmed played). The single reviewed W53 source-only case is Brisbane 2010. In particular removing W53 from an archive label is not approval to erase a required qualifying or Main phase.

### Existing detailed ATP phase evidence 2020–25

Inputs at #1898 exact head, six existing JSON files; all 320 joined by unique stable identity, historical category, Main archive dates and independently calculated mapped weeks. Observed Q weeks recomputed from **played** evidence only; scheduled-only evidence is not played. Explicit no-Q is taken only from the actual `not_applicable_no_onsite_qualifying` source status, not from an empty list.

| Year | Phase rows / dated references | Q observed | Explicit no onsite Q | Q overlaps mapped Main week | Q before indexed year's ISO W01 | Main opening observation outside projection | Archive finish outside projection |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 16/29 | 16 | 0 | 3 | 0 | 1 | 0 |
| 2021 | 58/58 | 54 | 4 | 24 | 0 | 11 | 2 |
| 2022 | 65/65 | 63 | 2 | 21 | 1 | 9 | 0 |
| 2023 | 62/62 | 60 | 2 | 19 | 2 | 9 | 4 |
| 2024 | 62/62 | 60 | 2 | 23 | 2 | 10 | 6 |
| 2025 | 57/57 | 55 | 2 | 20 | 2 | 9 | 4 |
| **Total** | **320/333** | **308** | **12** | **110** | **7** | **49** | **16** |

Other flags: 23 distinct source-disagreement markers, one row includes scheduled rather than played Q evidence, 2 rows have three selected Main weeks, 0 observed Q in ISO W53, 6 Q cases cross civil-year boundary (vs 7 previous ISO-year cases). Flags can overlap. The seven previous-ISO-year cases cannot be assigned to the January-start source-season Run using existing RunCalendar arithmetic; a shifted **test** calendar with offset 37 and start in previous year contains these observations (all seven), but this is not a decision to shift the ATP pre-alpha calendar or change its 27-season horizon.

The extra ISO-vs-civil year case is Adelaide 2022; it demonstrates why comparing the four characters of a civil date to the indexed season does not reliably identify the boundary. The other six existing source cases are Adelaide/Hong Kong 2023 and Brisbane/Hong Kong 2024/25. Three of the seven also share a mapped Main week. The two 2021 exceptional no-Q Australian events are not ordinary Q events with unknown data; they need explicit edition-specific no-Q/selection review alongside ranked and unranked Finals. For 2020, 13 dated references absent from this **one** phase evidence PR; 2000–19 and 2026 phase data are outside its scope and may exist in other specialist research. Do not interpret 320 as the total historical phase coverage or re-collect the older source files. Reuse the [consolidation manifest](ATP_RESEARCH_CONSOLIDATION_REVIEW.md) and existing source rights workflow to fill review gaps.

### Separate Grand Slam evidence

The pinned #1903 inventory has **108** in-scope nominal slots, 103 marked played, one cancelled and four unreviewed **in that source version**. The four unreviewed 2026 statuses need reconciliation with subsequent #1919 research, not automatic booking or exclusion. Eight modern source calendars: 5 Main windows exceed the current ATP mapper's 14-day input maximum, 5 touch three source ISO weeks, 5 share one or more source Q/Main ISO weeks, 2 preserve separate original-published qualifying evidence. All eight are marked not previewed by that source. This is source-only evidence, not the count of valid engine schedules.

Combined archive inventory denominator equals previous crosswalk's 1,743 non-cancelled candidate keys: 1,636 ATP dated + 108 GS nominal − 1 cancelled. Some ATP provisional statuses and GS unreviewed statuses still require reconciliation. No proof of completed playable seasons follows from this arithmetic.

## 3. Shared phase calendar contract (proposal, existing runtime authorities remain)

The key architecture decision is **separate source archive label, actual source phase evidence, approved projection, and actual Run slot**, not one new calendar per historical tournament.

| Independent versioned component | Contents and responsibility |
|---|---|
| `source_phase_evidence` | Original source edition ID, phase type/windows, civil date/time and IANA zone where known, planned/observed distinction, status incl. no-Q/unknown, source revision/evidence. No invented timezone, midnight or round allocation. |
| `phase_graph_template` | Generic stage nodes/sections, Q terminal dependencies, Main/Group/KO transition requirements; actual selection/eligibility and awards from already reviewed independent templates. Different graph template only when semantics differ, not because dates change. |
| `calendar_projection_revision` | Exact target W, offset, start/horizon, reviewed mapping of each phase/round and prerequisite to valid week and within-week ordering; explicit source-vs-target diff, unresolved fields and recorded correction if necessary. Capture original values alongside target. |
| `edition_binding` | Exact edition and immutable approved component revisions, schedule/clock references, conditions, rule/adaptation approval, source rights. A package import creates an independent Run snapshot, not a live link to changing source data. |
| Existing slot/lifecycle authorities | Resolve actual authoritative actions when prerequisites met; legitimate same-slot independent events remain simultaneous. No hidden event scheduler, no new calendar engine, no Viewer leak or reconstruction of unknowns from source databases. |

Template shape does **not** set number of days or clock values; source dates alone do **not** set order within a simulation slot or match graph. A generic projection can target supported Run calendars with different W; source ISO labels are only applicable to Earth candidate mapping when reviewed. W61 FAX and other package calendars retain their own source/projected semantics, not ATP's majority-week heuristic.

### Required case families

| Family | First acceptance witness (existing reference IDs) | Required behavior |
|---|---|---|
| Ordinary adjacent weeks | Dallas 2025 / routine KO | explicitly Q→Main dependency, valid reviewed dates/ordinals; no use of nominal template to guess missing slots |
| Same-week dependent phases | Montpellier 2025 or Adelaide 2025 | keep Q terminal results and field/entry resolution strictly before dependent Main actions; same source week is not automatic simultaneous play. Independent actions can share a slot; if placeholder/partial-opening mechanics are needed, existing sporting lifecycle must support and separately approve exact dependency. |
| First-week / prior source-year qualification | Brisbane and Hong Kong 2024/25; Adelaide 2022 | if prior week not in Run, show affected operation as blocked; review existing supported explicit prestart activity, alternative approved projection, or proper preceding-season context; **no W00/W53, no fictitious Q result or dropped Q**. In the 27-year career first year remains explicit boundary; later years test real rollover. |
| Multiweek Main | Canada/Cincinnati 2025; AO/US Open variants | allocate phase/round/slot graph across valid weeks on approved evidence; short-event majority mechanism not enough. For GS >14 days use a reviewed supported generic route rather than hack ATP V1 maximum; owner/core review of necessary extension separately. |
| No on-site Q | ATP Finals, Next Gen, exceptional Australian events 2021 | explicit selection policy and frozen participant/eligibility snapshot, not missing Q converted to zero, not ad hoc fake qualifying. Rank status separate. |
| W53 / calendar incompatibility | Brisbane 2010 (archive source-only W53) and synthetic W58→W52 import | fail closed on required unmapped phase; approved source-only label does not erase phase. Preview compatibility with strict W/offset; do not alter original dates, horizons or already stored histories. |
| Cancelled/uncertain/provisional | 2020 history and 2026 source statuses | prove cancelled not played; unknown remains Draft, provisional not confirmed, no invented replacement. |

### Operation-level gates

- **Authoring Draft:** missing safe component values can be saved using `Set later`; unknown Q mode, missing slot or unresolved evidence remain typed unknown. Invalid Run positions or bad identity are not made valid by Draft; source evidence outside Run can be retained as *evidence* without claiming a Run slot. Existing notification/validation authority owns reminders.
- **Projection preview:** preserve all original source evidence; enumerate proposed target offsets, removed/added/shifted placement and affected dependencies. No write when incompatible or incomplete.
- **Publish and entry/draw actions:** use complete applicable Master prerequisites (including full ranked point table, compatible entry and schedule scope). Missing unrelated future field blocks only affected action; prize alone is not ranking publication blocker. For ordinary Q, the required field resolution must see authoritative actual Q results; never create hidden order within one simultaneous slot. User must approve exact converted edition before production.
- **Advance/reopen:** Week/Season Transition operates on the same accepted Run snapshot; no resolving old slots against latest catalog. Save/reopen verifies Q history, locked fields/slots, final Main and actual ranking publication across boundary, and unaffected independent events in the same slot. A source schedule marker is never a runtime result.

## 4. Executable bounded reference probe

[universal_phase_calendar_review.mjs](universal_phase_calendar_review.mjs) performs 1,636 archive comparisons, all 320 phase joins, and the 8 modern GS source ISO-week checks. Aggregate results only; no source dates, point tables, edition-level records or source corpus output. Separate synthetic phase-plan guard checks strict W/offset/horizon and dependency ordering. **34/34 named synthetic checks executed successfully in connector-side V8**:
- ISO-vs-civil year boundary, leap date, majority/tie, 15-day limit, 3-week review, W53 rejection.
- W52 rollover, shifted offset, W61 arithmetic independence; W00/W53 and outside-horizon rejection.
- Q→Main strictly increasing dependent slots across actual season week positions; input order independence, missing/cyclic dependencies, simultaneous independent Q nodes; explicit no-Q.
- Incomplete safe Draft vs blocked requested operation, invalid known position/dependency, unreviewed slot and outside-horizon refusal.

Synthetic phase guard assumes one Main activation **dependent on all Q nodes**; it is deliberately not a complete graph scheduler, not a general rule forbidding any independent Main opening before every Q finishes. Production must express exact dependency edges with existing draw/phase authorities and match actual Master lifecycle, never impose this test fixture as historical rule. It has no production schema, authentication, source permission check, actual slot assignment, persistence, full preview or match execution. Date arithmetic treats civil date strings as day indices only, not UTC event instants. Known mapper bounds are reproduced for comparison, not adopted as universal scheduling restrictions.

Reproduce in authorized workspace (no fetching or writing data):

```sh
node docs/coordination/packages/universal_phase_calendar_review.mjs --self-test
node docs/coordination/packages/universal_phase_calendar_review.mjs \
  config/reference_packages/atp_tour_1990_2026/calendar.json \
  /path/to/authorized/phase/{2020,2021,2022,2023,2024,2025}.json \
  /path/to/authorized/grand_slams/calendar_evidence_v1.json
```

Local executor unavailable; **Node CLI, Python, actual Run import/Preview/Save/restart and native Gen II not executed**. No second long simulation. Existing #2094 and phase test evidence is cited as prior work, not new execution.

## 5. Next integration sequence

1. Obtain stable isolated core-owner native setup/play path; no overlap with core work. Keep exact source/edition authorization workflow.
2. Execute existing focused RunCalendar / mapper / phase evidence tests at compatible exact refs; use authorized synthetic phase plans to exercise Q-before-Main and rollover on real commands, including prestart rejection or explicitly approved solution. Do not rerun huge benchmarks.
3. Review each pilot conversion's original dates and projected slot graph, beginning with ordinary adjacent-week control, same-week dependency, prior-year, GS long format and grouped no-Q control. Then the 16 paired drafts and eventually all required 2024/25 editions. Targeted save/reopen, deterministic history, ranking and correctly scoped Draft checks before full two-season gate.
4. Extend phase review to older existing source shards rather than re-research. Prioritize exception classes identified above and prestart 2000; protect 27-season scope and existing FAX W61 evidence. FIFA and PSA remain independent package readiness tracks, no automatic ATP projection or rules.
5. Nothing added to production, existing sources, core, CI/workflows, Master or Codex branch. No merge or real edition approval. IP-02 remains BLOCKED.
