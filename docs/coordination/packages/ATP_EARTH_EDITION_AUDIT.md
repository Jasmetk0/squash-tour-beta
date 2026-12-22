# ATP Earth — edition audit tracker

Status: the first pass of the inherited modern inventory is complete; research was paused at R348 on 2026-12-22 at the owner's request. Independent nominal closure and integration remain open. See the final engineering handoff below. This branch carries the public-safe coordination record for the independent edition-by-edition audit. It does not carry historical tennis evidence or a production package.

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

## Historical follow-up log: ATP rules, 2000–2026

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

## Final pause and engineering handoff — 2026-12-22 (R348)

Research was paused at the owner's request after the 348th thematic block. Do not autonomously resume the chronological audit or the thematic rotation. This is the handoff point for the technical lead and subsequent reviewers, not a release approval or a claim that the historical package is finished.

| Progress measure | Status at handoff |
| --- | --- |
| Frozen modern inventory: distinct inherited editions | 1,742 / 1,742 first deep passes (100% first-pass coverage of that denominator) |
| Inherited profiles originally marked HOT / open | 584 / 1,158; both groups included in the independent first-pass queue |
| Additional preliminary ledger entries | 4, not four additional distinct editions |
| Separately tracked companion passes | 2 in the modern snapshot above; not included in the 1,742 denominator |
| Thematic research | R001–R348, 348 focused blocks, including ranking, lower circuits, team competitions and Olympic topics |
| Independent nominal audit closure | Not established; qualifications and missing evidence remain |
| Native playable package, W52 conversion, source/brand rights | Not certified or approved by this audit |
| Lower-circuit, team and Olympic calendar completeness | Not measured against the ATP/Grand Slam denominator |
| 1990–1999 | Separate paused historical queue; not part of modern acceptance |

The prior public checkpoint R210 was an intermediate status record. The final private ledger progressed through R348; this handoff supersedes intermediate totals without implying that the underlying evidence has been transferred. This branch is public. Do not place the private evidence, private links, third-party tables or actual historical values here or in public CI; the owner can provide access to the private research ledger (two parts, with the original edition audit and thematic blocks) to an authorized reviewer through an appropriate private surface. The block IDs below are navigation handles, not replicated data.

### Review entry points

1. Read this tracker and the existing [W52 backlog](../../ATP_TOUR_W52_CHRONOLOGICAL_BACKLOG.md), [week mapping](../../ATP_EARTH_WEEK_MAPPING_V1.md), [sporting profiles](../../ATP_SQUASH_SPORTING_PROFILES_V1.md), [rights gate](../../TENNIS_DATA_RIGHTS_RELEASE_GATE.md), [product release gate](../../PRODUCT_RELEASE_COMPLIANCE_GATE.md), and coordination crosswalk [PR #2258](https://github.com/Jasmetk0/squash-tour-beta/pull/2258). Inspect the current integration branch and packages rather than assuming this older documentation branch is the latest engine.
2. Use the private research ledger only when its access and intended use are authorized. Build a coverage/evidence matrix joining each historical edition by stable identifier to the existing profile and open-item schema. Search the thematic blocks by identifier; the second part starts at R170. Do not silently fill missing fields.
3. Reconcile this matrix with the existing historical research lineage and pinned source work identified in the repository map above. Do not overwrite generated artifacts or parallelize writes to the same edition. Separate source consolidation, reusable sporting contracts, runtime implementation and W52 package conversion.
4. Prioritize a correct, playable modern package for fictional careers: sport structure and deterministic scheduling/rankings first; no dependence on reproducing actual athletes, scores, payments, proprietary archives or branding. No runtime edits or actual acceptance runs were performed by this documentation audit.

### Research routing map

This map groups evidence/test proposals by engineering subsystem. Ranges and example IDs are thematic navigation, not a claim that every rule has been solved. Some topics intentionally cross subsystems.

| Review lane | Research coverage to inspect | Reusable contract to design |
| --- | --- | --- |
| ATP / Grand Slam edition identity and calendar | All 1,742 first-pass records; early thematic blocks through R45; R62–R90; R230, R234, R238, R293, R302, R338 | Stable series and edition identifiers; category and venue revisions; scheduled versus local played dates; interruptions and cancellations; effective rule version, not present-day label |
| Draws and entry eligibility | R38–R45, R93, R137, R149, R173, R177–R189, R201, R205, R209, R221, R225, R229, R233, R237, R241, R245, R249, R253, R257, R274, R289, R309, R313, R317, R325, R333 | Draw templates, allocations, protected rankings, junior/reserved admission, wildcard/alternate/LL/SE mechanisms, deadlines and selection/seeding snapshots; count actual vs nominal capacity |
| Ranking and awards | R25–R28, R34–R36, R44–R45, R50, R61, R136, R146, R150, R174, R182, R186, R190, R193–R194, R202, R206, R210, R214, R218, R222, R226, R230, R234, R238, R242, R246, R250, R254, R262, R266, R270, R274, R278, R286, R290, R298, R302, R306, R310, R314, R318, R322, R326, R330, R334, R338, R342, R346 | Entry vs Race vs team ranking; award, effective date, expiry and publication; countability and reserve replacement; injury and sanctions; payout eligibility separate from payment |
| Challenger / Futures / ITF pathways | R58–R67, R136–R137, R149, R173, R177, R181, R185, R189, R193, R201, R205, R209, R213, R217, R221, R225, R229, R233, R237, R241, R249, R253, R257, R261, R265, R269, R273, R277, R281, R285, R289, R293, R297, R301, R305, R309, R313, R317, R321, R325, R329, R333, R337, R341, R345 | Circuit governance, tier changes, series linkage and sanctioning, entry eligibility, pathways, development economics, rest/hospitality/facilities/officials; historical calendar reconstruction remains a separate deliverable |
| Team competitions | R46–R50, R91–R120, R143, R147, R175, R179, R183, R187, R191, R195, R203, R207, R211, R215, R219, R223, R227, R231, R235, R239, R243, R247, R251, R255, R259, R263, R267, R271, R275, R279, R283, R287, R291, R295, R299, R303, R307, R311, R315, R319, R323, R327, R331, R335, R339, R343, R347 | Competition-stage formats, nation eligibility, roster revision, chosen lineup, tie orders, group ranking/tiebreak, promotion/relegation, live/dead rubbers, optional matches, team vs individual award and standings |
| Olympic events | R51–R52, R121–R144, R148, R152, R156, R160, R164, R168, R172, R176, R180, R184, R188, R192, R196, R200, R204, R208, R212, R216, R220, R224, R228, R232, R236, R240, R244, R248, R252, R256, R260, R264, R268, R272, R276, R280, R284, R288, R292, R296, R300, R304, R308, R312, R316, R320, R324, R328, R332, R336, R340, R344, R348 | Edition-specific qualification and NOC limits, allocation and late withdrawals, discipline overlap, seeding/separation, format, points history, medals/diplomas, ceremonies, disqualification and award-review process |
| Match rules / operations | R69–R90, R173–R180, R209, R265, R283, R287–R289, R304–R305, R311–R312, R315–R316, R320–R321, R328, R335, R339–R341, R343–R345, R347–R348 | Stage-specific scoring, equipment and weather policies, interruptions, scheduled vs actual officials/courts, injury handling, line calling, coaching, disciplinary events, rest and resumption |
| Fictional career calibration (future) | Lower-circuit pathways, protected-entry studies, participation and award research are inputs; no full cohort calibration was completed | Separate ability/talent, skill acquisition, age, injury and recovery, participation preferences, resources, ranking and earnings. Do not infer distributions from isolated examples. |

### Proposed integration priorities and acceptance contracts (not implemented)

**P0 — foundations for a playable season.** Confirm calendar and package ownership, stable keys, shared templates and edition overrides. Define a data contract for each field with effective period, circuit, phase, confidence and explicit unknown state; require authorized source lineage for historical values. Resolve priority through period rule → category → edition/stage → approved exception without retroactive leakage. A template describes reusable sport behavior; a package binds versioned templates to the season calendar, event identities, approved overrides and entry/ranking policies. Compare against existing implementation before extending the interface.

**P0 — registration, draw and scoring state.** Distinguish application, acceptance, reserve list, actual draw position, seeding, withdrawal and first ball. Replace an entrant without accidentally inheriting a seed; preserve legitimate byes. At match level distinguish scheduled, suspended, resumed, walkover, retirement, default, not played and completed with an actual score. An administrative outcome must not create fabricated points, rallies, duration or match starts. Preserve deterministic RNG and replay/restore behavior. Independent date/snapshot fields prevent lookahead.

**P0 — ranking ledger.** Implement or verify a versioned award ledger (gross award, countable portion, reserved result, effective/posting dates and expiry). Test rolling and season rankings independently. Eligibility and exemptions are separate from sanctions. An unplayed event can occupy a mandatory slot, but need not constitute a start. A replacement should not count twice; reclassification and retrospective corrections preserve prior snapshots. Individual doubles and partnership rankings require independent ownership. Keep declared prize schedule, earned entitlement, actual payment and currency separate.

**P1 — source closure.** For each modern edition/profile, map every gate to supported, qualified, unresolved or not applicable. Reconcile scheduled/actual dates, draw routes and replacements, non-starts, retirements, period points and published/observed payments. Record conflicting contemporaneous sources before correction; avoid recomputing aggregate progress from generated overviews. Missing exact first-ball times, detailed OOP, actual receipts and certain exceptional confirmations remain open. No invented values. A qualified first pass is not nominal closure.

**P1 — lower circuits and team events.** Build a separate inventory/coverage denominator for lower tours and non-ATP competitions, then associate versioned format and eligibility contracts. Create synthetic progression tests before full historical fixture imports. Treat team progression, tiebreak and individual ranking awards as separate concerns. Version Olympic eligibility, NOC quotas and national nomination independently of rankings and competition schedules. Ensure cross-discipline participation is represented without duplicated athletes. Lower-circuit season counts and historical tier allocations are still incomplete.

**P2 — calibration and rich operations.** Model court and equipment conditions, rest, training, officiating and weather as explicit optional inputs; prioritize actual effect on play over descriptive detail. Build a separate original/fictional cohort study for career progression, aging, financial constraints and development. Do not mistake research case checks for validated simulation distributions. Historical rules alone cannot establish realistic player generation.

**Acceptance sequence:** validate schema and edition/profile joins → fixture-based rule tests → deterministic single-event simulation → full modern reference season → cross-season ranking/entry regression → replay/restore/export checks → explicit edition approval for W52 and separate release review. Reuse shared templates; avoid hundreds of bespoke engine implementations. Reconcile against current integration work, not the snapshot state of this branch.

### Synthetic regression checklist

These are proposed tests with invented values/identities, not historical fixtures or implemented tests.

| ID | Scenario | Expected invariant |
| --- | --- | --- |
| CAL-01 | A tournament moves across a local date boundary or is postponed | One stable edition; original schedule, revision and actual time preserved separately; no extra edition or match |
| DRAW-01 | A seed withdraws after draw release; an alternate enters the open line | Entry route and seed status remain separate; no implicit inherited seed |
| DRAW-02 | Nominal draw includes empty slots and a last-round qualifying withdrawal | Count accepted entrants, physical starts and advancement independently |
| MATCH-01 | Bye, walkover, mid-match retirement, default and weather suspension | Different lifecycle states; no fabricated rallies or duration; resume retains score and equipment state |
| RANK-01 | Gross award 100, a previously countable 80 is replaced | Net change +20, not +100; retain the award and displaced result in ledger |
| RANK-02 | Two independent expiration dates and delayed publication | Correct effective snapshot, no future information in entry/seed decisions |
| RANK-03 | A player qualifies independently for two rankings (individual and partnership) | Separate owners, eligibility, credit, rank and expiration |
| RANK-04 | Identical on-court outcome under two effective rule revisions | Different rule outputs only where applicable; historical awards not retroactively repriced |
| TEAM-01 | Nation tie settled before final individual rubber, optional match then played | Actual individual result recorded; team winner unchanged; standings rule governs counting |
| TEAM-02 | Team roster changes after publication; same athlete selected for singles and doubles | Preserve revisions; check selection eligibility per discipline and stage; no duplicated athlete |
| TEAM-03 | Two or three nations tied on team wins, different set/game ratios | Apply versioned tiebreak ordering; no accidental tie resolution using the wrong score units |
| OLY-01 | A national quota is full despite a qualifying ranking | Qualification route does not override quota; handle reallocation under event-specific policy |
| OLY-02 | Medal contest decided by walkover or a later adjudication | Separate valid placement from physical start; review and award records are independently versioned |
| LOWER-01 | Player first enters a lower tier via an alternate/reserved slot and earns points later | Entry, first qualifying result, first point and first published ranking are independent |
| OPS-01 | Court/official assignment changes after rain postponement | One logical match; multiple assignments, with reliable actual-state evidence |
| RIGHTS-01 | Unknown source permission in historical test input | Fail closed for public export/distribution; keep fictional base-game fixtures unaffected |

### Explicit open issues and next reviewer decision

- Do not infer complete ATP information from the first-pass count; detailed evidence gates and historical exception handling need consolidation. Resolve any inconsistencies in source rule revisions with period-native evidence, including conflicting sanction/mandatory-event policy wording and publication/expiry edge cases.
- Thematic blocks contain individually researched mechanisms, not a canonical data registry. Some historical records have unresolved timing, actual payment, reserve assignment or authority-of-exception details. Preserve these as qualified/open fields.
- Keep the 1990–1999 queue separate, and do not start it as part of this handoff.
- For each proposed change, state the affected canonical source/contract, the exact approved audience and rights status, evidence/uncertainty, and the planned test. No production pack, generated-view update, W52 transfer or merge was performed by this handoff.
- Next action for the technical reviewer: use this coordination document to prepare a gap-to-contract matrix and a prioritized, non-overlapping implementation plan against current integration HEAD. Request private evidence access from the owner for the exact topic/edition needed; route uncleared data to the existing IP-02 rights workflow rather than mirroring the evidence.

## Separate 1990–1999 first-pass queue

| Measure | Count |
| --- | ---: |
| Indexed calendar editions in this older phase | 811 |
| Distinct editions with first deep pass | 9 |
| Fully closed nominal audits in this phase | 0 |
