# Phase II • versioned sport templates and native W52

24 December 2026 • Draft / HOLD • [Coordinator readback](https://github.com/Jasmetk0/squash-tour-beta/pull/2401#issuecomment-8030053896)

This branch starts at the frozen [overnight protocol](ATP_NATIVE_W52_OVERNIGHT.md)
on `011973f59a5389ee2657c2b88b25d7989fab9bf7`. All gameplay uses
synthetic squash careers. No historical edition, data license, integration
base or merge is approved.

The [Entry package follow-up](ATP_NATIVE_PACKAGE_ENTRY.md) extends
the seeding review to 202 candidate keys, verifies two M96/Q48 careers
and separates historical application checks from live ranking evidence.

## Qualification

The first runtime version of the authored count is `template-count.v2`.
V1 remains a proposal. Keeping the two identifiers distinct prevents an old
selection from silently changing behavior. The template supplies the
integer count. There is no derivation from world, category, year or label.
The approved classic formula remains the default for existing formats.

The compiler binds the edition ID, template ID, revision, format digest,
seed count and Q WC count to Portfolio v9. The event also carries the rule.
The canonical builder resolves the ranked field including actual reviewed
replacements before choosing the seed prefix. Draw Input v14 retains this
rule. Source reconstruction compares it with the event, requires the
reviewed WC slots and regenerates the canonical draw. Older inputs omit the
optional field on serialization. Their count and placement checks remain.
A cold reader verifies the independent selected package and actual ranking.

V14 supports full fields with 2–128 equal binary sections and a positive
whole number of protected layers up to half of each section. The existing
layer shuffle, slot allocator, MatchEngine, result and publication paths are
shared. A shorter field, padded or unequal sections, unsupported reservations
or forecast cannot acquire this rule via a WC review. A reserve used before
Draw does not establish support for arbitrary repairs after Draw.

[80 tests in 478.15 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51570160612/job/159386620645)
on `4fd8d32db3f0dc80306078b6294ba052bd04d515` included four v14 careers,
M28 and M32 both with no WC and with three Main WC and two Q WC.
Each M28 played 39 matches, each M32 played 43. The four careers produced
164 played matches. Each exercised actual Entry, placement, Save before
Main, publication, two lineage audits, two restores and one fork. Separate
classic controls exercised v3 and v13. The first collection attempt failed
on a misspelled pytest marker and was corrected before this run.

[A second run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51571574818/job/159391324481)
on `8127707bd085b3a55187bb670d7b7f19a6441e5c` passed 91 tests in
407.60 s, with 4 earlier seed scenarios deselected and 362 warnings
reported. M28 and M32 both completed with three Main and three Q WC,
39 and 43 matches respectively. Across the six v14 cases there are
246 matches, excluding Replay, the classic controls and other jobs.
The same second job covered the chronological ordinary-only portfolio
(11 matches, a restored repeat and two root replays), the existing
mixed and legacy controls and Calendar prestart visibility on W52 and
W61 after HTTP confirmation, explicit Save and a fresh SQLite server.
The historical Draw adoption tests use an existing prepared field and
a nonpersisting service invocation. They check eligibility including
the refusal of an applicant not yet professional at Main Entry.
They do not play an L5 prestart career.

## Scope of the two proposed seed components

The [scope file](../../../scripts/atp_review_inputs/ATP_Q16_REVIEW_SCOPE.json) fixes revision 1 of each
candidate component and its exact review population. Each one-based
index identifies a Markdown profile within the pinned year's profiles
directory in lexicographic filename order. Use the existing Git objects
and `python scripts/atp_q16_review_scope.py` privately to expand candidates
to year and repository key. Missing objects must remain missing until
the corresponding repository history is available. The resolver reads
only tree names and requires exact annual counts. No external data source,
profile, results, roster, career or historical sports package is included.

The 170 keys were cross-checked against the file lists for #1919, #1961,
#1963 and #1969, including the two 2022 replacements. The source keys
are repository identifiers, not venue labels. The grouping concerns one
seed component only. Each complete packet still needs the exact admission,
timing, schedule, points, ranking, rights and separate exception decisions
under #2397 and #2396. No candidate below is a certified historical binding.
A proposal never enables an import.

| Year | Candidates | Profiles | M28 scope | M32 scope | Outside these scopes |
|---|---:|---:|---:|---:|---:|
| 2000 | 69 | 69 | 0 | 0 | 69 |
| 2001 | 69 | 69 | 0 | 0 | 69 |
| 2002 | 66 | 66 | 0 | 0 | 66 |
| 2003 | 67 | 67 | 0 | 0 | 67 |
| 2004 | 67 | 67 | 0 | 0 | 67 |
| 2005 | 67 | 67 | 0 | 0 | 67 |
| 2006 | 67 | 67 | 0 | 0 | 67 |
| 2007 | 66 | 66 | 0 | 0 | 66 |
| 2008 | 65 | 65 | 0 | 0 | 65 |
| 2009 | 65 | 65 | 0 | 0 | 65 |
| 2010 | 65 | 65 | 0 | 0 | 65 |
| 2011 | 65 | 65 | 0 | 0 | 65 |
| 2012 | 65 | 65 | 0 | 0 | 65 |
| 2013 | 65 | 65 | 0 | 0 | 65 |
| 2014 | 64 | 64 | 0 | 0 | 64 |
| 2015 | 66 | 66 | 0 | 0 | 66 |
| 2016 | 66 | 66 | 0 | 12 | 54 |
| 2017 | 68 | 68 | 0 | 0 | 68 |
| 2018 | 68 | 68 | 0 | 0 | 68 |
| 2019 | 67 | 67 | 0 | 0 | 67 |
| 2020 | 32 | 32 | 1 | 8 | 23 |
| 2021 | 62 | 62 | 0 | 0 | 62 |
| 2022 | 69 | 69 | 28 | 9 | 32 |
| 2023 | 66 | 66 | 20 | 7 | 39 |
| 2024 | 66 | 66 | 0 | 4 | 62 |
| 2025 | 61 | 61 | 28 | 13 | 20 |
| 2026 | 60 | 59 | 26 | 14 | 20 |
| Total | 1743 | 1742 | 103 | 67 | 1573 |

The [annual screen](ATP_NATIVE_EVIDENCE_SCREEN.md) retains the source
links and missing-evidence flags. The two Q16 scopes have 101 numeric
two-WC candidates and 61 three-WC candidates under the strict WC screen.
Eight require a dedicated check. Missing or annotated values are never
converted to zero. Zeros in the scope columns mean no strict screen hit.
The 1,573 outside these scopes include unclassified formats and one
missing profile. They cannot be treated as 1,573 unsupported formats
or as exceptions. The original 214-row sample is a prioritization aid.
No extrapolation to the full population is justified.

## Effective award periods and regression evidence

[234 tests passed in 86.69 s](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51572884038/job/159395635567)
on `f0782505911ccf515e336d355d85e52267140247` with 297 warnings.
The job verified 170 unique keys directly from the four Git trees.
It also checked the infrastructure Draw and Draw Input suites, FAX Q WC,
review metadata, five further synthetic Q shapes, and a real three-event
W52 career. These suites overlap earlier controls. Do not sum them as
unique tests or attribute all earlier acceptance runs to this head.

An opt-in award period matches the exact category ID and format digest
at an explicitly authored operation. The first supported basis is
`scheduled-main-end.v1`, inclusive on the Run clock. This is a synthetic
contract, never a default for historic tournaments. The match must be
unique and agree with the exact selected award revision. An ambiguous
period, calendar mismatch, gap, missing category or mismatched table
blocks the package. The period and evidence digest participate in review
and source provenance. The existing native result and ranking code still
own awards. Eligibility duration and ranking selection are independent.

Three consecutive events exercised revisions 1, 2 and 1, including a
100 → 111 → 100 champion award, distinct Q losses, qualifier points,
33 matches, cold results and root Replay. The other screened differences
M32/Q24, M48/Q16, M48/Q24, M56/Q28 and M96/Q48 reached individual
synthetic package compilation and decoding only. Together they account
for 32 further profile hits. They have no new full-career proof in this
block. The earlier W52 and W61 histories remain separate acceptance runs.

## Where the gate remains closed

The prestart adapter applies an exact Entry template to the reviewed
Calendar flow. The schedule fingerprint in this adapter is the existing
Calendar edition version. PrestartWeek stays a historical label. The
existing confirmed binding must match the imported notice and exact
Official publication, including the preceding completed week and owner.
Public reads go through the established visibility cut. The ordinary L5
Portfolio still refuses missing prehistory. Its Schedule command currently
runs one week before the earliest announcement and cannot run before W1.
Do not shift the dates, substitute the W1 list, or replay fictitious weeks.
An announcement alone with live Entry or a live first publication is a
different bridge. The direct L5 opening needs a signed initial entry state,
the existing participation and Turn Pro proof for each player, and exact
Replay across creation, Restore and Fork. Calendar tests are separate from
the native L5 career proof.

For ordinary chronological closure, the new package opts into the existing
`terminal_week_then_edition_id.v1` order for all ordinary members. The
canonical entity roster stays sorted by ID. One signed schedule owns
the closing order. Mixed member policies are invalid. Finals retain their
own policy and FAX retains its existing order. Never reorder a Saved root.

**Ranking and expiration proposal for the coordinator.** On this base
`calendar_tour_service.py` rejects the Policy action for sporting
checkpoints v11–v13 before the existing prospective validator can run.
`calendar_tour.effective_policy` already handles effective weeks.
The same module checks ordinary validity against the source calendar
length. A new predeclared ranking schedule must be part of an exact
competition root and all signed weekly transitions. Keep current roots
unchanged. Verify one transition from Best 15 to a different synthetic
Best N with identical archive history, denied retroactive or duplicate
weeks, first publication under the new rule, and fork immediately
before activation. Test expiration separately with a result still valid
at the cutoff and removed in the next publication. Race, mandatory
events, bonuses, actual historic periods and exemptions remain open.
Main-only automatic Entry and full group and Finals rules are separate
from the ordinary Q/Main path. See the [earlier controls](ATP_NATIVE_EVIDENCE_SCREEN.md).

## Integration instructions for #2412

Reference only, pending the coordinator's selected acceptance SHA.
Against #2399 `9abf0938d191407b29f6f61490daf74b55157316`, the sampled
#2412 head `75ef098a96941e108247a7f15f0f619acf18c1b7` changed 179 paths.
Five paths overlap this stream. A read-only text rehearsal matched the
28 combined edits in those five files using four lines of surrounding
context per side. This is a source comparison. No integrated Python
verification is implied.

1. Recompute the three-way path comparison on the chosen head. Use the
   net ATP delta from the common #2399 ancestor once. If #2401 is already
   present, remove matching content before applying the remaining changes.
   Do not stack #2398, #2400, the timing commit or the overnight workflow.
   Do not carry the verification branch history into the engine.
2. Preserve #2412's `ascii_hash` and `ascii_model_hash` helpers in
   `draw_authority.py` and `draw_input_authority.py`. Add only the layer
   extraction if missing, v14 checks and explicit rule. In
   `native_qmain.py` preserve `dumped_hash` and lightweight ranking
   reads and apply the opt-in rule at the original Draw call.
3. In `native_creation.py` add only Portfolio v9 decoding. Keep the
   common validation path. In `native_entry_portfolio.py` retain the
   optimized history lookup, receipt and public projections. Apply the
   new source model, optional order and validation without wholesale
   file replacement. Transfer remaining missing domain, compiler and
   test paths by content comparison. Review documentation separately.
4. On that exact combined SHA run old and new qualification, reviewed
   WC, package digest, archival and recovery controls, then normal Fast
   CI and CodeScene. Include cold comparisons of identical pre-change
   Saved roots. Escalate any hash drift. Keep the 1,986-match campaign
   deferred for the shared performance owner. Its last confirmed
   checkpoint was 1,691 matches with no terminal Replay.
