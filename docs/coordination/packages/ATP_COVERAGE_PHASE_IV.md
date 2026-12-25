# Reproducible ATP coverage diagnostic, 25 December 2026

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
| Played and reopened with four publication roles, Main 28 and 32 / Q16 and Main 96 / Q48 | 188 | 10.79% |
| Also exercised a final W/O preview on a matching phased geometry | 18 | 1.03% |
| Historical editions verified through this pilot | 0 | 0% |

The first three rows overlap. The compiled set contains the played set, which contains the W/O preview set. [Tested revision](https://github.com/Jasmetk0/squash-tour-beta/commit/ff928efa220b9722196231d573cec132b1846857) and [job](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51772203563/job/160052002665). The two Q16 fields used eight qualification seeds. [Additional integration](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51774890364/job/160060651192) on `54e0079d249de47ab0bf9ef09ef363f97cdc6db0` used 24 Q seeds and 32 Main seeds in the 96/48 field. Its W/O was projected on an isolated read. The original played a real final. The parent test reference records compilation, and each component now has its own played_evidence or null. No historical wild-card count, reference date, publication, ranking rule or award is implied. Actual historical runtime, approval and distribution fields stay unchanged by this evidence. A new component or changed digest needs a fresh test and review.
