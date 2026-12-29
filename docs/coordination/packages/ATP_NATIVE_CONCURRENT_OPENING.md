# W52 simultaneous opening · synthetic pilot

This follow-up depends on [#2458 at 64f58bd3](https://github.com/Jasmetk0/squash-tour-beta/pull/2458#issuecomment-8093501084). It addresses simultaneous opening draws at distinct venues. No production ATP input, decision about admission priority or historical approval is included.

## Input and ownership

* A `synthetic_opening_notice.v8` retains the v7 prior publication, original commitment and prior Draw timing. Each archived Main and Qualification slot must supply `player_ids` exactly matching its count, in ascending identity order. The order binds the existing commitment decisions. No repeated player within one edition. A player may appear on more than one list. Existing commitment, travel and global match rules still decide whether the resulting fields can play.
* The supplied IDs describe applications. The ordinary engine still checks dated professional status, approved timing, application origin, final commitment, publication, admission and seeding. An unavailable or foreign identity stops creation. No fallback to the first eligible identity. The separate prior publication can rank non-applicants and needs its own dated evidence.
* Slots are part of the reviewed package. Changing a player changes the package fingerprint. A new review is required. The v1–v7 inputs keep their original count-based selection and omit the extra field. They cannot silently consume explicit rosters.
* The shared lifecycle and player generator are unchanged. The test samples mature generated identities for its fixture only. Age does not grant sporting eligibility. This is a private synthetic input mechanism, with no arbitrary roster upload in Admin.

## Executable scope

Run with `PYTHONPATH=.:src python -m pytest -vv -s tests/api/test_gen2_ordinary_template_concurrent_opening.py`. Use a disposable working directory for career data. The slow case exercises three W52 events in a 512-player synthetic world, each with 28 direct entrants and 32 qualification players. Four eight-player sections feed the Main draw. Eight seeds in each phase. A single prior publication ranks 180 participants, with lists chosen independently of ranking. All fields are disjoint by construction. One control deliberately puts a player into overlapping commitments at two sites and must fail before play. Another supplies 33 Q applications for one 32-player field. A top-ranked applicant is also confirmed at another venue. Retaining both commitments fails. Withdrawing that single extra application before the Draw preserves all three full fields. This is a pre-Draw decision, separate from a Lucky Loser replacement after qualification.

The expected eight shared slots contain 48, 24 and 12 Q matches in W1, then 48, 24, 12, 6 and 3 Main matches in W2. W3 publishes all three together. The test checks the original Draw, actual slot counts, points, counted results, Save, restart, Restore, Fork and root audits. See the PR for measured results and exact commits.

## Mixed draws and replacements after qualification

Master §§15.8–15.10 preserve each physical slot after Draw Freeze. A player with a first-round BYE has not played a match. A replacement for that player takes the same position, without the former seed status. An existing BYE is never itself a vacancy. The regular Draw still owns its slots, feeder nodes and BYE indexes. The original Draw must be recoverable from the signed repair.

The additional cases use the same synthetic opening and Saved seat command. Two applications are withdrawn from the featured Main after its entire qualification has finished. The first is seed one and the second is the Q1 winner. The first two candidates in the LL order decline or are unavailable, so candidates three and four fill LL1 and LL2. These are explicit synthetic responses. Neither AI preferences nor historical availability are inferred. All cases retain the other tournament's original field. Each field uses independent identities.

| Case | Featured Main / Q | Main seeds | Adjacent Main / Q | Total matches expected |
| --- | --- | ---: | --- | ---: |
| short | 28 / 16 | 8 | 32 / 32 | 98 |
| padded | 28 / 32 | 8 | 32 / 32 | 114 |
| large16 | 128 / 128 | 16 | 32 / 32 | 298 |
| large32 | 128 / 128 | 32 | 32 / 32 | 298 |

Run one case with `PYTHONPATH=.:src python -m pytest -vv -s 'tests/api/test_gen2_concurrent_template_seats.py::test_concurrent_saved_replacements[short]'`. The short case saves a repair while the other event has one Q round left. The padded case also tries the same window against the wrong event with the same Q size. Both 28-player cases preserve four physical BYEs. A bye alone earns no higher Main award. The withdrawn qualifier retains the qualification award. The Lucky Losers retain their own qualification points.

For this pilot Q completes in W1, Main starts in W2 and official results publish together in W3. It tests a single frozen replacement window before Main begins, without in-progress Main edits, a second repair on the same Draw, new BYEs, W/O or a fallback after the LL list is exhausted. Separate [live W6 evidence through W8](https://github.com/Jasmetk0/squash-tour-beta/pull/2467#issuecomment-8095812184) belongs to the earlier head.

## Five editions through W18

The separate synthetic career in `tests/api/test_gen2_rolling_w52_publications.py` combines the repaired M28/Q16 and its M32/Q32 neighbour with three live events. Use `PYTHONPATH=.:src python -m pytest -vv -s tests/api/test_gen2_rolling_w52_publications.py`. The real match case is marked smoke. The smaller PR check refuses an incorrect policy in each of the three changed Entry periods.

| Qualification | Main | Field | Main and Q admission publications | Main and Q seed publications |
| --- | --- | --- | --- | --- |
| W6 | W7 | M32/Q32 | Shared W2 | Shared W2 |
| W11 | W12 | M28/Q16 | W7 and W8 | W9 and W10 |
| W16 | W17 | M32/Q32 | W12 and W13 | W14 and W15 |

Entry for each following live field starts during the previous qualification. The phased fields use an explicit opt-in policy. The two W1 fields keep their archived references. Only the opening M28 has two post-Q replacements. This is separate from the managed ten-event profile.

The live limit is Best 15 through W7, Best 1 at W8, Best 2 at W10 and Best 3 at W13. The W7 result activates in W8 and lasts seven publications, so W14 counts it and W15 excludes it. The other results have 52-week validity. These synthetic limits deliberately make exclusions and reinstatement observable within a short career.

The test derives counted results from each player's earned points, validity and completion order. It retains earlier event records, restarts between Q and Main, replays the original root and reads all match logs and five Saved entries. It also checks the four role-specific publication fingerprints against their corresponding Saved weeks. No part of this fixture changes an existing career.

## Three live fields through W11

Run `python -m pytest -vv -s tests/api/test_gen2_live_entry_declines.py` with the repository and `src` on PYTHONPATH. This is separate from the archived W1 opening and the five-edition career. The synthetic population has 256 players. Three M32/Q32 events share W9 qualifying and W10 Main at different sites. All three are open for simultaneous applications. The fixture distributes explicit decisions by generated identity independently of sporting ability or ranking. This distribution exists only in the test. The engine does not split a population into groups.

* An ordinary profile can explicitly supply `main_close_declines` with `schema_version` set to `synthetic_main_close_declines.v1` and a nonempty sorted list of distinct `player_ids`. These are decisions against applying to that edition. They confer no acceptance, ranking, priority or eligibility at any other edition. Missing plans preserve the existing serialized source and decision path.
* Creation verifies the declared selection against the compiled entities and checks the named players against the generated world. The operator's native creation summary shows the count of named decisions per opted-in edition. That number includes players who might never apply. The actual withdrawals can be counted only after the slot. The existing managed W52 recipe has no such plan.
* Only live ordinary fields with concrete availability review and no reservations, nominations or forecast opt in. Main and Q may use different publications. The last Main decision slot for each edition applies the choice to the complete eligible menu. Normal eligibility, frozen fields, locks and confirmed applications remain authoritative. Subsequent Q slots suppress fresh applications for those players. The plan cannot retroactively remove a retained Main application. A player may still be interested in multiple other events. Unresolved collisions remain subject to the existing commitment and match checks.
* The smoke test checks overlap immediately before closing, separate direct and qualifying lists at commitment and their identities after Draw. It reopens after Main close and again after qualification. All three events publish into the same W11 Best 15 ranking. The test verifies individual match IDs, stage awards and Replay from the original root.

The feature supplies explicit synthetic choices for reproducible careers. It provides no default player strategy, late withdrawal command, sanction or ATP policy. No new managed import or editor is exposed.

## Player-selected entries without named lists (synthetic pilot)

Run `python -m pytest -vv -s tests/api/test_gen2_joint_entry.py` with the repository and `src` on PYTHONPATH. This exercises the same three W9 qualification events at different sites. No player IDs are provided. The scenario keeps the existing high interest settings and identical event scores to exercise the tie path.

A live ordinary profile may explicitly opt into `joint_entry` with `schema_version` set to `synthetic_joint_entry.v1` and a shared `group_id`. Creation binds this input to the frozen package and shows each group membership. The profile cannot also supply explicit declines, nominated places, reservation decisions or public forecasting. A group requires two or more distinct sites, the same opening, cutoffs and decision cadence and coincident first Q and first Main positions. Unrelated tournaments in the same week remain independent.

At the last Main decision, every player considers their own eligible, interesting options from the frozen slot. The highest existing Entry score wins. On a score tie, this experimental version prefers the lower of the **already sampled** interest rolls, without generating a second draw. If those values also tie, all tied options stay visible to the normal commitment process. Neither record order nor a venue identifier breaks ties. The resolver still owns locks, confirmed commitments and frozen fields. In Q, an active Main application prevents this comparison from switching venues. The usual player interest and eligibility rules still apply. New Q applicants can choose independently.

The Saved receipt aggregates player decisions per group under `joint_entry_review`. Reasons are `none`, `single`, `score`, `sample`, `protected` and `unresolved`. Counts describe player choices before field allocation. The raw samples are excluded from the summary. Choice evidence binds the compared options. The ordinary application and ranking authorities still determine actual acceptance.

This is an experimental participation strategy under Master §§13.6 and 15.1. It is absent from the managed catalogue and existing recipes. It makes no promise of filling every field. Different deadlines, sequential rounds at a common venue, promotions, late withdrawals, travel certificates and sanctions are outside this strategy. It is not a historical ATP assignment or an approved preference calibration.

## Initial Qualification BYEs on a live field

Run `python -m pytest -vv -s tests/api/test_gen2_initial_qualification_byes.py` with the repository and `src` on PYTHONPATH. This includes a strict control in the same Run, a second cold restart between Q and Main, awards and full root Replay.

Use `qualification_fill_policy: "initial-byes.v1"` on the synthetic native edition profile. The profile is part of the reviewed source. The option is independent of joint choices and explicit declines. It requires a live direct-entry field with concrete availability, a `template-count.v2` seed rule and equal binary Q sections with at least four places each. It excludes archived openings, forecasts, reserved places and nominations. Without this option a short field still returns `insufficient_applications`. Existing Saved recipes omit the new fields.

The nominal Q capacity, section count, seed layers, round schedule, phase references and ranking authorities stay fixed. Only confirmed attendance can be short. Main direct places must be full. This first version supports more than half of Q capacity through the full field, keeping at least one real first-round match and at least two players in each section. With too few players the edition stays undrawn. No applicants are taken from another venue.

Draw Input binds the rule, the actual ordered list and the initial BYE count, including zero on a full opted-in field. The existing §15.6 algorithm distributes complete BYE layers across all sections and the remainder using the existing draw seed. The exact draw is reconstructed from frozen inputs. The phase path verifies admission and seeding against the signed field and dated publications. The single-reference path checks the signed field directly. A BYE produces no match or win. This is separate from BYEs after a withdrawal, uneven nominal section capacities, automatic qualification and historical eligibility.

## Historical boundary

The [private ATP 2000 review](https://github.com/Jasmetk0/squash-tour-beta/pull/2422#issuecomment-8090902494) identifies 23 full Q fields among 36 M32/Q32 candidates. This test assumes invented dates, awards and disjoint entry lists. It establishes no calendar correspondence or historical edition credit. Remaining work includes the initial rankings, entry quotas, wild cards, actual dates, unresolved Q occupancy, historical rights and individual exceptions. Irregular sections are still separate. This does not reinterpret pre-Run applications as a tournament played across a season boundary.
