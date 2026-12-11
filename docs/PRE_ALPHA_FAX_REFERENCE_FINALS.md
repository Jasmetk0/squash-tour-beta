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
| Best 15, Gold and Platinum, W60 cutoff | W59 results published in W60 can count. Edition 079 in W60 would first publish in W61. The Official publication fixes the boundary. Race supplies the order. |
| Direct places for winners of 003 and 004 | A repeated winner consumes one place. A withdrawal releases that place to the next available Race candidate. |
| Explicit Main awards | Champion 1800, finalist 1100, semifinal 650, quarterfinal 350. The next publication week is season 2 W1, calendar year 2001 week 37. |

The fixture supports 4, 8, 16 or 32 entrants with the corresponding explicit
award keys. The V1 Calendar and cutoff dates are specific to this experiment.
Changing the inputs requires a new Preview. Do not copy the numeric settings
into the Official World.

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
  Draw inputs and the native round schedule requires a Q slot. Finals uses
  v10/v11 and has no Q. The tests reproduce the geometry and schedule
  refusals separately. Coordinate the shared change with the owner of #2079.

The next execution test needs an authenticated Saved Finals Draw with the
original or replacement field, a Main-only schedule, actual matches, one
ranking result per player and a verified following-week publication.
Do not add dummy qualifiers or substitute an ordinary Draw. The individual
World Championship, actual signed seasons and external release are still open.

## Focused reproduction

From the repository root with the backend test dependencies installed, run

```bash
GITHUB_EVENT_NAME=fax_reference_preparation python -m pytest -v --maxfail=1 \
  tests/application/test_pre_alpha_fax_reference_finals.py \
  tests/application/test_pre_alpha_fax_finals_race.py \
  tests/application/test_pre_alpha_fax_acceptance_profile.py \
  tests/application/test_pre_alpha_fax_current_entry_decisions.py \
  tests/application/test_pre_alpha_fax_reference_materialization.py \
  tests/api/test_pre_alpha_fax_reference_finals_api.py
```
