# ATP Earth — edition audit tracker

Status: the first pass of the inherited modern inventory is complete; independent nominal closure and further research are in progress. This branch carries the public-safe coordination record for the independent edition-by-edition audit. It does not carry historical tennis evidence or a production package.

## Scope and completion

- First pre-alpha scope: ATP Earth 2000–2026, ATP Tour and Grand Slams. The 2024–2025 pilot is an intermediate proof, not a substitute for the full range. Include every edition in the audit, including profiles already marked nominally complete; track cancelled and moved entries separately from held editions.
- A completed nominal audit checks each applicable evidence group against period-appropriate documents, records exceptions and distinguishes the original plan, revisions and observed outcomes. A qualified audit retains explicitly unavailable or out-of-scope detail. It does not certify publication rights, approve a W52 edition conversion, or prove native playability.
- For each private audit entry retain stable edition identity, profile revision, evidence by field group, gaps and next action. Reuse shared period rules only after checking date and scope for the exact edition. When sources disagree, preserve the competing versions instead of overwriting one with the other.
- Only counts, status and non-data process changes are published here. Detailed evidence, edition values, third-party tables or documents, private links, source consolidation and uncleared production data stay out of public GitHub and Actions. Read [tennis data rights](../../TENNIS_DATA_RIGHTS_RELEASE_GATE.md) and [external release compliance](../../PRODUCT_RELEASE_COMPLIANCE_GATE.md) independently of technical acceptance.

## Repository map and writing rules

| What changes | Canonical destination | When to write |
| --- | --- | --- |
| Public audit progress or audit procedure | This tracker under `docs/coordination/packages/` | Update in the dedicated documentation branch. Public commits contain aggregate progress and procedural guidance only. |
| One historical edition, its evidence or an unresolved field | On the [historical research lineage](https://github.com/Jasmetk0/squash-tour-beta/tree/c1e8a67fdb71a31e709ccbd631cd9e32a13df1d8/docs/data/tennis_research): `seasons/<year>/profiles/<stable-id>.md` and `seasons/<year>/open/<stable-id>.json` | Store the pair as one change in the authorized source destination. Preserve the profile's nine-gate header and the open-file array order. A profile status change normally flows through the inventory's status marker. Use the private audit record for findings until a suitable source destination and rights scope are confirmed. |
| Source calendar, status of a static row, historical series identity | `docs/data/tennis_research/seasons/<year>/inventory.md` on the research lineage | Change only when the calendar, static row or identity itself is wrong; join by source year and stable ID rather than title. Do not write hand-edited totals into archive or generated Markdown. |
| Cross-edition rules for a source season | `docs/data/tennis_research/season_rules/<year>/`; see [existing rule work](https://github.com/Jasmetk0/squash-tour-beta/pulls?q=is%3Apr+tennis+rulebook) and pinned rule PRs #2028, #2027, #2030 | Keep rules, points, source revisions and open questions together. Separate version date from effectivity, keep scope and exceptions, and do not put uncovered rules into a later or earlier year's default. Apply the same data-rights boundary. |
| Challenger, ITF or other competitions | Existing circuit directories under `docs/data/tennis_research/circuits/`; [Challenger #2029](https://github.com/Jasmetk0/squash-tour-beta/pull/2029), [other circuits #2026](https://github.com/Jasmetk0/squash-tour-beta/pull/2026) | Keep separate from the pre-alpha ATP/Grand Slam coverage calculation and use the relevant circuit's evidence and rights checks. |
| W52 adaptation or package entry | [Edition approval workflow](../../ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md), [week mapping](../../ATP_EARTH_WEEK_MAPPING_V1.md), [sporting profiles](../../ATP_SQUASH_SPORTING_PROFILES_V1.md); reference files `calendar.json`, `seasons_1990_2026.json` and `squash_sporting_profiles_v1.json` under `config/reference_packages/atp_tour_1990_2026/` | Identify the owning calendar or sporting contract and propose the exact edition conversion before any applicable package write. The ATP paths do not replace separate Grand Slam ownership. No approval or release is inferred from historical audit status. |

The large rendered register and legacy baseline snapshots are outputs or archives, not additional files to edit. The historical research workflow can publish a combined artifact: keep uncleared source changes off this public branch and off public Actions. For cross-lane handoff, reuse the existing [pinned crosswalk and consolidation review](https://github.com/Jasmetk0/squash-tour-beta/pull/2258) rather than creating a parallel registry. **Private now** means use the same identifiers and file roles in the audit record, not put the restricted payload into public source shards. Any later source transfer must preserve lineage and be checked against the exact allowed audience and use.

## Snapshot — 2026-12-21

| Measure | Count |
| --- | ---: |
| Inherited research profiles | 1,742 |
| Inherited nominally complete | 584 |
| Inherited in progress | 1,158 |
| Edition-audit ledger records (includes four preliminary records) | 1,746 |
| Independent nominal audits completed with qualifications | 0 |
| First deep passes complete, nominal audit still open | 1,742 |
| Companion passes outside the inherited edition index | 2 |

The 2017 first-pass checkpoint matches all 68 edition keys in the pinned season inventory, with no gaps or duplicate entries.

The 2015 first-pass checkpoint matches all 66 edition keys in the pinned season inventory, with no gaps or duplicate entries. Nominal validation, rights clearance, and production playability remain separate.

Completed nominal audits and blocked first passes are subsets of the started count. A blocked first pass is not counted as nominally complete. A separately held, doubles-only companion is tracked outside the inherited singles-edition denominator and does not change it. These figures are audit progress, not the fraction of editions playable or legally cleared. No production pack or runtime change is part of this snapshot. The modern first-pass queue covered ATP Tour and Grand Slams in calendar order from 2000 through 2026. The 1990–1999 research is currently paused and is not a pre-alpha prerequisite.

The 2020 first-pass checkpoint matches all 32 held-edition keys in the pinned season inventory, with no gaps or duplicate entries. The chronological queue next enters 2021. Separate calendar-status checkpoint: 38 unheld inventory entries were reconciled without incrementing the inherited profile denominator. A moved edition remains one held-edition audit; distinguish cancelled, rescheduled and additional editions, and attach transitional ranking rules to their effective scope.

## Work boundaries

This is a documentation coordination lane from `buuk`. Keep historical-source, runtime and integration proposals separate. Radim retains exact W52 edition and merge approval. No auto-merge or publication of uncleared inputs.


## Modern first-pass milestone

- All 1,742 distinct inherited edition profiles for 2000–2026 now have a first independent deep pass. The ledger contains four additional preliminary records for keys later given a full pass; those are not four more editions.
- Newly held companion editions outside that frozen inventory are tracked separately and do not change this denominator.
- The 811 indexed editions for 1990–1999 form a separate historical queue. A calendar row is not evidence that an individual source profile already exists. Nominal closure, production playability, W52 conversion approval and data rights remain separate; no claim of completion is made for those gates.

## Active follow-up: ATP historical rules, 2000–2026

Modern edition first passes are complete. The current research focus is cross-season verification of ranking and tournament rules from 2000 onward, starting with the distinction between the calendar-year Race and rolling entry rankings, countable-event eligibility, and year-end event treatment. Keep rules, transition dates, exceptional cases and reproducible verification scenarios separate from production implementation. The 1990–1999 queue is paused; its prior coverage is retained below.

Early-era checks now distinguish qualifying for an event, seed eligibility, initial seeding, and late draw replacement. Preserve edition-specific effective dates rather than retroactively applying a later surface rule or counting a bye as a played win. Keep gross event awards separate from published weekly movement and verify separate Race and Entry outcomes independently.

The 2009 ranking-transition checks separate carry-over conversion, publication timing, and new award tables. Treat event category, participation commitment, and counted-result eligibility as separate properties; use period-effective sources and track open clauses as exceptions, not defaults.

The 2019–2021 checks add effective-dated acceptance, seeding and results-publication snapshots, plus temporary ranking carry-over as a distinct eligibility policy rather than an award-table change. Proposed synthetic checks cover a new result beating a weighted carry-over and the opposite case, at most one counted result per series, immutable original awards, and a penalty-relief sunset independent from ranking-publication changes. Reuse the #2258 rule timeline for the eventual handoff. No runtime tests or implementation are claimed; historical case evidence stays in the private research record.

The targeted rules pass has reached the 2026 season with 33 source-checked topic blocks. Coverage is by rule transition and example, not complete season validation. The follow-up will consolidate evidence into the existing rule timeline and distinguish reproducible scenarios from unresolved effective dates or source conflicts. Keep window, rank source, scoring, results/statistics, and event eligibility separate. Where a retrospective index conflicts with point-in-time event evidence, record the discrepancy and retain the independent event evidence rather than importing the summary unchanged. Edition counts and readiness gates are unchanged.

### Follow-up checkpoint: 50 source-checked topic blocks

The focused rules ledger has reached 50 topic blocks for the 2000–2026 scope. This is a research milestone, not complete coverage by season or an increase in the audited edition denominator. Recent verification distinguishes qualification cutoffs from seeding and points publication, and separates team scores from individually awarded or counted points. The existing independent nominal, playability, transfer and rights gates are unchanged.

For team competitions, the proposed checks distinguish scheduled slots, physical starts and results recorded without play. Use edition-specific team formats, ranking snapshots and tiebreak order. Determine whether the team result was already decided separately from whether the individual match took place or earned points. Preserve source discrepancies and effective dates. Do not treat proposals as implemented tests or copy the private evidence into public files or build artifacts.


### Follow-up checkpoint: 60 source-checked topic blocks

The private 2000–2026 rules ledger has reached 60 focused research blocks. The inherited modern edition denominator and all closure, playability, transfer and rights gates are unchanged. Lower-circuit research is tracked separately from the top-level edition inventory.

Additional proposed checks distinguish circuit participation, series identifiers, edition category and branded continuity; competition-day weights from ranking points; bracket capacity from accepted entrants; and a late replacement from a played start. For ranking migrations, retain both the historic snapshot and the subsequent publication, with independently recorded acceptance, seeding and effective-date rules. Flag conflicting result metadata rather than overwriting stronger contemporaneous evidence. These are verification proposals, not implemented tests or a production package.

### Follow-up checkpoint: 70 source-checked topic blocks

The 2000–2026 rules ledger has reached 70 focused research blocks. This measures source coverage by topic, not complete season verification, added editions, or production readiness.

Version the applicable rules separately by circuit, edition, court, and phase of play. Preserve original draw evidence and competing interpretations without silently replacing the underlying record. Keep published award schedules separate from independently corroborated receipts. In proposed scenarios, distinguish a missing official decision from a wider operational stoppage, and preserve the score state independently of the restart schedule. These are research and test proposals only; no runtime, transfer, or rights status changed.

### Follow-up checkpoint: 80 source-checked topic blocks

The 2000–2026 rules ledger has reached 80 focused research blocks. The inherited edition inventory, full-season coverage, nominal closure, playability, transfer and rights gates are unchanged.

Recent test proposals separate published schedules from actual starts, match completion from interruption, and assessments from the duration of a permitted break. Keep circuit, discipline, season and approved event exceptions explicit; retain the state of a match and its equipment across a resumption. An approved policy is not proof of how a specific event applied it. Proposals remain research artifacts and must not be counted as implemented tests or a production package.

## Follow-up checkpoint: 90 source-checked topic blocks

The 2000–2026 rules ledger has reached 90 focused research blocks. This measures reviewed topics, not additional editions, full season coverage, nominal audit closure, playability, or cleared release rights.

Recent verification proposals resolve the applicable match format by edition, discipline, and round. Keep a tie-break within a deciding set distinct from a match tie-break in place of that set. An edition-level or weather-related exception must not overwrite the default format of another round, or become a tour-wide rule. Preserve the observed match score alongside its applicable rules, and preserve the original local scheduling floor independently of any actual first-ball time. These are research and test proposals only; no runtime, transfer, or rights status changed.

## Follow-up checkpoint: 100 source-checked topic blocks

The 2000–2026 rules ledger has reached 100 focused research blocks. The inherited modern inventory still contains 1,742 editions with a first deep pass; the rule-topic total adds no editions and does not imply full evidence coverage, audit closure, playability, or cleared release rights.

Recent verification proposals keep entry routes, qualification stages, and admission or substitution decisions separate from ranking points, prize entitlements, and observed payments. Preserve the difference between qualification draw publication, actual qualifying start, and release of the main-draw order of play. A substitute priority list and allocation of draw positions are different operations; keep versioned circuit and discipline rules, with evidence of timing and actual match starts. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 110 source-checked topic blocks

The private 2000–2026 rules ledger has reached 110 focused research blocks. The inherited modern edition count and scope are unchanged. The topic total does not imply full-season coverage, nominal closure, playability, or cleared release rights.

Proposed team-competition checks separate group ordering, cross-group qualification, and bracket placement. Keep the actual score and start status separate from any standings adjustments, including a match tie-break weighting or a result without play. Version qualification, match obligations, ranking point schedules, and award components by competition and edition; distinguish a published award from independently verified payment. Preserve unresolved source wording without filling it from another edition. No runtime, generated output, transfer, or rights status changed.

## Follow-up checkpoint: 120 source-checked topic blocks

The private 2000–2026 rules ledger has reached 120 focused research blocks. This measures reviewed topics, not additional editions, complete season-level evidence, nominal closure, a playable package, or cleared release rights.

Proposed checks distinguish a qualification snapshot, seeding or draw band, post-draw roster, and actual participation. Keep local session dates, actual local start and end, and UTC values separate. A competition's tier, entry commitment, ranking treatment, and bonus eligibility may differ. Version award schedules and match formats by edition; record award events, expirations, official ranking publications, and projections separately. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 130 source-checked topic blocks

The private 2000–2026 rules ledger has reached 130 focused research blocks. The inherited modern edition inventory and first-pass scope are unchanged. This count does not establish full season coverage, nominal closure, playability, or cleared release rights.

Proposed Olympic rule checks distinguish athlete quota from discipline entries; keep individual eligibility, national nomination, roster version, draw position and actual match participation separate. Preserve qualification and seeding ranking snapshots independently, and distinguish an individual partner change from a whole-pair replacement. Version medal-match formats by edition, discipline and round rather than assuming a common tournament default. Preserve unresolved awards and ranking offsets unless supported by evidence. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 140 source-checked topic blocks

The private 2000–2026 ledger has reached 140 focused research blocks. The inherited modern edition inventory and first-pass scope are unchanged. This count does not establish full season coverage, nominal closure, playability, or cleared release rights.

Coverage now rotates among lower-circuit entry and progression, historical rankings, team competitions, and Olympic events. Proposed checks distinguish lower-circuit eligibility from ATP ranking points and admission snapshots from later publications and recalculations. Team-tie composition and progression depend on the precise edition and stage. Olympic draw size, delegation quota, and cross-discipline start status are independent fields. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 150 source-checked topic blocks

The private 2000–2026 ledger has reached 150 focused research blocks. The inherited modern edition inventory and first-pass scope are unchanged. This count does not establish full season coverage, nominal closure, playability, or cleared release rights.

Proposed checks distinguish lower-circuit entry eligibility, the entry route actually used, and progression from qualifying. Keep gross ranking awards, expiry, reserve results and separately counted slots distinct. Version the team competition's match obligations and administrative standings score separately from actual play. Olympic quota provenance and reallocation are independent of athlete ranking and seeding. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 160 source-checked topic blocks

The private 2000–2026 ledger has reached 160 focused research blocks. The inherited modern edition inventory and first-pass scope are unchanged. Reviewed topics do not establish full season coverage, nominal closure, playability, or cleared release rights.

Proposed checks distinguish qualifying sign-in from admission and exemption, as well as an individual's ranking from a pair's season standings. Preserve original team draws, permitted substitutions, and observed match participation separately. Version deciding-set format and score units by edition and discipline, and keep a match tie-break separate from a tie-break reached after a set of games. No production code, generated views, transfers, or rights status changed.

## Follow-up checkpoint: 170 source-checked topic blocks

The private 2000–2026 ledger has reached 170 focused research blocks. The inherited modern edition inventory and first-pass scope are unchanged. Reviewed topics do not establish full season coverage, nominal closure, playability, or cleared release rights.

Proposed checks distinguish a player's weekly event commitment from an entry or alternate position, and the award itself from its ranking system, posting time, weight, or expiration. Preserve national ranking snapshots independently from draw seeding and host choice. Keep an Olympic award and final standing separate from match start, score, and any later disciplinary decision. The private evidence ledger has a continuation; no private evidence, production code, generated views, transfers, or rights status changed here.

## Follow-up checkpoint: 180 source-checked topic blocks

The private 2000–2026 ledger has reached 180 focused research blocks across lower circuits, rankings, team competitions and Olympic events. The inherited modern edition inventory and first-pass scope are unchanged. This count does not establish full season coverage, nominal closure, playability, or cleared release rights.

Proposed checks distinguish planned draw capacity, published positions, actual match starts and each player's basis for entering the main draw. Keep published ranking tariffs separate from verified credits, and keep a team or medal match's phase and format separate from its competition name. Athlete eligibility and reallocation are distinct from seeding. No private evidence, production code, generated views, transfers, or rights status changed here.

## Follow-up checkpoint: 190 source-checked topic blocks

The private 2000–2026 ledger has reached 190 focused research blocks. The inherited modern edition inventory and first-pass scope remain unchanged; the topic count does not establish complete seasons, nominal closure, playability, or cleared release rights.

Recent verification proposals separate age and ranking eligibility from the applicable reference date, the first point award from the first published ranking, and a competition-wide points rule from a temporary adjustment. Team formats keep planned lineup, actual participants, match results, and weighted team scores distinct. Olympic exceptions are not entry or selection records. No private evidence, production code, generated views, transfers, or rights status changed here.

## Follow-up checkpoint: 200 source-checked topic blocks

The private 2000–2026 ledger has reached 200 focused topics across lower circuits, rankings, team competitions, and Olympic events. The 1,742 inherited edition first passes are a separate unchanged measure. Neither count establishes full evidence coverage, audit closure, playability, or cleared release rights.

Proposed checks distinguish a circuit's entry ranking from its rating and qualification points, and a published rank from match activity and official retirement. Team withdrawal, a match walkover, and a started match retirement are separate states. Olympic standings can include shared places; record diplomas and medals independently of match starts and any delivery of awards. No private evidence, production code, generated views, transfers, or rights status changed here.

## Follow-up checkpoint: 210 source-checked topic blocks

The private 2000–2026 ledger has reached 210 focused topics across lower circuits, rankings, team competitions, and Olympic events. The 1,742 inherited edition first passes are a separate unchanged measure. Neither count establishes full evidence coverage, audit closure, playability, or cleared release rights.

Proposed checks distinguish an entry preference from a committed place and version scoring by edition, discipline, and draw phase. Keep ranking corrections separate from regular expiry and keep individual doubles credits separate from a partnership's season total. Document competing-team designation, actual venue, and any authorized lineup exception independently. Olympic registration, reserve status, an unstarted reschedule, and a played match are distinct. No private evidence, production code, generated views, transfers, or rights status changed here.

## Separate 1990–1999 first-pass queue

| Measure | Count |
| --- | ---: |
| Indexed calendar editions in this older phase | 811 |
| Distinct editions with first deep pass | 9 |
| Fully closed nominal audits in this phase | 0 |
