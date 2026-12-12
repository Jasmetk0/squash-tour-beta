# FAX test copy, opening World Tour pair

This internal acceptance path is confined to the reviewed 2000/2001 plan and
the copied World. The default FAX preparation still stops at its existing gate.
The first blocker there was a legacy opening population and a W1 ranking at
YW37. Neither can prove earlier professional status or an Official publication
at YW31. Generic native Calendar adoption also excludes the default FAX clock.

## Reproduce

Run `python -m pytest -s tests/api/test_fax_opening_competition.py` from the
repository with its Python dependencies installed. The test creates a private
World copy and private graded Category registry, calls the real HTTP API,
closes the server, clears the weekly decision cache and reopens the SQLite
database. No fixture writes players, submissions, Draws, winners or standings to SQL.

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
- This is a separate opening root for the exact pair. It does not advance the
  ordinary multiweek Tour cursor, populate legacy ranking tables or authorize
  long-season acceptance. The initial FAX ranking policy for release remains
  OPEN. Other Editions receive no dates from this plan.
