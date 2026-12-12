# FAX 2000/01 test Calendar with World Tour Finals

This optional variant exercises Master §26.1 on a disposable copy. The test
values below leave the Official FAX decisions open. The original 80 ordinary
Editions remain available when the request omits `finals_plan`.

## Prepare and inspect the copy

1. Follow the [graded copy procedure](PRE_ALPHA_FAX_REFERENCE_PREPARATION.md).
   Add the contents of [the Finals fixture](../tests/support/fax_reference_finals_v1.json)
   as `finals_plan` to the Preview request. For the planned opening, include the
   [separate W1 plan](../tests/support/fax_reference_opening_v1.json) as well.
2. Review the returned Calendar fingerprint and request. Materialize with the
   canonical hash of the whole Preview. Changing the Race inputs or removing
   Finals invalidates the review before the server creates a Run.
3. Reopen the Saved revision. The Calendar Package provenance and the W61
   event override both carry `fax_reference_finals`. Check the input profile
   for `FAX_FINALS_PLANNED` and the independent execution blockers below.
   A changed field, missing provenance or mismatched awards must fail the
   plan check with `FAX_FINALS_PLAN_INVALID`.

| Fixture choice | What to check |
| --- | --- |
| 2000/2001, 61 weeks | Retain 001–079. Replace 080 with `FAX-ACCEPT-WT-FINALS` at W61, calendar year 2001 week 36. |
| Knockout, eight entrants | All eight follow the frozen Race order. The first two receive bracket seeds under §15.2. Four quarterfinals, two semifinals and a final. No Q, wild cards or byes. |
| Announcement at S1 W60 | The optional fixture pins `native_announcement_week` before the Calendar is hashed. It is a plan. The native public transition must independently announce the Edition. Generate a new Preview and copy for this variant if using an earlier Calendar without the date. |
| Best 15, Gold and Platinum, W60 cutoff | W59 results published in W60 can count. Edition 079 in W60 would first publish in W61. The Official publication fixes the boundary. Race supplies the order. |
| Direct places for winners of 003 and 004 | A repeated winner consumes one place. A withdrawal releases that place to the next available Race candidate. |
| Explicit Main awards | Champion 1800, finalist 1100, semifinal 650, quarterfinal 350. The next publication week is season 2 W1, calendar year 2001 week 37. |

The fixture supports 4, 8, 16 or 32 entrants with the corresponding explicit
award keys. The V1 Calendar and cutoff dates are specific to this experiment.
Changing the inputs requires a new Preview. Do not copy the numeric settings
into the Official World.

## Inspect a published Race on a Saved native copy

The native start for 001 and 002 is a dependency of this check, tracked in
#2098. The Calendar alone has no native publication. On a combined copy
with the reviewed Finals plan, request the Saved head and publication week.

```bash
curl -fsSG "$BRANCH_URL/finals-race/0/fax-standings" \
  --data-urlencode "expected_revision_id=$SAVED_HEAD" --data-urlencode "week=2"
```

`BRANCH_URL` ends in `/admin/runs/{run_id}/branches/{branch_id}`. The
read uses a single SQLite transaction and the authenticated Saved Tour.
A changed head, unpublished week or incomplete evidence fails the request.
The response gives the publication and Race fingerprints, Best 15, every
row and each counted source award. It exposes no tie-break tokens.
It creates no frozen Race authority, entries, replacement decisions or Draw.

W1 uses the empty opening Race. For W2 through W60, the Tour transition
identifies the Official publication and professional roster. The projection
uses full confirmed awards from eligible Editions through the preceding
week, including results outside Official Best N. Each award already includes
any Qualification points. The end of W60 is too late for the W60 cutoff.
Historical reads must still produce the same table after a later Save.

## Evidence and limits

The HTTP test uses a real server, SQLite and a fresh server on the same
database. It compares all 80 planned IDs and ending weeks from the Saved
projection with the [season-one manifest](../tests/support/fax_reference_finals_editions_v1.json).
It also checks an unchanged database after premature Race and participant
commands. The manifest has the input shape for `--expected-editions` in
#2053. A signed season is still required to audit actual play. The file
covers a single season and cannot establish the 25-season gate.

The separate Race test uses **synthetic** result, award and publication
inputs. It checks Best 15, the W60 boundary, reversed Official order,
duplicate wins and invalid source evidence. A separate SQLite database
exercises the Finals selection, withdrawal, declining and accepting a place,
Entry Field, Draw and topology. It checks replay and the seven bracket nodes.
No test results or future ranking are installed in the HTTP copy.

## Both restored Draws in Tournament Lab

The [component tests](../tests/application/test_pre_alpha_fax_finals_race.py)
pass the exact restored v10 and v11 Draw authorities to the existing
[Tournament Lab MatchEngine consumer](../tests/support/fax_finals_lab.py).
Using the consumer directly preserves the saved slots and seeds. A new Lab
draw would have tested a different bracket. Player attributes are test inputs.
Three cases exercise the same frozen Race.

| Input | Withdrawal and offer history | Seeds | Last entrant by Race rank |
| --- | --- | --- | --- |
| v10 | Original field including the winner of both direct events | P01, P02 | P12 |
| v11 | P12 withdraws, P08 declines, P09 accepts | P01, P02 | P09 |
| v11, successive replacements | P01 withdraws, P08 accepts, then P08 withdraws and P09 accepts | P02, P03 | P12 |

The service must reject an obsolete offer after a decline. Retrying an
accepted command leaves the captured component unchanged. The verifier
replays every offer and decision from the original frozen Race. Detached
checks cover a missing first vacancy, an incorrect first candidate, a
missing decline and a different direct winner.

For each Draw the test checks seven distinct played match fingerprints,
positive rally counts, all feeders, final placements and eight awards totalling
5,600. The test serializes the simulation component to JSON and uses
`restore_saved_simulation_slots` in a separate SQLite file with an empty
Run and Branch. After closing the connections, the component must match
the original exactly. The Lab then repeats play from the restored Draw.
Lab results and awards must be identical and never enter the database.
This exercises component restore independently of a full Run Save.

The Run-calendar ranking calculator then gets a separate synthetic prior
history for all 12 players. Each has 15 results worth 10 through 24 points.
At S2 W1 each actual entrant must retain all but the 10-point result and add
one Finals award. The other four players retain their entire profiles.
S2 W2 must have the same rows. The calculator must reject early inclusion
at S1 W61 and duplicate inputs, and preserve the result under reversed input
order. These are ranking candidates. Native publication, Saved results and
restart on a real W61 Run still require the two commands below.

## Next integration boundary

- `FAX_PRESTART_EVIDENCE_REQUIRED` remains on copies with the W1 plan.
  Coordinate actual history, professional status and validation with #2083.
  The two direct source Editions also need early preparation. The approved
  opening dates cover only 001 and 002.
- `FAX_FINALS_RACE_REQUIRED` keeps the ordinary copied-FAX ranking and Entry
  helpers away from the Finals field. The real selection needs the W60
  publication, transition, canonical results, awards and direct winners.
- `FAX_FINALS_MAIN_ONLY_UNSUPPORTED` blocks long acceptance even without the
  W1 plan. The generic draw reaches `draw_ready`. The current Saved FAX
  geometry requires qualifier places, `FaxReferencePlayerDraw` admits v3/v12
  Draw inputs and the v1 round schedule requires a Q slot. The separate
  #2089 draft introduces an explicit Main-only v2 schedule for Finals
  inputs v10/v11. It still needs the Saved source and announcement work.

## Run exact W61 verification after shared adoption

The shared implementation owner supplies a signed SQLite checkpoint **before
the first match** in S1 W61. It must already contain the adopted Main-only
Finals Draw, with the original Saved source still reachable. Use a separate
checkpoint for each field. In the replacement case the offer and acceptance
must precede the Draw. The Saved view must include confirmed champions
of 003 and 004 with results made public by W60. The checker uses these
winners and the frozen Race to reconstruct the initial field before
applying replacements. The W60 projection from the Saved Tour must match
the frozen field source, including every counted award fingerprint. The
runner repeats the historical query after reopening S2 W2. W61 must have only the three Finals rounds due.
The next season must allow one more transition after publication.

```bash
python -m tests.support.verify_saved_fax_finals "$ORIGINAL_DB" \
  --run "$RUN" --branch "$BRANCH" --head "$ORIGINAL_HEAD" --version v10
python -m tests.support.verify_saved_fax_finals "$REPLACEMENT_DB" \
  --run "$REPLACEMENT_RUN" --branch "$REPLACEMENT_BRANCH" \
  --head "$REPLACEMENT_HEAD" --version v11
```

The [runner](../tests/support/verify_saved_fax_finals.py) opens the source
read-only and uses SQLite backup to create a disposable copy. It requires the
exact Run, Branch, head, Calendar and Saved Draw. The restore validator checks
the Race and participant history. For v11 it also checks the accepted reserve
and exclusion of withdrawn players. This runner expects the current
`canonical_binding` shape. If shared adoption changes that representation,
review the source check with its owner.

1. Require one published announcement matching the Edition in W60 and the
   explicit v2 Main-only schedule from #2089. Check each of its three slots
   against the actual native schedule. Execute and Save each one. Check seven
   distinct scheduled IDs and rally logs. Trace every winner into the next
   round from the eight saved slots. Compare the derived finishing stages
   against all eight results and the Edition's award table.
2. Repeat the confirmation request. Require the exact same response, eight
   pending contributions and an unchanged S1 W61 ranking. Save and restart.
3. Run the season transition, Save and check S2 W1. Each player must have
   one Finals contribution in the full ledger and the identical counted
   result. Verify totals including any other Editions. This test requires
   all eight Finals results inside Best N. Exclusion fails this check.
4. Reopen SQLite in a fresh API server. Verify the Saved revision, tournament
   fingerprint, entire ranking history and seven exact MatchEngine replays.
   Advance to S2 W2 to detect a repeated publication. Compare the signed
   S1 champion and finalist to the verified matches. Reconcile all signed
   Edition fingerprints, appearances and player award totals with confirmed
   S1 results, including the Qualification share exactly once. Check that
   the closing ranking still refers to W61 after the rollover.
5. Restart again after the S2 W2 Save. Reopen the four distinct revisions
   for the adopted Draw, confirmation, S2 W1 and S2 W2. Verify each hash
   and reconstruct the selection and Draw using the original W60 Race and
   direct winners. A missing or changed source fails acceptance even if
   the champion, point totals and latest ranking all agree.

**Integration risk for Work.** On the reviewed tree,
`calendar_global_slot_service.py` serializes canonical v2 ranking awards
with `ranking_points_awarded`. The season summary reads `main_points`
from each prepared award. #2090 addresses this difference in a separate
branch. The W4 control uses the ordinary award format. Keep the final signed
summary assertions separate from the earlier ranking checks.

Only a successful invocation prints a JSON receipt for its own variant.
The receipt identifies the Race, selection, withdrawals and four revisions
checked for the same field. Derived revision IDs describe the temporary
run. Keep receipts with the
input heads and tested code SHA. A missing bridge or input is an outstanding
test. The profile blocker stays in place until the integration is proven.

The [HTTP control](../tests/api/test_fax_finals_publication_control.py) runs
the same execution and ranking checks on a regular eight-player Edition in a
short four-week calendar. It exercises Save/restart and rejects damaged
inspection copies. The strict W61 runner must reject this control. The
individual World Championship, the 25-season gate and release remain open.

## Focused reproduction

From the repository root with the backend test dependencies installed, run

```bash
GITHUB_EVENT_NAME=fax_reference_preparation python -m pytest -v --maxfail=1 \
  tests/application/test_pre_alpha_fax_reference_finals.py \
  tests/application/test_pre_alpha_fax_finals_race.py \
  tests/application/test_pre_alpha_fax_acceptance_profile.py \
  tests/application/test_pre_alpha_fax_current_entry_decisions.py \
  tests/application/test_pre_alpha_fax_reference_materialization.py \
  tests/api/test_pre_alpha_fax_reference_finals_api.py \
  tests/api/test_fax_finals_publication_control.py
```
