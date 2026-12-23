# ATP · isolated native W52 integration log

23–24 December 2026 CET. [Coordination thread](https://github.com/Jasmetk0/squash-tour-beta/pull/2401#issuecomment-8011519785).
Internal synthetic verification only. No production package, ATP approval,
distribution, integration into buuk or merge recommendation.

## Integration boundary

* Branch `verification/atp-native-w52-20261223` starts at the coordinator's
  temporary #2399 candidate `9abf0938d191407b29f6f61490daf74b55157316`.
  Preserve #2401 `f51d6d4a2163f4ee0d4a398314da279ce6079f9c` intact.
* [91fad190](https://github.com/Jasmetk0/squash-tour-beta/commit/91fad190f5ccebdb7de049bbd965a81a9ec47638)
  transfers twelve exact new blobs and two draw_authority.py hunks,
  reconciling both sides against buuk fa4cd02d. Verified the resulting 13
  files and preserved the native v13 Q WC guards and assignments. Do not
  add #2398, #2400, the old joint branch or #2401 again on this tree.
* [bc41f094](https://github.com/Jasmetk0/squash-tour-beta/commit/bc41f094de5649620a1b76f6220dbc19cbc8f23b)
  introduces a **branch-only** verification workflow. Omit that workflow
  from any eventual integration. No general CI thresholds have changed.
* [f7811826](https://github.com/Jasmetk0/squash-tour-beta/commit/f78118265dee60cf854bd81999bfadcbadc96875)
  compiles an external exact template selection to an ordinary Category
  v5 edition inside the native portfolio. The existing CLI, Admin,
  tournament and ranking authorities handle the career. Input provenance
  is part of the Category fingerprint. Compare against an independently
  provided selection before native preview. Generic CLI ingestion alone
  does not certify owner approval or perform this independent comparison.
* When the coordinator chooses a final base, compare trees again. If it
  already includes the template foundation, carry only the subsequent
  adapter, tests and relevant notes. Otherwise reconcile the foundation
  once against that base. Do not promote the temporary engine candidate.

## Execution evidence

The local executor failed during provisioning. Use GitHub Actions on
specific commits. A queued workflow, prepared test or domain projection
does not establish native play. Earlier 158 and Fast CI results belong
to #2401 only. No CodeScene verdict for this isolated branch yet.

* [51453136374](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51453136374)
  on bc41f094 covers the foundation and existing native sporting / Q WC tests.
* [51453508837](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51453508837)
  on f7811826 covers the foundation, compiler and first W52 scenario.
* At 23:38 CET both were queued. Read the job conclusions and logs for
  these immutable SHAs before retrying. Do not trigger another broad Fast CI.

## Acceptance and next work

The first target is a 48-player generated population, W2 announcement,
W4–5 Main, W6 Q, W8 draw, W9 Q, W10 Main, W11 publication. Check 12
players, 11 distinct matches with rallies, two Main BYEs, points for
each player, restart between Q and Main, Fork, two Restore targets,
replay of both lineages from root and SQLite integrity. A two-season
clock alone never counts as two played seasons.

After success, exercise reviewed Main and Q WC through existing
native v6/v7 with explicit counts, nomination and reserve evidence.
Keep rejecting unsupported Q seed rules, including in the WC path.
Exercise consecutive editions, padded Q, previous-season Entry and
ranking carry-over in the real portfolio. Preserve every unsupported
component refusal until the exact native authority covers it.

See the [annual evidence and seed screen](ATP_NATIVE_EVIDENCE_SCREEN.md).
Prioritize versioned Q seeding with the coordinator. Keep release rights,
sporting approval, structural screening and actual acceptance distinct.

## Foundation verified and first W52 result

* Run 51453136374 on bc41f094 passed 158/158 domain tests in 1.17 s
  and 5/5 native regressions in 151.37 s. The latter include real native
  sporting recovery and the two existing Q WC play cases with and without
  Main WC. This verifies the transferred foundation, not the new compiler.
* Run 51453508837 on f7811826 passed 158/158 in 0.84 s, then 14/15
  compiler and career checks in 17.25 s. It reached W11 publication after
  11 distinct matches with positive rally counts and a Q/Main restart.
  Main awards were 70 × 4, 90, 100 instead of the test's assumed
  70 × 2, 80 × 2, 90, 100. Recovery checks were not reached.
* Master §15.4 and application/canonical_tournament_points.py require an
  actual advancement beyond a BYE to unlock a higher award. The corrected
  test checks every player's points against actual Main match winners at
  each slot rather than awarding both semifinal losers a fixed amount.
  No score, seed or ranking engine changes. Added per-revision consistency
  across editions, a prior-season compilation case, a comparison against
  the frozen Saved Category and cold inspection of detailed match logs
  on both lineages. Await the exact rerun for those claims.

## W52 recovery and fork probe

[51457730349](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51457730349)
on 819c4d42 passed 158 domain and 24/25 package checks. The W52 test
confirmed two first-match losses after BYE, Main/Q awards, the points
in the published ranking, two restores after a fork, both anchor-free
audits and all original-lineage match detail checks. The additional
inspection process incorrectly opened the fork pointer as a new sporting
owner, hitting the intended "Revision belongs to another sporting Branch"
guard in runtime_l5.py. Use the original owner and explicit fork pointer
and assert both identities. No change to the runtime or its checks.

## First end-to-end pass · 24 December

[1590f171](https://github.com/Jasmetk0/squash-tour-beta/commit/1590f1711ad0d402a3c20c2a481dc7bc44e72f6e)
passed [51459575649](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51459575649/job/159021195681).
158/158 domain tests in 1.16 s and 25/25 package and career tests in
49.29 s. W52 ran from a selected template via native preview and
confirmation to W11 publication. Source input removed after creation.
12 distinct participants, 11 completed matches, 521 rallies. Both
Main BYE holders lost their first match. Verified the official ranking
against each player's Q + Main award, cold restart between draws, a
fork and restores to the draw and published targets, anchor-free replay
of both lineages, 22 cold match-detail checks (the same 11 matches on
both lineages) with timeline and stamina logs, Saved provenance and
SQLite integrity. The v5 adapter and these tests are synthetic only.

Next batch adds nominal Main v6 and Q v7 reviews via the native WC
authorities, explicit availability, and exact count guards. A W52
Main 28, Q16 case uses four classic Q seeds and two Q WC. A separate
test plays two editions spanning a W52 boundary, a padded second
qualification, previous-season Entry and a revised award table.
Neither test changes native seeding or permits historical data release.
Read their actual outcomes separately.

## Reviewed WC pass and boundary refusal

[51460695496](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51460695496/job/159025004107)
on 727800c9 passed 158 domain tests and 37/38 adapter and career tests.
The original W52 scenario repeated with the same 521 rallies. The new
Main 28 / Q16 synthetic case completed 39 matches for 40 players with
three Main WC, two Q WC, two reserve releases, Q seed count four,
restart, points and anchor-free replay. No ATP-specific seeding inferred.
The two-edition case reached a 409 season_transition_required because
the test requested a normal transition at the season boundary. Respect
the existing season-transition command. The isolated workflow temporarily
targets just that test for the correction. Restore its full isolated
selection from 727800c9 for any subsequent adapter changes.

## S2W1 reached

[51461857366](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51461857366)
on e9b0bd41 confirmed the native season transition, two completed
editions and 20 unique matches. The assertion aggregating every past
award into the current ranking failed for one player with 70 points.
Master requires the current ranking to exclude retired players while
retaining historical results. The follow-up checks first publication,
unchanged evidence, the exact lifecycle status and points, and the full
eligible ranking. Do not waive missing active players.

## Verified rollover · 00:27 CET

[51462486440](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51462486440/job/159031052799)
on 5f620fa3 passed the isolated W52 rollover in 149.14 s. The first
ranking matched every participant. The second tournament was announced
in W48, accepted Main entries in W50–51 and Q in W52 before the real
season transition. Cold restart at S2W2, padded Q with one BYE per
section, new champion value 111, 20 distinct played matches across
the two editions. One earner actually retired. The prior 70 points
remained in the unchanged edition record and were correctly absent
from the current ranking. Verified S2W5 publication after another restart
and anchor-free replay. Two synthetic tournaments are not two completed
ATP seasons. Do not sum match counts across repeated CI attempts.

The next push restores the complete isolated suite (158 + 38) after the
two diagnostic runs. Read its GitHub Actions conclusion before claiming
a joint result. For continuation, prioritize an explicit ranking reference
in the preceding season and proof that a later publication cannot silently
change the Entry ranking. Then exercise the largest reusable geometry
groups with explicit, synthetic seed rules. Hold changes to common Draw
Input schema pending coordination in #2401. Check for newer directions.
No general Fast CI or CodeScene approval inferred from branch actions.

## Joint baseline · 00:32 CET

[38bf3982](https://github.com/Jasmetk0/squash-tour-beta/commit/38bf39822a65b7ac2ae3cca8ebb54048a128523b)
passed [51463553158](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51463553158/job/159034727058).
158/158 domain tests in 1.07 s and 38/38 package and career tests in
203.58 s. All three native scenarios above passed together. This covers
the default publication rule for the second edition (S1W51).

Next probe uses an explicit synthetic override of 45 weeks before S2W3.
The selected S1W10 publication has no awarded points yet. The S1W11
publication already includes the first event. Check archived Entry
decisions, authenticated Draw, feeder plan, both ranking fingerprints
and an attempted substitution after restart. The 45-week offset tests
archive access only and makes no ATP policy claim.

## Publication cross-check and scope of deterministic assertions

[2b60dbfe](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51464464035)
passed 158/158 and 37/38 in 0.82 s and 192.24 s. The cold checker
validated three W5 publications and rejected later snapshots (source,
restored fork and Main 28 WC case). The S1W10 selection reached S2W5
but the previous fixture's assertion of one retired earner failed.
The explicit S1W10 package is a different Run under native_creation._identities.
It had zero retired earners. Retain the unchanged default package and
its exact 70-point retirement case as well as a separate S1W10 scenario.
Both must match every eligible player's points before and after restart.

Additional targeted work covers full binary M32/Q16 and M128/Q128
synthetic fields with Main and Q WC. Their test-only counts use the
classic native seed policy, never a substitution for historical approval.
Use the existing L5 authenticated batch reader (64 IDs maximum).
The focused branch workflow targets rollover and full fields. Restore
the full branch-only workflow from 38bf3982 for final joint verification.

## Full fields and both ranking references · 00:48 CET

[79049be2](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51465311920/job/159040648759)
passed 4/4 targeted careers in 529.35 s. On real native W52 with both
Main and Q WC, reserve releases and restarts, M32/Q16 produced 43 matches
and 2,516 rallies. M128/Q128 produced 239 matches and 12,129 rallies.
The latter used a generated population of 480, 240 unique participants,
16 qualification sections, 32 Q seeds, 32 Main seeds and eight WC per field.
All slot sizes, unique match IDs, point distributions, individual official
ranking totals, cold timeline, stamina and rally logs, and replay checked.
M32 uses the synthetic classic quota (four Q seeds). Never apply it to
an eight-seed source proposal.

Both two-edition cases completed 20 matches apiece to S2W5 and replayed.
S1W51 default confirmed exactly one retired earner with 70 retained points.
S1W10 explicit confirmed zero retired earners. Six cold Draw checks read
the real publication, authenticated Entry decisions and original feeder plan,
and rejected substitution with the next actual ranking. For S1W10, S1W11
also changed the points. No archive shortcuts or injected match results.

A separate metadata bridge now targets the existing #2397 planner staged
at 147432ed, one commit beyond that PR's untouched be2fce5a. The proposed
ranking artifact is an explicit input to the metadata, not an instruction
to apply that policy to a Run. The temporary branch job checks only the
bridge and its direct interoperation with that exact planner. No external
collection, historical profiles or career artifacts are included.

## Planner interoperation · 00:49 CET

[7390d183](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51467040328/job/159046484853)
passed 8/8 bridge tests in 2.75 s and the separate Node plan/compare
probe against the staged planner at 147432ed. Compiled 54 **synthetic**
bindings over 27 W52 years, in two review groups of 28 and 26 with one
separate exception. A one-edition schedule change invalidated the affected
group and exception references. The other group remained current. This
is a metadata compatibility check. It grants no permissions and provides
no evidence of 27 years of simulated play. See
`tests/support/ordinary_template_review_probe.py` for direct reproduction.

Next targeted matrix uses the same native test harness for the eight
remaining full-Q knockout geometries beside M28/Q16 from the modern pilot.
The M128/Q192 capacity probe adds a two-week Main on top of a Q week.
M32/Q16 and M128/Q128 are included again because the assertions now
check points for **each** player by played round, including BYE unlocks
and both WC paths. The isolated workflow targets this file only.
