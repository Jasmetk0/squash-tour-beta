# Reproducible ATP coverage diagnostic, 26 December 2026

Internal only. Read the prior [crosswalk](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md) and [rule timeline](https://github.com/Jasmetk0/squash-tour-beta/blob/53814bb3d563da2810004f0cb7cf44eaca27f28e/docs/coordination/packages/UNIVERSAL_HISTORICAL_RULE_TIMELINE.md) in #2258. #2397 supplies the base review planner. #2415 at 8867f730 supplies two offline JSON inputs only. No engine dependency. Never replace the separately pinned v1 planner in prior verification.

## Private generation

Use an isolated checkout with these existing Git objects. Keep the output and inputs outside the worktree. No external sources or write back to historical packages.

```sh
set -eu
d=$(mktemp -d)
git show fa4cd02dc5227768f75b3d12d3501a40ded30a68:config/reference_packages/atp_tour_1990_2026/calendar.json > "$d/atp"
git show 4174cc9993f155c5f30178fb9b1e6f4de219004c:config/reference_packages/grand_slams_1990_2026/calendar_evidence_v1.json > "$d/slams"
git show 8867f7303f5b7ad2abf49546eaa7e79e40bf4828:scripts/atp_review_inputs/ATP_Q16_REVIEW_SCOPE.json > "$d/q16"
git show 8867f7303f5b7ad2abf49546eaa7e79e40bf4828:scripts/atp_review_inputs/ATP_SEED_REVIEW_EXTENSION.json > "$d/extension"
p=docs/coordination/packages/sport_template_review.mjs
node "$p" --self-test
node "$p" coverage-atp "$d/atp" "$d/slams" "$d/q16" "$d/extension" > "$d/coverage.json"
```

Append an optional fifth path after the extension for a #2397 review input covering the exact 1,768 keys and scope diagnostic:atp-2000-2026-pinned-roster. Preserve all 25 excluded keys. A proposed binding carries the template version, all seven component digests, packet and separate exception digests. The CLI rebuilds the plan and never accepts packet approvals. The resulting fields describe proposed references only. Unknowns remain null. Runtime evidence and rights need independent review. No historical runtime credit is inferred from synthetic tests.

## Meaning and priorities

The diagnostic emits 1,743 candidates and 25 separate source-labelled exclusions. File presence follows the pinned join in #2258. Only the 2026 Next Gen Finals key lacks a reported profile. Presence never establishes verification. The planner reconstructs proposed seed groups by sorted keys and accepts them only on exact equality with all seven original definition-and-membership SHA-256 values from #2415. The first two groups cover 170/1,743 (9.75%), all seven 202/1,743 (11.59%). The seven groups together contribute zero complete edition approvals. Start with Main 28 / Q16 and Main 32 / Q16, then Main 96 / Q48. Reconcile cancellations, incomplete evidence and all 2026 rows before binding.

The 27 annual history rows identify evidence gaps. Keep ranking reforms, mandatory counting, bonus points, emergency freezes, replacement results, eligibility and exceptions separate from ordinary Best N. A category change alone does not determine a rule. The 2020 and 2021 routing flags require specific research review.

## Calendar decision proposal, not enabled

Compare positions in the chosen Run calendar after explicit date mapping. An ISO year change alone does not imply a Run boundary. An application or dated ranking may be in an earlier season. A pre-Run reference needs the exact historical publication. Never substitute W1. If Q and Main actually occupy different Run seasons, block the edition. A future opt-in version would need a single edition identity and field, immutable Q evidence through rollover, preserved advancement and reservations, a specified Race season, one combined result with a dated first publication, and Save, Restore, Fork and Replay at the boundary. Decide which season owns each of those rules before implementation.

## Dated rule review

Each annual record now has a reference to the pinned #2258 chronology and a list of component-specific observations. The `observed_date` is interpreted together with `kind`. A tournament week, a statement and a published table are separate observations. An absent date remains null. All `effective_from` fields stay null and all observations stay open. An empty list means no boundary encoded from this crosswalk. It gives no evidence that rules remained unchanged. The four special counting fields are deliberately unknown unless a future separate review establishes them.

In particular, the four events recorded for 2020 do not implement a freeze, an award extension or an alternate result rule. 2021 requires its own evidence. The ordinary #2423 publication timeline cannot derive any of these exceptions from a Best N change.

## Dated Entry and Q seeding together

The optional pilot report `seeded_phase_pilot` uses each edition key once and keeps three nested measures. The denominator is all candidates, including the missing profile. The 25 exclusions remain separate. The CLI associates a proposed geometry with a test through its pinned component and revision. It never uses the category to infer a draw. The association describes the reviewed seed layers only.

| Synthetic evidence | Candidate keys sharing that geometry | Share |
|---|---:|---:|
| Direct-only native v13 compilation, seven seed components | 202 | 11.59% |
| Played and reopened with four publication roles, all seven components | 202 | 11.59% |
| Also exercised a final W/O preview on a matching phased geometry | 18 | 1.03% |
| Historical editions verified through this pilot | 0 | 0% |

The first three rows overlap. The compiled set contains the played set, which contains the W/O preview set. [Tested revision](https://github.com/Jasmetk0/squash-tour-beta/commit/ff928efa220b9722196231d573cec132b1846857) and [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51772203563/job/160052002665). The initial 28/16 and 32/16 fields used eight qualification seeds. [Additional integration](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51774890364/job/160060651192) on `54e0079d249de47ab0bf9ef09ef363f97cdc6db0` used 24 Q seeds and 32 Main seeds in the 96/48 field. Its W/O was projected on an isolated read. The original played a real final. [The other four fields](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51776441656/job/160065582572) at `d8cde8f3d226278978972fb5d23d1a6a3f63e52a` added 249 played matches, 12,753 rallies, eight cold checks, eight Replays, eight Restores and four Forks. The parent test reference records compilation, and each component now has its own played_evidence or null. No historical wild-card count, reference date, publication, ranking rule or award is implied. Actual historical runtime, approval and distribution fields stay unchanged by this evidence. A new component or changed digest needs a fresh test and review.

Across these three jobs, the seven synthetic fields played 462 matches. A single exercise can correspond to several historical candidates. The total counts a historical key at most once. `seeded_phase_pilot.by_season` uses each season's candidate count as its denominator and includes years without a matching shape. Aggregate with sums of counts and denominators, never with an average of percentages.

| Main / Q | Q seeds | Played matches |
|---|---:|---:|
| 28 / 16 | 8 | 39 |
| 32 / 16 | 8 | 43 |
| 32 / 24 | 12 | 49 |
| 48 / 16 | 8 | 59 |
| 48 / 24 | 12 | 65 |
| 56 / 28 | 14 | 76 |
| 96 / 48 | 24 | 131 |

## Reviewed nominations and split publication evidence

The additional `nomination_pilot` counts the union of matching **seed geometries** separately for reviewed Main and Q nominations, a dated Best N change, and LL order reconstruction from an explicit ranking role. A candidate may appear in several subsets. Do not add them. The 27 annual denominators and underlying pinned component membership are unchanged. Trial WC capacities, ranking policy sequences and selected LL roles apply only to the synthetic test. They do not populate historical Entry rules. Follow the exact job links in `trials` for the tested commits, including isolated verification trees. A reconstructed order confers no right to alter Saved history.

### Dated policies and LL order in the same career

The field `dated_lucky_loser_order` requires one trial with both the dated Best N sequence (15, 4, 1, 2) and a verified publication for Lucky Loser priority. Each trial also used reviewed Main and Qualification Wild Cards. Group by seed component only after applying both checks. Two trials that each satisfy one condition cannot be combined. `dated_lucky_loser_by_role` retains all four possible roles and the 27 annual denominators. A shape exercised under multiple roles contributes at most once to the total.

The seven matching groups cover 202 candidate keys out of 1,743 (11.59%) for seed geometry. The figures below count synthetic play once per shape, excluding replays and restored copies. LL candidates are eligible Qualification losers, not replacements made in a Saved career. No historical ranking selection, availability, substitution or distribution right follows.

| Main / Q | Frozen LL role | Candidates | Matches | Rallies | Verification |
|---|---|---:|---:|---:|---|
| 28 / 16 | qualification_entry | 12 | 39 | 1886 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51787085842/job/160099614384) |
| 32 / 16 | main_seed | 12 | 43 | 2120 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51787085842/job/160099614384) |
| 32 / 24 | qualification_entry | 18 | 49 | 2543 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51781553611/job/160081979589) |
| 48 / 16 | main_entry | 12 | 59 | 3095 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51781862161/job/160082920305) |
| 48 / 24 | qualification_seed | 18 | 65 | 3222 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51787085842/job/160099614384) |
| 56 / 28 | qualification_seed | 21 | 76 | 4006 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51781862161/job/160082920305) |
| 96 / 48 | main_seed | 36 | 131 | 6864 | [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51781856616/job/160082902191) |
| Total | | 129 | 462 | 23736 | |

## Optional research metadata

To include the previous two-season research inventory, add the following input to the private generation procedure after loading the seed scopes.

```sh
git show 53814bb3d563da2810004f0cb7cf44eaca27f28e:docs/coordination/packages/ATP_GEN2_RESEARCH_CROSSWALK.md > "$d/modern"
node "$p" coverage-atp "$d/atp" "$d/slams" "$d/q16" "$d/extension" --crosswalk "$d/modern" > "$d/coverage.json"
```

With a review packet, put its path immediately before `--crosswalk`. The CLI checks the normalized input digest and exact 127 IDs, years and categories, then exposes the nine original gate labels in source order I/T/H/E/D/R/B/P/Z. A qualified gate needs review. A reported profile, profile equivalence or covered gate never sets `inputs_verified`. No source dates, entrant lists or source text are copied into the repository. The coverage output stays private.

The source identifies two rows with an explicitly missing gate and eleven with a conflict flag. Four earlier-calendar-year Q observations are review candidates. The Run boundary is unknown until dates map to the chosen Run calendar. Four Finals observations have no onsite Q. These flags confer no season exception and do not imply approval of any Finals eligibility rule. Other seasons retain their existing evidence level.

## Admission research by year

The optional admission input adds the #2258 routing inventory. Use either research option independently or combine them, following any review packet.

```sh
git show 53814bb3d563da2810004f0cb7cf44eaca27f28e:docs/coordination/packages/atp_admission_evidence_routing.json > "$d/admission"
node "$p" coverage-atp "$d/atp" "$d/slams" "$d/q16" "$d/extension" --crosswalk "$d/modern" --admission "$d/admission" > "$d/coverage.json"
```

The planner pins normalized UTF-8 input, checks 41 existing reference IDs and groups ten topics once each for all 27 years. Look up `history[].admission_research` by year. The source IDs point into the pinned file. The 18 boundary records are open research questions with no assumed effective dates. Even an observed Grand Slam case in the annual index cannot establish a general admission rule.

An edition's `admission_research.season_ref` points to a year of research only. Grand Slams, Finals and Next Gen Finals keep separate scopes and a null pointer. The planner preserves unknowns, conflicting sources and gaps. No entry policy, field slot, runtime evidence, rights clearance or approval follows from a research reference. The information stays in the private diagnostic.

## Main reservations and withdrawals

With `--admission`, each edition now carries a `reservation_review`. For ordinary events it points to the pinned annual SE and LE research statuses and only those open boundaries whose year and topic both match. A match flags a question for the reviewer. Applicability to the edition, quota, allocation and release remain unknown. Grand Slams, Finals and Next Gen require separate evidence and inherit no ordinary statuses.

The summary ranks the largest review queues first. All percentages use the entire 1,743-candidate roster. Boundary and topic totals overlap. Use `any_boundary_review` for their union by edition ID. A year without a boundary still needs independent evidence.

The [M28/Q16 field and Draw](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51795447263/job/160126280180) uses four Q seeds, two assigned places and one release. The [live M6/Q8 trial](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51795796508/job/160127407141) tests one explicit release with no assignments. Neither grants historical runtime coverage. Keep the existing Q seed-layer denominator separate, even where nominal bracket sizes match.


## Year and edition evidence for all ten admission topics

With `--admission`, inspect `admission_review.research_queue` and each row's `admission_research.questions`. The queue is ordered by the size of the year-and-topic review. It joins only the pinned local inventory. The 2005 Grand Slam observation stays in the chronology and outside ordinary LL reviews. Grand Slams, Finals and Next Gen Finals keep separate scopes. A year without a question remains unverified.

* `year_topic` counts distinct ordinary editions in a year touched by that topic. It marks a research question only.
* `source_key` requires the edition ID itself in that specific boundary's evidence list and the year's source list. A source mentioned elsewhere in the year does not qualify. `source_listed` tracks that wider list separately. An exact key cannot establish eligibility, a slot, or an effective date.
* `seed_proposal` is the intersection with the seven pinned seed groups. It can help select a reusable test fixture. It carries no Entry policy or playability credit.
* `union` deduplicates all ten topics. Percentages use 1,743 candidates. Keep unmatched source keys visible for reconciliation. No approval or redistribution follows.

The [one-place conditional trial](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51803630169/job/160152332721) and the [joint Best N trial](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51804440503/job/160154903610) exercise M6/Q8 with one named player, two Q seeds and both Saved lineages. This adds no historical edition credit.

## Grand Slam transition by edition

`slam_tier_study` is an offline structural comparison using the existing [2000 profiles](https://github.com/Jasmetk0/squash-tour-beta/tree/f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3/docs/data/tennis_research/seasons/2000/profiles) and [2001 profiles](https://github.com/Jasmetk0/squash-tour-beta/tree/a3451f35f7435c7a8166ef2416a33bd9d57bf327/docs/data/tennis_research/seasons/2001/profiles).
Only the eight named editions are in scope. Use the profile links for evidence quality and individual exceptions. A seed withdrawal does not change the nominal tier count.

* Six keys match the reduced Main tiers exercised by [the synthetic large field](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51822377674/job/160212085300). Four are in 2000, two in early 2001. This is 6/1,743 (0.34%).
* Two later 2001 keys belong to a separate comparison group starting at Wimbledon. The [second of two independently inspected Draws](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51838966160/job/160265035329) had 32 Main and 32 Q seeds. Both events in that career were played, Saved, reopened and replayed from root. The two later keys account for 2/1,743 (0.11%).
* All 99 other Slam candidates remain outside this comparison. Membership grants no calendar, admission, scoring, ranking, Draw procedure, exception, approval, rights or historical runtime credit. Preserve any separate review packets. The comparison never populates them.

## Saved replacements by complete geometry

Inspect `saved_seat_study` alongside `slam_tier_study`. The inputs are synthetic runs on full brackets. Each includes the exact tested code, job, number of direct and qualified withdrawals, matches and rallies. Compare Main size, number and width of sections and both seed counts within the same trial. Count profile keys once across trials.

Both 128-player tests exercise one direct and one qualified withdrawal. The [32-seed case](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51934260741/job/160570088803) uses the standard Main policy. The 16-seed case selects the reduced policy. The union is 8/1,743 (0.46%) for geometry, including the 4/69 opening-season Slam candidates. The 99 remaining Slam candidates have no credit from this study. The smaller six-place batch exercises six direct withdrawals while preserving all eight qualifiers. Do not combine these into a six-place 128-player claim. A zero match for a smaller trial means it matched no geometry in the eight-profile Slam study. The study makes no assertion about other events, historical allocations, actual withdrawal order, WC priority or a production LL procedure. The 202-key phase pilot has a different scope and must stay separate. Historical credit remains zero.

## ATP 2000 opening review

Append `--profiles-2000 DIRECTORY` to the coverage command for a private diagnostic against the existing [2000 profiles in #1998](https://github.com/Jasmetk0/squash-tour-beta/tree/f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3/docs/data/tennis_research/seasons/2000/profiles). Use the local profiles directory only. Keep the report private. No requests to external research sites are needed. Without the option, the previous command still works.

`opening_qualification_review` sorts the 64 ordinary keys derived from the roster, verifies a digest over exact basenames and normalized file hashes, then checks the structure field in each profile. It separates the 4 Slams and 1 Finals from the 69 candidates before comparison. The field must have a plain check mark. Only affirmative counts qualify for the first group. Review the short cases individually. The optional report contains keys for each group without reproducing the source text.

| Review group | Count | Share of 69 | Next check |
| --- | ---: | ---: | --- |
| M32/Q32 with 32 Q entrants reported | 23 | 33.33% | Verify seed counts, admission quotas, calendar and points for each key before proposing a template |
| Short Q selected for review | 7 | 10.14% | Confirm actual occupancy and distribution, including provisional reconstructions |
| Irregular Q | 2 | 2.90% | Keep separate from balanced byes pending a rule decision |
| Nominal Q32 only | 4 | 5.80% | Establish actual entrants |
| Other or unresolved ordinary | 28 | 40.58% | Review separately, including other draw sizes |

The first four groups reproduce the earlier [36/69 screen](https://github.com/Jasmetk0/squash-tour-beta/pull/2415#issuecomment-8070115852). The [synthetic 17-case comparison](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51839603607/job/160267063399) exercises balanced four-section Draws and squash matches. It does not show how any historical bracket was filled or how absences were handled. No admission, season initialization, Saved historical run, rights or approval follows from a structural match. Never add these keys to the separate 202-key seed-policy comparison.

### Short-field attendance and the live career pilot

The optional `opening_qualification_review.short_screen` reads only the seven pinned `short_review` records. Its private `by_id` entries distinguish a stated count, a transcription, a reconstruction and an unresolved count. A match links to a synthetic job by real entrant count alone. Nominal capacity stays 32. The link assigns no field, initial BYE policy or specific seed position. The cause and timing of any vacancies must be established separately. Keep the two irregular cases and four occupancy gaps outside this comparison.

The pinned queue contains five direct count statements, one transcription and one reconstruction. All seven have a same-size synthetic run. This group represents 10.14% of 69 candidates in 2000 and 0.40% of 1,743 across the inventory. It is an existing subgroup of the 36 nominal M32/Q32 candidates in 2000. It adds zero historical editions.

The independent live career checks in [#2467](https://github.com/Jasmetk0/squash-tour-beta/pull/2467#issuecomment-8103493720) used synthetic M32 draws with four Q sections of eight, eight seeds per phase and no nominations. On `1d05f29032216240937cfacac26bd86d647f516c`, [Q25 and Q26](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52010192073/job/160810517406) and [Q27 and Q31](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52009580609/job/160808554492) used explicit decisions. [Q28 and Q29](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52009582846/job/160808561239) used joint decisions alongside a full Q32. Each job includes real squash matches, Save, reopening, awards and full root Replay. Earlier offline bracket comparisons remain separate. This does not cover every allowed live attendance or establish the historical distribution of slots. Keep the report private and every historical credit unchanged.

### Seed wording inside the 23 reported full fields

The optional `opening_qualification_review.seed_screen` partitions the 23 existing `reported_full` IDs. It reads only the pinned structure field and keeps exact keys in the private report. A checked field and an affirmative occupancy statement are prerequisites.

| Review route | Keys | Meaning |
| --- | ---: | --- |
| `paired_counts` | 14 | Both leading field descriptions indicate 32 entrants, eight seeds and no BYEs. Q also mentions four sections of eight. |
| `position_wording` | 4 | Distinguish designated positions from actual seeded players before proposing a rule. |
| `review` | 5 | Reconcile incomplete or qualified wording manually. Do not copy the other field's seed count. |

The first group is **14/69 (20.29%)** of 2000 and 14/1,743 (0.80%) of the full inventory. It is a subset of the 23, with no additional runtime credit. It is a conservative wording screen, not proof of actual seed status, promotion procedure, entry quotas, historical eligibility, timing, rights or approval. Later notes, substitutions and source conflicts still require review.

The [five-event W18 comparison](https://github.com/Jasmetk0/squash-tour-beta/pull/2467#issuecomment-8099508063) uses an M32/Q32 field with eight seeds in each part, including a live four-publication example. Its dates and policy changes are synthetic. Five matching keys encounter a peak of two published intervals, nine encounter three. The private join uses the maximum including the candidate itself. It cannot identify collisions or confirm any pair of actual draws. Do not infer the other event's geometry from these counts.

## Published dates and simultaneous fields

The private `coverage-atp` command also returns `calendar_pressure`. Join its `peak_by_edition` to existing keys, including optional opening groups, inside the private report only. Count each ATP published event interval and each reviewed Slam Main interval once per inclusive UTC date. Group by season label. Each dated edition contributes once to the highest daily count it encounters, including itself. Two tournaments meeting on the same end/start date overlap. Successive dates do not. This measures potential workload. It gives no evidence about actual slots, travel, qualification timing, eligibility or Run week assignments.

| Scope | Candidates | Peak 1 | Peak 2 | Peak 3 | Peak 4 | Peak 5 | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2000 | 69 | 19 | 26 | 24 | 0 | 0 | 0 |
| 2000–2026 | 1,743 | 290 | 499 | 788 | 152 | 10 | 4 |

The 25 known exclusions remain outside the denominator. The 56 provisional ATP intervals in 2026 count toward observed peaks. Four unreviewed Slams remain unknown, so some observed peaks could be lower than the eventual counts. The 22 intervals outside their season label year require calendar review. No Run boundary crossing is inferred. No dates, original profiles or rosters are included here.

The three simultaneous synthetic qualification draws in [#2467](https://github.com/Jasmetk0/squash-tour-beta/pull/2467) exercise one relevant workload. They do not establish coverage of the 24 historical candidates. Keep calendar compatibility and historical edition credit unchanged until reviewed independently.

## Concurrent Saved replacements

The private `mixed_seat_study` compares the featured Draw of each synthetic career with the two pinned Q16 seed groups and the reviewed 2000–01 Slam sample. A seed and a qualifier withdraw after the featured Q. Two LL candidates enter the original physical slots. Every trial includes a separate simultaneous M32/Q32 event with 59 matches. The totals below count each featured match once and omit the neighbour. The machine-readable job counts and rallies cover **both** events. Keep those denominators separate.

| Featured Main / Q | Main / Q seeds | Featured matches | Matching keys | Share of 1,743 |
| --- | --- | ---: | ---: | ---: |
| 28 / 16 | 8 / 8 | 39 | 103 | 5.91% |
| 32 / 16 | 8 / 8 | 43 | 67 | 3.84% |
| 128 / 128 | 16 / 32 | 239 | 6 | 0.34% |
| 128 / 128 | 32 / 32 | 239 | 2 | 0.11% |
| Distinct primary geometries by edition key | | | 178 | 10.21% |

Read `trials[].profile_keys` and `by_season` only in the private report. The 170 ordinary keys overlap the seed pilot. The eight Slam keys overlap the earlier full-bracket seat study. Do not add these studies together. The separate [M28/Q32 control](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51972777309/job/160691255500) produced 114 matches including its neighbour. There is no matching pinned group for that comparison. The adjacent event is never used to assign an additional historical key.

Four of 69 candidates in the opening season share the featured geometry, all in the reduced Slam tier sample. No particular pair of historical tournaments, joint dates, withdrawals, availability or match results is claimed. The runtime flag, policy review, approval and rights remain independent. Historical edition credit is zero.

## Phase VII · private first-season review

Internal diagnostic based on [#2422 at b5b94071](https://github.com/Jasmetk0/squash-tour-beta/pull/2422). Reuse the four pinned files under **Private generation**. Point `profiles` at the local 2000 profiles directory from `f56c1dad800d3c44c1d0e5926d5cc6423f5db3a3`. Use a private, fresh temporary directory outside the checkout. No download, export, package writes or additional collection. Keep the report, input, proposal, exact IDs and source material private.

```sh
umask 077
node "$p" coverage-atp "$d/atp" "$d/slams" "$d/q16" "$d/extension" \
  --profiles-2000 "$profiles" > "$d/opening.json"
node -e 'const fs=require("node:fs"); const r=JSON.parse(fs.readFileSync(process.argv[1],"utf8")); console.log(JSON.stringify(r.opening_review_input,null,2))' \
  "$d/opening.json" > "$d/proposal.json"
node "$p" coverage-atp "$d/atp" "$d/slams" "$d/q16" "$d/extension" \
  --profiles-2000 "$profiles" --review-2000 "$d/proposal.json" > "$d/checked.json"
```

The generated input intentionally has **69 blocked bindings**. The first round trip should return zero template packets and zero exception packets in `opening_review_plan`. Review scope is limited to 2000. The optional whole-inventory REVIEW argument and the single-season option exclude each other. No evidence that this year's calendar or rules carry into another season.

### Read the private index

`opening_qualification_review.size_review` lists each edition exactly once in `batches[].payload.members` or `separate[].payload.row`. Read `checks` as additional questions about members, never extra editions. Each question binds one edition to the digest of its entire size group. These research digests cannot serve as template or exception packets. All groups retain the common review list.

| Main / Q size signal | Members | Remaining structure work |
| --- | ---: | --- |
| 32 / 32 | 36 | 14 paired-count descriptions. Check 4 position-only descriptions, 5 other seed questions, 7 short fields, 2 irregular fields and 4 open attendance records individually. |
| 32 / 16 | 3 | Resolve seed positions, entrants and section evidence. |
| 48 / 24 | 4 | Distinguish padded Main slots, actual seeds and Q attendance. |
| 48 / 48 | 1 | Verify sections and Q chronology. |
| 56 / 28 | 4 | Verify Main BYEs, seed replacements and Q sections. |
| 56 / 56 | 1 | Resolve the smaller Main field inside the 64-position grid. |
| 64 / 32 | 6 | Check substitutions, Q attendance and seeding independently. |
| 96 / 48 | 1 | Verify Main BYEs and actual Q assignment. |
| 128 / 128 | 4 | Reuse the 2000 reduced seed study. Verify Entry, draw positions, awards and dates independently. |
| Separate | 9 | Eight uncertain structure fields plus Finals format, qualification and Race. |

Thus 60 of 69 have a size comparison across nine groups. **42 of the 60** have individual research checks, including all 20 outside the earlier 32/32 and Slam screens. **Zero historical editions verified.** A size match is insufficient to adopt any of the seven existing seed components. The checked structure field can describe a planned field, positions or participants. Section D wording is evidence for review only. The scope pins the exact normalised ordinary profile hashes, earlier Slam references, Finals calendar reference, signals and memberships. Revisit the index explicitly if sources or interpretations change. Keep the prior 36-edition qualification study for occupancy and its graded evidence.

### Prepare a genuine proposal

1. Start with the 14 paired-count descriptions as a format review. Check common rules independently, including publication dates, explicit W52 mapping, admission and deadlines, WC/RWC, withdrawals, LL, seeding, points, mandatory counting and Race. Source confirmation, reconstruction and unresolved evidence stay separate. Split any divergent template or version. Keep insufficient evidence blocked.
2. In the private proposal, preserve the generated scope and roster. Supply complete #2397 template definitions including all seven component digests, and replace only reviewed bindings with exact `review_candidate` records. Replace the initial research hash with the verified evidence digest for each candidate. Include the binding digest and each exception's own ID, change digest and evidence digest. Verify all underlying artifacts independently. The planner checks references and membership only.
3. Re-run the final command. Show Radim each version and its exact `opening_review_plan.template_packets[].payload.editions` and submit **every** `exception_packets[]` item separately. The review plan binds exceptions to that exact group. A changed scope, roster, version, member, artifact or exception requires fresh review. No automatic owner decision, runtime activation or distribution clearance. A changed source also requires updating the separately pinned inventory before reuse.

Local verification on the candidate used an isolated V8 harness with in-memory file inputs and a SHA-256 adapter. All 189 portable checks passed, including 17 new checks. The pinned round trip with and without the optional research joins preserved the same 69 blocked rows and no proposals. Unchanged global totals were 1,743 candidates and 25 exclusions. Single-season roster digest `f4e9b554021e12d24bc2a3dfbd80771a0d4eb1084077e2af0e8df7eba4542d72`. Node filesystem execution and shared engine acceptance remain pending. No CI dispatch.

### Compare private records before owner review

Append `--check-2000 "$d/records.json"` to the final command above. Keep the records in a separate private file from the proposal. Use a JSON array, initially `[]`. Each entry contains exactly `kind` (`template` or `exception`), `digest` (the corresponding packet SHA-256) and `state` (`open` or `reviewed`). Record only an independently reviewed packet as reviewed. Do not copy the full proposed list into a new set of reviewed records. The tool cannot authenticate that process. Duplicate, conflicting or approval-bearing records are invalid.

Inspect `opening_record_check.groups` for the template ID, version, exact edition IDs, template state and every separate exception ID, edition and state. A group has `matching_records` only with a reviewed record for the exact template packet and for every associated exception. Replacing members while keeping group sizes constant changes affected packet digests. A version revision or a changed exception also invalidates the dependent records. The separate `stale_or_unknown` list catches older extras even if all current records match.

* Exit 1 and `HOLD` indicate missing, open, stale or unknown records, a blocked edition or an empty set of groups. A hold on one group leaves unaffected groups inspectable. Read the report even on exit 1.
* Exit 2 indicates invalid inputs. No comparison should be inferred.
* Exit 0 and `RECORDS_ONLY` for this option indicate reference consistency only. Even a complete comparison cannot detect an omitted real-world exception without source review. It grants no product approval, rights, historical credit or runtime access.

The extended V8 check passed 201/201 tests. The private 69-edition blocked proposal with empty records correctly returned `HOLD` and exit 1. Substitution, version changes and exception handling were tested on synthetic data only.
