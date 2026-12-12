# FAX test copy, opening World Tour pair

This internal acceptance path is confined to the reviewed 2000/2001 plan and
the copied World. The default FAX preparation still stops at its existing gate.
The first blocker there was a legacy opening population and a W1 ranking at
YW37. Neither can prove earlier professional status or an Official publication
at YW31. Generic native Calendar adoption also excludes the default FAX clock.

## Shared preparation

Run `python -m pytest -s tests/api/test_fax_native_opening.py` from the
repository with its Python dependencies installed. The test creates a private
World copy and private graded Category registry, calls the real HTTP API,
reopens SQLite after slot 1 and starts a fresh process for Saved W2. No fixture writes players, submissions, Draws, winners or standings to SQL.

1. Preview and materialize the reference with the exact plan from
   `tests/support/fax_reference_opening_v1.json` and `opening_mode=native_v87.v1`.
   Use the returned clean Saved revision. Each subsequent stage is a separate
   POST under `/admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/`
   with `expected_revision_id` and `explicit_confirmation=true`.
2. Run `history`. The two YW29 announcements and their versioned timing
   reference the same Official publication. The owner-approved test policy
   uses no previous standings or results. Only professionals through YW30
   enter the YW31 zero-point Best 15 list. Its source records the roster,
   decision fingerprints, policy and stable tokens. Other players remain NR.
3. Preview, commit and Save the existing [automatic validation](PRESTART_ENTRY.md)
   separately for YW30 and YW32, slot 1. Both Main windows span YW30–31.
   Opening AI decides at the start of each window. No YW31 ranking is available
   to YW30 AI, including during replay.
4. Run `draw` for the two YW36 Draws, then `health` for fresh W1 health.
   The Field and Draw builders use the Saved submissions. An accepted Main
   applicant may fall into Q without applying again. A definitive WC has its
   own YW32 proof.

## Continue on the ordinary Tour

5. POST `native` on the clean health revision. This stages the initial 1,000
   sporting records, W1 Official and zero Race. The root reproduces the two
   Draws from the actual validation and submission records. Save it with
   `POST /admin/runs/{run_id}/branches/{branch_id}/calendar-tour/save` using
   the draft version and Tour fingerprint. No exhibition is played.
6. Read `fax-opening/adoptions?expected_revision_id=...` under Packages. Use
   each returned plan as command data for the usual `calendar-tour/preview`
   and `calendar-tour/execute` with `adopt-saved-draw`. Save after each
   adoption and refresh the plan against that head before taking the next
   Draw. Both Draws must be present before the first slot.
7. Use `next-slot` for the eight joint slots. The test saves after 16 matches,
   reopens the same Branch, plays the other 70 and saves. The slot match
   counts are 16, 12, 4, 24, 16, 8, 4 and 2. Confirm each result independently
   with `confirm-result` and Save. The historical notice is authenticated
   through the Draw. There is no artificial W1 announcement.
8. Preview and execute `transition`, then explicitly Save. The W1 eligibility
   check accepts the original v87 opening identities only with the exact
   verified initial publication. The normal transition advances health,
   lifecycle and sporting state and publishes one Q/Main result per player.
   Inspect the Saved head and read
   `/viewer/runs/{run_id}/calendar-tour?week_ordinal=0` and ordinal 1.
   W1 shows the two completed events and zero points. W2 includes the
   transition and 88 counted contributions. Winner IDs belong to this Run.
9. On that same W2 head request native Full Simulation to W3. The task
   awaits review at `saved_draw_required:FAX-ACCEPT-WT-003`. GET
   `packages/calendar/calendar-2000-2001/editions/FAX-ACCEPT-WT-003/entry-timing`
   reports `entry_timing_missing`. POST to its `preview` with the W2 position
   as `timing.main_open` returns 409. Entry must end before play. The first
   missing input is a separately approved earlier timetable for 003. Its
   actual notice, exact ranking and eligible Entry records must then support
   a Saved Draw. No dates for 003–006 are inferred from the opening pair.

## Earlier package-only Saves

On the historical #2095 path the ordinary Tour has no checkpoint or cursor
after restart. Existing Saves retain the independent verification command
`python -m pytest -s tests/api/test_fax_opening_competition.py`. A completed
package cannot start another ledger. Use steps 1–4 above to reproduce the
original input, then use the following legacy operation only for that test.

5. Run `play`. Both simultaneous W1 Editions (YW37) share the same calendar
   slots. Q uses slots 1–2 and 1–3 respectively, then Main uses 4–8.
   The native feeder plans and match engine resolve 12 + 23 and 20 + 31
   competitive matches. Full rally logs, zero opening Finals Race, W1 baseline
   and W2 Official (YW38) are stored in the copied Branch's Saved results Package.
   GET `publication?expected_revision_id=...` on that clean head verifies
   replay from the parent, including actual log contents and both point components.
   Reading does not write or progress a second time.

## Limits and test choices

- InitialTurnProEvidence v3 describes membership at W1. Dated v87 decisions
  use weekly trials from age 15 through YW36. As a calibration simplification,
  one self-perception from the generated profile supplies fixed readiness
  without home opportunities or detailed earlier development. Every action
  must have its own applicable professional evidence.
- Test-only simultaneous choices use higher Entry AI score then event ID.
  WC nominations follow the best remaining applicants below the Q cut.
  The graded Q numbers come from `tests/api/fax_reference_points.py`.
  BYEs without competitive wins use first-round values within that draw.
- This acceptance covers the opening pair through W2 on the copied calendar. The initial FAX ranking policy for release remains
  OPEN. Other Editions receive no dates from this plan.

## Saved follow-up review for 003 and 004

[Work's follow-up](https://github.com/Jasmetk0/squash-tour-beta/pull/2098#issuecomment-7649957860)
concerns the same W61 test copy. After step 8, read
`GET /admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/prestart-review?expected_revision_id={saved_head}`.
It requires a clean, matching head and reads the opening lifecycle even after
transition. No preview, Save or insertion of earlier decisions occurs.

The [approved v1 plan](../tests/support/fax_reference_opening_v1.json)
covers only 001/002. On the [Saved W2 from #2098](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/48960695535)
the two following Editions lack timing, public notice, applications and WC
nominations. Without timing the required publication is unresolved. After timing
is specified, a missing exact publication is a distinct error. A matching
publication must come from the historical records and agree with the frozen
binding. A schedule or an embedded ranking alone cannot supply history.
The review checks individual dated decisions and source capacity. It does
not approve a plan, certify a ranking calculation, validate submissions
automatically, allocate places or authorize play. Those steps still require
their respective Saved authorities. The synthetic two-player tests exercise
the evidence checks only.

### Approved by Radim on 12 December 2026 for a fresh test copy only

Apply the example lead times in [Master §15.1](../SQUASH_ENGINE_MASTER_VISION.md#151-entry-systém)
and the [§13.9](../SQUASH_ENGINE_MASTER_VISION.md#139-veřejná-znalost-turnaje-a-announcement) notice interval.
Use separate publications per [§18.1](../SQUASH_ENGINE_MASTER_VISION.md#181-msa-official-ranking).
All YW values below refer to 2000.

| Edition | Notice | Main | Official (through) | Q and definitive WC | Draw | Play | Result publication |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 003 Gold | YW30 | YW31–32 | YW32 (YW31) | YW33 | W1 / YW37 | W2 / YW38 | W3 |
| 004 Platinum | YW31 | YW32–33 | YW33 (YW32) | YW34 | W2 / YW38 | W3 / YW39 | W4 |

On this opt-in path only, continue the test Best 15 from YW31 without invented
results. Recompute the eligible roster through each cutoff using dated v87,
retain NR for everyone else, apply the stored tie-break rules including prior
order and tokens, and save both distinct publications and their sources.
Keep Race at zero before play. At Main opening AI may see only publications
already effective. Record both announcements, decisions and their sources in
chronological order before W1. Use the existing test Entry selection and
nominate the next two eligible applicants
below each Q cut, with separate WC proof. No names or points are preselected.
A Main applicant may fall into Q without applying again. For a full field,
003 needs 18 direct and 16 Q players plus two WCs, 004 needs 26 direct and
24 Q players plus two WCs. Four qualifiers feed each Main.

Prepare both histories together so the W2 Draw for 004 is possible. Keep
each Draw at its own week. The [#2084 Finals plan](https://github.com/Jasmetk0/squash-tour-beta/pull/2084)
uses the actual winners. Compare Q + Main with [#2090](https://github.com/Jasmetk0/squash-tour-beta/pull/2090)
only after results exist. W61 adoption and [#2091](https://github.com/Jasmetk0/squash-tour-beta/pull/2091)
remain separate. No decision for 005/006 is implied.


### HTTP procedure for the four-Edition copy

Use the original v1 materialization and call `history-four` instead of
`history` at step 2. This explicitly selects `fax_test_following.v1` in
the new history Package. The original two-Edition command, plan and earlier
Saved histories retain their own replay inputs. Never run both commands.
Validate and Save slot 1 in YW30, 31, 32, 33 and 34 in order. YW32 includes
001/002 Q and 004 Main in the same frozen slot. Main decisions cannot use
their own later publication. The stored previous publication and tokens
determine each new zero-point order. W1 carries forward YW33 in this copy.

Run `draw` and `health` as before. Only the fields, WC decisions and draw seeds
for 003/004 are frozen alongside the opening Draws. Check `prestart-review`
before `native`. The two rows should have `covered_by_following_plan` true,
no evidence issues and distinct publication fingerprints. After saving the
native root, request `adoptions` as in step 6 before each adoption. Generate
and adopt 001/002/003 in W1, then 004 in W2, each from its own Saved source.
The canonical builder derives the bracket from the frozen field in the
scheduled week and the ordinary Tour Save persists the adopted authority.
A replay returns to that original source week.

Use the native slots, result confirmation and explicit transition Save in
each week through W4. The next missing histories are 005/006. Run
`python -m pytest -s tests/api/test_fax_native_following.py` for the
independent four-Edition HTTP/SQLite and cold restart check. It compares
the complete participant sets and the canonical `ranking_points_awarded`
used by #2090 against Q/Main results and Official. The completed-season
summary itself requires a completed season.

The W2 Draw source also contains the logs of both played W1 Editions.
Repeated source reads may reuse the small serialized feeder plan within
the existing bounded origin map. Each check still requires the reachable
owner, the complete physical row signature (including the actual payload
and change summary bytes), season, Edition and equality with the live
binding and Draw. An absent projection or changed source goes through the
full Saved reader. Run `tests/infrastructure/test_fax_saved_draw_origin.py`
for warm reads and altered inputs.

### Known birthday at Entry

The first integrated W3 trial on #2103 reached the first Main slot with
a retired entrant. Master §§12.1–12.2 make the player's birthday effective
before the first slot of that week. In a new four-Edition copy,
`fax_test_following.v2` checks the announced play date against the birth
identity and current automatic retirement policy before committing a Main
or Q application. This also excludes an unavailable candidate from the WC
pool. The test selection keeps its original RNG order, ranking and Entry
score. No future lifecycle, result or ranking is consulted.

A saved v1 history replays its original inputs. If an entrant retires after
play, preserve the original result, award and earlier publications. Check
the new Official against the active roster at that transition. The two
opening Editions alone continue to use their original history format.
